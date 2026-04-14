"""
app/infrastructure/logger.py
─────────────────────────────
Loguru-based structured logger configuration.

Call ``setup_logger()`` once at application startup (in ``main.py``).
After that, import ``logger`` from this module anywhere in the codebase.

Example
-------
    from app.infrastructure.logger import logger

    logger.info("Application started")
    logger.error("Something went wrong: {err}", err=exc)
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from loguru import logger

if TYPE_CHECKING:
    pass


def setup_logger(log_level: str = "INFO") -> None:
    """Configure the global Loguru logger.

    Parameters
    ----------
    log_level:
        Minimum log level to emit (DEBUG, INFO, WARNING, ERROR, CRITICAL).
    """
    # Remove the default handler so we don't get duplicate output.
    logger.remove()

    # ── Console handler (coloured, human-readable) ──────────────────────
    logger.add(
        sys.stdout,
        level=log_level.upper(),
        format=(
            "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
            "<level>{message}</level>"
        ),
        colorize=True,
        enqueue=True,  # thread-safe async-friendly logging
    )

    # ── Rotating file handler (JSON-structured for log aggregators) ──────
    logger.add(
        "logs/app.log",
        level=log_level.upper(),
        format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level} | {name}:{function}:{line} | {message}",
        rotation="50 MB",
        retention="14 days",
        compression="gz",
        enqueue=True,
        serialize=True,  # outputs JSON lines
    )

    logger.info(
        "Logger initialised | level={level}", level=log_level.upper()
    )


# Re-export the configured ``logger`` instance for convenient imports.
__all__ = ["logger", "setup_logger"]
