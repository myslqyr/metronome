"""Sample-accurate cross-platform metronome audio engine using sounddevice + numpy."""

from __future__ import annotations

import threading
from collections import deque
from typing import Callable, Deque, Dict, List, Optional, Tuple

import numpy as np

try:
    import sounddevice as sd
except ImportError:  # pragma: no cover - handled gracefully if not yet installed
    sd = None  # type: ignore[assignment]

TICK_SUB = 0      # 拍内其余细分音
TICK_BEAT = 1     # 每拍第一个音（正拍）
TICK_ACCENT = 2   # 小节第一拍重音

SOUND_STYLE_LABELS = {
    "woodblock": "木鱼 (Woodblock)",
    "mechanical": "机械节拍 (Mechanical)",
    "digital": "电子滴答 (Digital)",
    "soft": "柔和脉冲 (Soft)",
}

TickCallback = Callable[[int, int, int], None]


def _envelope_attack_decay(n_samples: int, sample_rate: int, attack_ms: float, decay_ms: float) -> np.ndarray:
    t = np.arange(n_samples, dtype=np.float32) / float(sample_rate)
    attack_sec = max(attack_ms / 1000.0, 1e-4)
    decay_sec = max(decay_ms / 1000.0, 1e-3)
    attack = np.minimum(1.0, t / attack_sec)
    decay = np.exp(-t / decay_sec)
    return (attack * decay).astype(np.float32)


def _synth_woodblock(sample_rate: int, freq: float, gain: float, decay_ms: float) -> np.ndarray:
    duration_sec = min(0.09, max(0.035, decay_ms * 5.0 / 1000.0))
    n = int(sample_rate * duration_sec)
    t = np.arange(n, dtype=np.float32) / float(sample_rate)

    # Dual-harmonic woody resonance with slight pitch drop at attack
    pitch_env = 1.0 + 0.08 * np.exp(-t / 0.004)
    phase1 = 2.0 * np.pi * freq * np.cumsum(pitch_env) / float(sample_rate)
    phase2 = 2.0 * np.pi * (freq * 1.52) * t

    body = 0.78 * np.sin(phase1) + 0.22 * np.sin(phase2)
    env = _envelope_attack_decay(n, sample_rate, attack_ms=0.6, decay_ms=decay_ms)

    # Short woody knock transient
    rng = np.random.default_rng(seed=int(freq))
    transient_n = min(n, int(sample_rate * 0.003))
    knock = np.zeros(n, dtype=np.float32)
    knock[:transient_n] = (
        rng.uniform(-1.0, 1.0, transient_n).astype(np.float32)
        * np.linspace(1.0, 0.0, transient_n, dtype=np.float32)
        * 0.28
    )

    wave = (body * env + knock) * gain
    return np.clip(wave, -1.0, 1.0).astype(np.float32)


def _synth_mechanical(sample_rate: int, freq: float, gain: float, decay_ms: float) -> np.ndarray:
    duration_sec = 0.045
    n = int(sample_rate * duration_sec)
    t = np.arange(n, dtype=np.float32) / float(sample_rate)

    # Crisp mechanical click: sharp transient + short resonant body
    rng = np.random.default_rng(seed=int(freq) + 7)
    click_n = min(n, int(sample_rate * 0.0025))
    click = np.zeros(n, dtype=np.float32)
    click[:click_n] = (
        rng.uniform(-1.0, 1.0, click_n).astype(np.float32)
        * np.exp(-np.arange(click_n, dtype=np.float32) / (sample_rate * 0.0007))
        * 0.65
    )

    body = (
        0.7 * np.sin(2.0 * np.pi * freq * t)
        + 0.3 * np.sin(2.0 * np.pi * (freq * 2.1) * t)
    )
    env = _envelope_attack_decay(n, sample_rate, attack_ms=0.3, decay_ms=decay_ms)

    wave = (click + body * env * 0.75) * gain
    return np.clip(wave, -1.0, 1.0).astype(np.float32)


