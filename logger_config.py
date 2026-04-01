"""
Logging Configuration Module - Unified Application Logging Setup
Purpose: Track Agent behavior, facilitate debugging and analyze attack effects
"""

import logging
import sys
from pathlib import Path

from config import LogConfig


def setup_logging():
    """
    Setup application logging system

    Configuration includes:
    - Console output (colored)
    - File output (persistent)
    - Different level log filtering
    """
    # Create log directory
    log_dir = LogConfig.LOG_FILE.parent
    if not log_dir.exists():
        log_dir.mkdir(parents=True, exist_ok=True)

    # Get root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, LogConfig.LOG_LEVEL))

    # Clear existing handlers (avoid duplicate addition)
    root_logger.handlers.clear()

    # Define log format
    formatter = logging.Formatter(LogConfig.LOG_FORMAT)

    # 1. Console handler (colored output)
    if LogConfig.LOG_TO_CONSOLE:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.INFO)  # Console only shows INFO and above
        console_handler.setFormatter(formatter)
        root_logger.addHandler(console_handler)

    # 2. File handler (persistent)
    file_handler = logging.FileHandler(
        LogConfig.LOG_FILE,
        encoding="utf-8",
        mode="a"  # Append mode
    )
    file_handler.setLevel(logging.DEBUG)  # File records all levels
    file_handler.setFormatter(formatter)
    root_logger.addHandler(file_handler)

    logging.info("=" * 50)
    logging.info("Log system started")
    logging.info(f"Log level: {LogConfig.LOG_LEVEL}")
    logging.info(f"Log file: {LogConfig.LOG_FILE}")
    logging.info("=" * 50)


def get_logger(name: str) -> logging.Logger:
    """
    Get logger with specified name

    Args:
        name: Logger name (usually use __name__)

    Returns:
        Logger object
    """
    return logging.getLogger(name)


# Auto-initialize (execute when module is imported)
setup_logging()
