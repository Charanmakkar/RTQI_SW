"""YOLO11n detector wrapper supporting PyTorch, ONNX, and NCNN backends."""

from dataclasses import dataclass
import logging
from pathlib import Path
import platform
from typing import List, Optional, Tuple
import numpy as np

from core.config_loader import DetectorConfig, TrackerConfig

logger = logging.getLogger("rtqi.detector")


def _is_arm_architecture() -> bool:
    machine = platform.machine().lower()
    return any(tok in machine for tok in ("arm", "aarch64"))


def _has_cuda() -> bool:
    try:
        import torch  # type: ignore

        return bool(torch.cuda.is_available())
    except Exception:
        return False


def _infer_backend_from_path(path: Path) -> str:
    name = path.name.lower()
    if name.endswith("_ncnn_model") or path.is_dir():
        return "ncnn"
    if name.endswith(".onnx"):
        return "onnx"
    return "pytorch"


def _candidate_paths_for_auto(base_path: Path, is_arm: bool, has_cuda: bool) -> List[Tuple[Path, str]]:
    """Return ordered (path, backend) candidates derived from a master .pt or exported path."""
    # Derive the base stem regardless of whether the user pointed at .pt, .onnx, or _ncnn_model
    parent = base_path.parent
    name = base_path.name
    if name.endswith("_ncnn_model"):
        stem = name[: -len("_ncnn_model")]
    else:
        stem = base_path.stem

    ncnn_path = parent / f"{stem}_ncnn_model"
    onnx_path = parent / f"{stem}.onnx"
    pt_path = parent / f"{stem}.pt"

    if has_cuda:
        order = [(pt_path, "pytorch"), (onnx_path, "onnx"), (ncnn_path, "ncnn")]
    elif is_arm:
        # Raspberry Pi 5 / ARM CPU: NCNN is fastest, then ONNX, then PyTorch
        order = [(ncnn_path, "ncnn"), (onnx_path, "onnx"), (pt_path, "pytorch")]
    else:
        # x86 / Windows CPU: ONNX is typically fastest, then PyTorch, then NCNN
        order = [(onnx_path, "onnx"), (pt_path, "pytorch"), (ncnn_path, "ncnn")]

    # Include the explicitly configured path at the end if not already listed
    seen = {str(p) for p, _ in order}
    if str(base_path) not in seen:
        order.append((base_path, _infer_backend_from_path(base_path)))
    return order


def resolve_model_path(
    model_path: str,
    backend: str = "auto",
    device: str = "auto",
    is_arm: Optional[bool] = None,
    has_cuda: Optional[bool] = None,
) -> Tuple[Path, str]:
    """Resolve the best available model artifact and backend.

    Best practice: keep ``yolo11n_pothole.pt`` as the master model and export
    to NCNN (Raspberry Pi 5) or ONNX (x86 CPU). When ``backend == "auto"``,
    this function selects the fastest exported artifact present alongside the
    master ``.pt`` file.
    """
    configured = Path(model_path)
    req_backend = (backend or "auto").strip().lower()

    if req_backend != "auto":
        return configured, req_backend

    arm_flag = _is_arm_architecture() if is_arm is None else is_arm
    if device.strip().lower().startswith("cuda"):
        cuda_flag = True
    elif device.strip().lower() == "cpu":
        cuda_flag = False
    else:
        cuda_flag = _has_cuda() if has_cuda is None else has_cuda

    candidates = _candidate_paths_for_auto(configured, is_arm=arm_flag, has_cuda=cuda_flag)
    for cand_path, cand_backend in candidates:
        if cand_path.exists():
            return cand_path, cand_backend

    # Nothing found on disk; return the originally configured path for error/mock reporting
    return configured, _infer_backend_from_path(configured)


@dataclass
class DetectionBox:
    track_id: int
    confidence: float
    class_name: str
    bbox: Tuple[int, int, int, int]  # x1, y1, x2, y2


