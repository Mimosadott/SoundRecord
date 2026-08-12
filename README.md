# SoundRecord

一个轻量的 Windows 桌面工具，用于录制系统播放的声音并导出 WAV 文件。

## 开发环境

需要 Windows 10/11 与 Python 3.12 或 3.13。请从 [Python 官网](https://www.python.org/downloads/windows/) 安装 Python，并在安装时勾选 **Add python.exe to PATH**。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

## 常用命令

```powershell
python -m soundrecord                  # 启动开发版
ruff format .                          # 格式化代码
ruff format --check .                  # 检查格式
ruff check .                           # 静态检查
pytest                                 # 运行自动化测试
python -m PyInstaller --noconfirm --windowed --name SoundRecord src/soundrecord/__main__.py
```

打包产物位于 `dist/SoundRecord/`。实际 WASAPI 录制功能完成后，按 `docs/manual-audio-test-plan.md` 在 Windows 真机验证。

