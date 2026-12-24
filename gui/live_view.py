"""Live camera monitor tab for PySide6 GUI."""

from PySide6.QtCore import Qt, Signal, Slot
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
    QFrame,
)
import numpy as np

from core.pipeline import LiveFramePacket, RTQIPipeline


class LiveMonitorWidget(QWidget):
    """Displays live annotated video feed, Start/Stop controls, and real-time telemetry."""

    frame_received = Signal(object)

    def __init__(self, pipeline: RTQIPipeline, parent=None) -> None:
        super().__init__(parent)
        self._pipeline = pipeline
        self.frame_received.connect(self._update_ui)
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)

        # Controls bar
        ctrl = QHBoxLayout()
        self.btn_start = QPushButton("Start Live Detection")
        self.btn_stop = QPushButton("Stop")
        self.btn_stop.setEnabled(False)
        self.lbl_status = QLabel("Status: Idle")
        self.lbl_status.setStyleSheet("font-weight: bold; color: #90caf9;")

        self.btn_start.clicked.connect(self._on_start)
        self.btn_stop.clicked.connect(self._on_stop)

        ctrl.addWidget(self.btn_start)
        ctrl.addWidget(self.btn_stop)
        ctrl.addStretch()
        ctrl.addWidget(self.lbl_status)
        root.addLayout(ctrl)

        # Main video display
        self.video_label = QLabel("Press 'Start Live Detection' to begin camera stream.")
        self.video_label.setAlignment(Qt.AlignCenter)
        self.video_label.setMinimumSize(720, 420)
        self.video_label.setStyleSheet("background-color: #10141a; color: #b0bec5; border: 1px solid #263238;")
        root.addWidget(self.video_label, stretch=1)

        # Telemetry KPI bar
        kpi_frame = QFrame()
        kpi_layout = QHBoxLayout(kpi_frame)
        self.lbl_unique = QLabel("Unique Potholes: 0")
        self.lbl_fps = QLabel("FPS: 0.0")
        self.lbl_gps = QLabel("GPS: --, --")
        self.lbl_imu = QLabel("Impact: 1.00 G")
        self.lbl_health = QLabel("System: OK")

        for lbl in (self.lbl_unique, self.lbl_fps, self.lbl_gps, self.lbl_imu, self.lbl_health):
            lbl.setStyleSheet("padding: 6px 10px; background: #1c242e; border-radius: 4px; color: #eceff1;")
            kpi_layout.addWidget(lbl)
        root.addWidget(kpi_frame)

    def emit_frame(self, packet: LiveFramePacket) -> None:
        self.frame_received.emit(packet)

    @Slot()
    def _on_start(self) -> None:
        self._pipeline.start()
        self.btn_start.setEnabled(False)
        self.btn_stop.setEnabled(True)
        self.lbl_status.setText("Status: Running (Live)")
        self.lbl_status.setStyleSheet("font-weight: bold; color: #69f0ae;")

    @Slot()
    def _on_stop(self) -> None:
        self._pipeline.stop()
        self.btn_start.setEnabled(True)
        self.btn_stop.setEnabled(False)
        self.lbl_status.setText("Status: Stopped")
        self.lbl_status.setStyleSheet("font-weight: bold; color: #ffab40;")

    @Slot(object)
    def _update_ui(self, packet: LiveFramePacket) -> None:
        # Use Qt6 native Format_BGR888 (zero cvtColor copy overhead on RPi5)
        bgr = packet.frame
        if not bgr.flags["C_CONTIGUOUS"]:
            bgr = np.ascontiguousarray(bgr)
        h, w, ch = bgr.shape
        qimg = QImage(bgr.data, w, h, ch * w, QImage.Format_BGR888)
        pix = QPixmap.fromImage(qimg).scaled(
            self.video_label.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation
        )
        self.video_label.setPixmap(pix)

        self.lbl_unique.setText(f"Unique Potholes: {packet.unique_count}")
        self.lbl_fps.setText(f"FPS: {packet.fps:.1f}")
        gps = packet.telemetry.gps
        self.lbl_gps.setText(f"GPS: {gps.latitude:.5f}, {gps.longitude:.5f}")
        self.lbl_imu.setText(f"Impact: {packet.telemetry.imu.impact_g:.2f} G")

        if packet.health:
            temp_str = f" | {packet.health.cpu_temp_c:.1f}C" if packet.health.cpu_temp_c is not None else ""
            warn = " [THROTTLE]" if packet.health.thermal_throttle else (" [DISK LOW]" if packet.health.disk_low else "")
            self.lbl_health.setText(f"CPU: {packet.health.cpu_percent:.0f}%{temp_str}{warn}")
