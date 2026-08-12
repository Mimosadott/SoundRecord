"""Recording session state and valid transitions."""

from dataclasses import dataclass
from enum import StrEnum


class RecordingState(StrEnum):
    """The lifecycle states of a recording session."""

    IDLE = "idle"
    PREPARING = "preparing"
    RECORDING = "recording"
    PAUSED = "paused"
    FINALIZING = "finalizing"
    SAVED = "saved"
    FAILED = "failed"


class InvalidStateTransitionError(ValueError):
    """Raised when a recording lifecycle transition is not allowed."""


_ALLOWED_TRANSITIONS: dict[RecordingState, frozenset[RecordingState]] = {
    RecordingState.IDLE: frozenset({RecordingState.PREPARING}),
    RecordingState.PREPARING: frozenset({RecordingState.RECORDING, RecordingState.FAILED}),
    RecordingState.RECORDING: frozenset(
        {RecordingState.PAUSED, RecordingState.FINALIZING, RecordingState.FAILED}
    ),
    RecordingState.PAUSED: frozenset(
        {RecordingState.RECORDING, RecordingState.FINALIZING, RecordingState.FAILED}
    ),
    RecordingState.FINALIZING: frozenset({RecordingState.SAVED, RecordingState.FAILED}),
    RecordingState.SAVED: frozenset({RecordingState.IDLE}),
    RecordingState.FAILED: frozenset({RecordingState.IDLE}),
}


@dataclass
class RecordingSession:
    """Apply and expose the domain lifecycle of a single recording."""

    state: RecordingState = RecordingState.IDLE

    def transition_to(self, target: RecordingState) -> None:
        """Move to a valid target state or raise a descriptive error."""
        if target not in _ALLOWED_TRANSITIONS[self.state]:
            message = f"Cannot transition recording from {self.state} to {target}."
            raise InvalidStateTransitionError(message)
        self.state = target
