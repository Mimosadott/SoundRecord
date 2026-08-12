"""Discovery of recoverable temporary recording files."""

from pathlib import Path

from soundrecord.infrastructure.wav_writer import TEMPORARY_FILE_SUFFIX


def find_recoverable_recordings(directory: Path) -> list[Path]:
    """Return this application's closed temporary WAV files in a directory."""
    if not directory.is_dir():
        return []
    return sorted(path for path in directory.glob(f"*{TEMPORARY_FILE_SUFFIX}") if path.is_file())
