"""Centralized logging configuration for the backend."""

import logging
import sys


def setup_logging(log_level: str = "INFO") -> None:
    """Configure clean, consistent console logging for the application."""
    normalized_level = getattr(logging, log_level.upper(), logging.INFO)

    logging.basicConfig(
        level=normalized_level,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        stream=sys.stdout,
        force=True,
    )
