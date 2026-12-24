"""System health & RPi5 thermal/disk watchdog."""

from dataclasses import dataclass
from pathlib import Path
import shutil
import time
from typing import Optional
import psutil

from core.config_loader import SafetyConfig


@dataclass
class HealthStatus:
    cpu_percent: float
    memory_percent: float
    free_disk_mb: float
    cpu_temp_c: Optional[float]
    disk_low: bool
    thermal_warning: bool
    thermal_throttle: bool
    timestamp: float


class SystemWatchdog:
    """Monitors CPU, RAM, disk space, and RPi5 SoC temperature."""

    THERMAL_SYSFS = Path("/sys/class/thermal/thermal_zone0/temp")

    def __init__(self, safety_cfg: SafetyConfig, storage_path: str = "results") -> None:
        self._cfg = safety_cfg
        self._storage_path = Path(storage_path)
        self._storage_path.mkdir(parents=True, exist_ok=True)

    def read_cpu_temp_c(self) -> Optional[float]:
        """Read Raspberry Pi 5 / Linux SoC temperature; returns None on Windows."""
        if self.THERMAL_SYSFS.exists():
            try:
                raw = self.THERMAL_SYSFS.read_text(encoding="utf-8").strip()
                return float(raw) / 1000.0
            except (OSError, ValueError):
                return None
        return None

    def check(self) -> HealthStatus:
        """Collect current system health snapshot."""
        cpu = psutil.cpu_percent(interval=None)
        mem = psutil.virtual_memory().percent
        usage = shutil.disk_usage(self._storage_path)
        free_mb = usage.free / (1024 * 1024)
        temp_c = self.read_cpu_temp_c()

        return HealthStatus(
            cpu_percent=cpu,
            memory_percent=mem,
            free_disk_mb=free_mb,
            cpu_temp_c=temp_c,
            disk_low=free_mb < self._cfg.min_free_disk_mb,
            thermal_warning=(temp_c is not None and temp_c >= self._cfg.rpi_temp_warn_c),
            thermal_throttle=(temp_c is not None and temp_c >= self._cfg.rpi_temp_throttle_c),
            timestamp=time.time(),
        )
