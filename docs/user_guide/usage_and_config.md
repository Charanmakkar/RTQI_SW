# Configuration & Usage Guide

## 1. Running RTQI_SW

### GUI Mode (Windows 10 Dev & RPi5 Desktop)
```bash
python main.py
```
- **Live Detection Tab**: Click **Start Live Detection** to begin streaming, tracking, and saving confirmed pothole evidence. Click **Stop** to end the session cleanly.
- **Analytics & Reports Dashboard Tab**: Filter stored potholes by **Min/Max Latitude**, **Min/Max Longitude**, **Min Confidence**, and **Min Impact G**. Click any row to inspect the saved evidence JPEG and full GPS/IMU telemetry side-by-side, or click **Export CSV** / **Export PDF**.

### Headless Mode (Raspberry Pi 5 Production)
```bash
python main.py --headless --config config/settings.yaml
```
Handles `SIGINT` / `SIGTERM` cleanly, flushing queued evidence to disk and SQLite before exiting.

---

## 2. Master Configuration Reference (`config/settings.yaml`)

### `app`
| Key | Default | Description |
|---|---|---|
| `device_name` | `"win10-dev"` | Identifier recorded in `sessions` table |
| `headless` | `false` | Force CLI headless mode without `--headless` flag |

### `camera`
| Key | Default | Description |
|---|---|---|
| `source` | `0` | `0`/`1` (USB webcam), `"picamera2"` (RPi5 CSI), `"sample_inputs/video.mp4"`, or `"rtsp://..."` |
| `width`, `height` | `640`, `480` | Requested capture resolution (optimal USB webcam size for `imgsz=416`) |
| `target_fps` | `30` | Target capture FPS |
| `reconnect_delay_sec` | `3.0` | Wait time before retrying disconnected camera |
| `loop_video_file` | `true` | Loop when `source` is a local video file |

### `detector`
| Key | Default | Description |
|---|---|---|
| `model_path` | `"data/models/yolo11n_pothole.pt"` | Path to `.pt`, `.onnx`, or `_ncnn_model` directory |
| `backend` | `"pytorch"` | `"pytorch"`, `"onnx"`, or `"ncnn"` |
| `device` | `"auto"` | `"auto"`, `"cpu"`, or `"cuda:0"` |
| `imgsz` | `416` | Inference size (`416` recommended balance; `320` for max FPS) |
| `conf_threshold` | `0.35` | Minimum detection confidence |
| `iou_threshold` | `0.45` | NMS IoU threshold |
| `target_classes` | `["pothole"]` | Class filter (empty list = accept all model classes) |
| `fallback_to_mock_if_missing` | `true` | Run in safe dry-run mode if weights file is absent |

### `tracker`
| Key | Default | Description |
|---|---|---|
| `tracker_config` | `"config/bytetrack.yaml"` | ByteTrack parameters |
| `min_confirm_frames` | `3` | Frames a `track_id` must persist before counting |
| `dedup_cache_size` | `5000` | Max unique IDs in rolling deduplication cache |
| `dedup_ttl_sec` | `300.0` | Seconds before an unseen `track_id` expires |

### `sensors`
| Key | Default | Description |
|---|---|---|
| `poll_rate_hz` | `10.0` | Background sensor polling frequency |
| `gps.mode` | `"static"` | `"static"`, `"mock_route"`, or `"serial_nmea"` |
| `gps.serial_port` | `"COM3"` | Windows: `"COM3"`, RPi5: `"/dev/ttyAMA0"` or `"/dev/ttyUSB0"` |
| `imu.mode` | `"static"` | `"static"`, `"mock_vibration"`, `"i2c_mpu6050"`, or `"i2c_mpu9250"` |
| `imu.axes` | `6` | `6` (accel+gyro) or `9` (accel+gyro+mag) |
| `imu.i2c_bus`, `i2c_address` | `1`, `0x68` | RPi5 I2C bus and IMU address |

### `storage` & `safety`
| Key | Default | Description |
|---|---|---|
| `storage.db_path` | `"data/rtqi.db"` | Local SQLite WAL database file |
| `storage.results_dir` | `"results/images"` | Date-organized JPEG evidence folder |
| `storage.reports_dir` | `"results/reports"` | Exported CSV/PDF reports folder |
| `storage.jpeg_quality` | `88` | JPEG compression quality (1–100) |
| `storage.save_raw_alongside` | `false` | Also save unannotated raw frame |
| `safety.queue_max_frames` | `2` | Bounded capture queue size (drop-oldest) |
| `safety.min_free_disk_mb` | `500` | Pause image saving if free disk drops below threshold |
| `safety.rpi_temp_warn_c` | `75.0` | Log/GUI thermal warning threshold (°C) |
| `safety.rpi_temp_throttle_c` | `80.0` | Enable `throttle_frame_skip` above this SoC temperature |

### YOLO11n Resolution Guide (`416` vs `320`)
Benchmarked on CPU (`torch 2.11.0+cpu`, `ultralytics 8.4.41`, `640×480` USB camera input):

| `imgsz` | Latency | FPS | Pixels | Recommendation |
| :--- | :--- | :--- | :--- | :--- |
| **`416` (default)** | **64.1 ms** | **15.6 FPS** | **173,056** (+69%) | Best pothole recall and ByteTrack stability |
| `320` | 51.6 ms | 19.4 FPS | 102,400 | Use if you need maximum FPS on slower CPUs |

For faster CPU inference after placing your trained weights at `data/models/yolo11n_pothole.pt`, export to ONNX or NCNN:
```bash
yolo export model=data/models/yolo11n_pothole.pt format=onnx imgsz=416
```

---

## 3. Troubleshooting
- **`[NO WEIGHTS - DRY RUN]` shown in HUD**: Place your pothole-trained YOLO11n weights at `data/models/yolo11n_pothole.pt`.
- **Camera unavailable**: Verify `camera.source` in `config/settings.yaml` (e.g. `0` for built-in webcam or a valid video path). `CaptureWorker` automatically retries every `reconnect_delay_sec`.
- **Dashboard shows 0 rows**: Ensure a detection session ran and confirmed potholes, then click **Apply / Refresh** or **Reset**.
