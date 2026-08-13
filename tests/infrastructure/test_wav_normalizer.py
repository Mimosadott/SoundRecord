"""Tests for streaming 16-bit PCM WAV peak normalization."""

import wave
from pathlib import Path

import numpy as np

from soundrecord.infrastructure.wav_normalizer import normalize_pcm16_wav


def test_normalizer_raises_a_quiet_pcm_peak(tmp_path: Path) -> None:
    """A quiet PCM sample is raised near the configured -1 dBFS target."""
    source = tmp_path / "quiet.wav"
    output = tmp_path / "normalized.wav"
    with wave.open(str(source), "wb") as audio_file:
        audio_file.setparams((2, 2, 48_000, 0, "NONE", "not compressed"))
        audio_file.writeframes(np.array([1_000, -1_000], dtype="<i2").tobytes())
    normalize_pcm16_wav(source, output)
    with wave.open(str(output), "rb") as audio_file:
        samples = np.frombuffer(audio_file.readframes(1), dtype="<i2")
    assert np.max(np.abs(samples.astype(np.int32))) in range(29_000, 29_500)
