"""Streaming WAV PCM writing with safe temporary-file finalization."""

import os
import wave
from pathlib import Path

TEMPORARY_FILE_SUFFIX = ".soundrecord.tmp"


class WavRecordingWriter:
    """Write signed 16-bit PCM frames into a recoverable temporary WAV file."""

    def __init__(self, output_path: Path, sample_rate: int = 48_000, channels: int = 2) -> None:
        if sample_rate <= 0:
            raise ValueError("Sample rate must be positive.")
        if channels <= 0:
            raise ValueError("Channel count must be positive.")

        self.output_path = output_path
        self.temporary_path = output_path.with_suffix(output_path.suffix + TEMPORARY_FILE_SUFFIX)
        self._closed = False
        self._has_frames = False
        self._writer = wave.open(  # noqa: SIM115 - intentionally open for streaming frames.
            str(self.temporary_path), "wb"
        )
        self._writer.setnchannels(channels)
        self._writer.setsampwidth(2)
        self._writer.setframerate(sample_rate)

    def write_frames(self, frames: bytes) -> None:
        """Append complete PCM frames to the temporary WAV file."""
        if self._closed:
            raise RuntimeError("Cannot write after the WAV writer is closed.")
        self._writer.writeframesraw(frames)
        self._has_frames = self._has_frames or bool(frames)

    @property
    def has_frames(self) -> bool:
        """Return whether at least one PCM block was written."""
        return self._has_frames

    def finalize(self) -> Path:
        """Close the WAV file and atomically move it to the requested output path."""
        self._close_writer()
        if self.output_path.exists():
            raise FileExistsError(f"Refusing to overwrite existing file: {self.output_path.name}")
        os.replace(self.temporary_path, self.output_path)
        return self.output_path

    def abandon(self) -> Path:
        """Close the partial WAV file and retain it for later recovery."""
        self._close_writer()
        return self.temporary_path

    def discard(self) -> None:
        """Close and remove this application's unfinished temporary recording."""
        self._close_writer()
        self.temporary_path.unlink(missing_ok=True)

    def _close_writer(self) -> None:
        if not self._closed:
            self._writer.close()
            self._closed = True

    def __enter__(self) -> "WavRecordingWriter":
        """Return the active streaming writer."""
        return self

    def __exit__(self, *_: object) -> None:
        """Preserve unfinished data if the writing scope exits unexpectedly."""
        self.abandon()
