"""Phase 1 static and simulated dynamic GPS/IMU sensor providers."""

import math
import random
import time

from core.config_loader import GPSConfig, IMUConfig, SensorsConfig
from sensors.base import BaseGPSProvider, BaseIMUProvider, GPSReading, IMUReading


class StaticGPSProvider(BaseGPSProvider):
    """Returns fixed GPS coordinates from settings.yaml."""

    def __init__(self, cfg: GPSConfig) -> None:
        self._cfg = cfg

    def read(self) -> GPSReading:
        return GPSReading(
            latitude=self._cfg.static_lat,
            longitude=self._cfg.static_lon,
            speed_kmh=self._cfg.static_speed_kmh,
            satellites=8,
            fix_valid=True,
            source="static",
        )


class MockRouteGPSProvider(BaseGPSProvider):
    """Simulates vehicle movement along a road loop for dashboard area-filter testing."""

    def __init__(self, cfg: GPSConfig) -> None:
        self._cfg = cfg
        self._start = time.time()

    def read(self) -> GPSReading:
        t = time.time() - self._start
        # Simulate ~500m loop around static base coordinates
        dlat = 0.0025 * math.sin(t * 0.08)
        dlon = 0.0025 * math.cos(t * 0.08)
        speed = max(15.0, self._cfg.static_speed_kmh + 5.0 * math.sin(t * 0.2))
        return GPSReading(
            latitude=round(self._cfg.static_lat + dlat, 6),
            longitude=round(self._cfg.static_lon + dlon, 6),
            speed_kmh=round(speed, 1),
            satellites=10,
            fix_valid=True,
            source="mock_route",
        )


class StaticIMUProvider(BaseIMUProvider):
    """Returns fixed 6-axis or 9-axis IMU values from settings.yaml."""

    def __init__(self, cfg: IMUConfig) -> None:
        self._cfg = cfg

    def read(self) -> IMUReading:
        ax, ay, az = self._cfg.static_accel
        gx, gy, gz = self._cfg.static_gyro
        mx, my, mz = (self._cfg.static_mag if self._cfg.axes == 9 else (None, None, None))
        return IMUReading(
            accel_x=ax,
            accel_y=ay,
            accel_z=az,
            gyro_x=gx,
            gyro_y=gy,
            gyro_z=gz,
            mag_x=mx,
            mag_y=my,
            mag_z=mz,
            impact_g=IMUReading.compute_g(ax, ay, az),
            source="static",
        )


class MockVibrationIMUProvider(BaseIMUProvider):
    """Simulates road vibration with occasional pothole bump spikes."""

    def __init__(self, cfg: IMUConfig) -> None:
        self._cfg = cfg

    def read(self) -> IMUReading:
        bump = random.uniform(2.5, 5.5) if random.random() < 0.08 else 0.0
        ax = round(random.uniform(-0.35, 0.35), 3)
        ay = round(random.uniform(-0.35, 0.35), 3)
        az = round(9.81 + random.uniform(-0.4, 0.4) + bump, 3)
        gx = round(random.uniform(-2.0, 2.0), 2)
        gy = round(random.uniform(-2.0, 2.0), 2)
        gz = round(random.uniform(-1.5, 1.5), 2)
        mx, my, mz = (self._cfg.static_mag if self._cfg.axes == 9 else (None, None, None))
        return IMUReading(
            accel_x=ax,
            accel_y=ay,
            accel_z=az,
            gyro_x=gx,
            gyro_y=gy,
            gyro_z=gz,
            mag_x=mx,
            mag_y=my,
            mag_z=mz,
            impact_g=IMUReading.compute_g(ax, ay, az),
            source="mock_vibration",
        )


def build_sensor_providers(cfg: SensorsConfig):
    """Factory that creates GPS and IMU providers based on settings.yaml."""
    from sensors.gps_nmea import SerialNMEAGPSProvider
    from sensors.imu_i2c import I2CIMUProvider

    gps_mode = cfg.gps.mode.lower()
    if gps_mode == "mock_route":
        gps = MockRouteGPSProvider(cfg.gps)
    elif gps_mode == "serial_nmea":
        gps = SerialNMEAGPSProvider(cfg.gps)
    else:
        gps = StaticGPSProvider(cfg.gps)

    imu_mode = cfg.imu.mode.lower()
    if imu_mode == "mock_vibration":
        imu = MockVibrationIMUProvider(cfg.imu)
    elif imu_mode in ("i2c_mpu6050", "i2c_mpu9250"):
        imu = I2CIMUProvider(cfg.imu)
    else:
        imu = StaticIMUProvider(cfg.imu)

    return gps, imu
