"""Small local JSON store for non-sensitive user preferences."""

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from soundrecord.domain.export_options import ExportFormat, ExportOptions
from soundrecord.domain.recording_file import validate_file_prefix


@dataclass(frozen=True)
class AppSettings:
    """Local preferences used to initialize the next application session."""

    output_directory: Path
    export_options: ExportOptions
    file_name_prefix: str = ""


class SettingsStore:
    """Persist minimal UI settings under the current user's local app data."""

    def __init__(self, path: Path | None = None) -> None:
        self._path = path or Path.home() / "AppData" / "Local" / "SoundRecord" / "settings.json"

    def load(self) -> AppSettings:
        """Load settings or return safe defaults when no valid file exists."""
        defaults = AppSettings(Path.home(), ExportOptions())
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
            file_name_prefix = str(data.get("file_name_prefix", "")).strip()
            validate_file_prefix(file_name_prefix)
            return AppSettings(
                output_directory=Path(data["output_directory"]),
                export_options=ExportOptions(
                    output_format=ExportFormat(data["output_format"]),
                    normalize_volume=bool(data["normalize_volume"]),
                ),
                file_name_prefix=file_name_prefix,
            )
        except (KeyError, OSError, ValueError, json.JSONDecodeError):
            return defaults

    def save(self, settings: AppSettings) -> None:
        """Atomically save only local path and export preferences."""
        file_name_prefix = settings.file_name_prefix.strip()
        validate_file_prefix(file_name_prefix)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = self._path.with_suffix(".tmp")
        data = asdict(settings)
        data["output_directory"] = str(settings.output_directory)
        data["output_format"] = settings.export_options.output_format.value
        data["normalize_volume"] = settings.export_options.normalize_volume
        data["file_name_prefix"] = file_name_prefix
        data.pop("export_options")
        temporary_path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        temporary_path.replace(self._path)
