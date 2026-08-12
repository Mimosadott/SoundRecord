"""Coordinate loopback capture and safe WAV file finalization."""

import logging
import threading
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import numpy as np

from soundrecord.domain.audio_capture import AudioCaptureError, LoopbackCaptureFactory
from soundrecord.domain.recording_file import build_available_output_path
from soundrecord.domain.recording_state import RecordingSession, RecordingState
from soundrecord.infrastructure.wav_writer import WavRecordingWriter

SAMPLE_RATE = 48_000
CHANNELS = 2
FRAMES_PER_BLOCK = 1_024


@dataclass(frozen=True)
class RecordingResult:
    """Describe the result of a completed recording operation."""

    output_path: Path | None
    error_message: str | None


class RecordingService:
    """Record the default system output into a WAV file on a worker thread."""

    def __init__(self, capture_factory: LoopbackCaptureFactory, output_directory: Path) -> None:
        self._capture_factory = capture_factory
        self._output_directory = output_directory
        self._session = RecordingSession()
        self._stop_requested = threading.Event()
        self._pause_requested = threading.Event()
        self._worker: threading.Thread | None = None
        self._writer: WavRecordingWriter | None = None
        self._worker_error: Exception | None = None
        self._lock = threading.Lock()
        self._latest_level = 0.0

    @property
    def state(self) -> RecordingState:
        """Return the current lifecycle state."""
        return self._session.state

    @property
    def latest_level(self) -> float:
        """Return the most recently observed normalized input peak."""
        with self._lock:
            return self._latest_level

    def set_output_directory(self, directory: Path) -> None:
        """Use an existing output directory for the next recording only."""
        with self._lock:
            if self._session.state is not RecordingState.IDLE:
                raise RuntimeError("Output directory cannot change during a recording.")
            self._output_directory = directory

    def start(self) -> None:
        """Prepare a temporary WAV file and begin loopback capture."""
        with self._lock:
            if self._session.state in {RecordingState.SAVED, RecordingState.FAILED}:
                self._session.transition_to(RecordingState.IDLE)
            self._session.transition_to(RecordingState.PREPARING)
            try:
                output_path = build_available_output_path(self._output_directory, datetime.now())
                self._writer = WavRecordingWriter(output_path, SAMPLE_RATE, CHANNELS)
                self._stop_requested.clear()
                self._pause_requested.clear()
                self._latest_level = 0.0
                self._worker_error = None
                self._worker = threading.Thread(
                    target=self._capture_loop, name="soundrecord-capture"
                )
                self._worker.start()
                self._session.transition_to(RecordingState.RECORDING)
            except Exception:
                self._session.transition_to(RecordingState.FAILED)
                self._abandon_writer()
                raise

    def pause(self) -> None:
        """Discard captured frames until recording is resumed."""
        with self._lock:
            self._session.transition_to(RecordingState.PAUSED)
            self._pause_requested.set()

    def resume(self) -> None:
        """Resume appending captured frames to the active WAV file."""
        with self._lock:
            self._session.transition_to(RecordingState.RECORDING)
            self._pause_requested.clear()

    def stop(self) -> RecordingResult:
        """Stop capture, finalize its WAV file, and return an actionable result."""
        with self._lock:
            if self._session.state not in {RecordingState.RECORDING, RecordingState.PAUSED}:
                raise RuntimeError("Recording is not active.")
            self._session.transition_to(RecordingState.FINALIZING)
            self._stop_requested.set()
            worker = self._worker

        if worker is not None:
            worker.join()

        with self._lock:
            if self._worker_error is not None:
                self._abandon_writer()
                self._session.transition_to(RecordingState.FAILED)
                return RecordingResult(None, self._to_user_error(self._worker_error))
            try:
                output_path = self._require_writer().finalize()
            except OSError as error:
                self._abandon_writer()
                self._session.transition_to(RecordingState.FAILED)
                return RecordingResult(None, self._to_user_error(error))
            self._session.transition_to(RecordingState.SAVED)
            return RecordingResult(output_path, None)

    def cancel(self) -> None:
        """Stop capture and delete this application's unfinished temporary file."""
        with self._lock:
            if self._session.state not in {RecordingState.RECORDING, RecordingState.PAUSED}:
                raise RuntimeError("Recording is not active.")
            self._session.transition_to(RecordingState.FINALIZING)
            self._stop_requested.set()
            worker = self._worker
        if worker is not None:
            worker.join()
        with self._lock:
            if self._writer is not None:
                self._writer.discard()
            self._session.transition_to(RecordingState.SAVED)

    def _capture_loop(self) -> None:
        try:
            with self._capture_factory.create(SAMPLE_RATE, CHANNELS) as recorder:
                while not self._stop_requested.is_set():
                    frames = recorder.record(numframes=FRAMES_PER_BLOCK)
                    with self._lock:
                        self._latest_level = _peak_level(frames)
                        is_paused = self._pause_requested.is_set()
                    if not is_paused:
                        self._require_writer().write_frames(_float_frames_to_pcm16(frames))
        except Exception as error:
            if not self._stop_requested.is_set():
                logging.getLogger(__name__).exception("Loopback capture failed")
                self._worker_error = error

    def _require_writer(self) -> WavRecordingWriter:
        if self._writer is None:
            raise RuntimeError("Recording writer was not initialized.")
        return self._writer

    def _abandon_writer(self) -> None:
        if self._writer is not None:
            self._writer.abandon()

    @staticmethod
    def _to_user_error(error: Exception) -> str:
        if isinstance(error, AudioCaptureError):
            return str(error)
        return "录制未能完成。请检查播放设备和保存目录后重试。"


def _float_frames_to_pcm16(frames: np.ndarray) -> bytes:
    """Convert a float audio block to little-endian signed 16-bit PCM bytes."""
    if frames.ndim != 2 or frames.shape[1] != CHANNELS:
        raise AudioCaptureError("播放设备返回了不受支持的声道格式。")
    clipped = np.clip(frames, -1.0, 1.0)
    pcm = np.rint(clipped * 32_767).astype("<i2")
    return pcm.tobytes()


def _peak_level(frames: np.ndarray) -> float:
    """Return the normalized peak level of a captured floating-point block."""
    if frames.size == 0:
        return 0.0
    return float(np.clip(np.max(np.abs(frames)), 0.0, 1.0))
