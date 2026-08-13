"""Rules for naming and locating user-owned recording files."""

from datetime import datetime
from pathlib import Path

DEFAULT_FILE_PREFIX = "录音"
INVALID_FILE_NAME_CHARACTERS = frozenset('<>:"/\\|?*')


def validate_output_directory(directory: Path) -> Path:
    """Return an existing writable output directory, or raise ValueError."""
    resolved_directory = directory.expanduser().resolve()
    if not resolved_directory.is_dir():
        raise ValueError("The selected output path is not an existing directory.")
    return resolved_directory


def validate_file_prefix(prefix: str) -> str:
    """Return a safe optional file-name prefix without an extension or path."""
    normalized_prefix = prefix.strip()
    if not normalized_prefix:
        return DEFAULT_FILE_PREFIX
    if any(character in INVALID_FILE_NAME_CHARACTERS for character in normalized_prefix):
        raise ValueError("File name cannot contain Windows-reserved characters.")
    if normalized_prefix.endswith((".", " ")):
        raise ValueError("File name cannot end with a period or space.")
    return normalized_prefix


def build_available_output_path(directory: Path, recorded_at: datetime, prefix: str = "") -> Path:
    """Create a collision-free WAV path without overwriting user files."""
    output_directory = validate_output_directory(directory)
    stem = f"{validate_file_prefix(prefix)}_{recorded_at:%Y%m%d_%H%M%S}"
    candidate = output_directory / f"{stem}.wav"
    suffix = 1
    while candidate.exists():
        candidate = output_directory / f"{stem}_{suffix}.wav"
        suffix += 1
    return candidate
