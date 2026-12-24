"""Rotating file and console logging setup for RTQI_SW."""

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from core.config_loader import LoggingConfig


def setup_logger(cfg: LoggingConfig, name: str = "rtqi") -> logging.Logger:
    """Configure application logger with rotating file handler and console output."""
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    level = getattr(logging, cfg.level.upper(), logging.INFO)
    logger.setLevel(level)

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-7s | %(threadName)-14s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    log_dir = Path(cfg.log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)
    file_handler = RotatingFileHandler(
        log_dir / "rtqi.log",
        maxBytes=cfg.max_bytes,
        backupCount=cfg.backup_count,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    file_handler.setLevel(level)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    console_handler.setLevel(level)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    return logger