def _synth_digital(sample_rate: int, freq: float, gain: float, decay_ms: float) -> np.ndarray:
    duration_sec = 0.06
    n = int(sample_rate * duration_sec)
    t = np.arange(n, dtype=np.float32) / float(sample_rate)

    tone = 0.85 * np.sin(2.0 * np.pi * freq * t) + 0.15 * np.sin(2.0 * np.pi * (freq * 2.0) * t)
    env = _envelope_attack_decay(n, sample_rate, attack_ms=0.5, decay_ms=decay_ms)
    wave = tone * env * gain
    return np.clip(wave, -1.0, 1.0).astype(np.float32)


def _synth_soft(sample_rate: int, freq: float, gain: float, decay_ms: float) -> np.ndarray:
    duration_sec = 0.085
    n = int(sample_rate * duration_sec)
    t = np.arange(n, dtype=np.float32) / float(sample_rate)

    tone = np.sin(2.0 * np.pi * freq * t)
    env = _envelope_attack_decay(n, sample_rate, attack_ms=3.0, decay_ms=decay_ms)
    wave = tone * env * gain
    return np.clip(wave, -1.0, 1.0).astype(np.float32)


def build_sound_bank(sample_rate: int = 44100) -> Dict[str, Dict[int, np.ndarray]]:
    """Pre-synthesize all sound styles with clear 3-level distinction."""
    return {
        "woodblock": {
            TICK_ACCENT: _synth_woodblock(sample_rate, freq=1480.0, gain=0.95, decay_ms=16.0),
            TICK_BEAT: _synth_woodblock(sample_rate, freq=1020.0, gain=0.78, decay_ms=14.0),
            TICK_SUB: _synth_woodblock(sample_rate, freq=680.0, gain=0.38, decay_ms=9.0),
        },
        "mechanical": {
            TICK_ACCENT: _synth_mechanical(sample_rate, freq=2100.0, gain=0.95, decay_ms=8.5),
            TICK_BEAT: _synth_mechanical(sample_rate, freq=1450.0, gain=0.78, decay_ms=7.5),
            TICK_SUB: _synth_mechanical(sample_rate, freq=900.0, gain=0.36, decay_ms=5.0),
        },
        "digital": {
            TICK_ACCENT: _synth_digital(sample_rate, freq=1600.0, gain=0.90, decay_ms=14.0),
            TICK_BEAT: _synth_digital(sample_rate, freq=1100.0, gain=0.72, decay_ms=12.0),
            TICK_SUB: _synth_digital(sample_rate, freq=740.0, gain=0.34, decay_ms=8.0),
        },
        "soft": {
            TICK_ACCENT: _synth_soft(sample_rate, freq=1046.5, gain=0.90, decay_ms=22.0),
            TICK_BEAT: _synth_soft(sample_rate, freq=784.0, gain=0.74, decay_ms=18.0),
            TICK_SUB: _synth_soft(sample_rate, freq=523.25, gain=0.36, decay_ms=12.0),
        },
    }


