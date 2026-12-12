"""Cross-platform preference persistence for Windows and Linux."""

from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Optional

VALID_SUBDIVISIONS = (1, 2, 3, 4)
VALID_BEATS_PER_MEASURE = (2, 3, 4, 6)
VALID_SOUND_STYLES = ("woodblock", "mechanical", "digital", "soft")

MIN_BPM = 30
MAX_BPM = 300


@dataclass
class MetronomeConfig:
    bpm: int = 120
    subdivision: int = 1  # 1: 四分, 2: 八分, 3: 三连音, 4: 十六分
    beats_per_measure: int = 4
    accent_first_beat: bool = True
    sound_style: str = "woodblock"
    volume: float = 0.8
    muted: bool = False
    monitor_volume: float = 0.8
    default_input_device: Optional[str] = None   # "device_name|hostapi_name" or None (system default)
    default_output_device: Optional[str] = None  # "device_name|hostapi_name" or None (system default)
    window_x: Optional[int] = None
    window_y: Optional[int] = None

    def normalized(self) -> "MetronomeConfig":
        """Clamp and validate all fields to safe values."""
        bpm = int(self.bpm) if isinstance(self.bpm, (int, float)) else 120
        bpm = max(MIN_BPM, min(MAX_BPM, bpm))

        subdivision = (
            int(self.subdivision)
            if isinstance(self.subdivision, (int, float))
            and int(self.subdivision) in VALID_SUBDIVISIONS
            else 1
        )

        beats = (
            int(self.beats_per_measure)
            if isinstance(self.beats_per_measure, (int, float))
            and int(self.beats_per_measure) in VALID_BEATS_PER_MEASURE
            else 4
        )

        accent_first_beat = bool(self.accent_first_beat)
        sound_style = (
            self.sound_style
            if self.sound_style in VALID_SOUND_STYLES
            else "woodblock"
        )

        volume = float(self.volume) if isinstance(self.volume, (int, float)) else 0.8
        volume = max(0.0, min(1.0, volume))

        monitor_volume = (
            float(self.monitor_volume)
            if isinstance(self.monitor_volume, (int, float))
            else 0.8
        )
        monitor_volume = max(0.0, min(1.0, monitor_volume))

        default_input_device = (
            str(self.default_input_device)
            if isinstance(self.default_input_device, str) and self.default_input_device.strip()
            else None
        )
        default_output_device = (
            str(self.default_output_device)
            if isinstance(self.default_output_device, str) and self.default_output_device.strip()
            else None
        )

        muted = bool(self.muted)
        window_x = int(self.window_x) if isinstance(self.window_x, (int, float)) else None
        window_y = int(self.window_y) if isinstance(self.window_y, (int, float)) else None

        return MetronomeConfig(
            bpm=bpm,
            subdivision=subdivision,
            beats_per_measure=beats,
            accent_first_beat=accent_first_beat,
            sound_style=sound_style,
            volume=volume,
            muted=muted,
            monitor_volume=monitor_volume,
            default_input_device=default_input_device,
            default_output_device=default_output_device,
            window_x=window_x,
            window_y=window_y,
        )


def get_config_path(app_name: str = "Metronome") -> Path:
    """Return the platform-standard config file path for Windows / Linux / macOS."""
    if sys.platform == "win32":
        appdata = os.environ.get("APPDATA")
        base = Path(appdata) if appdata else Path.home() / "AppData" / "Roaming"
        return base / app_name / "config.json"

    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / app_name / "config.json"

    xdg_config = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg_config) if xdg_config else Path.home() / ".config"
    return base / app_name.lower() / "config.json"


def load_config(path: Optional[Path] = None) -> MetronomeConfig:
    """Load preferences from disk, falling back to defaults on error."""
    config_path = path or get_config_path()
    try:
        if not config_path.exists():
            return MetronomeConfig()
        raw = json.loads(config_path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return MetronomeConfig()
        defaults = asdict(MetronomeConfig())
        merged = {key: raw.get(key, val) for key, val in defaults.items()}
        return MetronomeConfig(**merged).normalized()
    except (OSError, ValueError, TypeError):
        return MetronomeConfig()


def save_config(config: MetronomeConfig, path: Optional[Path] = None) -> bool:
    """Persist preferences atomically to disk."""
    config_path = path or get_config_path()
    normalized = config.normalized()
    try:
        config_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = config_path.with_suffix(".json.tmp")
        tmp_path.write_text(
            json.dumps(asdict(normalized), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        tmp_path.replace(config_path)
        return True
    except OSError:
        return False
