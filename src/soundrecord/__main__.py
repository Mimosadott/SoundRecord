"""Application entry point."""

import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from soundrecord.application.recording_service import RecordingService
from soundrecord.infrastructure.logging_setup import configure_logging
from soundrecord.infrastructure.settings_store import SettingsStore
from soundrecord.infrastructure.soundcard_capture import SoundcardLoopbackCaptureFactory
from soundrecord.presentation.main_window import MainWindow


def main() -> int:
    """Start the desktop application."""
    configure_logging()
    application = QApplication(sys.argv)
    application.setApplicationName("SoundRecord")
    output_directory = Path.home()
    recording_service = RecordingService(SoundcardLoopbackCaptureFactory(), output_directory)
    window = MainWindow(recording_service, SettingsStore())
    window.show()
    return application.exec()


if __name__ == "__main__":
    raise SystemExit(main())
