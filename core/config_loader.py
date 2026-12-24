"""Typed configuration loader for RTQI_SW."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, List, Union
import yaml

from core.version import APP_NAME, __version__


@dataclass
class AppConfig:
    name: str = APP_NAME
    version: str = __version__
    device_name: str = "win10-dev"
    headless: bool = False


@dataclass
class CameraConfig:
    source: Union[int, str] = 0
    width: int = 1280
    height: int = 720
    target_fps: int = 30
    reconnect_delay_sec: float = 3.0
    loop_video_file: bool = True


@dataclass
class DetectorConfig:
    model_path: str = "data/models/yolov12n_pothole.pt"
    backend: str = "pytorch"
    device: str = "auto"
    imgsz: int = 640
    conf_threshold: float = 0.40
    iou_threshold: float = 0.45
    target_classes: List[str] = field(default_factory=lambda: ["pothole"])
    fallback_to_mock_if_missing: bool = True


@dataclass
class TrackerConfig:
    tracker_config: str = "config/bytetrack.yaml"
    min_confirm_frames: int = 3
    dedup_cache_size: int = 5000
    dedup_ttl_sec: float = 300.0


@dataclass
class GPSConfig:
    mode: str = "static"
    static_lat: float = 13.5556
    static_lon: float = 80.0267
    static_speed_kmh: float = 35.0
    serial_port: str = "COM3"
    baud_rate: int = 9600


@dataclass
class IMUConfig:
    mode: str = "static"
    axes: int = 6
    static_accel: List[float] = field(default_factory=lambda: [0.02, -0.01, 9.81])
    static_gyro: List[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])
    static_mag: List[float] = field(default_factory=lambda: [25.0, -5.0, 42.0])
    i2c_bus: int = 1
    i2c_address: int = 0x68
    bump_threshold_g: float = 1.35


@dataclass
class SensorsConfig:
    poll_rate_hz: float = 10.0
    gps: GPSConfig = field(default_factory=GPSConfig)
    imu: IMUConfig = field(default_factory=IMUConfig)


@dataclass
class StorageConfig:
    db_path: str = "data/rtqi.db"
    results_dir: str = "results/images"
    reports_dir: str = "results/reports"
    jpeg_quality: int = 88
    save_raw_alongside: bool = False
    hud_overlay_on_saved_image: bool = True


@dataclass
class SafetyConfig:
    queue_max_frames: int = 2
    storage_queue_max: int = 128
    min_free_disk_mb: int = 500
    rpi_temp_warn_c: float = 75.0
    rpi_temp_throttle_c: float = 80.0
    throttle_frame_skip: int = 2


@dataclass
class LoggingConfig:
    level: str = "INFO"
    log_dir: str = "results/logs"
    max_bytes: int = 5242880
    backup_count: int = 5


@dataclass
class Settings:
    app: AppConfig = field(default_factory=AppConfig)
    camera: CameraConfig = field(default_factory=CameraConfig)
    detector: DetectorConfig = field(default_factory=DetectorConfig)
    tracker: TrackerConfig = field(default_factory=TrackerConfig)
    sensors: SensorsConfig = field(default_factory=SensorsConfig)
    storage: StorageConfig = field(default_factory=StorageConfig)
    safety: SafetyConfig = field(default_factory=SafetyConfig)
    logging: LoggingConfig = field(default_factory=LoggingConfig)


def _merge_dataclass(cls: Any, data: dict) -> Any:
    if not data:
        return cls()
    valid_fields = {f.name for f in cls.__dataclass_fields__.values()}
    filtered = {k: v for k, v in data.items() if k in valid_fields}
    return cls(**filtered)


def load_settings(config_path: Union[str, Path] = "config/settings.yaml") -> Settings:
    """Load and validate YAML configuration into typed Settings."""
    path = Path(config_path)
    if not path.exists():
        return Settings()

    with path.open("r", encoding="utf-8") as fh:
        raw = yaml.safe_load(fh) or {}

    sensors_raw = raw.get("sensors", {}) or {}
    sensors_cfg = SensorsConfig(
        poll_rate_hz=float(sensors_raw.get("poll_rate_hz", 10.0)),
        gps=_merge_dataclass(GPSConfig, sensors_raw.get("gps", {})),
        imu=_merge_dataclass(IMUConfig, sensors_raw.get("imu", {})),
    )

    return Settings(
        app=_merge_dataclass(AppConfig, raw.get("app", {})),
        camera=_merge_dataclass(CameraConfig, raw.get("camera", {})),
        detector=_merge_dataclass(DetectorConfig, raw.get("detector", {})),
        tracker=_merge_dataclass(TrackerConfig, raw.get("tracker", {})),
        sensors=sensors_cfg,
        storage=_merge_dataclass(StorageConfig, raw.get("storage", {})),
        safety=_merge_dataclass(SafetyConfig, raw.get("safety", {})),
        logging=_merge_dataclass(LoggingConfig, raw.get("logging", {})),
    )
