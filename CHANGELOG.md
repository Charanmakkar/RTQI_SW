# Changelog

All notable changes to **RTQI_SW** are documented in this file.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and [Semantic Versioning](https://semver.org/).

## [Unreleased]
### Added
- `scripts/export_model.py` helper to export master `data/models/yolo11n_pothole.pt` weights to NCNN (RPi5) or ONNX (x86 CPU) at the configured `imgsz`.
- `config/settings.rpi5.yaml` headless production profile targeting explicit NCNN (`data/models/yolo11n_pothole_ncnn_model`).
- Smart `backend: "auto"` resolution in `detection/detector.py` (`resolve_model_path`) preferring `_ncnn_model` on ARM, `.onnx` on x86 CPU, and `.pt` on CUDA, with unit tests in `tests/test_detector_resolution.py`.

### Changed
- Switched default detector model from YOLOv12 to **YOLO11n** (`data/models/yolo11n_pothole.pt`) with `imgsz: 416` (selected over `320` after CPU benchmarking: `64.1 ms / 15.6 FPS` vs `51.6 ms / 19.4 FPS` with 69% more pixels for better pothole recall).
- Optimized USB camera capture defaults to `640×480` @ 30 FPS, `CAP_PROP_BUFFERSIZE=1`, and Windows `cv2.CAP_DSHOW` backend with automatic fallback.
- Lowered `conf_threshold` to `0.35` and aligned `config/bytetrack.yaml` thresholds (`track_high_thresh: 0.40`, `new_track_thresh: 0.45`) for steadier tracking at `416`/`320`.
- Added YOLO11n CPU benchmark results, USB camera tuning notes, and ONNX export instructions to `docs/` and `html-doc/index.html`.

## [1.0.0] - 2026-12-25
### Added
- Multi-threaded zero-delay pipeline (`CaptureWorker`, `SensorWorker`, `InferenceWorker`, `StorageWorker`) with drop-oldest bounded queues.
- YOLOv12 + ByteTrack pothole detection with `PotholeDeduplicator` confirmation gate and TTL-ordered `OrderedDict` cache (zero duplicate counts).
- Phase 1 static/mock GPS & 6/9-axis IMU providers and Phase 2 `serial_nmea` GPS + `i2c_mpu6050`/`i2c_mpu9250` hardware drivers.
- Local SQLite WAL database (`data/rtqi.db`) with atomic batch inserts and date-organized JPEG evidence storage (`results/images/`).
- PySide6 Live Monitor (`Format_BGR888` zero-copy display) and Area-Filtered Analytics Dashboard with CSV and multi-page PDF report export.
- Raspberry Pi 5 support (`Picamera2`, thermal/disk `SystemWatchdog`, NCNN/ONNX export docs).
- Categorized Markdown documentation (`docs/`) and interactive offline HTML documentation (`html-doc/index.html`).
- Centralized SemVer tracking (`VERSION`, `core/version.py`), `--version` CLI flag, and session version auditing.
