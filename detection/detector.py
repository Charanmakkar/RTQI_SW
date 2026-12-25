"""YOLO11n detector wrapper supporting PyTorch, ONNX, and NCNN backends."""

from dataclasses import dataclass
import logging
from pathlib import Path
from typing import List, Optional, Tuple
import numpy as np

from core.config_loader import DetectorConfig, TrackerConfig

logger = logging.getLogger("rtqi.detector")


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
        self._load_model()

    @property
    def is_mock_mode(self) -> bool:
        return self._mock_mode

    def reset_tracker(self) -> None:
        """Reset Ultralytics ByteTrack state when starting a fresh detection session."""
        if self._model is not None and hasattr(self._model, "predictor") and self._model.predictor is not None:
            if hasattr(self._model.predictor, "trackers"):
                for tracker in self._model.predictor.trackers:
                    if hasattr(tracker, "reset"):
                        tracker.reset()
            self._model.predictor = None

    def _load_model(self) -> None:
        model_path = Path(self._det_cfg.model_path)
        if not model_path.exists():
            if self._det_cfg.fallback_to_mock_if_missing:
                logger.warning(
                    "Model weights not found at '%s'. Running in dry-run mode (0 detections) "
                    "until YOLO11n pothole weights are placed there.",
                    model_path,
                )
                self._mock_mode = True
                return
            raise FileNotFoundError(f"YOLO11n model weights not found: {model_path}")

        from ultralytics import YOLO  # type: ignore

        logger.info("Loading YOLO11n model from %s (backend=%s, imgsz=%d)", model_path, self._det_cfg.backend, self._det_cfg.imgsz)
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
