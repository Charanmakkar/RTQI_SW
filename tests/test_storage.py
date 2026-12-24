"""Tests for SQLite WAL database, area-range filtering, and image evidence writer."""

import numpy as np
from core.config_loader import StorageConfig
from storage.database import DatabaseManager, PotholeEventRecord
from storage.image_writer import ImageEvidenceWriter


def test_sqlite_insert_and_area_filter(tmp_path):
    db_file = tmp_path / "test_rtqi.db"
    db = DatabaseManager(str(db_file))
    sid = db.create_session("test-dev", "static", "static")

    # Event inside target area
    db.insert_event(
        PotholeEventRecord(
            session_id=sid, track_id=1, timestamp_utc="2026-12-25T01:00:00+00:00",
            latitude=13.5550, longitude=80.0260, speed_kmh=30.0,
            accel_x=0.1, accel_y=0.0, accel_z=12.5, gyro_x=0.0, gyro_y=0.0, gyro_z=0.0,
            impact_g=1.27, confidence=0.88, bbox_x1=10, bbox_y1=10, bbox_x2=50, bbox_y2=50,
            severity_score=0.75, image_path="results/images/sample1.jpg",
        )
    )
    # Event outside target area
    db.insert_event(
        PotholeEventRecord(
            session_id=sid, track_id=2, timestamp_utc="2026-12-25T01:05:00+00:00",
            latitude=14.1000, longitude=81.1000, speed_kmh=40.0,
            accel_x=0.0, accel_y=0.0, accel_z=9.81, gyro_x=0.0, gyro_y=0.0, gyro_z=0.0,
            impact_g=1.00, confidence=0.91, bbox_x1=20, bbox_y1=20, bbox_x2=60, bbox_y2=60,
            severity_score=0.64, image_path="results/images/sample2.jpg",
        )
    )

    area_hits = db.query_events(min_lat=13.50, max_lat=13.60, min_lon=80.00, max_lon=80.10)
    assert len(area_hits) == 1
    assert area_hits[0]["track_id"] == 1

    db.end_session(sid, total_unique_potholes=2)
    db.close()


def test_sqlite_batch_insert(tmp_path):
    db = DatabaseManager(str(tmp_path / "batch.db"))
    sid = db.create_session("batch-dev", "static", "static")
    records = [
        PotholeEventRecord(
            session_id=sid, track_id=i, timestamp_utc="2026-12-25T01:00:00+00:00",
            latitude=13.555 + i * 0.0001, longitude=80.026, speed_kmh=30.0,
            accel_x=0.0, accel_y=0.0, accel_z=11.0, gyro_x=0.0, gyro_y=0.0, gyro_z=0.0,
            impact_g=1.12, confidence=0.80 + i * 0.02, bbox_x1=10, bbox_y1=10, bbox_x2=50, bbox_y2=50,
            severity_score=0.65, image_path="results/images/shared_batch.jpg",
        )
        for i in range(4)
    ]
    assert db.insert_events_batch(records) == 4
    rows = db.query_events(min_conf=0.83)
    assert len(rows) == 2
    db.close()


def test_image_evidence_writer(tmp_path):
    cfg = StorageConfig(results_dir=str(tmp_path / "images"), jpeg_quality=85)
    writer = ImageEvidenceWriter(cfg)
    frame = np.zeros((120, 160, 3), dtype=np.uint8)
    saved = writer.save_evidence(annotated_frame=frame, raw_frame=None, session_id=1, track_id=7)
    assert (tmp_path / "images").exists()
    assert saved.endswith(".jpg")
