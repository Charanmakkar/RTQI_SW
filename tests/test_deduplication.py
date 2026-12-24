"""Tests for multi-pothole tracking deduplication and confirmation gate."""

from core.config_loader import TrackerConfig
from detection.detector import DetectionBox
from detection.tracker import PotholeDeduplicator


def _box(track_id: int, conf: float = 0.85) -> DetectionBox:
    return DetectionBox(track_id=track_id, confidence=conf, class_name="pothole", bbox=(10, 10, 80, 80))


def test_single_pothole_counted_once_across_many_frames():
    dedup = PotholeDeduplicator(TrackerConfig(min_confirm_frames=3))
    # Frames 1 & 2: not yet confirmed
    assert dedup.update([_box(1)], now=1.0) == []
    assert dedup.update([_box(1)], now=1.1) == []
    assert dedup.total_unique_count == 0

    # Frame 3: confirmed!
    confirmed = dedup.update([_box(1)], now=1.2)
    assert len(confirmed) == 1
    assert confirmed[0].track_id == 1
    assert dedup.total_unique_count == 1

    # Frames 4..20: same pothole stays in frame -> never counted again
    for i in range(4, 21):
        assert dedup.update([_box(1)], now=1.0 + i * 0.1) == []
    assert dedup.total_unique_count == 1


def test_multiple_potholes_in_same_frame_counted_accurately():
    dedup = PotholeDeduplicator(TrackerConfig(min_confirm_frames=2))
    frame_objs = [_box(10), _box(11), _box(12)]
    assert dedup.update(frame_objs, now=1.0) == []
    confirmed = dedup.update(frame_objs, now=1.1)
    assert {d.track_id for d in confirmed} == {10, 11, 12}
    assert dedup.total_unique_count == 3

    # Re-appearing ID 11 + new ID 13
    assert dedup.update([_box(11), _box(13)], now=1.2) == []
    confirmed2 = dedup.update([_box(11), _box(13)], now=1.3)
    assert [d.track_id for d in confirmed2] == [13]
    assert dedup.total_unique_count == 4


def test_single_frame_flicker_not_counted():
    dedup = PotholeDeduplicator(TrackerConfig(min_confirm_frames=3))
    assert dedup.update([_box(99)], now=1.0) == []
    assert dedup.total_unique_count == 0


def test_stale_pending_ids_are_evicted():
    dedup = PotholeDeduplicator(TrackerConfig(min_confirm_frames=3, dedup_ttl_sec=10.0))
    # Inject many unconfirmed flickers
    for i in range(50):
        dedup.update([_box(1000 + i)], now=1.0)
    assert dedup.active_pending_count == 50

    # Advance past TTL -> stale pending IDs are pruned
    dedup.update([_box(2000)], now=20.0)
    assert dedup.active_pending_count == 1
    assert dedup.total_unique_count == 0


def test_refreshed_confirmed_id_stays_ordered_by_timestamp():
    dedup = PotholeDeduplicator(TrackerConfig(min_confirm_frames=1, dedup_ttl_sec=10.0))
    dedup.update([_box(1)], now=1.0)
    dedup.update([_box(2)], now=2.0)
    # Refresh ID 1 at t=9.0 -> ID 2 (t=2.0) should now expire first at t=13.0
    assert dedup.update([_box(1)], now=9.0) == []
    assert dedup.update([], now=13.0) == []
    assert dedup.cached_counted_size == 1
    # ID 1 is still in cache so it won't be double-counted
    assert dedup.update([_box(1)], now=14.0) == []
    assert dedup.total_unique_count == 2
