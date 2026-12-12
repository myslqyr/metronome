"""Unit tests for config persistence and sample-accurate audio engine."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import numpy as np

from src.audio_devices import AudioDeviceInfo, resolve_device_index
from src.audio_engine import (
    TICK_ACCENT,
    TICK_BEAT,
    TICK_SUB,
    MetronomeAudioEngine,
    MicMonitorEngine,
    build_sound_bank,
    resample_linear,
)
from src.config import MetronomeConfig, load_config, save_config


class TestConfig(unittest.TestCase):
    def test_save_and_load_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            cfg = MetronomeConfig(
                bpm=144,
                subdivision=3,
                beats_per_measure=6,
                accent_first_beat=False,
                sound_style="mechanical",
                volume=0.65,
                muted=True,
                monitor_volume=0.55,
                default_input_device="USB Mic|Windows WASAPI",
                default_output_device="Headphones|Windows WASAPI",
                window_x=120,
                window_y=240,
            )
            self.assertTrue(save_config(cfg, path))
            loaded = load_config(path)
            self.assertEqual(loaded, cfg)

    def test_invalid_values_are_normalized(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            path.write_text(
                '{"bpm": 999, "subdivision": 7, "beats_per_measure": 5, "volume": -2.0, "sound_style": "unknown"}',
                encoding="utf-8",
            )
            loaded = load_config(path)
            self.assertEqual(loaded.bpm, 300)
            self.assertEqual(loaded.subdivision, 1)
            self.assertEqual(loaded.beats_per_measure, 4)
            self.assertEqual(loaded.volume, 0.0)
            self.assertEqual(loaded.sound_style, "woodblock")


class TestAudioEngine(unittest.TestCase):
    def test_sound_bank_levels_are_distinct(self) -> None:
        bank = build_sound_bank(44100)
        for style, levels in bank.items():
            rms_accent = float(np.sqrt(np.mean(levels[TICK_ACCENT] ** 2)))
            rms_beat = float(np.sqrt(np.mean(levels[TICK_BEAT] ** 2)))
            rms_sub = float(np.sqrt(np.mean(levels[TICK_SUB] ** 2)))
            self.assertGreater(rms_accent, rms_beat, f"{style}: accent should be louder than beat")
            self.assertGreater(rms_beat, rms_sub, f"{style}: beat should be louder than subdivision")

    def test_subdivision_tick_sequence_and_accent(self) -> None:
        engine = MetronomeAudioEngine(sample_rate=44100, blocksize=512)
        engine.set_bpm(120)
        engine.set_subdivision(4)  # 16th notes: 8 ticks per second
        engine.set_beats_per_measure(2)
        engine.set_accent_first_beat(True)
        engine._running = True  # Test offline rendering without opening hardware stream

        events = []
        # Render 1.05 seconds -> should cover full 2-beat measure (8 subdivisions) + start of next
        total_samples = int(44100 * 1.05)
        rendered = 0
        while rendered < total_samples:
            _, ev = engine.render_block(512)
            events.extend(ev)
            rendered += 512

        # Expect first 8 events to match beat/sub/level pattern exactly
        expected = [
            (0, 0, TICK_ACCENT),
            (0, 1, TICK_SUB),
            (0, 2, TICK_SUB),
            (0, 3, TICK_SUB),
            (1, 0, TICK_BEAT),
            (1, 1, TICK_SUB),
            (1, 2, TICK_SUB),
            (1, 3, TICK_SUB),
            (0, 0, TICK_ACCENT),
        ]
        self.assertEqual(events[: len(expected)], expected)

    def test_accent_disabled_distinguishes_beat_start_from_subdivisions(self) -> None:
        engine = MetronomeAudioEngine(sample_rate=44100, blocksize=512)
        engine.set_bpm(120)
        engine.set_subdivision(2)  # 8th notes: 4 ticks per second
        engine.set_beats_per_measure(4)
        engine.set_accent_first_beat(False)
        engine._running = True

        events = []
        for _ in range(90):  # ~1.04s
            _, ev = engine.render_block(512)
            events.extend(ev)

        expected = [
            (0, 0, TICK_BEAT),
            (0, 1, TICK_SUB),
            (1, 0, TICK_BEAT),
            (1, 1, TICK_SUB),
        ]
        self.assertEqual(events[:4], expected)

    def test_mute_produces_silence(self) -> None:
        engine = MetronomeAudioEngine(sample_rate=44100, blocksize=512)
        engine.set_volume(0.9)
        engine.set_muted(True)
        engine._current_gain = 0.0
        engine._running = True

        buf, events = engine.render_block(512)
        self.assertTrue(len(events) >= 1)
        self.assertEqual(float(np.max(np.abs(buf))), 0.0)


class TestAudioDevicesAndMicMonitor(unittest.TestCase):
    def test_resolve_device_index_exact_and_fallback(self) -> None:
        devices = [
            AudioDeviceInfo(2, "Mic A", "MME", 2, 0, 44100.0),
            AudioDeviceInfo(5, "Mic A", "Windows WASAPI", 2, 0, 48000.0),
        ]
        self.assertIsNone(resolve_device_index(None, devices))
        self.assertEqual(resolve_device_index("Mic A|Windows WASAPI", devices), 5)
        self.assertEqual(resolve_device_index("Mic A|ALSA", devices), 2)
        self.assertIsNone(resolve_device_index("Missing Mic|MME", devices))

    def test_mic_monitor_loopback_and_resampling(self) -> None:
        mon = MicMonitorEngine(blocksize=256)
        mon._in_sr = 16000
        mon._out_sr = 48000
        mon.set_volume(0.5)
        mon._current_gain = 0.5
        mon._running = True

        src = np.full(160, 0.4, dtype=np.float32)
        level = mon.push_input_samples(src)
        self.assertGreater(level, 0.5)

        # 160 samples at 16kHz -> 480 samples at 48kHz
        out = mon.pull_output_block(480)
        self.assertEqual(len(out), 480)
        self.assertAlmostEqual(float(np.mean(out)), 0.2, places=3)

    def test_resample_linear_length(self) -> None:
        x = np.linspace(0.0, 1.0, 100, dtype=np.float32)
        y = resample_linear(x, 44100, 48000)
        self.assertEqual(len(y), int(round(100 * 48000 / 44100)))


if __name__ == "__main__":
    unittest.main()
