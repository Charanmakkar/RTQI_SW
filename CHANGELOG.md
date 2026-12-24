# Changelog

All notable changes to **RTQI_SW** are documented in this file.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and [Semantic Versioning](https://semver.org/).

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
