# Pipeline, Deduplication & Database Architecture

## 1. Parallel Producer-Consumer Pipeline

`RTQIPipeline` (`core/pipeline.py`) decouples I/O, AI inference, sensor polling, disk persistence, and GUI rendering across dedicated threads so slow operations never block the live camera feed.

```mermaid
flowchart LR
    CAM["CaptureWorker\n(OpenCV / Picamera2 / Video)"] -->|"_capture_q (maxsize=2)\nDrop-oldest policy"| INF["InferenceWorker\n(YOLOv12 + ByteTrack + HUD)"]
    SENS["SensorWorker\n(GPS + 6/9-axis IMU @ 10Hz)"] -->|"Lock-protected\nTelemetrySnapshot"| INF
    WD["SystemWatchdog\n(CPU / Disk / RPi5 Temp)"] -.->|"Adaptive frame-skip\n& disk-low guard"| INF
    INF -->|"LiveFramePacket\n(Qt Signal)"| GUI["PySide6 GUI\n(Format_BGR888)"]
    INF -->|"_storage_q (maxsize=128)\nConfirmed batches only"| STOR["StorageWorker\n(JPEG + SQLite WAL)"]
```

### Zero-Delay Guarantees
1. **Drop-Oldest Bounded Capture Queue**: `_put_drop_oldest()` ensures `_capture_q` never accumulates stale frames; `InferenceWorker` always processes the newest frame.
2. **Non-Blocking Sensor Reads**: `SensorManager` polls GPS/IMU on its own thread and exposes `get_latest()` via a lightweight `threading.Lock`.
3. **ROI-Only HUD Blending**: `FrameAnnotator` (`detection/annotator.py`) blends only the top `84px` banner slice (`out[:banner_h, :]`) instead of copying the full frame.
4. **Zero-Copy GUI Rendering**: `LiveMonitorWidget` passes `QImage.Format_BGR888` directly to Qt6 without an extra `cv2.cvtColor(..., COLOR_BGR2RGB)` copy.
5. **Graceful Shutdown Order**: `RTQIPipeline.stop()` joins `CaptureWorker` and `InferenceWorker` first, then waits for `StorageWorker` to finish draining `_storage_q` before closing the session in SQLite.

---

## 2. Multi-Pothole Tracking & Zero-Duplicate Counting

Implemented in `detection/detector.py` (`PotholeDetector`) and `detection/tracker.py` (`PotholeDeduplicator`):

1. **Object Tracking**: Each frame is processed by `YOLOv12` + `ByteTrack` (`persist=True`), assigning each pothole a persistent integer `track_id`.
2. **Confirmation Gate**: A `track_id` must be observed for at least `min_confirm_frames` (default `3`) before it is counted, filtering out single-frame false positives.
3. **Rolling Deduplication Cache**:
   - Confirmed IDs are stored in an `OrderedDict[int, float]` (`track_id -> last_seen_ts`), bounded by `dedup_cache_size` (default `5000`) and `dedup_ttl_sec` (default `300s`).
   - When an already-counted `track_id` stays in view, its timestamp is updated and `move_to_end(tid)` keeps the cache strictly ordered by recency.
   - Stale unconfirmed candidates in `_pending_counts` are periodically pruned so long drives never leak memory.
4. **Multi-Pothole Frame Batching**:
   - If multiple new potholes are confirmed in the same frame (e.g., 3 potholes with distinct `track_id`s), all 3 are counted accurately.
   - `StorageWorker` saves **one** shared evidence JPEG for that frame batch and inserts all 3 rows atomically via `DatabaseManager.insert_events_batch()`.

---

## 3. Severity Scoring Formula

Calculated in `RTQIPipeline._storage_loop()`:

```python
bump_bonus = max(0.0, imu.impact_g - 1.0) * 0.5
severity_score = round(min(1.0, detection.confidence * 0.7 + bump_bonus), 3)
```

- Visual confidence contributes up to `0.70`.
- Physical impact above `1.0 G` (measured by the accelerometer) boosts the severity score up to `1.00`.

---

## 4. Local SQLite WAL Database Schema

Stored locally at `data/rtqi.db` (`storage/database.py`) with `PRAGMA journal_mode=WAL;` and `PRAGMA synchronous=NORMAL;` so the Dashboard can query concurrently while `StorageWorker` writes.

### Table: `sessions`
| Column | Type | Description |
|---|---|---|
| `id` | `INTEGER PRIMARY KEY` | Auto-increment session ID |
| `started_at` | `TEXT` | UTC ISO-8601 start timestamp |
| `ended_at` | `TEXT` | UTC ISO-8601 end timestamp |
| `device_name` | `TEXT` | Configured device identifier (e.g. `win10-dev`, `rpi5-unit-01`) |
| `app_version` | `TEXT` | Software version recorded at session start (e.g. `1.0.0`) |
| `gps_mode` | `TEXT` | Active GPS mode (`static`, `mock_route`, `serial_nmea`) |
| `imu_mode` | `TEXT` | Active IMU mode (`static`, `mock_vibration`, `i2c_mpu6050`, `i2c_mpu9250`) |
| `total_unique_potholes` | `INTEGER` | Final deduplicated pothole count for the session |

### Table: `pothole_events`
| Column | Type | Description |
|---|---|---|
| `id` | `INTEGER PRIMARY KEY` | Auto-increment event ID |
| `session_id` | `INTEGER` | Foreign key to `sessions.id` |
| `track_id` | `INTEGER` | ByteTrack persistent ID |
| `timestamp_utc` | `TEXT` | UTC ISO-8601 capture timestamp |
| `latitude`, `longitude` | `REAL` | GPS coordinates (indexed: `idx_events_lat_lon`) |
| `speed_kmh` | `REAL` | Vehicle speed in km/h |
| `accel_x`, `accel_y`, `accel_z` | `REAL` | Accelerometer axes in m/s² |
| `gyro_x`, `gyro_y`, `gyro_z` | `REAL` | Gyroscope axes in deg/s |
| `impact_g` | `REAL` | Total acceleration magnitude in G |
| `confidence` | `REAL` | YOLOv12 detection confidence (0–1) |
| `bbox_x1..bbox_y2` | `INTEGER` | Bounding box pixel coordinates |
| `severity_score` | `REAL` | Combined visual + IMU severity (0–1) |
| `image_path` | `TEXT` | Local path to saved JPEG evidence |
