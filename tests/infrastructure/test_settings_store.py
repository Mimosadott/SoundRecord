"""Tests for minimal local preference persistence."""

from pathlib import Path

from soundrecord.domain.export_options import ExportFormat, ExportOptions
from soundrecord.infrastructure.settings_store import AppSettings, SettingsStore


def test_settings_store_round_trips_local_preferences(tmp_path: Path) -> None:
    """The selected output directory and export options survive a reload."""
    store = SettingsStore(tmp_path / "settings.json")
    expected = AppSettings(
        tmp_path, ExportOptions(ExportFormat.MP3, normalize_volume=True), "语音包"
    )
    store.save(expected)
    assert store.load() == expected


def test_settings_store_rejects_an_invalid_persisted_prefix(tmp_path: Path) -> None:
    """A corrupt filename preference falls back safely instead of blocking startup."""
    settings_path = tmp_path / "settings.json"
    settings_path.write_text(
        '{"output_directory":"C:/","output_format":"wav","normalize_volume":false,'
        '"file_name_prefix":"bad/name"}',
        encoding="utf-8",
    )
    settings = SettingsStore(settings_path).load()
    assert settings.file_name_prefix == ""
