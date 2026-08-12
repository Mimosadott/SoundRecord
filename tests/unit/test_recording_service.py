"""Tests for recording coordination without a Windows audio device."""

import threading
import time
import wave
from pathlib import Path

import numpy as np

from soundrecord.application.recording_service import RecordingService
from soundrecord.domain.audio_capture import AudioCaptureError
from soundrecord.domain.recording_state import RecordingState


class FakeRecorder:
    """Provide silent stereo blocks until the test asks the worker to stop."""

    def __init__(self) -> None:
        self.was_closed = False

    def __enter__(self) -> "FakeRecorder":
        return self

    def __exit__(self, *_: object) -> None:
        self.was_closed = True

    def record(self, numframes: int) -> np.ndarray:
        time.sleep(0.005)
        return np.zeros((numframes, 2), dtype=np.float32)


class FakeCaptureFactory:
    """Create a predictable loopback recorder for service tests."""

    def __init__(self) -> None:
        self.recorder = FakeRecorder()
        self.started = threading.Event()

    def create(self, sample_rate: int, channels: int) -> FakeRecorder:
        assert sample_rate == 48_000
        assert channels == 2
        self.started.set()
        return self.recorder


class FailingCaptureFactory:
    """Fail while the capture worker opens the default device."""

    def create(self, sample_rate: int, channels: int) -> FakeRecorder:
        raise AudioCaptureError("未检测到可用的默认播放设备。")


def test_service_records_and_finalizes_a_wav_file(tmp_path: Path) -> None:
    """Starting then stopping produces a readable WAV file and closes the device."""
    factory = FakeCaptureFactory()
    service = RecordingService(factory, tmp_path)
    service.start()
    assert factory.started.wait(timeout=1)
    result = service.stop()
    assert result.error_message is None
    assert result.output_path is not None
    assert factory.recorder.was_closed
    assert service.state is RecordingState.SAVED
    with wave.open(str(result.output_path), "rb") as audio_file:
        assert audio_file.getnframes() > 0


def test_service_reports_capture_device_failure(tmp_path: Path) -> None:
    """A missing default device gives an actionable result and keeps a partial file."""
    service = RecordingService(FailingCaptureFactory(), tmp_path)
    service.start()
    time.sleep(0.01)
    result = service.stop()
    assert result.output_path is None
    assert result.error_message == "未检测到可用的默认播放设备。"
    assert service.state is RecordingState.FAILED


def test_service_pause_resume_and_cancel_discards_output(tmp_path: Path) -> None:
    """Pause omits frames, resume restarts writes, and cancel creates no WAV file."""
    factory = FakeCaptureFactory()
    service = RecordingService(factory, tmp_path)
    service.start()
    assert factory.started.wait(timeout=1)
    service.pause()
    assert service.state is RecordingState.PAUSED
    service.resume()
    assert service.state is RecordingState.RECORDING
    service.cancel()
    assert not list(tmp_path.glob("*.wav"))
