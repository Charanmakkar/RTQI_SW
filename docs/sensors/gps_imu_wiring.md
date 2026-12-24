# GPS & 6-Axis / 9-Axis IMU Guide (Phase 1 & Phase 2)

## 1. Phase 1: Static & Simulated Modes (No Hardware Required)
Configure `sensors` in `config/settings.yaml`:
- **Static coordinates & gravity**:
  ```yaml
  sensors:
    gps:
      mode: "static"
    imu:
      mode: "static"
  ```
- **Simulated driving loop & road bumps** (great for testing Dashboard area-range filtering):
  ```yaml
  sensors:
    gps:
      mode: "mock_route"
    imu:
      mode: "mock_vibration"
  ```

## 2. Phase 2: Hardware Wiring on Raspberry Pi 5

### I2C 6-Axis / 9-Axis IMU (MPU6050 / MPU9250)
| IMU Pin | RPi5 Physical Pin | Function |
|---|---|---|
| `VCC` | Pin 1 (`3.3V`) | Power (verify module logic level) |
| `GND` | Pin 6 (`GND`) | Ground |
| `SDA` | Pin 3 (`GPIO 2`) | I2C1 Data |
| `SCL` | Pin 5 (`GPIO 3`) | I2C1 Clock |

Verify the sensor is detected on bus 1:
```bash
sudo i2cdetect -y 1
```
Default address is `0x68` (or `0x69` if `AD0` is pulled high).

### UART / USB GPS (NEO-6M / NEO-8M)
- **USB GPS**: Plug into any USB port; set `serial_port: "/dev/ttyUSB0"` on RPi5 (or `"COM3"` on Windows).
- **UART GPS**: Connect GPS `TX` -> RPi5 Pin 10 (`GPIO 15 / RXD`), GPS `RX` -> Pin 8 (`GPIO 14 / TXD`), `VCC` -> `3.3V/5V`, `GND` -> `GND`; set `serial_port: "/dev/ttyAMA0"`.

## 3. Driver Behavior & Reliability
- **NMEA Buffer Draining (`sensors/gps_nmea.py`)**: Reads up to 16 queued sentences per poll cycle so GPS fixes (`$GPRMC`/`$GNRMC`, `$GPGGA`/`$GNGGA`) never lag behind the camera.
- **I2C Auto-Reconnect (`sensors/imu_i2c.py`)**: Automatically closes and retries the I2C bus every 5 seconds on transient electrical/bus errors.
- **Impact G-Force**: Computed continuously as $\sqrt{a_x^2 + a_y^2 + a_z^2} / 9.80665$.
