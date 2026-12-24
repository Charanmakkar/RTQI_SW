"""Multi-pothole tracking deduplicator with confirmation gate."""

from collections import OrderedDict
import time
from typing import Dict, List, Tuple

from core.config_loader import TrackerConfig
from detection.detector import DetectionBox


class PotholeDeduplicator:
    """
    Ensures each physical pothole (track_id) is counted and persisted exactly once,
    while accurately counting multiple distinct potholes in the same frame.

    Prevents unbounded memory growth by expiring both confirmed IDs and
    unconfirmed single-frame flicker candidates.
    """

    def __init__(self, cfg: TrackerConfig) -> None:
        self._cfg = cfg
        # track_id -> (consecutive_or_total_count, last_seen_ts)
        self._pending_counts: Dict[int, Tuple[int, float]] = {}
        # track_id -> last_seen_ts (kept strictly ordered by recency)
        self._counted_ids: "OrderedDict[int, float]" = OrderedDict()
        self._total_unique_count: int = 0
        self._last_evict_ts: float = 0.0

    @property
    def total_unique_count(self) -> int:
        return self._total_unique_count

    @property
    def active_pending_count(self) -> int:
        return len(self._pending_counts)

    @property
    def cached_counted_size(self) -> int:
        return len(self._counted_ids)

    def reset(self) -> None:
        self._pending_counts.clear()
        self._counted_ids.clear()
        self._total_unique_count = 0
        self._last_evict_ts = 0.0

    def _evict_expired(self, now: float) -> None:
        ttl = self._cfg.dedup_ttl_sec
        max_cache = self._cfg.dedup_cache_size

        # Evict expired or over-capacity confirmed IDs (strictly oldest first)
        while self._counted_ids:
            oldest_id, ts = next(iter(self._counted_ids.items()))
            if (now - ts) > ttl or len(self._counted_ids) > max_cache:
                self._counted_ids.popitem(last=False)
            else:
                break

        # Periodically prune stale unconfirmed flicker IDs to prevent memory leaks
        if (now - self._last_evict_ts) >= min(10.0, max(1.0, ttl * 0.25)) or len(self._pending_counts) > max_cache:
            pending_ttl = min(ttl, 30.0)
            stale = [tid for tid, (_, last_ts) in self._pending_counts.items() if (now - last_ts) > pending_ttl]
            for tid in stale:
                self._pending_counts.pop(tid, None)
            self._last_evict_ts = now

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
                # Update timestamp AND move to end so TTL eviction stays strictly ordered
                self._counted_ids[tid] = ts
                self._counted_ids.move_to_end(tid)
                continue

            prev_count, _ = self._pending_counts.get(tid, (0, ts))
            new_count = prev_count + 1
            if new_count >= self._cfg.min_confirm_frames:
                self._pending_counts.pop(tid, None)
                self._counted_ids[tid] = ts
                self._total_unique_count += 1
                newly_confirmed.append(det)
            else:
                self._pending_counts[tid] = (new_count, ts)

        return newly_confirmed
