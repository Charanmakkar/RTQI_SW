"""Multi-pothole tracking deduplicator with confirmation gate."""

from collections import OrderedDict
import time
from typing import Dict, List

from core.config_loader import TrackerConfig
from detection.detector import DetectionBox


class PotholeDeduplicator:
    """
    Ensures each physical pothole (track_id) is counted and persisted exactly once,
    while accurately counting multiple distinct potholes in the same frame.
    """

    def __init__(self, cfg: TrackerConfig) -> None:
        self._cfg = cfg
        self._seen_counts: Dict[int, int] = {}
        self._counted_ids: "OrderedDict[int, float]" = OrderedDict()
        self._total_unique_count: int = 0

    @property
    def total_unique_count(self) -> int:
        return self._total_unique_count

    def reset(self) -> None:
        self._seen_counts.clear()
        self._counted_ids.clear()
        self._total_unique_count = 0

    def _evict_expired(self, now: float) -> None:
        ttl = self._cfg.dedup_ttl_sec
        while self._counted_ids:
            oldest_id, ts = next(iter(self._counted_ids.items()))
            if (now - ts) > ttl or len(self._counted_ids) > self._cfg.dedup_cache_size:
                self._counted_ids.popitem(last=False)
                self._seen_counts.pop(oldest_id, None)
            else:
                break

    def update(self, detections: List[DetectionBox], now: float | None = None) -> List[DetectionBox]:
        """
        Process current frame's tracked detections.
        Returns ONLY newly confirmed unique pothole detections not yet counted.
        """
        ts = now if now is not None else time.monotonic()
        self._evict_expired(ts)

        newly_confirmed: List[DetectionBox] = []
        for det in detections:
            tid = det.track_id
            if tid in self._counted_ids:
                # Already counted; refresh recency
                self._counted_ids.move_to_end(tid)
                continue

            self._seen_counts[tid] = self._seen_counts.get(tid, 0) + 1
            if self._seen_counts[tid] >= self._cfg.min_confirm_frames:
                self._counted_ids[tid] = ts
                self._total_unique_count += 1
                newly_confirmed.append(det)

        return newly_confirmed
