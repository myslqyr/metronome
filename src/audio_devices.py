"""Cross-platform audio input/output device enumeration and matching."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple

try:
    import sounddevice as sd
except ImportError:  # pragma: no cover
    sd = None  # type: ignore[assignment]


@dataclass(frozen=True)
class AudioDeviceInfo:
    index: int
    name: str
    hostapi_name: str
    max_input_channels: int
    max_output_channels: int
    default_samplerate: float

    @property
    def key(self) -> str:
        """Stable identifier persisted in config (survives device index shifts)."""
        return f"{self.name}|{self.hostapi_name}"

    @property
    def display_name(self) -> str:
        return f"{self.name} [{self.hostapi_name}]"


def refresh_audio_backend() -> None:
    """Re-initialize PortAudio so newly plugged/unplugged devices are detected."""
    if sd is None:
        return
    try:
        sd._terminate()
        sd._initialize()
    except Exception:
        pass


def list_audio_devices(refresh: bool = False) -> Tuple[List[AudioDeviceInfo], List[AudioDeviceInfo]]:
    """Return (input_devices, output_devices) detected on the system."""
    if sd is None:
        return [], []
    if refresh:
        refresh_audio_backend()

    try:
        hostapis = sd.query_hostapis()
        raw_devices = sd.query_devices()
    except Exception:
        return [], []

    inputs: List[AudioDeviceInfo] = []
    outputs: List[AudioDeviceInfo] = []

    for idx, dev in enumerate(raw_devices):
        hostapi_idx = int(dev.get("hostapi", 0))
        hostapi_name = (
            str(hostapis[hostapi_idx]["name"])
            if 0 <= hostapi_idx < len(hostapis)
            else "Unknown"
        )
        max_in = int(dev.get("max_input_channels", 0))
        max_out = int(dev.get("max_output_channels", 0))
        sr = float(dev.get("default_samplerate", 44100.0) or 44100.0)
        name = str(dev.get("name", f"Device {idx}")).strip()

        info = AudioDeviceInfo(
            index=idx,
            name=name,
            hostapi_name=hostapi_name,
            max_input_channels=max_in,
            max_output_channels=max_out,
            default_samplerate=sr,
        )
        if max_in > 0:
            inputs.append(info)
        if max_out > 0:
            outputs.append(info)

    return inputs, outputs


def resolve_device_index(
    device_key: Optional[str],
    devices: List[AudioDeviceInfo],
) -> Optional[int]:
    """Resolve a persisted 'name|hostapi' key to a current PortAudio device index.

    Returns None when device_key is None (meaning system default) or not found.
    """
    if not device_key:
        return None

    # Exact match on "name|hostapi"
    for dev in devices:
        if dev.key == device_key:
            return dev.index

    # Fallback: match by device name alone if host API string changed
    target_name = device_key.split("|", 1)[0]
    for dev in devices:
        if dev.name == target_name:
            return dev.index

    return None
