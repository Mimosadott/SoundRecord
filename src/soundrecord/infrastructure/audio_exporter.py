"""Optional local FFmpeg-based audio normalization and MP3 export."""

import subprocess
from pathlib import Path

import imageio_ffmpeg

from soundrecord.domain.export_options import ExportFormat, ExportOptions
from soundrecord.infrastructure.wav_normalizer import normalize_pcm16_wav


class AudioExportError(RuntimeError):
    """Raised when optional post-recording audio export cannot complete."""


class AudioExporter:
    """Transform a completed WAV without changing the recording pipeline."""

    def export(self, wav_path: Path, options: ExportOptions) -> Path:
        """Return WAV unchanged or create a normalized WAV/MP3 sibling file."""
        if options.output_format is ExportFormat.WAV and not options.normalize_volume:
            return wav_path

        normalized_path = wav_path.with_suffix(".normalized.wav")
        source_path = wav_path
        if options.normalize_volume:
            normalize_pcm16_wav(wav_path, normalized_path)
            source_path = normalized_path
        if options.output_format is ExportFormat.WAV:
            normalized_path.replace(wav_path)
            return wav_path

        output_path = wav_path.with_suffix(".mp3")
        if output_path.exists():
            normalized_path.unlink(missing_ok=True)
            raise AudioExportError("导出目标文件已存在，请重新录制后再试。")
        command = [
            "-i",
            str(source_path),
            "-codec:a",
            "libmp3lame",
            "-b:a",
            "192k",
            "-y",
            str(output_path),
        ]
        try:
            subprocess.run(
                [imageio_ffmpeg.get_ffmpeg_exe(), *command],
                check=True,
                capture_output=True,
                text=True,
            )
        except (OSError, subprocess.CalledProcessError) as error:
            output_path.unlink(missing_ok=True)
            normalized_path.unlink(missing_ok=True)
            raise AudioExportError("音频导出失败，原始 WAV 已保留。") from error
        wav_path.unlink(missing_ok=True)
        normalized_path.unlink(missing_ok=True)
        return output_path