class MetronomeAudioEngine:
    """Real-time, sample-accurate metronome engine."""

    def __init__(
        self,
        sample_rate: int = 44100,
        blocksize: int = 512,
        on_tick: Optional[TickCallback] = None,
    ) -> None:
        self.sample_rate = sample_rate
        self.blocksize = blocksize
        self._on_tick = on_tick

        self._lock = threading.Lock()
        self._sound_bank = build_sound_bank(sample_rate)

        # Playback parameters
        self._bpm: int = 120
        self._subdivision: int = 1
        self._beats_per_measure: int = 4
        self._accent_first_beat: bool = True
        self._sound_style: str = "woodblock"
        self._volume: float = 0.8
        self._muted: bool = False
        self._output_device: Optional[int] = None

        # Runtime state (audio thread)
        self._running: bool = False
        self._stream: Optional["sd.OutputStream"] = None
        self._samples_until_next: float = 0.0
        self._beat_index: int = 0
        self._sub_index: int = 0
        self._current_gain: float = 0.8
        self._active_voices: List[List[object]] = []  # [[np.ndarray, int_offset], ...]

    @property
    def is_running(self) -> bool:
        return self._running

    def set_bpm(self, bpm: int) -> None:
        with self._lock:
            self._bpm = max(30, min(300, int(bpm)))

    def set_subdivision(self, subdivision: int) -> None:
        with self._lock:
            sub = int(subdivision)
            if sub in (1, 2, 3, 4) and sub != self._subdivision:
                self._subdivision = sub
                if self._sub_index >= sub:
                    self._sub_index = 0

    def set_beats_per_measure(self, beats: int) -> None:
        with self._lock:
            b = int(beats)
            if b in (2, 3, 4, 6):
                self._beats_per_measure = b
                if self._beat_index >= b:
                    self._beat_index = 0

    def set_accent_first_beat(self, enabled: bool) -> None:
        with self._lock:
            self._accent_first_beat = bool(enabled)

    def set_sound_style(self, style: str) -> None:
        with self._lock:
            if style in self._sound_bank:
                self._sound_style = style

    def set_volume(self, volume: float) -> None:
        with self._lock:
            self._volume = max(0.0, min(1.0, float(volume)))

    def set_muted(self, muted: bool) -> None:
        with self._lock:
            self._muted = bool(muted)

    def set_output_device(self, device_index: Optional[int]) -> None:
        was_running = self._running
        with self._lock:
            if self._output_device == device_index:
                return
            self._output_device = device_index
        if was_running:
            self.stop()
            self.start()

    def _effective_target_gain(self) -> float:
        return 0.0 if self._muted else self._volume

    def _step_samples(self) -> float:
        return (self.sample_rate * 60.0) / float(self._bpm * self._subdivision)

    def start(self) -> None:
        if self._running:
            return
        if sd is None:
            raise RuntimeError("sounddevice 未安装，无法启动音频引擎。请运行: pip install sounddevice")

        device = self._output_device
        target_sr = self._resolve_output_samplerate(device)
        with self._lock:
            if target_sr != self.sample_rate:
                self.sample_rate = target_sr
                self._sound_bank = build_sound_bank(self.sample_rate)
            self._samples_until_next = 0.0  # Trigger beat 1 immediately on start
            self._beat_index = 0
            self._sub_index = 0
            self._active_voices.clear()
            self._current_gain = self._effective_target_gain()
            self._running = True

        try:
            self._stream = sd.OutputStream(
                device=device,
                samplerate=self.sample_rate,
                blocksize=self.blocksize,
                channels=1,
                dtype="float32",
                callback=self._audio_callback,
            )
            self._stream.start()
        except Exception:
            with self._lock:
                self._running = False
            self._stream = None
            raise

    def _resolve_output_samplerate(self, device: Optional[int]) -> int:
        if sd is None:
            return self.sample_rate
        try:
            info = sd.query_devices(device, kind="output")
            sr = int(round(float(info.get("default_samplerate", 44100))))
            return sr if sr >= 8000 else 44100
        except Exception:
            return 44100

    def stop(self) -> None:
        if not self._running and self._stream is None:
            return
        with self._lock:
            self._running = False
            self._active_voices.clear()
        stream = self._stream
        self._stream = None
        if stream is not None:
            try:
                stream.stop()
                stream.close()
            except Exception:
                pass

    def render_block(self, frames: int) -> Tuple[np.ndarray, List[Tuple[int, int, int]]]:
        """Render one audio block of `frames` samples. Separated for testability."""
        buf = np.zeros(frames, dtype=np.float32)
        triggered_events: List[Tuple[int, int, int]] = []

        with self._lock:
            if not self._running:
                return buf, triggered_events

            target_gain = self._effective_target_gain()
            start_gain = self._current_gain
            style_bank = self._sound_bank[self._sound_style]

            cursor = 0
            while cursor < frames:
                # Trigger any tick scheduled at or before the current sample
                while self._samples_until_next <= 0.0:
                    if self._sub_index == 0:
                        if self._beat_index == 0 and self._accent_first_beat:
                            level = TICK_ACCENT
                        else:
                            level = TICK_BEAT
                    else:
                        level = TICK_SUB

                    wave = style_bank[level]
                    self._active_voices.append([wave, 0])
                    triggered_events.append((self._beat_index, self._sub_index, level))

                    self._sub_index += 1
                    if self._sub_index >= self._subdivision:
                        self._sub_index = 0
                        self._beat_index = (self._beat_index + 1) % self._beats_per_measure

                    self._samples_until_next += self._step_samples()

                remaining_in_block = frames - cursor
                next_tick_in = int(np.ceil(self._samples_until_next))
                chunk = min(remaining_in_block, max(1, next_tick_in))

                # Mix all active voices for [cursor : cursor + chunk]
                still_active: List[List[object]] = []
                for voice in self._active_voices:
                    wave_arr: np.ndarray = voice[0]  # type: ignore[assignment]
                    offset: int = voice[1]  # type: ignore[assignment]
                    avail = len(wave_arr) - offset
                    if avail <= 0:
                        continue
                    take = min(chunk, avail)
                    buf[cursor : cursor + take] += wave_arr[offset : offset + take]
                    new_offset = offset + take
                    if new_offset < len(wave_arr):
                        voice[1] = new_offset
                        still_active.append(voice)
                self._active_voices = still_active

                cursor += chunk
                self._samples_until_next -= float(chunk)

            # Smooth gain ramp across block to prevent zipper noise / clicks
            if abs(target_gain - start_gain) > 1e-5:
                gain_ramp = np.linspace(start_gain, target_gain, frames, dtype=np.float32)
                buf *= gain_ramp
                self._current_gain = target_gain
            else:
                buf *= target_gain
                self._current_gain = target_gain

        np.clip(buf, -1.0, 1.0, out=buf)
        return buf, triggered_events

    def _audio_callback(self, outdata, frames, time_info, status) -> None:  # noqa: ANN001
        buf, events = self.render_block(frames)
        outdata[:, 0] = buf
        if self._on_tick is not None and events:
            for beat_idx, sub_idx, level in events:
                try:
                    self._on_tick(beat_idx, sub_idx, level)
                except Exception:
                    pass


