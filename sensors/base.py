"""Base sensor interfaces and thread-safe TelemetrySnapshot."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timezone
import math
import threading
import time
from typing import Optional, Tuple

from core.config_loader import SensorsConfig


@dataclass
class GPSReading:
    latitude: float
    longitude: float
    speed_kmh: float
    satellites: int = 0
    fix_valid: bool = True
    source: str = "static"


@dataclass
class IMUReading:
    accel_x: float
    accel_y: float
    accel_z: float
    gyro_x: float = 0.0
    gyro_y: float = 0.0
    gyro_z: float = 0.0
    mag_x: Optional[float] = None
    mag_y: Optional[float] = None
    mag_z: Optional[float] = None
    impact_g: float = 1.0
    source: str = "static"

    @staticmethod
    def compute_g(ax: float, ay: float, az: float) -> float:
        return round(math.sqrt(ax * ax + ay * ay + az * az) / 9.80665, 3)


@dataclass
class TelemetrySnapshot:
    timestamp_utc: str
    gps: GPSReading
    imu: IMUReading


class BaseGPSProvider(ABC):
    @abstractmethod
    def read(self) -> GPSReading:
        """Return latest GPS reading."""

    def close(self) -> None:
        pass


class BaseIMUProvider(ABC):
    @abstractmethod
    def read(self) -> IMUReading:
        """Return latest 6-axis or 9-axis IMU reading."""

    def close(self) -> None:
        pass


class SensorManager:
    """Polls GPS and IMU providers in a background thread with lock-protected latest snapshot."""

    def __init__(self, cfg: SensorsConfig, gps_provider: BaseGPSProvider, imu_provider: BaseIMUProvider) -> None:
        self._cfg = cfg
        self._gps = gps_provider
        self._imu = imu_provider
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._latest = TelemetrySnapshot(
            timestamp_utc=datetime.now(timezone.utc).isoformat(),
            gps=self._gps.read(),
            imu=self._imu.read(),
        )

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._poll_loop, name="SensorWorker", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        self._gps.close()
        self._imu.close()

    def get_latest(self) -> TelemetrySnapshot:
        with self._lock:
            return self._latest

    def _poll_loop(self) -> None:
        interval = 1.0 / max(1.0, self._cfg.poll_rate_hz)
        while not self._stop_event.is_set():
            gps_val = self._gps.read()
            imu_val = self._imu.read()
            snap = TelemetrySnapshot(
                timestamp_utc=datetime.now(timezone.utc).isoformat(),
                gps=gps_val,
                imu=imu_val,
            )
            with self._lock:
                self._latest = snap
            time.sleep(interval)
