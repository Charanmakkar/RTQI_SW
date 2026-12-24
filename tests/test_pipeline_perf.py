"""Tests for bounded drop-oldest queue behavior and CSV/PDF report export."""

import queue
from core.pipeline import _put_drop_oldest
from gui.report_generator import ReportGenerator


def test_drop_oldest_queue_keeps_latest_frames():
    q: queue.Queue = queue.Queue(maxsize=2)
    _put_drop_oldest(q, "frame_1")
    _put_drop_oldest(q, "frame_2")
    _put_drop_oldest(q, "frame_3")
    _put_drop_oldest(q, "frame_4")

    items = [q.get_nowait(), q.get_nowait()]
    assert items == ["frame_3", "frame_4"]


def test_report_generator_csv_and_pdf(tmp_path):
    reporter = ReportGenerator(str(tmp_path / "reports"))
    sample_events = [
        {
            "id": 1, "session_id": 1, "track_id": 5,
            "timestamp_utc": "2026-12-25T01:00:00",
            "latitude": 13.5556, "longitude": 80.0267, "speed_kmh": 32.0,
            "accel_x": 0.1, "accel_y": -0.1, "accel_z": 13.2,
            "impact_g": 1.35, "confidence": 0.91, "severity_score": 0.81,
            "image_path": "results/images/sample.jpg",
        }
    ]
    csv_path = reporter.export_csv(sample_events)
    pdf_path = reporter.export_pdf(sample_events, "Lat [13.5, 13.6]")
    assert csv_path.exists() and csv_path.stat().st_size > 0
    assert pdf_path.exists() and pdf_path.stat().st_size > 0


def test_report_generator_pdf_multipage(tmp_path):
    from pypdf import PdfReader

    reporter = ReportGenerator(str(tmp_path / "reports"))
    many_events = [
        {
            "id": i, "session_id": 1, "track_id": i,
            "timestamp_utc": "2026-12-25T01:00:00",
            "latitude": 13.5556, "longitude": 80.0267, "speed_kmh": 30.0,
            "accel_x": 0.1, "accel_y": -0.1, "accel_z": 10.5,
            "impact_g": 1.08, "confidence": 0.85, "severity_score": 0.65,
            "image_path": "results/images/sample.jpg",
        }
        for i in range(60)
    ]
    pdf_path = reporter.export_pdf(many_events, "Full Area")
    reader = PdfReader(str(pdf_path))
    assert len(reader.pages) >= 2
    assert "#59" in reader.pages[-1].extract_text()
