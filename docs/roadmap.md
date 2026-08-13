# Roadmap

## v1.0.0 — completed

- WASAPI Loopback recording of the default output device;
- WAV and 192 kbps MP3 export;
- Optional peak normalization to approximately -1 dBFS;
- Pause/resume, cancellation, custom output folder and file-name prefix;
- Persisted local preferences, tray menu, local diagnostics and temporary-file recovery support;
- Safe handling for device changes, capture failures, write failures and MP3 conversion failure;
- PyInstaller Windows x64 onedir release build.

## Known limitations

- Records the complete mix of the default output device; it does not isolate a browser tab or a single application.
- Device switching safely stops the current recording; seamless continuation is not implemented.
- Peak normalization is not LUFS loudness normalization.
- Some protected/DRM content may be unavailable to loopback recording.
- The application currently targets Windows 10/11 x64 only.

## Planned work

The following items are intentionally deferred and are not promised for a specific release:

- Global hotkeys and richer tray controls;
- Trim, fade in/out, silence detection and clip splitting;
- Mono export and optional sample-rate conversion;
- Seamless default-device follow-up recording;
- Per-process audio capture feasibility research;
- Installer, code signing and release automation;
- Optional true LUFS normalization after performance and dependency review.

## Release checklist

- Run `ruff format --check .`, `ruff check .`, and `pytest --basetemp .test-tmp --cache-clear`.
- Build the release from the documented PyInstaller command.
- Run the packaged EXE on a clean Windows test device.
- Verify WAV, MP3, cancellation, output-folder persistence, a device change, and Soundpad import.
- Publish the complete release ZIP and its SHA-256 checksum.
- Add an open-source license before representing the repository as open source.
