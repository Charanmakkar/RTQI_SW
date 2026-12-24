# RTQI_SW — Real-Time Pothole Detection & Road Quality Index

**RTQI_SW** is a real-time road pothole detection, geo-tagging, and analytics system built with **Python**, **OpenCV**, **YOLOv12**, **ByteTrack**, **SQLite (WAL)**, and **PySide6**. It is designed for **Windows 10** development and **Raspberry Pi 5** edge deployment.

## Key Features
- **Zero-Delay Parallel Pipeline**: Decoupled threads for camera capture (drop-oldest bounded queue), sensor polling, YOLOv12 inference, GUI rendering, and async disk/DB writes.
- **Zero-Duplicate Multi-Pothole Counting**: ByteTrack object tracking + confirmation gate (`min_confirm_frames`) + rolling deduplication cache ensures multiple potholes in one frame are counted accurately and the same pothole is never counted twice.
- **Detection-Only Evidence Storage**: Saves annotated evidence JPEGs (with GPS, IMU, timestamp, and track IDs burned onto the HUD) into `results/images/YYYY-MM-DD/` and records metadata in local SQLite (`data/rtqi.db`).
- **Phase 1 & Phase 2 Sensor Abstraction**: Switch seamlessly in `config/settings.yaml` between `static`, `mock_route` / `mock_vibration`, and live hardware (`serial_nmea` GPS + `i2c_mpu6050`/`i2c_mpu9250` 6/9-axis IMU).
- **Analytics & Reports Dashboard**: Filter captured potholes by geographic area (Lat/Lon bounds), time, and impact G-force; inspect evidence side-by-side; export **CSV** and **PDF** reports.
- **RPi5 Safety Watchdog**: Monitors SoC temperature, CPU/RAM, free disk space, and auto-reconnects dropped cameras.

## Project Structure
```text
RTQI_SW/
├── main.py                  # Entry point (GUI & --headless CLI)
├── config/                  # settings.yaml & bytetrack.yaml
├── core/                    # Config loader, logger, watchdog, parallel pipeline
├── detection/               # YOLOv12 detector, ByteTrack deduplicator, HUD annotator
├── sensors/                 # Base interfaces, static/mock providers, NMEA GPS & I2C IMU
├── storage/                 # SQLite WAL manager & JPEG evidence writer
├── gui/                     # PySide6 Live Monitor, Dashboard & CSV/PDF report generator
├── planning/                # Architecture & phased roadmap
├── docs/                    # Categorized docs (architecture, hardware_rpi5, sensors, user_guide)
├── sample_inputs/           # Sample road videos/images for testing
├── results/                 # Local evidence images, reports & logs
├── data/                    # Local SQLite DB & YOLOv12 model weights (data/models/)
└── tests/                   # Automated pytest suite
```

## Quickstart (Windows 10)
1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Place your pothole-trained YOLOv12 weights at `data/models/yolov12n_pothole.pt` (if omitted, `fallback_to_mock_if_missing: true` lets you test the GUI, sensors, and pipeline safely).
3. Configure camera/video source and sensor modes in `config/settings.yaml`.
4. Launch the application:
   ```bash
   python main.py
   ```

## Running Tests
```bash
python -m pytest tests/ -v
```

## Documentation
- **Interactive HTML Documentation Website**: [html-doc/index.html](html-doc/index.html) (offline-ready, diagrams, graphs, pinouts)
- **Markdown Documentation Hub**: [docs/README.md](docs/README.md)
- **Changelog & Version History**: [CHANGELOG.md](CHANGELOG.md) ([VERSION](VERSION))
- **Architecture & Database**: [docs/architecture/pipeline_and_db.md](docs/architecture/pipeline_and_db.md)
- **Developer & Module Reference**: [docs/api_and_modules/module_reference.md](docs/api_and_modules/module_reference.md)
- **User & Config Guide**: [docs/user_guide/usage_and_config.md](docs/user_guide/usage_and_config.md)
- **Raspberry Pi 5 Setup & Tuning**: [docs/hardware_rpi5/rpi5_setup_and_tuning.md](docs/hardware_rpi5/rpi5_setup_and_tuning.md)
- **GPS & 6/9-Axis IMU Guide**: [docs/sensors/gps_imu_wiring.md](docs/sensors/gps_imu_wiring.md)
- **Testing & Verification**: [docs/testing/testing_and_verification.md](docs/testing/testing_and_verification.md)