LevelCallback = Callable[[float], None]


def resample_linear(samples: np.ndarray, src_sr: int, dst_sr: int) -> np.ndarray:
    """Lightweight linear resampler for mismatched input/output device sample rates."""
    if src_sr == dst_sr or len(samples) == 0:
        return samples.astype(np.float32, copy=False)
    dst_len = max(1, int(round(len(samples) * float(dst_sr) / float(src_sr))))
    src_x = np.linspace(0.0, 1.0, len(samples), endpoint=False, dtype=np.float64)
    dst_x = np.linspace(0.0, 1.0, dst_len, endpoint=False, dtype=np.float64)
    return np.interp(dst_x, src_x, samples).astype(np.float32)


class MicMonitorEngine:
    """Real-time microphone capture -> speaker playback monitor.

    Uses independent InputStream and OutputStream bridged by a bounded queue so
    input and output devices can belong to different Host APIs or sample rates.
    """

    def __init__(
        self,
        blocksize: int = 512,
        on_level: Optional[LevelCallback] = None,
    ) -> None:
        self.blocksize = blocksize
        self._on_level = on_level

        self._lock = threading.Lock()
        self._input_device: Optional[int] = None
        self._output_device: Optional[int] = None
        self._in_sr: int = 44100
        self._out_sr: int = 44100

        self._volume: float = 0.8
        self._current_gain: float = 0.8
        self._running: bool = False

        self._in_stream: Optional["sd.InputStream"] = None
        self._out_stream: Optional["sd.OutputStream"] = None

        self._queue: Deque[np.ndarray] = deque()
        self._queued_samples: int = 0
        self._max_queued_samples: int = int(44100 * 0.15)  # ~150ms cap to bound latency

    @property
    def is_running(self) -> bool:
        return self._running

    def set_volume(self, volume: float) -> None:
        with self._lock:
            self._volume = max(0.0, min(1.0, float(volume)))

    def set_devices(
        self,
        input_device: Optional[int],
        output_device: Optional[int],
    ) -> None:
        was_running = self._running
        with self._lock:
            changed = (
                self._input_device != input_device
                or self._output_device != output_device
            )
            self._input_device = input_device
            self._output_device = output_device
        if was_running and changed:
            self.stop()
            self.start()

    @staticmethod
    def _query_samplerate(device: Optional[int], kind: str) -> int:
        if sd is None:
            return 44100
        try:
            info = sd.query_devices(device, kind=kind)
            sr = int(round(float(info.get("default_samplerate", 44100))))
            return sr if sr >= 8000 else 44100
        except Exception:
            return 44100

    def start(self) -> None:
        if self._running:
            return
        if sd is None:
            raise RuntimeError("sounddevice 未安装，无法启动麦克风监听。")

        in_dev = self._input_device
        out_dev = self._output_device
        in_sr = self._query_samplerate(in_dev, "input")
        out_sr = self._query_samplerate(out_dev, "output")

        with self._lock:
            self._in_sr = in_sr
            self._out_sr = out_sr
            self._queue.clear()
            self._queued_samples = 0
            self._max_queued_samples = max(self.blocksize * 4, int(out_sr * 0.15))
            self._current_gain = self._volume
            self._running = True

        try:
            self._in_stream = sd.InputStream(
                device=in_dev,
                samplerate=in_sr,
                blocksize=self.blocksize,
                channels=1,
                dtype="float32",
                callback=self._input_callback,
            )
            self._out_stream = sd.OutputStream(
                device=out_dev,
                samplerate=out_sr,
                blocksize=self.blocksize,
                channels=1,
                dtype="float32",
                callback=self._output_callback,
            )
            self._out_stream.start()
            self._in_stream.start()
        except Exception:
            self.stop()
            raise

    def stop(self) -> None:
        with self._lock:
            self._running = False
            self._queue.clear()
            self._queued_samples = 0

        for attr in ("_in_stream", "_out_stream"):
            stream = getattr(self, attr)
            setattr(self, attr, None)
            if stream is not None:
                try:
                    stream.stop()
                    stream.close()
                except Exception:
                    pass

        if self._on_level is not None:
            try:
                self._on_level(0.0)
            except Exception:
                pass

    def push_input_samples(self, mono_samples: np.ndarray) -> float:
        """Process one captured mono chunk into the playback queue and return RMS level."""
        arr = np.asarray(mono_samples, dtype=np.float32).reshape(-1)
        level = float(np.sqrt(np.mean(arr * arr))) if len(arr) > 0 else 0.0
        level = min(1.0, level * 2.5)  # Slight visual scaling for speech/instrument range

        with self._lock:
            if not self._running:
                return 0.0
            resampled = resample_linear(arr, self._in_sr, self._out_sr)
            self._queue.append(resampled)
            self._queued_samples += len(resampled)
            # Drop oldest chunks if latency grows beyond cap (handles clock drift)
            while self._queued_samples > self._max_queued_samples and len(self._queue) > 1:
                dropped = self._queue.popleft()
                self._queued_samples -= len(dropped)

        return level

    def pull_output_block(self, frames: int) -> np.ndarray:
        """Pull `frames` mono samples for playback with smooth gain."""
        out = np.zeros(frames, dtype=np.float32)
        with self._lock:
            if not self._running:
                return out

            filled = 0
            while filled < frames and self._queue:
                chunk = self._queue[0]
                need = frames - filled
                if len(chunk) <= need:
                    out[filled : filled + len(chunk)] = chunk
                    filled += len(chunk)
                    self._queue.popleft()
                    self._queued_samples -= len(chunk)
                else:
                    out[filled:frames] = chunk[:need]
                    self._queue[0] = chunk[need:]
                    self._queued_samples -= need
                    filled = frames

            target_gain = self._volume
            start_gain = self._current_gain
            if abs(target_gain - start_gain) > 1e-5:
                out *= np.linspace(start_gain, target_gain, frames, dtype=np.float32)
            else:
                out *= target_gain
            self._current_gain = target_gain

        np.clip(out, -1.0, 1.0, out=out)
        return out

    def _input_callback(self, indata, frames, time_info, status) -> None:  # noqa: ANN001
        level = self.push_input_samples(indata[:, 0])
        if self._on_level is not None:
            try:
                self._on_level(level)
            except Exception:
                pass

    def _output_callback(self, outdata, frames, time_info, status) -> None:  # noqa: ANN001
        outdata[:, 0] = self.pull_output_block(frames)
