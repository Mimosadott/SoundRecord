# SoundRecord

[中文 README](README.md) · [Roadmap](docs/roadmap.md) · [Manual test plan](docs/manual-audio-test-plan.md)

SoundRecord is a lightweight Windows system-audio recorder. It uses WASAPI Loopback to record the mix from the default output device and exports WAV or MP3 files for tools such as Soundpad.

## Features

- Records audio playing through the Windows default speaker or headphones;
- Start, pause, resume, stop/save, and cancel controls;
- WAV (48 kHz, 16-bit, stereo) or 192 kbps MP3 output;
- Optional peak normalization (approximately -1 dBFS);
- Persistent output folder and optional file-name prefix;
- Safely ends recording and preserves captured audio when the default device changes;
- No administrator privileges, drivers, virtual sound cards, or network connection required.

> Record only content you are authorized to use and comply with applicable laws and platform rules. SoundRecord does not bypass DRM or content protection.

## Usage

Download and extract the release package. Keep `SoundRecord.exe` and the adjacent `_internal` folder together, then run `SoundRecord.exe`. Python is not required.

1. Select an output folder and, optionally, a file-name prefix.
2. Select WAV or MP3 and enable peak normalization if needed.
3. Start the audio you want to capture, then click **Start Recording**.
4. Click **Stop and Save**, then use **Open Output Folder** to access the file.

## Development

Requires Windows 10/11 and Python 3.12 or 3.13.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
ruff format --check .
ruff check .
pytest --basetemp .test-tmp --cache-clear
```

The Windows x64 build command and manual test plan are documented in the [Chinese README](README.md) and [manual test plan](docs/manual-audio-test-plan.md).

## Project status

Current version: 1.0.0. See the [Roadmap](docs/roadmap.md) for completed work, limitations, and planned features.

## License

This repository currently has **no open-source license**. Until the owner adds one, the code does not grant permission to copy, modify, or redistribute it. The repository owner should select and add a license (for example, MIT) before a public open-source release.