class PotholeDetector:
    """Wraps Ultralytics YOLO11n with ByteTrack tracking and graceful fallback."""

    def __init__(self, det_cfg: DetectorConfig, trk_cfg: TrackerConfig) -> None:
        self._det_cfg = det_cfg
        self._trk_cfg = trk_cfg
        self._model = None
        self._mock_mode = False
        self._resolved_model_path: Optional[Path] = None
        self._resolved_backend: str = det_cfg.backend
        self._load_model()

    @property
    def is_mock_mode(self) -> bool:
        return self._mock_mode

    @property
    def active_model_path(self) -> Optional[Path]:
        return self._resolved_model_path

    @property
    def active_backend(self) -> str:
        return self._resolved_backend

    def reset_tracker(self) -> None:
        """Reset Ultralytics ByteTrack state when starting a fresh detection session."""
        if self._model is not None and hasattr(self._model, "predictor") and self._model.predictor is not None:
            if hasattr(self._model.predictor, "trackers"):
                for tracker in self._model.predictor.trackers:
                    if hasattr(tracker, "reset"):
                        tracker.reset()
            self._model.predictor = None

    def _load_model(self) -> None:
        model_path, resolved_backend = resolve_model_path(
            self._det_cfg.model_path,
            backend=self._det_cfg.backend,
            device=self._det_cfg.device,
        )
        self._resolved_model_path = model_path
        self._resolved_backend = resolved_backend

        if not model_path.exists():
            if self._det_cfg.fallback_to_mock_if_missing:
                logger.warning(
                    "Model weights not found at '%s' (backend=%s). Running in dry-run mode "
                    "(0 detections) until YOLO11n pothole weights (.pt / .onnx / _ncnn_model) "
                    "are placed there.",
                    model_path,
                    resolved_backend,
                )
                self._mock_mode = True
                return
            raise FileNotFoundError(
                f"YOLO11n model weights not found: {model_path} (backend={resolved_backend})"
            )

        from ultralytics import YOLO  # type: ignore

        logger.info(
            "Loading YOLO11n model from %s (backend=%s, imgsz=%d)",
            model_path,
            resolved_backend,
            self._det_cfg.imgsz,
        )
        self._model = YOLO(str(model_path), task="detect")

    def detect_and_track(self, frame: np.ndarray) -> List[DetectionBox]:
        """Run YOLO11n + ByteTrack on a single BGR frame."""
        if self._mock_mode or self._model is None:
            return []

        kwargs = {
            "source": frame,
            "persist": True,
            "tracker": self._trk_cfg.tracker_config,
            "conf": self._det_cfg.conf_threshold,
            "iou": self._det_cfg.iou_threshold,
            "imgsz": self._det_cfg.imgsz,
            "verbose": False,
        }
        if self._det_cfg.device != "auto":
            kwargs["device"] = self._det_cfg.device

        results = self._model.track(**kwargs)
        if not results:
            return []

        res = results[0]
        if res.boxes is None or len(res.boxes) == 0:
            return []

        names = res.names or {}
        target_set = {c.lower() for c in self._det_cfg.target_classes} if self._det_cfg.target_classes else None
        detections: List[DetectionBox] = []

        boxes_xyxy = res.boxes.xyxy.cpu().numpy()
        confs = res.boxes.conf.cpu().numpy()
        clss = res.boxes.cls.cpu().numpy()
        ids = res.boxes.id.cpu().numpy() if res.boxes.id is not None else None

        for idx, (xyxy, conf, cls_id) in enumerate(zip(boxes_xyxy, confs, clss)):
            cls_name = str(names.get(int(cls_id), f"class_{int(cls_id)}"))
            if target_set and cls_name.lower() not in target_set:
                continue
            if ids is None:
                continue
            track_id = int(ids[idx])
            x1, y1, x2, y2 = (int(xyxy[0]), int(xyxy[1]), int(xyxy[2]), int(xyxy[3]))
            detections.append(
                DetectionBox(
                    track_id=track_id,
                    confidence=float(conf),
                    class_name=cls_name,
                    bbox=(x1, y1, x2, y2),
                )
            )
        return detections
