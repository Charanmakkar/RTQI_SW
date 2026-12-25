"""Tests for smart YOLO11n model/backend resolution and dry-run fallback."""

import pytest

from core.config_loader import DetectorConfig, TrackerConfig
from detection.detector import PotholeDetector, resolve_model_path


def test_auto_prefers_ncnn_on_arm(tmp_path):
    pt = tmp_path / "yolo11n_pothole.pt"
    onnx = tmp_path / "yolo11n_pothole.onnx"
    ncnn = tmp_path / "yolo11n_pothole_ncnn_model"
    pt.write_bytes(b"pt")
    onnx.write_bytes(b"onnx")
    ncnn.mkdir()

    path, backend = resolve_model_path(str(pt), backend="auto", is_arm=True, has_cuda=False)
    assert path == ncnn
    assert backend == "ncnn"


def test_auto_prefers_onnx_on_x86_cpu(tmp_path):
    pt = tmp_path / "yolo11n_pothole.pt"
    onnx = tmp_path / "yolo11n_pothole.onnx"
    ncnn = tmp_path / "yolo11n_pothole_ncnn_model"
    pt.write_bytes(b"pt")
    onnx.write_bytes(b"onnx")
    ncnn.mkdir()

    path, backend = resolve_model_path(str(pt), backend="auto", is_arm=False, has_cuda=False)
    assert path == onnx
    assert backend == "onnx"


def test_auto_prefers_pt_on_cuda(tmp_path):
    pt = tmp_path / "yolo11n_pothole.pt"
    onnx = tmp_path / "yolo11n_pothole.onnx"
    pt.write_bytes(b"pt")
    onnx.write_bytes(b"onnx")

    path, backend = resolve_model_path(str(pt), backend="auto", is_arm=False, has_cuda=True)
    assert path == pt
    assert backend == "pytorch"


def test_auto_falls_back_to_pt_when_no_exports(tmp_path):
    pt = tmp_path / "yolo11n_pothole.pt"
    pt.write_bytes(b"pt")

    path, backend = resolve_model_path(str(pt), backend="auto", is_arm=True, has_cuda=False)
    assert path == pt
    assert backend == "pytorch"


def test_explicit_backend_is_respected(tmp_path):
    pt = tmp_path / "yolo11n_pothole.pt"
    ncnn = tmp_path / "yolo11n_pothole_ncnn_model"
    pt.write_bytes(b"pt")
    ncnn.mkdir()

    path, backend = resolve_model_path(str(pt), backend="pytorch", is_arm=True, has_cuda=False)
    assert path == pt
    assert backend == "pytorch"


def test_detector_dry_run_and_missing_error(tmp_path):
    missing = str(tmp_path / "yolo11n_pothole.pt")
    det = PotholeDetector(
        DetectorConfig(model_path=missing, backend="auto", fallback_to_mock_if_missing=True),
        TrackerConfig(),
    )
    assert det.is_mock_mode is True
    assert det.detect_and_track(None) == []  # type: ignore[arg-type]

    with pytest.raises(FileNotFoundError):
        PotholeDetector(
            DetectorConfig(model_path=missing, backend="auto", fallback_to_mock_if_missing=False),
            TrackerConfig(),
        )
