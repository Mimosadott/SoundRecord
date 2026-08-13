"""Local diagnostic logging configuration."""

import logging
from pathlib import Path


def configure_logging(log_directory: Path | None = None) -> None:
    """Configure local diagnostics without recording audio or sensitive paths."""
    directory = log_directory or Path.home() / "AppData" / "Local" / "SoundRecord" / "logs"
    directory.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[logging.FileHandler(directory / "soundrecord.log", encoding="utf-8")],
        force=True,
    )
