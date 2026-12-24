# GPS & 6-Axis / 9-Axis IMU Wiring Guide (Phase 2)

## 1. I2C IMU (MPU6050 6-axis / MPU9250 9-axis)
| IMU Pin | RPi5 Pin | Notes |
|---|---|---|
| VCC | Pin 1 (3.3V) | Do not use 5V on 3.3V-only breakouts |
| GND | Pin 6 (GND) | Common ground |
| SDA | Pin 3 (GPIO 2) | I2C1 SDA |
| SCL | Pin 5 (GPIO 3) | I2C1 SCL |

Verify detection with: `sudo i2cdetect -y 1` (expected address `0x68`).

## 2. UART / USB GPS (NEO-6M / NEO-8M)
- **USB GPS**: Plug into USB port; set `sensors.gps.serial_port: "/dev/ttyUSB0"` (or `COM3` on Windows).
- **UART GPS**: Connect TX -> RPi5 GPIO 15 (RXD), RX -> GPIO 14 (TXD), VCC -> 3.3V/5V per module, GND -> GND; set `serial_port: "/dev/ttyAMA0"`.
