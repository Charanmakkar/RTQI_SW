# Module & API Reference

## Package Overview

| Package | Responsibility | Key Files |
|---|---|---|
| `core/` | Configuration, logging, health watchdog, and thread orchestration | `config_loader.py`, `logger.py`, `watchdog.py`, `pipeline.py` |
| `detection/` | YOLO11n inference, ByteTrack deduplication, and OpenCV HUD | `detector.py`, `tracker.py`, `annotator.py` |
| `sensors/` | Sensor interfaces, Phase 1 static/mock providers, Phase 2 hardware drivers | `base.py`, `mock_sensors.py`, `gps_nmea.py`, `imu_i2c.py` |
| `storage/` | SQLite WAL persistence and date-organized JPEG evidence writer | `database.py`, `image_writer.py` |
| `gui/` | PySide6 desktop UI, area-filtered Dashboard, and CSV/PDF reports | `main_window.py`, `live_view.py`, `dashboard_view.py`, `report_generator.py` |

---

## Core Interfaces & Extension Points

### 1. `core/config_loader.py`
- `load_settings(config_path="config/settings.yaml") -> Settings`: Parses YAML into typed dataclasses (`AppConfig`, `CameraConfig`, `DetectorConfig`, `TrackerConfig`, `SensorsConfig`, `StorageConfig`, `SafetyConfig`, `LoggingConfig`).

### 2. `detection/detector.py`
- `DetectionBox(track_id, confidence, class_name, bbox)`: Normalized detection output.
- `PotholeDetector.detect_and_track(frame: np.ndarray) -> List[DetectionBox]`: Runs Ultralytics `model.track(persist=True)`. Automatically enters dry-run mode if weights are missing and `fallback_to_mock_if_missing: true`.
- `PotholeDetector.reset_tracker()`: Resets ByteTrack internal state between sessions.

### 3. `sensors/base.py`
- `BaseGPSProvider` / `BaseIMUProvider`: Abstract base classes with `.read()` and `.close()`.
- To add a new sensor (e.g., BNO085 or CAN-bus speed):
  1. Subclass `BaseGPSProvider` or `BaseIMUProvider`.
  2. Register the new `mode` string in `build_sensor_providers()` inside `sensors/mock_sensors.py`.
  3. Set the new mode in `config/settings.yaml`.

### 4. `storage/database.py`
- `DatabaseManager.create_session(device_name, gps_mode, imu_mode) -> int`
- `DatabaseManager.insert_event(event: PotholeEventRecord) -> int`
- `DatabaseManager.insert_events_batch(events: List[PotholeEventRecord]) -> int`
- `DatabaseManager.query_events(min_lat, max_lat, min_lon, max_lon, start_utc, end_utc, min_conf, min_impact_g, limit) -> List[Dict]`

### 5. `gui/report_generator.py`
- `ReportGenerator.export_csv(events, prefix="rtqi_report") -> Path`
- `ReportGenerator.export_pdf(events, area_summary, prefix="rtqi_report") -> Path`: Generates multi-page A4 PDF reports with summary KPIs and repeated table headers.
