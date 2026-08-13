"""Tests for WAV finalization and temporary-file recovery."""

import wave
from datetime import datetime
from pathlib import Path

import pytest

from soundrecord.domain.recording_file import (
    build_available_output_path,
    validate_file_prefix,
    validate_output_directory,
)
from soundrecord.infrastructure.recovery import find_recoverable_recordings
from soundrecord.infrastructure.wav_writer import TEMPORARY_FILE_SUFFIX, WavRecordingWriter


def test_build_available_output_path_never_overwrites(tmp_path: Path) -> None:
    """A duplicate timestamp receives an incrementing suffix."""
    recorded_at = datetime(2026, 8, 12, 14, 30, 0)
    first = build_available_output_path(tmp_path, recorded_at)
    first.touch()
    second = build_available_output_path(tmp_path, recorded_at)
    assert second.name == "录音_20260812_143000_1.wav"


def test_validate_output_directory_rejects_a_file(tmp_path: Path) -> None:
    """A regular file is not a valid destination directory."""
    file_path = tmp_path / "not-a-directory"
    file_path.touch()
    with pytest.raises(ValueError):
        validate_output_directory(file_path)


def test_build_available_output_path_uses_custom_prefix(tmp_path: Path) -> None:
    """A user prefix is preserved and defaults are used when it is empty."""
    recorded_at = datetime(2026, 8, 12, 14, 30, 0)
    assert build_available_output_path(tmp_path, recorded_at, "恶搞语音").name.startswith(
        "恶搞语音_"
    )
    assert validate_file_prefix("") == "录音"


def test_validate_file_prefix_rejects_reserved_characters() -> None:
    """A prefix cannot be used to create a nested or invalid Windows path."""
    with pytest.raises(ValueError):
        validate_file_prefix("wrong/name")


def test_wav_writer_finalizes_a_readable_pcm_file(tmp_path: Path) -> None:
    """Finalization fixes WAV metadata and moves the temporary file."""
    output_path = tmp_path / "sample.wav"
    writer = WavRecordingWriter(output_path)
    writer.write_frames(b"\x00\x00\x00\x00" * 10)
    finalized_path = writer.finalize()
    assert finalized_path == output_path
    assert not writer.temporary_path.exists()
    with wave.open(str(finalized_path), "rb") as audio_file:
        assert audio_file.getframerate() == 48_000
        assert audio_file.getnchannels() == 2
        assert audio_file.getsampwidth() == 2
        assert audio_file.getnframes() == 10


def test_abandoned_writer_is_discoverable_for_recovery(tmp_path: Path) -> None:
    """A closed partial WAV file is retained instead of silently discarded."""
    writer = WavRecordingWriter(tmp_path / "partial.wav")
    writer.write_frames(b"\x00\x00\x00\x00")
    temporary_path = writer.abandon()
    assert temporary_path.name == f"partial.wav{TEMPORARY_FILE_SUFFIX}"
    assert find_recoverable_recordings(tmp_path) == [temporary_path]
