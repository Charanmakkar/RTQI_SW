"""Tests for config-driven static and mock GPS/IMU sensor providers."""

from core.config_loader import GPSConfig, IMUConfig, SensorsConfig, load_settings
from sensors.mock_sensors import build_sensor_providers


def test_static_sensor_providers():
    cfg = SensorsConfig(
        gps=GPSConfig(mode="static", static_lat=13.5556, static_lon=80.0267, static_speed_kmh=35.0),
        imu=IMUConfig(mode="static", axes=9, static_accel=[0.0, 0.0, 9.81]),
    )
    gps, imu = build_sensor_providers(cfg)
    g = gps.read()
    i = imu.read()
    assert g.latitude == 13.5556
    assert g.longitude == 80.0267
    assert g.source == "static"
    assert abs(i.impact_g - 1.0) < 0.02
    assert i.mag_x is not None


def test_mock_dynamic_sensor_providers():
    cfg = SensorsConfig(
        gps=GPSConfig(mode="mock_route"),
        imu=IMUConfig(mode="mock_vibration", axes=6),
    )
    gps, imu = build_sensor_providers(cfg)
    g = gps.read()
    i = imu.read()
    assert g.source == "mock_route"
    assert i.source == "mock_vibration"
    assert i.mag_x is None


def test_load_default_settings_yaml():
    settings = load_settings("config/settings.yaml")
    assert settings.app.name == "RTQI_SW"
    assert settings.tracker.min_confirm_frames >= 1
