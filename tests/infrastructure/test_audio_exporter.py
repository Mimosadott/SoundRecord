"""Tests for local post-recording audio export commands."""

from pathlib import Path
from unittest.mock import patch

import pytest

from soundrecord.domain.export_options import ExportFormat, ExportOptions
from soundrecord.infrastructure.audio_exporter import AudioExporter, AudioExportError


def test_exporter_leaves_plain_wav_unchanged(tmp_path: Path) -> None:
    """The default export path avoids an unnecessary external process."""
    wav_path = tmp_path / "recording.wav"
    wav_path.touch()
    assert AudioExporter().export(wav_path, ExportOptions()) == wav_path


def test_exporter_builds_mp3_command(tmp_path: Path) -> None:
    """MP3 export requests a fixed bitrate from the local encoder."""
    wav_path = tmp_path / "recording.wav"
    wav_path.touch()
    options = ExportOptions(ExportFormat.MP3)
    with (
        patch("imageio_ffmpeg.get_ffmpeg_exe", return_value="ffmpeg.exe"),
        patch("subprocess.run") as run,
    ):
        output_path = AudioExporter().export(wav_path, options)
    command = run.call_args.args[0]
    assert output_path.suffix == ".mp3"
    assert "libmp3lame" in command


def test_exporter_uses_a_temporary_path_for_normalized_wav(tmp_path: Path) -> None:
    """Normalizing WAV does not overwrite the input while processing."""
    wav_path = tmp_path / "recording.wav"
    wav_path.touch()
    normalized_path = tmp_path / "recording.normalized.wav"

    with patch("soundrecord.infrastructure.audio_exporter.normalize_pcm16_wav") as normalize:
        normalize.side_effect = lambda *_: normalized_path.touch()
        output_path = AudioExporter().export(
            wav_path, ExportOptions(ExportFormat.WAV, normalize_volume=True)
        )
    assert output_path == wav_path


def test_exporter_removes_normalized_temporary_file_after_mp3_failure(tmp_path: Path) -> None:
    """A failed MP3 encode preserves WAV but removes normalization intermediates."""
    wav_path = tmp_path / "recording.wav"
    wav_path.touch()
    normalized_path = tmp_path / "recording.normalized.wav"

    def create_normalized_wav(*_: object) -> None:
        normalized_path.touch()

    with (
        patch(
            "soundrecord.infrastructure.audio_exporter.normalize_pcm16_wav",
            side_effect=create_normalized_wav,
        ),
        patch("subprocess.run", side_effect=OSError("encoder unavailable")),
        pytest.raises(AudioExportError),
    ):
        AudioExporter().export(wav_path, ExportOptions(ExportFormat.MP3, normalize_volume=True))
    assert wav_path.exists()
    assert not normalized_path.exists()
