"""User-selectable local audio export options."""

from dataclasses import dataclass
from enum import StrEnum


class ExportFormat(StrEnum):
    """Supported local output containers."""

    WAV = "wav"
    MP3 = "mp3"


@dataclass(frozen=True)
class ExportOptions:
    """Control the final local audio file after recording stops."""

    output_format: ExportFormat = ExportFormat.WAV
    normalize_volume: bool = False
