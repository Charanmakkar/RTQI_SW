"""Phase 2: I2C 6-axis/9-axis IMU driver for Raspberry Pi 5 (MPU6050 / MPU9250)."""

import logging
import time
from core.config_loader import IMUConfig
from sensors.base import BaseIMUProvider, IMUReading

logger = logging.getLogger("rtqi.imu")


class I2CIMUProvider(BaseIMUProvider):
    """Reads 6-axis/9-axis accelerometer & gyroscope over RPi5 I2C bus with auto-reconnect."""

    PWR_MGMT_1 = 0x6B
    ACCEL_XOUT_H = 0x3B
    GYRO_XOUT_H = 0x43
    RECONNECT_INTERVAL_SEC = 5.0

    def __init__(self, cfg: IMUConfig) -> None:
        self._cfg = cfg
        self._bus = None
        self._last_retry_ts = 0.0
        self._last = IMUReading(
            accel_x=0.0,
            accel_y=0.0,
            accel_z=9.81,
            impact_g=1.0,
            source=cfg.mode,
        )
        self._connect()

    def _connect(self) -> None:
        self._last_retry_ts = time.monotonic()
        try:
            import smbus2  # type: ignore

            self._bus = smbus2.SMBus(self._cfg.i2c_bus)
            self._bus.write_byte_data(self._cfg.i2c_address, self.PWR_MGMT_1, 0)
            logger.info("Connected to IMU over I2C bus %d addr 0x%02X", self._cfg.i2c_bus, self._cfg.i2c_address)
        except Exception as exc:
            logger.warning("I2C IMU unavailable (%s); returning fallback reading.", exc)
            self._bus = None

    def _read_word_2c(self, reg: int) -> int:
        high = self._bus.read_byte_data(self._cfg.i2c_address, reg)
        low = self._bus.read_byte_data(self._cfg.i2c_address, reg + 1)
        val = (high << 8) + low
        return val - 65536 if val >= 0x8000 else val

    def read(self) -> IMUReading:
        if self._bus is None:
            if (time.monotonic() - self._last_retry_ts) >= self.RECONNECT_INTERVAL_SEC:
                self._connect()
            if self._bus is None:
                return self._last
        try:
            # Default MPU6050/9250 scale: ±2g (16384 LSB/g), ±250 deg/s (131 LSB/deg/s)
            ax = round((self._read_word_2c(self.ACCEL_XOUT_H) / 16384.0) * 9.80665, 3)
            ay = round((self._read_word_2c(self.ACCEL_XOUT_H + 2) / 16384.0) * 9.80665, 3)
            az = round((self._read_word_2c(self.ACCEL_XOUT_H + 4) / 16384.0) * 9.80665, 3)
            gx = round(self._read_word_2c(self.GYRO_XOUT_H) / 131.0, 2)
            gy = round(self._read_word_2c(self.GYRO_XOUT_H + 2) / 131.0, 2)
            gz = round(self._read_word_2c(self.GYRO_XOUT_H + 4) / 131.0, 2)
            self._last = IMUReading(
                accel_x=ax,
                accel_y=ay,
                accel_z=az,
                gyro_x=gx,
                gyro_y=gy,
                gyro_z=gz,
                impact_g=IMUReading.compute_g(ax, ay, az),
                source=self._cfg.mode,
            )
        except Exception as exc:
            logger.debug("I2C IMU read error (%s); will retry.", exc)
            self.close()
        return self._last

    def close(self) -> None:
        if self._bus is not None:
            try:
                self._bus.close()
            except Exception:
                pass
            self._bus = None
