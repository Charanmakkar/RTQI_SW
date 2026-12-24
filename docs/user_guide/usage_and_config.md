# Usage & Configuration Guide

## Running the Application
- **GUI Mode (Windows 10 / RPi5 Desktop)**:
  ```bash
  python main.py
  ```
- **Headless Mode (RPi5 CLI / Auto-start)**:
  ```bash
  python main.py --headless
  ```
- **Custom Config**:
  ```bash
  python main.py --config config/settings.yaml
  ```

## Switching Sensor Modes (`config/settings.yaml`)
- **Static data (Phase 1 default)**: `sensors.gps.mode: "static"`, `sensors.imu.mode: "static"`
- **Simulated driving/bumps**: `sensors.gps.mode: "mock_route"`, `sensors.imu.mode: "mock_vibration"`
- **Live hardware (Phase 2)**: `sensors.gps.mode: "serial_nmea"`, `sensors.imu.mode: "i2c_mpu6050"`
