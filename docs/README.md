# RTQI_SW Documentation Hub

Welcome to the official documentation for **RTQI_SW** (Real-Time Road Quality Index Software).

## Documentation Categories

| Category | Document | Description |
|---|---|---|
| **Architecture** | [Pipeline, Deduplication & Database](architecture/pipeline_and_db.md) | Multi-threaded zero-delay pipeline, ByteTrack deduplication, severity scoring, and SQLite WAL schema. |
| **Developer Reference** | [Module & API Reference](api_and_modules/module_reference.md) | Detailed reference for `core/`, `detection/`, `sensors/`, `storage/`, `gui/`, and extension patterns. |
| **User Guide** | [Configuration & Usage Guide](user_guide/usage_and_config.md) | Complete `settings.yaml` & `bytetrack.yaml` reference, GUI/Dashboard walkthrough, and troubleshooting. |
| **Raspberry Pi 5** | [RPi5 Setup & Performance Tuning](hardware_rpi5/rpi5_setup_and_tuning.md) | OS setup, Picamera2, NCNN/ONNX export, thermal watchdog tuning, and `systemd` headless service. |
| **Sensors (Phase 1 & 2)** | [GPS & 6/9-Axis IMU Guide](sensors/gps_imu_wiring.md) | Static/mock modes, RPi5 pinouts, I2C/UART setup, and driver internals. |
| **Deployment & Testing** | [Deployment & Testing Guide](deployment/deployment_and_testing.md) | Master `.pt` → NCNN/ONNX export, `backend: "auto"`, `YOLO11n` benchmark, `rtqi.bat`/`rtqi.sh` launchers, logs, and checklist. |
| **Testing & QA** | [Testing & Verification Guide](testing/testing_and_verification.md) | Automated `pytest` suite, sample video testing, and verification guide. |

## Related Planning Documents
- [System Architecture Overview](../planning/architecture.md)
- [Phased Implementation Roadmap](../planning/roadmap.md)
