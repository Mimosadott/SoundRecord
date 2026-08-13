"""Interfaces and errors for system-audio capture."""

from contextlib import AbstractContextManager
from typing import Protocol

import numpy as np


class AudioCaptureError(RuntimeError):
    """Raised when the default output device cannot be captured."""


class OutputDeviceChangedError(AudioCaptureError):
    """Raised when the system default output changes during a recording."""


class LoopbackRecorder(AbstractContextManager["LoopbackRecorder"], Protocol):
    """Read floating-point frames from a system-output loopback stream."""

    def record(self, numframes: int) -> np.ndarray:
        """Return a two-dimensional frame block in the range -1.0 to 1.0."""


class LoopbackCaptureFactory(Protocol):
    """Open a recorder for the current default output device."""

    def create(self, sample_rate: int, channels: int) -> LoopbackRecorder:
        """Create a loopback recorder without starting a background thread."""

    def default_device_id(self) -> str:
        """Return an opaque identifier for the current default output device."""
