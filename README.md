# 节拍器 (Desktop Metronome)

跨平台（Windows / Linux）高精度桌面节拍器，基于 **Python + PySide6 + sounddevice + numpy** 构建。

## 主要功能

- **BPM 速度控制**：30 ～ 300 BPM，支持滑块、直接输入、`-5 / -1 / +1 / +5` 微调以及 **Tap 测速**。
- **节奏细分与音符区分**：
  - 支持 **四分音符**（1 音/拍）、**八分音符**（2 音/拍）、**三连音**（3 音/拍）、**十六分音符**（4 音/拍）。
  - **每拍第一个音（正拍）** 与 **拍内其余细分音** 在音色与音量上明显区分。
  - 支持常用拍号（`2/4`、`3/4`、`4/4`、`6/8`）及可选的「首拍重音」开关。
- **多音色与平滑音量控制**：内置木鱼、机械节拍、电子滴答、柔和脉冲 4 种实时合成音色；支持 0%～100% 平滑音量调节与一键静音。
- **采样级高精度音频引擎**：在音频底层回调中按采样点精确计数，避免 UI 定时器抖动导致的跑拍。
- **音频设备选择与默认设备设置**：自动检测系统所有音频输入/输出设备，支持手动切换与一键刷新，并可通过「设为默认设备」按钮保存为启动默认设备。
- **麦克风实时监听**：支持将所选麦克风的声音实时回放到所选输出设备（自动适配不同采样率与 Host API），附带独立监听音量滑块与实时电平表。
- **跨平台偏好设置**：自动保存 BPM、节奏细分、拍号、首拍重音、音色、音量、静音状态、默认输入/输出设备、监听音量及窗口位置。
  - Windows：`%APPDATA%\Metronome\config.json`
  - Linux：`~/.config/metronome/config.json`

## 安装与运行

### Windows

```powershell
pip install -r requirements.txt
python main.py
```

### Linux (Ubuntu / Debian / Arch / Fedora)

Linux 上 `sounddevice` 依赖 PortAudio 运行库，如系统未预装可先安装：

```bash
# Ubuntu / Debian
sudo apt update && sudo apt install -y libportaudio2

# Fedora
sudo dnf install -y portaudio

# Arch Linux
sudo pacman -S portaudio
```

然后安装 Python 依赖并启动：

```bash
pip install -r requirements.txt
python3 main.py
```

## 快捷键

- `Space`：开始 / 停止
- `↑` / `↓`：BPM +1 / -1
- `Shift + ↑` / `Shift + ↓`：BPM +5 / -5
- `T`：Tap 敲击测速
- `M`：静音 / 取消静音

## 打包为独立可执行文件（可选）

可在对应平台使用 PyInstaller 打包：

```bash
pip install pyinstaller
pyinstaller --noconsole --onefile --name Metronome main.py
```
