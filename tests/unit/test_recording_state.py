"""Tests for the hardware-free recording lifecycle."""

import pytest

from soundrecord.domain.recording_state import (
    InvalidStateTransitionError,
    RecordingSession,
    RecordingState,
)


def test_session_can_complete_a_recording_lifecycle() -> None:
    """A session follows the supported record, pause, and save path."""
    session = RecordingSession()
    for state in (
        RecordingState.PREPARING,
        RecordingState.RECORDING,
        RecordingState.PAUSED,
        RecordingState.RECORDING,
        RecordingState.FINALIZING,
        RecordingState.SAVED,
        RecordingState.IDLE,
    ):
        session.transition_to(state)
    assert session.state is RecordingState.IDLE


def test_session_rejects_an_invalid_transition() -> None:
    """A session cannot save before it is finalized."""
    with pytest.raises(InvalidStateTransitionError):
        RecordingSession().transition_to(RecordingState.SAVED)
