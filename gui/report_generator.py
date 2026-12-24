"""CSV and PDF report generator for area-filtered pothole events."""

import csv
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from core.version import get_version_string


class ReportGenerator:
    """Exports filtered pothole records to CSV and executive PDF reports."""

    def __init__(self, reports_dir: str = "results/reports") -> None:
        self._dir = Path(reports_dir)
        self._dir.mkdir(parents=True, exist_ok=True)

    def export_csv(self, events: List[Dict[str, Any]], prefix: str = "rtqi_report") -> Path:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        out_path = self._dir / f"{prefix}_{stamp}.csv"
        fieldnames = [
            "id", "session_id", "track_id", "timestamp_utc", "latitude", "longitude",
            "speed_kmh", "accel_x", "accel_y", "accel_z", "impact_g",
            "confidence", "severity_score", "image_path",
        ]
        with out_path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(events)
        return out_path

    def export_pdf(
        self,
        events: List[Dict[str, Any]],
        area_summary: str,
        prefix: str = "rtqi_report",
    ) -> Path:
        from reportlab.lib.pagesizes import A4  # type: ignore
        from reportlab.lib.units import cm  # type: ignore
        from reportlab.pdfgen import canvas  # type: ignore

        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        out_path = self._dir / f"{prefix}_{stamp}.pdf"

        c = canvas.Canvas(str(out_path), pagesize=A4)
        width, height = A4
        y = height - 2 * cm

        c.setFont("Helvetica-Bold", 16)
        c.drawString(2 * cm, y, "RTQI_SW - Road Quality & Pothole Inspection Report")
        y -= 0.8 * cm

        c.setFont("Helvetica", 10)
        c.drawString(2 * cm, y, f"Software: {get_version_string(include_git=False)}   |   Generated (UTC): {datetime.now(timezone.utc).isoformat()[:19]}")
        y -= 0.5 * cm
        c.drawString(2 * cm, y, f"Area Filter: {area_summary}")
        y -= 0.6 * cm

        total = len(events)
        avg_sev = sum(e.get("severity_score", 0.0) for e in events) / total if total else 0.0
        max_g = max((e.get("impact_g", 1.0) for e in events), default=1.0)

        c.setFont("Helvetica-Bold", 11)
        c.drawString(2 * cm, y, f"Total Unique Potholes: {total}   |   Avg Severity: {avg_sev:.2f}   |   Max Impact: {max_g:.2f} G")
        y -= 0.9 * cm

        c.setFont("Helvetica-Bold", 9)
        c.drawString(2 * cm, y, "ID   | Timestamp (UTC)     | Lat, Lon              | Conf | Impact G | Severity")
        y -= 0.4 * cm
        c.line(2 * cm, y, width - 2 * cm, y)
        y -= 0.4 * cm

        c.setFont("Helvetica", 8.5)
        for ev in events:
            if y < 2.2 * cm:
                c.showPage()
                y = height - 2 * cm
                c.setFont("Helvetica-Bold", 9)
                c.drawString(2 * cm, y, "ID   | Timestamp (UTC)     | Lat, Lon              | Conf | Impact G | Severity")
                y -= 0.4 * cm
                c.line(2 * cm, y, width - 2 * cm, y)
                y -= 0.4 * cm
                c.setFont("Helvetica", 8.5)
            line = (
                f"#{ev.get('track_id', ''):<4} | {str(ev.get('timestamp_utc', ''))[:19]} | "
                f"{ev.get('latitude', 0):.5f}, {ev.get('longitude', 0):.5f} | "
                f"{ev.get('confidence', 0):.2f} | {ev.get('impact_g', 1):.2f} G   | {ev.get('severity_score', 0):.2f}"
            )
            c.drawString(2 * cm, y, line)
            y -= 0.45 * cm

        c.save()
        return out_path
