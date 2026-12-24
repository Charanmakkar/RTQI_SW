"""Evidence JPEG writer for confirmed pothole detections."""

from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
import cv2
import numpy as np

from core.config_loader import StorageConfig


class ImageEvidenceWriter:
    """Writes detection-only evidence frames into date-organized local folders."""

    def __init__(self, cfg: StorageConfig) -> None:
        self._cfg = cfg
        self._base_dir = Path(cfg.results_dir)
        self._base_dir.mkdir(parents=True, exist_ok=True)

    def save_evidence(
        self,
        annotated_frame: np.ndarray,
        raw_frame: Optional[np.ndarray],
        session_id: int,
        track_id: int,
    ) -> str:
        """Save evidence image(s) and return the relative path to the primary evidence image."""
        now = datetime.now(timezone.utc)
        day_dir = self._base_dir / now.strftime("%Y-%m-%d")
        day_dir.mkdir(parents=True, exist_ok=True)

        stamp = now.strftime("%H%M%S_%f")[:-3]
        filename = f"s{session_id}_id{track_id}_{stamp}.jpg"
        out_path = day_dir / filename

        img_to_save = annotated_frame if self._cfg.hud_overlay_on_saved_image or raw_frame is None else raw_frame
        encode_params = [int(cv2.IMWRITE_JPEG_QUALITY), int(self._cfg.jpeg_quality)]
        cv2.imwrite(str(out_path), img_to_save, encode_params)

        if self._cfg.save_raw_alongside and raw_frame is not None:
            raw_path = day_dir / f"s{session_id}_id{track_id}_{stamp}_raw.jpg"
            cv2.imwrite(str(raw_path), raw_frame, encode_params)

        return str(out_path)
