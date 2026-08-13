"""Tests for recording coordination without a Windows audio device."""

import threading
import time
import wave
from pathlib import Path

import numpy as np

from soundrecord.application.recording_service import RecordingService
from soundrecord.domain.audio_capture import AudioCaptureError
from soundrecord.domain.export_options import ExportFormat, ExportOptions
from soundrecord.domain.recording_state import RecordingState
from soundrecord.infrastructure.audio_exporter import AudioExportError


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

    def default_device_id(self) -> str:
        """Return a stable fake default device identifier."""
        return "default-device"


class FailingCaptureFactory:
    """Fail while the capture worker opens the default device."""

    def create(self, sample_rate: int, channels: int) -> FakeRecorder:
        raise AudioCaptureError("未检测到可用的默认播放设备。")

    def default_device_id(self) -> str:
        """Return a fake device identifier before opening capture."""
        return "missing-device"


class ChangedDeviceCaptureFactory(FakeCaptureFactory):
    """Report a different default device after capture starts."""

    def __init__(self) -> None:
        super().__init__()
        self._calls = 0

    def default_device_id(self) -> str:
        """Change the reported device after the initial start-time lookup."""
        self._calls += 1
        return "first-device" if self._calls == 1 else "second-device"


class FailingAudioExporter:
    """Simulate an optional MP3 conversion error after WAV finalization."""

    def export(self, wav_path: Path, options: ExportOptions) -> Path:
        raise AudioExportError("音频导出失败，原始 WAV 已保留。")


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


def test_service_allows_directory_change_after_saving(tmp_path: Path) -> None:
    """A completed recording does not prevent choosing a new next destination."""
    factory = FakeCaptureFactory()
    service = RecordingService(factory, tmp_path)
    service.start()
    assert factory.started.wait(timeout=1)
    service.stop()
    next_directory = tmp_path / "next"
    next_directory.mkdir()
    service.set_output_directory(next_directory)


def test_service_saves_partial_recording_when_device_changes(tmp_path: Path) -> None:
    """A default-device change safely preserves already captured audio."""
    factory = ChangedDeviceCaptureFactory()
    service = RecordingService(factory, tmp_path)
    service.start()
    assert factory.started.wait(timeout=1)
    time.sleep(0.4)
    result = service.stop()
    assert result.output_path is not None
    assert result.error_message == "播放设备已切换，已安全保存当前录音。"
    assert service.state is RecordingState.FAILED


def test_service_returns_saved_wav_when_mp3_export_fails(tmp_path: Path) -> None:
    """A failed optional MP3 export leaves the finalized WAV visible to the user."""
    factory = FakeCaptureFactory()
    service = RecordingService(factory, tmp_path, audio_exporter=FailingAudioExporter())
    service.set_export_options(ExportOptions(ExportFormat.MP3))
    service.start()
    assert factory.started.wait(timeout=1)
    result = service.stop()
    assert result.output_path is not None
    assert result.output_path.suffix == ".wav"
    assert result.output_path.exists()
    assert result.error_message == "音频导出失败，原始 WAV 已保留。"
    assert service.state is RecordingState.SAVED
