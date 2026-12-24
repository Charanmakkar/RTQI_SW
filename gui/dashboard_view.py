"""Analytics Dashboard tab with GPS area-range filtering, evidence viewer, and report export."""

from pathlib import Path
from typing import Any, Dict, List, Optional
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QDoubleSpinBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

from gui.report_generator import ReportGenerator
from storage.database import DatabaseManager


class DashboardWidget(QWidget):
    """Area-range filtered pothole analytics, GPS plot, evidence preview, and CSV/PDF export."""

    def __init__(self, db: DatabaseManager, reports_dir: str = "results/reports", parent=None) -> None:
        super().__init__(parent)
        self._db = db
        self._reporter = ReportGenerator(reports_dir)
        self._events: List[Dict[str, Any]] = []
        self._build_ui()
        self.refresh_data()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)

        # Area & severity filter bar
        flt = QHBoxLayout()
        self.min_lat = self._make_coord_spin(-90.0, 90.0, -90.0, "Min Lat: ")
        self.max_lat = self._make_coord_spin(-90.0, 90.0, 90.0, "Max Lat: ")
        self.min_lon = self._make_coord_spin(-180.0, 180.0, -180.0, "Min Lon: ")
        self.max_lon = self._make_coord_spin(-180.0, 180.0, 180.0, "Max Lon: ")
        self.min_conf = QDoubleSpinBox()
        self.min_conf.setRange(0.0, 1.0)
        self.min_conf.setSingleStep(0.05)
        self.min_conf.setValue(0.0)
        self.min_conf.setPrefix("Conf>= ")
        self.min_g = QDoubleSpinBox()
        self.min_g.setRange(0.0, 10.0)
        self.min_g.setValue(0.0)
        self.min_g.setPrefix("Min G: ")

        btn_filter = QPushButton("Apply / Refresh")
        btn_reset = QPushButton("Reset")
        btn_csv = QPushButton("Export CSV")
        btn_pdf = QPushButton("Export PDF")

        btn_filter.clicked.connect(self.refresh_data)
        btn_reset.clicked.connect(self._reset_filters)
        btn_csv.clicked.connect(self._export_csv)
        btn_pdf.clicked.connect(self._export_pdf)

        for w in (
            self.min_lat, self.max_lat, self.min_lon, self.max_lon,
            self.min_conf, self.min_g, btn_filter, btn_reset, btn_csv, btn_pdf,
        ):
            flt.addWidget(w)
        root.addLayout(flt)

        # KPI summary
        self.lbl_summary = QLabel("Total Potholes: 0 | Avg Severity: 0.00 | Max Impact: 1.00 G")
        self.lbl_summary.setStyleSheet("font-weight: bold; padding: 6px; background: #1c242e; color: #80cbc4;")
        root.addWidget(self.lbl_summary)

        # Split view: Table (left) + Plot & Evidence Preview (right)
        splitter = QSplitter(Qt.Horizontal)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["ID", "Track#", "Timestamp", "Lat, Lon", "Impact G", "Severity"])
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.itemSelectionChanged.connect(self._on_row_selected)
        splitter.addWidget(self.table)

        right_pane = QWidget()
        right_layout = QVBoxLayout(right_pane)

        self.figure = Figure(figsize=(4.5, 3.0), facecolor="#12161c")
        self.canvas = FigureCanvas(self.figure)
        right_layout.addWidget(self.canvas, stretch=1)

        self.lbl_evidence = QLabel("Select a row to inspect saved evidence image & telemetry.")
        self.lbl_evidence.setAlignment(Qt.AlignCenter)
        self.lbl_evidence.setMinimumHeight(200)
        self.lbl_evidence.setStyleSheet("background: #10141a; color: #b0bec5; border: 1px solid #263238;")
        right_layout.addWidget(self.lbl_evidence, stretch=1)

        self.lbl_details = QLabel("Telemetry details will appear here when a pothole row is selected.")
        self.lbl_details.setWordWrap(True)
        self.lbl_details.setStyleSheet("background: #1c242e; color: #cfd8dc; padding: 8px; border-radius: 4px;")
        right_layout.addWidget(self.lbl_details)

        splitter.addWidget(right_pane)
        splitter.setSizes([520, 480])
        root.addWidget(splitter, stretch=1)

    @staticmethod
    def _make_coord_spin(lo: float, hi: float, val: float, prefix: str) -> QDoubleSpinBox:
        sb = QDoubleSpinBox()
        sb.setDecimals(4)
        sb.setRange(lo, hi)
        sb.setValue(val)
        sb.setPrefix(prefix)
        return sb

    def _reset_filters(self) -> None:
        self.min_lat.setValue(-90.0)
        self.max_lat.setValue(90.0)
        self.min_lon.setValue(-180.0)
        self.max_lon.setValue(180.0)
        self.min_conf.setValue(0.0)
        self.min_g.setValue(0.0)
        self.refresh_data()

    def refresh_data(self) -> None:
        self._events = self._db.query_events(
            min_lat=self.min_lat.value(),
            max_lat=self.max_lat.value(),
            min_lon=self.min_lon.value(),
            max_lon=self.max_lon.value(),
            min_conf=self.min_conf.value(),
            min_impact_g=self.min_g.value(),
        )
        self.table.setRowCount(len(self._events))
        for r, ev in enumerate(self._events):
            self.table.setItem(r, 0, QTableWidgetItem(str(ev["id"])))
            self.table.setItem(r, 1, QTableWidgetItem(str(ev["track_id"])))
            self.table.setItem(r, 2, QTableWidgetItem(str(ev["timestamp_utc"])[:19]))
            self.table.setItem(r, 3, QTableWidgetItem(f"{ev['latitude']:.5f}, {ev['longitude']:.5f}"))
            self.table.setItem(r, 4, QTableWidgetItem(f"{ev['impact_g']:.2f}"))
            self.table.setItem(r, 5, QTableWidgetItem(f"{ev['severity_score']:.2f}"))

        total = len(self._events)
        avg_sev = sum(e["severity_score"] for e in self._events) / total if total else 0.0
        max_g = max((e["impact_g"] for e in self._events), default=1.0)
        self.lbl_summary.setText(
            f"Total Potholes in Area: {total} | Avg Severity: {avg_sev:.2f} | Max Impact: {max_g:.2f} G"
        )
        self._update_plot()

    def _update_plot(self) -> None:
        self.figure.clear()
        ax = self.figure.add_subplot(111)
        ax.set_facecolor("#181e26")
        if self._events:
            lats = [e["latitude"] for e in self._events]
            lons = [e["longitude"] for e in self._events]
            sevs = [e["severity_score"] for e in self._events]
            ax.scatter(lons, lats, c=sevs, cmap="YlOrRd", s=45, edgecolors="white", linewidths=0.5)
        ax.set_title("Detected Potholes (GPS Area)", color="white", fontsize=10)
        ax.set_xlabel("Longitude", color="#b0bec5", fontsize=8)
        ax.set_ylabel("Latitude", color="#b0bec5", fontsize=8)
        ax.tick_params(colors="#b0bec5", labelsize=7)
        self.figure.tight_layout()
        self.canvas.draw()

    def _on_row_selected(self) -> None:
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return
        idx = rows[0].row()
        if idx < 0 or idx >= len(self._events):
            return
        ev = self._events[idx]
        self.lbl_details.setText(
            f"Track #{ev['track_id']} | UTC: {str(ev['timestamp_utc'])[:19]} | "
            f"GPS: ({ev['latitude']:.6f}, {ev['longitude']:.6f}) @ {ev['speed_kmh']:.1f} km/h\n"
            f"Accel: ({ev['accel_x']:+.2f}, {ev['accel_y']:+.2f}, {ev['accel_z']:+.2f}) m/s^2 | "
            f"Impact: {ev['impact_g']:.2f} G | Conf: {ev['confidence']:.2f} | Severity: {ev['severity_score']:.2f}"
        )
        img_path = Path(ev["image_path"])
        if img_path.exists():
            pix = QPixmap(str(img_path)).scaled(
                self.lbl_evidence.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation
            )
            self.lbl_evidence.setPixmap(pix)
        else:
            self.lbl_evidence.clear()
            self.lbl_evidence.setText(f"Image not found: {img_path}")

    def _area_desc(self) -> str:
        return (
            f"Lat [{self.min_lat.value():.4f}, {self.max_lat.value():.4f}], "
            f"Lon [{self.min_lon.value():.4f}, {self.max_lon.value():.4f}], "
            f"Min G >= {self.min_g.value():.2f}"
        )

    def _export_csv(self) -> None:
        out = self._reporter.export_csv(self._events)
        QMessageBox.information(self, "CSV Exported", f"Saved to:\n{out}")

    def _export_pdf(self) -> None:
        out = self._reporter.export_pdf(self._events, self._area_desc())
        QMessageBox.information(self, "PDF Exported", f"Saved to:\n{out}")
