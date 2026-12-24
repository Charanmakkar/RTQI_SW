"""Main PySide6 application window uniting Live Monitor and Analytics Dashboard."""

from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QMainWindow, QTabWidget

from core.config_loader import Settings
from core.pipeline import RTQIPipeline
from core.version import get_version_string
from gui.dashboard_view import DashboardWidget
from gui.live_view import LiveMonitorWidget
from storage.database import DatabaseManager


class MainWindow(QMainWindow):
    """Top-level RTQI_SW window with Live Detection and Dashboard tabs."""

    def __init__(self, settings: Settings) -> None:
        super().__init__()
        self.setWindowTitle(f"{settings.app.name} v{settings.app.version} ({settings.app.device_name})")
        self.resize(1240, 800)
        self.setStyleSheet(
            """
            QMainWindow, QWidget { background-color: #12161c; color: #eceff1; font-family: 'Segoe UI', Arial, sans-serif; }
            QTabWidget::pane { border: 1px solid #263238; }
            QTabBar::tab { background: #1c242e; color: #b0bec5; padding: 8px 18px; border-top-left-radius: 4px; border-top-right-radius: 4px; margin-right: 2px; }
            QTabBar::tab:selected { background: #263238; color: #69f0ae; font-weight: bold; }
            QPushButton { background-color: #1e88e5; color: white; border: none; padding: 6px 14px; border-radius: 4px; font-weight: bold; }
            QPushButton:hover { background-color: #2196f3; }
            QPushButton:disabled { background-color: #37474f; color: #78909c; }
            QDoubleSpinBox { background: #1c242e; color: #eceff1; border: 1px solid #37474f; padding: 4px; border-radius: 3px; }
            QTableWidget { background: #161b22; color: #eceff1; gridline-color: #263238; selection-background-color: #1e88e5; }
            QHeaderView::section { background: #1c242e; color: #90caf9; padding: 5px; border: 1px solid #263238; font-weight: bold; }
            """
        )

        self._db = DatabaseManager(settings.storage.db_path)
        self._live_tab: LiveMonitorWidget | None = None

        self._pipeline = RTQIPipeline(
            settings=settings,
            db=self._db,
            on_frame=lambda pkt: self._live_tab.emit_frame(pkt) if self._live_tab else None,
        )

        self._tabs = QTabWidget()
        self._live_tab = LiveMonitorWidget(self._pipeline)
        self._dashboard_tab = DashboardWidget(self._db, settings.storage.reports_dir)

        self._tabs.addTab(self._live_tab, "Live Detection")
        self._tabs.addTab(self._dashboard_tab, "Analytics & Reports Dashboard")
        self._tabs.currentChanged.connect(self._on_tab_changed)
        self.setCentralWidget(self._tabs)
        self.statusBar().showMessage(f"{get_version_string()} | Device: {settings.app.device_name}")

    def _on_tab_changed(self, index: int) -> None:
        if index == 1:
            self._dashboard_tab.refresh_data()

    def closeEvent(self, event: QCloseEvent) -> None:
        self._pipeline.stop()
        self._db.close()
        event.accept()
