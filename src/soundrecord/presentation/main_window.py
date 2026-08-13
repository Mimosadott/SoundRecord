"""Main application window and recording controls."""

import threading
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QStyle,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from soundrecord.application.recording_service import RecordingResult, RecordingService
from soundrecord.domain.export_options import ExportFormat, ExportOptions
from soundrecord.domain.recording_state import RecordingState
from soundrecord.infrastructure.settings_store import AppSettings, SettingsStore


class _CompletionNotifier(QObject):
    """Deliver a worker operation result to the Qt UI thread."""

    completed = Signal(object)
    failed = Signal(str)


class MainWindow(QMainWindow):
    """Let users manage a local system-audio recording."""

    def __init__(self, recording_service: RecordingService, settings_store: SettingsStore) -> None:
        super().__init__()
        self._recording_service = recording_service
        self._settings_store = settings_store
        self._settings = settings_store.load()
        self._recording_service.set_output_directory(self._settings.output_directory)
        self._recording_service.set_export_options(self._settings.export_options)
        self._recording_service.set_file_name_prefix(self._settings.file_name_prefix)
        self._valid_file_name_prefix = self._settings.file_name_prefix
        self._seconds_elapsed = 0
        self._completion_notifier = _CompletionNotifier(self)
        self._completion_notifier.completed.connect(self._handle_completion)
        self._completion_notifier.failed.connect(self._show_error)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._refresh_recording_display)
        self.setWindowTitle("SoundRecord")
        self.setMinimumSize(480, 260)
        self._build_ui()
        self._configure_tray()
        self._update_controls()

    def _configure_tray(self) -> None:
        """Provide small tray controls without a persistent background service."""
        icon = self.style().standardIcon(QStyle.SP_MediaPlay)
        self._tray_icon = QSystemTrayIcon(icon, self)
        menu = QMenu(self)
        show_action = menu.addAction("显示窗口")
        show_action.triggered.connect(self._show_from_tray)
        exit_action = menu.addAction("退出")
        exit_action.triggered.connect(self._exit_application)
        self._tray_icon.setContextMenu(menu)
        self._tray_icon.setToolTip("SoundRecord")
        if QSystemTrayIcon.isSystemTrayAvailable():
            self._tray_icon.show()

    def _show_from_tray(self) -> None:
        """Restore and foreground the application window."""
        self.showNormal()
        self.activateWindow()

    def _exit_application(self) -> None:
        """Exit only when no recording is active."""
        if self._recording_service.state in {RecordingState.RECORDING, RecordingState.PAUSED}:
            QMessageBox.warning(self, "SoundRecord", "请先停止或取消当前录制。")
            return
        self._tray_icon.hide()
        self.close()

    def closeEvent(self, event: object) -> None:
        """Prevent closing the window while its recording worker is active."""
        if self._recording_service.state in {RecordingState.RECORDING, RecordingState.PAUSED}:
            QMessageBox.warning(self, "SoundRecord", "请先停止或取消当前录制。")
            event.ignore()  # type: ignore[union-attr]
            return
        self._tray_icon.hide()
        event.accept()  # type: ignore[union-attr]

    def _build_ui(self) -> None:
        central_widget = QWidget(self)
        layout = QVBoxLayout(central_widget)
        layout.setSpacing(12)

        self._status_label = QLabel("准备就绪")
        self._duration_label = QLabel("00:00")
        self._level_bar = QProgressBar()
        self._level_bar.setRange(0, 100)
        self._level_bar.setTextVisible(False)
        self._directory_label = QLabel(str(self._settings.output_directory))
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

        file_name_layout = QHBoxLayout()
        file_name_layout.addWidget(QLabel("文件名前缀："))
        self._file_name_input = QLineEdit(self._settings.file_name_prefix)
        self._file_name_input.setPlaceholderText("留空则使用“录音”")
        self._file_name_input.editingFinished.connect(self._save_file_name_prefix)
        file_name_layout.addWidget(self._file_name_input)
        layout.addLayout(file_name_layout)

        export_layout = QHBoxLayout()
        export_layout.addWidget(QLabel("保存格式："))
        self._format_combo = QComboBox()
        self._format_combo.addItem("WAV（无损）", ExportFormat.WAV)
        self._format_combo.addItem("MP3（192 kbps）", ExportFormat.MP3)
        self._format_combo.setCurrentIndex(
            0 if self._settings.export_options.output_format is ExportFormat.WAV else 1
        )
        self._normalize_checkbox = QCheckBox("峰值标准化（约 -1 dBFS）")
        self._normalize_checkbox.setChecked(self._settings.export_options.normalize_volume)
        self._format_combo.currentIndexChanged.connect(self._save_export_options)
        self._normalize_checkbox.toggled.connect(self._save_export_options)
        export_layout.addWidget(self._format_combo)
        export_layout.addWidget(self._normalize_checkbox)
        layout.addLayout(export_layout)

        buttons = QHBoxLayout()
        self._start_button = QPushButton("开始录制")
        self._pause_button = QPushButton("暂停")
        self._stop_button = QPushButton("停止并保存")
        self._cancel_button = QPushButton("取消")
        self._open_directory_button = QPushButton("打开保存位置")
        self._start_button.clicked.connect(self._start_recording)
        self._pause_button.clicked.connect(self._toggle_pause)
        self._stop_button.clicked.connect(self._stop_recording)
        self._cancel_button.clicked.connect(self._cancel_recording)
        self._open_directory_button.clicked.connect(self._open_output_directory)
        for button in (
            self._start_button,
            self._pause_button,
            self._stop_button,
            self._cancel_button,
            self._open_directory_button,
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
            try:
                self._recording_service.set_output_directory(Path(directory))
                self._directory_label.setText(directory)
                self._save_settings()
            except RuntimeError:
                self._show_error("录制进行中，无法更改保存位置。")

    def _open_output_directory(self) -> None:
        """Open the selected local output directory in Windows Explorer."""
        directory = Path(self._directory_label.text())
        if not directory.is_dir():
            self._show_error("保存位置不存在，请重新选择。")
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(directory)))

    def _start_recording(self) -> None:
        """Start capture after the user explicitly requests it."""
        try:
            self._recording_service.start()
        except Exception as error:
            self._show_error(self._recording_service.describe_error(error))
            return
        self._seconds_elapsed = 0
        self._timer.start(200)
        self._update_controls()

    def _save_export_options(self) -> None:
        """Apply and persist the selected format and local normalization setting."""
        self._recording_service.set_export_options(self._current_export_options())
        self._save_settings()

    def _save_file_name_prefix(self) -> None:
        """Validate and persist an optional file-name prefix for future recordings."""
        prefix = self._file_name_input.text()
        try:
            self._recording_service.set_file_name_prefix(prefix)
        except (RuntimeError, ValueError):
            self._file_name_input.setText(self._valid_file_name_prefix)
            self._show_error('文件名前缀不能包含 < > : " / \\ | ? *，请重新输入。')
            return
        self._valid_file_name_prefix = prefix.strip()
        self._save_settings()

    def _current_export_options(self) -> ExportOptions:
        return ExportOptions(
            output_format=self._format_combo.currentData(),
            normalize_volume=self._normalize_checkbox.isChecked(),
        )

    def _save_settings(self) -> None:
        self._settings_store.save(
            AppSettings(
                Path(self._directory_label.text()),
                self._current_export_options(),
                self._valid_file_name_prefix,
            )
        )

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
            if result.output_path is not None:
                self._status_label.setText(f"已安全保存：{result.output_path.name}")
                QMessageBox.warning(self, "SoundRecord", result.error_message)
            else:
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
        self._format_combo.setEnabled(not active)
        self._normalize_checkbox.setEnabled(not active)
        self._file_name_input.setEnabled(not active)
        if state is RecordingState.RECORDING:
            self._status_label.setText("正在录制")
        elif state is RecordingState.PAUSED:
            self._status_label.setText("已暂停")
