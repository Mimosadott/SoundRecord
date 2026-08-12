"""Rules for naming and locating user-owned recording files."""

from datetime import datetime
from pathlib import Path

DEFAULT_FILE_PREFIX = "录音"


def validate_output_directory(directory: Path) -> Path:
    """Return an existing writable output directory, or raise ValueError."""
    resolved_directory = directory.expanduser().resolve()
    if not resolved_directory.is_dir():
        raise ValueError("The selected output path is not an existing directory.")
    return resolved_directory


def build_available_output_path(directory: Path, recorded_at: datetime) -> Path:
    """Create a collision-free WAV path without overwriting user files."""
    output_directory = validate_output_directory(directory)
    stem = f"{DEFAULT_FILE_PREFIX}_{recorded_at:%Y%m%d_%H%M%S}"
    candidate = output_directory / f"{stem}.wav"
    suffix = 1
    while candidate.exists():
        candidate = output_directory / f"{stem}_{suffix}.wav"
        suffix += 1
    return candidate
