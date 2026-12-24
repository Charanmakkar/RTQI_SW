# RTQI_SW — Implementation Roadmap

## Phase 1: Core Vision, Deduplication & Offline/Static Telemetry (Windows 10 Dev)
- [x] Modular project layout (`core/`, `detection/`, `sensors/`, `storage/`, `gui/`, `docs/`, `tests/`)
- [x] Config-driven settings (`config/settings.yaml`, `config/bytetrack.yaml`)
- [x] YOLOv12 + ByteTrack multi-pothole tracking & zero-duplicate confirmation gate
- [x] Static & simulated dynamic GPS/IMU providers (`mock_sensors.py`)
- [x] Local SQLite WAL database + detection-only JPEG evidence writer
- [x] PySide6 Live Monitor + Area-Filtered Dashboard + CSV/PDF report export
- [ ] Plug in custom-trained `data/models/yolov12n_pothole.pt` weights

## Phase 2: Live Hardware Sensors & Raspberry Pi 5 Deployment
- [ ] Export YOLOv12 `.pt` weights to ONNX / NCNN (`imgsz: 416` or `320`) for RPi5
- [ ] Connect UART/USB GPS (`mode: "serial_nmea"`) and verify live NMEA fix
- [ ] Connect I2C 6-axis/9-axis IMU (`mode: "i2c_mpu6050"` or `"i2c_mpu9250"`)
- [ ] Calibrate `bump_threshold_g` and severity scoring on real road drives
- [ ] Deploy with `--headless` systemd service or GUI on RPi5
