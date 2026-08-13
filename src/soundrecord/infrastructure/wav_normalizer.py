"""Streaming peak normalization for signed 16-bit PCM WAV files."""

import wave
from pathlib import Path

import numpy as np

TARGET_PEAK = 0.891_250_938
FRAMES_PER_CHUNK = 65_536


def normalize_pcm16_wav(source_path: Path, output_path: Path) -> None:
    """Write a peak-normalized WAV without retaining all audio in memory."""
    with wave.open(str(source_path), "rb") as source:
        if source.getsampwidth() != 2:
            raise ValueError("Only 16-bit PCM WAV normalization is supported.")
        peak = _find_peak(source)
        source.rewind()
        with wave.open(str(output_path), "wb") as output:
            output.setparams(source.getparams())
            gain = TARGET_PEAK * 32_767 / peak if peak else 1.0
            while frames := source.readframes(FRAMES_PER_CHUNK):
                samples = np.frombuffer(frames, dtype="<i2").astype(np.float64)
                normalized = np.clip(np.rint(samples * gain), -32_768, 32_767).astype("<i2")
                output.writeframesraw(normalized.tobytes())


def _find_peak(source: wave.Wave_read) -> float:
    peak = 0.0
    while frames := source.readframes(FRAMES_PER_CHUNK):
        samples = np.frombuffer(frames, dtype="<i2").astype(np.int32)
        peak = max(peak, float(np.max(np.abs(samples), initial=0)))
    return peak
