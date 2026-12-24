"""RTQI_SW main entry point (supports GUI mode and headless RPi5 mode)."""

import argparse
import signal
import sys
import time

from core.config_loader import load_settings
from core.logger import setup_logger
from core.version import get_version_string


def main() -> int:
    parser = argparse.ArgumentParser(description="RTQI_SW - Real-Time Pothole Detection & Road Quality Index")
    parser.add_argument("--config", default="config/settings.yaml", help="Path to settings.yaml")
    parser.add_argument("--headless", action="store_true", help="Run without GUI (ideal for RPi5 production)")
    parser.add_argument("-V", "--version", action="version", version=get_version_string())
    args = parser.parse_args()

    settings = load_settings(args.config)
    logger = setup_logger(settings.logging)
    headless = args.headless or settings.app.headless

    if headless:
        from core.pipeline import RTQIPipeline

        pipeline = RTQIPipeline(settings)
        stop_requested = False

        def _handle_sig(_signum, _frame):
            nonlocal stop_requested
            stop_requested = True

        signal.signal(signal.SIGINT, _handle_sig)
        signal.signal(signal.SIGTERM, _handle_sig)

        logger.info("Starting RTQI_SW in headless mode...")
        pipeline.start()
        try:
            while not stop_requested:
                time.sleep(0.5)
        finally:
            pipeline.stop()
        return 0

    from PySide6.QtWidgets import QApplication
    from gui.main_window import MainWindow

    app = QApplication(sys.argv)
    window = MainWindow(settings)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
