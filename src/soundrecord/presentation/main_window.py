"""Main application window and recording controls."""

import threading
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from soundrecord.application.recording_service import RecordingResult, RecordingService
from soundrecord.domain.recording_state import RecordingState


class _CompletionNotifier(QObject):
    """Deliver a worker operation result to the Qt UI thread."""

    completed = Signal(object)
    failed = Signal(str)


class MainWindow(QMainWindow):
    """Let users manage a local system-audio recording."""

    def __init__(self, recording_service: RecordingService) -> None:
        super().__init__()
        self._recording_service = recording_service
        self._seconds_elapsed = 0
        self._completion_notifier = _CompletionNotifier(self)
        self._completion_notifier.completed.connect(self._handle_completion)
        self._completion_notifier.failed.connect(self._show_error)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._refresh_recording_display)
        self.setWindowTitle("SoundRecord")
        self.setMinimumSize(480, 260)
        self._build_ui()
        self._update_controls()

    def _build_ui(self) -> None:
        central_widget = QWidget(self)
        layout = QVBoxLayout(central_widget)
        layout.setSpacing(12)

        self._status_label = QLabel("准备就绪")
        self._duration_label = QLabel("00:00")
        self._level_bar = QProgressBar()
        self._level_bar.setRange(0, 100)
        self._level_bar.setTextVisible(False)
        self._directory_label = QLabel(str(Path.home()))
        self._directory_label.setWordWrap(True)

        details = QGridLayout()
        details.addWidget(QLabel("状态："), 0, 0)
        details.addWidget(self._status_label, 0, 1)
        details.addWidget(QLabel("时长："), 1, 0)
        details.addWidget(self._duration_label, 1, 1)
        details.addWidget(QLabel("音量："), 2, 0)
        details.addWidget(self._level_bar, 2, 1)
        details.addWidget(QLabel("保存位置："), 3, 0)
        details.addWidget(self._directory_label, 3, 1)
        layout.addLayout(details)

        self._directory_button = QPushButton("选择保存位置")
        self._directory_button.clicked.connect(self._choose_output_directory)
        layout.addWidget(self._directory_button)

        buttons = QHBoxLayout()
        self._start_button = QPushButton("开始录制")
        self._pause_button = QPushButton("暂停")
        self._stop_button = QPushButton("停止并保存")
        self._cancel_button = QPushButton("取消")
        self._start_button.clicked.connect(self._start_recording)
        self._pause_button.clicked.connect(self._toggle_pause)
        self._stop_button.clicked.connect(self._stop_recording)
        self._cancel_button.clicked.connect(self._cancel_recording)
        for button in (
            self._start_button,
            self._pause_button,
            self._stop_button,
            self._cancel_button,
        ):
            buttons.addWidget(button)
        layout.addLayout(buttons)
        self.setCentralWidget(central_widget)

    def _choose_output_directory(self) -> None:
        """Select the local destination for the next completed recording."""
        directory = QFileDialog.getExistingDirectory(
            self, "选择保存位置", self._directory_label.text()
        )
        if directory:
            self._recording_service.set_output_directory(Path(directory))
            self._directory_label.setText(directory)

    def _start_recording(self) -> None:
        """Start capture after the user explicitly requests it."""
        try:
            self._recording_service.start()
        except Exception:
            self._show_error("无法开始录制。请检查保存位置和播放设备。")
            return
        self._seconds_elapsed = 0
        self._timer.start(200)
        self._update_controls()

    def _toggle_pause(self) -> None:
        """Pause or resume writing the active recording."""
        if self._recording_service.state is RecordingState.RECORDING:
            self._recording_service.pause()
        else:
            self._recording_service.resume()
        self._update_controls()

    def _stop_recording(self) -> None:
        """Finish capture asynchronously so the Qt event loop stays responsive."""
        self._run_completion_operation(self._recording_service.stop)

    def _cancel_recording(self) -> None:
        """Discard the active local temporary file without creating an output WAV."""
        self._run_completion_operation(self._recording_service.cancel)

    def _run_completion_operation(self, operation: object) -> None:
        self._set_completion_pending()

        def run() -> None:
            try:
                result = operation()  # type: ignore[operator]
                self._completion_notifier.completed.emit(result)
            except Exception:
                self._completion_notifier.failed.emit("录制未能正常结束。")

        threading.Thread(target=run, name="soundrecord-finalize", daemon=True).start()

    def _refresh_recording_display(self) -> None:
        """Refresh duration and level from the service without blocking capture."""
        if self._recording_service.state is RecordingState.RECORDING:
            self._seconds_elapsed += 0.2
        minutes, seconds = divmod(int(self._seconds_elapsed), 60)
        self._duration_label.setText(f"{minutes:02}:{seconds:02}")
        self._level_bar.setValue(round(self._recording_service.latest_level * 100))

    def _handle_completion(self, result: RecordingResult | None) -> None:
        self._timer.stop()
        self._level_bar.setValue(0)
        if result is not None and result.error_message is not None:
            self._show_error(result.error_message)
        elif result is not None and result.output_path is not None:
            self._status_label.setText(f"已保存：{result.output_path.name}")
        else:
            self._status_label.setText("已取消录制")
        self._update_controls()

    def _set_completion_pending(self) -> None:
        self._status_label.setText("正在完成录制…")
        for button in (self._pause_button, self._stop_button, self._cancel_button):
            button.setEnabled(False)

    def _show_error(self, message: str) -> None:
        self._timer.stop()
        self._status_label.setText("录制失败")
        self._update_controls()
        QMessageBox.warning(self, "SoundRecord", message)

    def _update_controls(self) -> None:
        state = self._recording_service.state
        active = state in {RecordingState.RECORDING, RecordingState.PAUSED}
        self._start_button.setEnabled(not active and state is not RecordingState.FINALIZING)
        self._pause_button.setEnabled(active)
        self._pause_button.setText("继续" if state is RecordingState.PAUSED else "暂停")
        self._stop_button.setEnabled(active)
        self._cancel_button.setEnabled(active)
        self._directory_button.setEnabled(not active)
        if state is RecordingState.RECORDING:
            self._status_label.setText("正在录制")
        elif state is RecordingState.PAUSED:
            self._status_label.setText("已暂停")
