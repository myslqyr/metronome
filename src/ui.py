"""PySide6 desktop UI for the cross-platform metronome."""

from __future__ import annotations

import time
from typing import List, Optional

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QCloseEvent, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from .audio_devices import AudioDeviceInfo, list_audio_devices, resolve_device_index
from .audio_engine import (
    SOUND_STYLE_LABELS,
    TICK_ACCENT,
    TICK_BEAT,
    TICK_SUB,
    MetronomeAudioEngine,
    MicMonitorEngine,
)
from .config import MAX_BPM, MIN_BPM, MetronomeConfig, load_config, save_config

SUBDIVISION_OPTIONS = [
    (1, "♩", "四分", "1 音/拍"),
    (2, "♫", "八分", "2 音/拍"),
    (3, "3", "三连音", "3 音/拍"),
    (4, "♬", "十六分", "4 音/拍"),
]

TIME_SIGNATURES = [
    (2, "2/4"),
    (3, "3/4"),
    (4, "4/4"),
    (6, "6/8"),
]


def bpm_tempo_name(bpm: int) -> str:
    if bpm < 45:
        return "Grave · 庄板"
    if bpm < 60:
        return "Largo · 广板"
    if bpm < 72:
        return "Adagio · 柔板"
    if bpm < 92:
        return "Andante · 行板"
    if bpm < 112:
        return "Moderato · 中板"
    if bpm < 136:
        return "Allegro · 快板"
    if bpm < 168:
        return "Vivace · 活泼"
    if bpm < 200:
        return "Presto · 急板"
    return "Prestissimo · 最急板"


DARK_STYLESHEET = """
QMainWindow {
    background-color: #0F131A;
}
QWidget {
    color: #E5E9F0;
    font-family: "Microsoft YaHei UI", "PingFang SC", "Noto Sans CJK SC", "Segoe UI", sans-serif;
}
QFrame#Card {
    background-color: #181E29;
    border: 1px solid #263042;
    border-radius: 14px;
}
QLabel#AppTitle {
    font-size: 16px;
    font-weight: 700;
    color: #F8FAFC;
    letter-spacing: 0.5px;
}
QLabel#SectionLabel {
    font-size: 12px;
    font-weight: 600;
    color: #8A96AC;
}
QLabel#TempoLabel {
    font-size: 13px;
    color: #7DD3FC;
    font-weight: 500;
}
QSpinBox#BpmSpin {
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 8px;
    font-size: 52px;
    font-weight: 800;
    color: #F8FAFC;
    padding: 0px 8px;
}
QSpinBox#BpmSpin:focus {
    background-color: #111620;
    border: 1px solid #38BDF8;
}
QSlider::groove:horizontal {
    height: 6px;
    background: #273244;
    border-radius: 3px;
}
QSlider::sub-page:horizontal {
    background: #38BDF8;
    border-radius: 3px;
}
QSlider::handle:horizontal {
    background: #F8FAFC;
    border: 2px solid #38BDF8;
    width: 18px;
    height: 18px;
    margin: -7px 0;
    border-radius: 10px;
}
QSlider::handle:horizontal:hover {
    background: #E0F2FE;
}
QPushButton#StepBtn {
    background-color: #212A3A;
    border: 1px solid #2F3C52;
    border-radius: 8px;
    padding: 7px 12px;
    font-size: 13px;
    font-weight: 600;
    color: #E2E8F0;
}
QPushButton#StepBtn:hover {
    background-color: #2A364B;
    border-color: #38BDF8;
}
QPushButton#StepBtn:pressed {
    background-color: #1A2230;
}
QPushButton#TapBtn {
    background-color: #1E293B;
    border: 1px solid #38BDF8;
    border-radius: 8px;
    padding: 7px 18px;
    font-size: 13px;
    font-weight: 700;
    color: #7DD3FC;
}
QPushButton#TapBtn:hover {
    background-color: #24354D;
}
QPushButton#TapBtn:pressed {
    background-color: #38BDF8;
    color: #0F131A;
}
QPushButton#SubBtn {
    background-color: #131822;
    border: 1px solid #283347;
    border-radius: 10px;
    padding: 10px 6px;
    font-size: 13px;
    color: #CBD5E1;
}
QPushButton#SubBtn:hover {
    border-color: #475A78;
    background-color: #1D2534;
}
QPushButton#SubBtn:checked {
    background-color: #173046;
    border: 2px solid #38BDF8;
    color: #F8FAFC;
    font-weight: 700;
}
QPushButton#PlayBtn {
    background-color: #10B981;
    border: none;
    border-radius: 12px;
    padding: 14px 20px;
    font-size: 16px;
    font-weight: 700;
    color: #06281E;
}
QPushButton#PlayBtn:hover {
    background-color: #34D399;
}
QPushButton#PlayBtn[running="true"] {
    background-color: #EF4444;
    color: #FFFFFF;
}
QPushButton#PlayBtn[running="true"]:hover {
    background-color: #F87171;
}
QPushButton#MuteBtn {
    background-color: #212A3A;
    border: 1px solid #2F3C52;
    border-radius: 8px;
    padding: 6px 10px;
    font-size: 14px;
    min-width: 38px;
}
QPushButton#MuteBtn:hover {
    border-color: #38BDF8;
}
QPushButton#SmallActionBtn {
    background-color: #212A3A;
    border: 1px solid #2F3C52;
    border-radius: 7px;
    padding: 4px 10px;
    font-size: 12px;
    font-weight: 600;
    color: #CBD5E1;
}
QPushButton#SmallActionBtn:hover {
    background-color: #2A364B;
    border-color: #38BDF8;
    color: #F8FAFC;
}
QPushButton#DefaultDevBtn {
    background-color: #1B2B40;
    border: 1px solid #38BDF8;
    border-radius: 7px;
    padding: 4px 10px;
    font-size: 12px;
    font-weight: 600;
    color: #7DD3FC;
}
QPushButton#DefaultDevBtn:hover {
    background-color: #243B57;
    color: #E0F2FE;
}
QPushButton#MonitorBtn {
    background-color: #212A3A;
    border: 1px solid #334155;
    border-radius: 9px;
    padding: 7px 14px;
    font-size: 13px;
    font-weight: 700;
    color: #E2E8F0;
}
QPushButton#MonitorBtn:hover {
    border-color: #38BDF8;
    background-color: #293548;
}
QPushButton#MonitorBtn[monitoring="true"] {
    background-color: #0EA5E9;
    border: 1px solid #7DD3FC;
    color: #082F49;
}
QPushButton#MonitorBtn[monitoring="true"]:hover {
    background-color: #38BDF8;
}
QProgressBar#MicMeter {
    background-color: #131822;
    border: 1px solid #263042;
    border-radius: 4px;
    height: 8px;
}
QProgressBar#MicMeter::chunk {
    background-color: #10B981;
    border-radius: 3px;
}
QComboBox {
    background-color: #131822;
    border: 1px solid #2D3A50;
    border-radius: 8px;
    padding: 5px 10px;
    font-size: 13px;
    color: #E5E9F0;
}
QComboBox:hover {
    border-color: #38BDF8;
}
QComboBox::drop-down {
    border: none;
    width: 22px;
}
QComboBox QAbstractItemView {
    background-color: #181E29;
    border: 1px solid #2D3A50;
    selection-background-color: #1E3A5F;
    color: #E5E9F0;
}
QCheckBox {
    spacing: 6px;
    font-size: 13px;
    color: #CBD5E1;
}
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid #475569;
    background-color: #131822;
}
QCheckBox::indicator:checked {
    background-color: #F59E0B;
    border-color: #F59E0B;
}
"""


class MetronomeWindow(QMainWindow):
    tick_received = Signal(int, int, int)  # beat_index, sub_index, level
    mic_level_received = Signal(float)     # 0.0 .. 1.0

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("节拍器 · Metronome")
        self.setFixedWidth(520)
        self.setStyleSheet(DARK_STYLESHEET)

        self._config: MetronomeConfig = load_config()
        self._tap_timestamps: List[float] = []
        self._beat_dots: List[QLabel] = []
        self._sub_dots: List[QLabel] = []
        self._input_devices: List[AudioDeviceInfo] = []
        self._output_devices: List[AudioDeviceInfo] = []
        self._selected_input_key: Optional[str] = self._config.default_input_device
        self._selected_output_key: Optional[str] = self._config.default_output_device

        # Debounced config saver so slider dragging won't spam disk I/O
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(350)
        self._save_timer.timeout.connect(self._flush_config)

        # Status toast clear timer
        self._status_timer = QTimer(self)
        self._status_timer.setSingleShot(True)
        self._status_timer.setInterval(2500)
        self._status_timer.timeout.connect(lambda: self.device_status_label.setText(""))

        # Visual pulse decay timer
        self._flash_timer = QTimer(self)
        self._flash_timer.setSingleShot(True)
        self._flash_timer.setInterval(120)
        self._flash_timer.timeout.connect(self._dim_indicators)

        # Audio engines
        self._engine = MetronomeAudioEngine(
            on_tick=lambda b, s, lvl: self.tick_received.emit(b, s, lvl)
        )
        self.tick_received.connect(self._on_tick_ui)

        self._mic_monitor = MicMonitorEngine(
            on_level=lambda lvl: self.mic_level_received.emit(lvl)
        )
        self.mic_level_received.connect(self._on_mic_level_ui)

        self._build_ui()
        self._populate_audio_devices(refresh=False, select_defaults=True)
        self._apply_config_to_ui_and_engine()
        self._setup_shortcuts()
        self._restore_window_position()

    # ------------------------------------------------------------------
    # UI Construction
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(14)

        # 1. Header row: Title + Time Signature + Accent toggle
        header = QHBoxLayout()
        title = QLabel("节拍器")
        title.setObjectName("AppTitle")
        header.addWidget(title)
        header.addStretch()

        ts_label = QLabel("拍号")
        ts_label.setObjectName("SectionLabel")
        header.addWidget(ts_label)

        self.time_sig_combo = QComboBox()
        for beats, text in TIME_SIGNATURES:
            self.time_sig_combo.addItem(text, beats)
        self.time_sig_combo.currentIndexChanged.connect(self._on_time_sig_changed)
        header.addWidget(self.time_sig_combo)

        self.accent_checkbox = QCheckBox("首拍重音")
        self.accent_checkbox.setToolTip("开启后每小节第 1 拍进一步强调；关闭后每拍第 1 音一致")
        self.accent_checkbox.toggled.connect(self._on_accent_toggled)
        header.addWidget(self.accent_checkbox)

        root.addLayout(header)

        # 2. Beat & Subdivision Visual Indicator Card
        indicator_card = QFrame()
        indicator_card.setObjectName("Card")
        ind_layout = QVBoxLayout(indicator_card)
        ind_layout.setContentsMargins(16, 14, 16, 14)
        ind_layout.setSpacing(10)

        self.beat_dots_layout = QHBoxLayout()
        self.beat_dots_layout.setSpacing(16)
        self.beat_dots_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ind_layout.addLayout(self.beat_dots_layout)

        self.sub_dots_layout = QHBoxLayout()
        self.sub_dots_layout.setSpacing(10)
        self.sub_dots_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ind_layout.addLayout(self.sub_dots_layout)

        root.addWidget(indicator_card)

        # 3. BPM Card
        bpm_card = QFrame()
        bpm_card.setObjectName("Card")
        bpm_layout = QVBoxLayout(bpm_card)
        bpm_layout.setContentsMargins(18, 14, 18, 16)
        bpm_layout.setSpacing(10)

        bpm_top = QHBoxLayout()
        bpm_title = QLabel("速度 (BPM)")
        bpm_title.setObjectName("SectionLabel")
        self.tempo_label = QLabel(bpm_tempo_name(self._config.bpm))
        self.tempo_label.setObjectName("TempoLabel")
        bpm_top.addWidget(bpm_title)
        bpm_top.addStretch()
        bpm_top.addWidget(self.tempo_label)
        bpm_layout.addLayout(bpm_top)

        self.bpm_spin = QSpinBox()
        self.bpm_spin.setObjectName("BpmSpin")
        self.bpm_spin.setRange(MIN_BPM, MAX_BPM)
        self.bpm_spin.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.bpm_spin.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        self.bpm_spin.valueChanged.connect(self._on_bpm_changed)
        bpm_layout.addWidget(self.bpm_spin)

        self.bpm_slider = QSlider(Qt.Orientation.Horizontal)
        self.bpm_slider.setRange(MIN_BPM, MAX_BPM)
        self.bpm_slider.valueChanged.connect(self._on_bpm_changed)
        bpm_layout.addWidget(self.bpm_slider)

        step_row = QHBoxLayout()
        step_row.setSpacing(8)
        for delta, label in [(-5, "-5"), (-1, "-1")]:
            btn = QPushButton(label)
            btn.setObjectName("StepBtn")
            btn.clicked.connect(lambda _=False, d=delta: self._nudge_bpm(d))
            step_row.addWidget(btn)

        self.tap_btn = QPushButton("Tap 测速")
        self.tap_btn.setObjectName("TapBtn")
        self.tap_btn.setToolTip("按节奏连续点击（或按 T 键）自动测速")
        self.tap_btn.clicked.connect(self._on_tap_tempo)
        step_row.addWidget(self.tap_btn, 1)

        for delta, label in [(1, "+1"), (5, "+5")]:
            btn = QPushButton(label)
            btn.setObjectName("StepBtn")
            btn.clicked.connect(lambda _=False, d=delta: self._nudge_bpm(d))
            step_row.addWidget(btn)

        bpm_layout.addLayout(step_row)
        root.addWidget(bpm_card)

        # 4. Subdivision & Sound Style Card
        rhythm_card = QFrame()
        rhythm_card.setObjectName("Card")
        rhythm_layout = QVBoxLayout(rhythm_card)
        rhythm_layout.setContentsMargins(18, 14, 18, 16)
        rhythm_layout.setSpacing(12)

        sub_header = QHBoxLayout()
        sub_label = QLabel("节奏细分（每拍首音自动强调）")
        sub_label.setObjectName("SectionLabel")
        sub_header.addWidget(sub_label)
        sub_header.addStretch()
        rhythm_layout.addLayout(sub_header)

        self.sub_group = QButtonGroup(self)
        self.sub_group.setExclusive(True)
        sub_row = QHBoxLayout()
        sub_row.setSpacing(8)
        for sub_val, symbol, name, hint in SUBDIVISION_OPTIONS:
            btn = QPushButton(f"{symbol}\n{name}\n{hint}")
            btn.setObjectName("SubBtn")
            btn.setCheckable(True)
            btn.setMinimumHeight(70)
            self.sub_group.addButton(btn, sub_val)
            sub_row.addWidget(btn)
        self.sub_group.idClicked.connect(self._on_subdivision_changed)
        rhythm_layout.addLayout(sub_row)

        style_row = QHBoxLayout()
        style_label = QLabel("音色风格")
        style_label.setObjectName("SectionLabel")
        style_row.addWidget(style_label)
        style_row.addStretch()

        self.sound_combo = QComboBox()
        self.sound_combo.setMinimumWidth(200)
        for key, display in SOUND_STYLE_LABELS.items():
            self.sound_combo.addItem(display, key)
        self.sound_combo.currentIndexChanged.connect(self._on_sound_style_changed)
        style_row.addWidget(self.sound_combo)
        rhythm_layout.addLayout(style_row)

        root.addWidget(rhythm_card)

        # 5. Transport & Volume Card
        control_card = QFrame()
        control_card.setObjectName("Card")
        ctrl_layout = QVBoxLayout(control_card)
        ctrl_layout.setContentsMargins(18, 14, 18, 16)
        ctrl_layout.setSpacing(12)

        vol_row = QHBoxLayout()
        vol_row.setSpacing(10)

        self.mute_btn = QPushButton("🔊")
        self.mute_btn.setObjectName("MuteBtn")
        self.mute_btn.setToolTip("静音 / 取消静音 (M)")
        self.mute_btn.clicked.connect(self._toggle_mute)
        vol_row.addWidget(self.mute_btn)

        self.volume_slider = QSlider(Qt.Orientation.Horizontal)
        self.volume_slider.setRange(0, 100)
        self.volume_slider.valueChanged.connect(self._on_volume_changed)
        vol_row.addWidget(self.volume_slider, 1)

        self.volume_label = QLabel("80%")
        self.volume_label.setMinimumWidth(40)
        self.volume_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        vol_row.addWidget(self.volume_label)

        ctrl_layout.addLayout(vol_row)

        self.play_btn = QPushButton("▶  开始")
        self.play_btn.setObjectName("PlayBtn")
        self.play_btn.setProperty("running", False)
        self.play_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.play_btn.clicked.connect(self._toggle_playback)
        ctrl_layout.addWidget(self.play_btn)

        shortcut_hint = QLabel("快捷键：Space 开始/停止  ·  ↑/↓ 调速  ·  T 测速  ·  M 静音")
        shortcut_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        shortcut_hint.setStyleSheet("font-size: 11px; color: #64748B;")
        ctrl_layout.addWidget(shortcut_hint)

        root.addWidget(control_card)

        # 6. Audio Devices & Microphone Monitor Card
        audio_card = QFrame()
        audio_card.setObjectName("Card")
        audio_layout = QVBoxLayout(audio_card)
        audio_layout.setContentsMargins(18, 14, 18, 14)
        audio_layout.setSpacing(10)

        audio_header = QHBoxLayout()
        audio_title = QLabel("音频设备与麦克风监听")
        audio_title.setObjectName("SectionLabel")
        audio_header.addWidget(audio_title)

        self.device_status_label = QLabel("")
        self.device_status_label.setStyleSheet("font-size: 11px; color: #34D399;")
        audio_header.addWidget(self.device_status_label)
        audio_header.addStretch()

        self.refresh_dev_btn = QPushButton("刷新设备")
        self.refresh_dev_btn.setObjectName("SmallActionBtn")
        self.refresh_dev_btn.setToolTip("重新检测电脑连接的麦克风与扬声器")
        self.refresh_dev_btn.clicked.connect(self._on_refresh_devices)
        audio_header.addWidget(self.refresh_dev_btn)

        self.set_default_dev_btn = QPushButton("设为默认设备")
        self.set_default_dev_btn.setObjectName("DefaultDevBtn")
        self.set_default_dev_btn.setToolTip("将当前选择的输入与输出设备保存为启动默认设备")
        self.set_default_dev_btn.clicked.connect(self._on_set_default_devices)
        audio_header.addWidget(self.set_default_dev_btn)
        audio_layout.addLayout(audio_header)

        in_row = QHBoxLayout()
        in_row.setSpacing(10)
        in_lbl = QLabel("输入设备")
        in_lbl.setObjectName("SectionLabel")
        in_lbl.setFixedWidth(56)
        in_row.addWidget(in_lbl)
        self.input_device_combo = QComboBox()
        self.input_device_combo.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )
        self.input_device_combo.currentIndexChanged.connect(self._on_input_device_changed)
        in_row.addWidget(self.input_device_combo, 1)
        audio_layout.addLayout(in_row)

        out_row = QHBoxLayout()
        out_row.setSpacing(10)
        out_lbl = QLabel("输出设备")
        out_lbl.setObjectName("SectionLabel")
        out_lbl.setFixedWidth(56)
        out_row.addWidget(out_lbl)
        self.output_device_combo = QComboBox()
        self.output_device_combo.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )
        self.output_device_combo.currentIndexChanged.connect(self._on_output_device_changed)
        out_row.addWidget(self.output_device_combo, 1)
        audio_layout.addLayout(out_row)

        mon_row = QHBoxLayout()
        mon_row.setSpacing(10)

        self.monitor_btn = QPushButton("🎤 开启监听")
        self.monitor_btn.setObjectName("MonitorBtn")
        self.monitor_btn.setProperty("monitoring", False)
        self.monitor_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.monitor_btn.setToolTip("实时接收麦克风声音并通过输出设备播放（建议佩戴耳机避免啸叫）")
        self.monitor_btn.clicked.connect(self._toggle_mic_monitor)
        mon_row.addWidget(self.monitor_btn)

        mon_vol_lbl = QLabel("监听音量")
        mon_vol_lbl.setObjectName("SectionLabel")
        mon_row.addWidget(mon_vol_lbl)

        self.monitor_volume_slider = QSlider(Qt.Orientation.Horizontal)
        self.monitor_volume_slider.setRange(0, 100)
        self.monitor_volume_slider.valueChanged.connect(self._on_monitor_volume_changed)
        mon_row.addWidget(self.monitor_volume_slider, 1)

        self.monitor_volume_label = QLabel("80%")
        self.monitor_volume_label.setMinimumWidth(36)
        self.monitor_volume_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        mon_row.addWidget(self.monitor_volume_label)
        audio_layout.addLayout(mon_row)

        self.mic_meter = QProgressBar()
        self.mic_meter.setObjectName("MicMeter")
        self.mic_meter.setRange(0, 100)
        self.mic_meter.setValue(0)
        self.mic_meter.setTextVisible(False)
        audio_layout.addWidget(self.mic_meter)

        root.addWidget(audio_card)

    def _setup_shortcuts(self) -> None:
        QShortcut(QKeySequence(Qt.Key.Key_Space), self, self._toggle_playback)
        QShortcut(QKeySequence(Qt.Key.Key_Up), self, lambda: self._nudge_bpm(1))
        QShortcut(QKeySequence(Qt.Key.Key_Down), self, lambda: self._nudge_bpm(-1))
        QShortcut(QKeySequence("Shift+Up"), self, lambda: self._nudge_bpm(5))
        QShortcut(QKeySequence("Shift+Down"), self, lambda: self._nudge_bpm(-5))
        QShortcut(QKeySequence("M"), self, self._toggle_mute)
        QShortcut(QKeySequence("T"), self, self._on_tap_tempo)

    # ------------------------------------------------------------------
    # Indicators
    # ------------------------------------------------------------------
    def _rebuild_beat_dots(self) -> None:
        while self.beat_dots_layout.count():
            item = self.beat_dots_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._beat_dots.clear()

        for i in range(self._config.beats_per_measure):
            dot = QLabel(str(i + 1))
            dot.setFixedSize(36, 36)
            dot.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._set_beat_dot_style(dot, active=False, is_accent=(i == 0))
            self.beat_dots_layout.addWidget(dot)
            self._beat_dots.append(dot)

    def _rebuild_sub_dots(self) -> None:
        while self.sub_dots_layout.count():
            item = self.sub_dots_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._sub_dots.clear()

        sub = self._config.subdivision
        for i in range(sub):
            dot = QLabel()
            size = 12 if i == 0 else 8
            dot.setFixedSize(size, size)
            self._set_sub_dot_style(dot, active=False, is_first=(i == 0))
            self.sub_dots_layout.addWidget(dot)
            self._sub_dots.append(dot)

    @staticmethod
    def _set_beat_dot_style(dot: QLabel, active: bool, is_accent: bool) -> None:
        if active:
            if is_accent:
                dot.setStyleSheet(
                    "background-color: #F59E0B; color: #0F131A; border: 2px solid #FDE68A;"
                    "border-radius: 18px; font-weight: 800; font-size: 14px;"
                )
            else:
                dot.setStyleSheet(
                    "background-color: #38BDF8; color: #0F131A; border: 2px solid #BAE6FD;"
                    "border-radius: 18px; font-weight: 800; font-size: 14px;"
                )
        else:
            dot.setStyleSheet(
                "background-color: #131822; color: #64748B; border: 2px solid #2A3548;"
                "border-radius: 18px; font-weight: 600; font-size: 13px;"
            )

    @staticmethod
    def _set_sub_dot_style(dot: QLabel, active: bool, is_first: bool) -> None:
        radius = dot.width() // 2
        if active:
            color = "#38BDF8" if is_first else "#94A3B8"
            dot.setStyleSheet(f"background-color: {color}; border-radius: {radius}px;")
        else:
            dot.setStyleSheet(f"background-color: #253042; border-radius: {radius}px;")

    def _dim_indicators(self) -> None:
        for i, dot in enumerate(self._beat_dots):
            self._set_beat_dot_style(dot, active=False, is_accent=(i == 0))
        for i, dot in enumerate(self._sub_dots):
            self._set_sub_dot_style(dot, active=False, is_first=(i == 0))

    def _on_tick_ui(self, beat_idx: int, sub_idx: int, level: int) -> None:
        for i, dot in enumerate(self._beat_dots):
            is_current = i == beat_idx
            is_accent = level == TICK_ACCENT and is_current
            # Highlight beat dot brightly on beat start, keep subtle highlight on subdivisions
            if is_current and sub_idx == 0:
                self._set_beat_dot_style(dot, active=True, is_accent=is_accent)
            elif is_current:
                dot.setStyleSheet(
                    "background-color: #1B2B40; color: #93C5FD; border: 2px solid #38BDF8;"
                    "border-radius: 18px; font-weight: 700; font-size: 13px;"
                )
            else:
                self._set_beat_dot_style(dot, active=False, is_accent=(i == 0))

        for i, dot in enumerate(self._sub_dots):
            self._set_sub_dot_style(dot, active=(i == sub_idx), is_first=(i == 0))

        # Keep flash duration shorter than the subdivision interval
        step_ms = int(60000 / max(1, self._config.bpm * self._config.subdivision))
        self._flash_timer.start(max(45, min(140, int(step_ms * 0.6))))

    # ------------------------------------------------------------------
    # State Sync & Handlers
    # ------------------------------------------------------------------
    def _apply_config_to_ui_and_engine(self) -> None:
        cfg = self._config

        # Block signals while initializing UI controls
        for w in (
            self.bpm_spin,
            self.bpm_slider,
            self.time_sig_combo,
            self.accent_checkbox,
            self.sound_combo,
            self.volume_slider,
            self.monitor_volume_slider,
        ):
            w.blockSignals(True)

        self.bpm_spin.setValue(cfg.bpm)
        self.bpm_slider.setValue(cfg.bpm)
        self.tempo_label.setText(bpm_tempo_name(cfg.bpm))

        ts_idx = self.time_sig_combo.findData(cfg.beats_per_measure)
        self.time_sig_combo.setCurrentIndex(ts_idx if ts_idx >= 0 else 2)
        self.accent_checkbox.setChecked(cfg.accent_first_beat)

        sub_btn = self.sub_group.button(cfg.subdivision)
        if sub_btn is not None:
            sub_btn.setChecked(True)

        style_idx = self.sound_combo.findData(cfg.sound_style)
        self.sound_combo.setCurrentIndex(style_idx if style_idx >= 0 else 0)

        vol_pct = int(round(cfg.volume * 100))
        self.volume_slider.setValue(vol_pct)
        self._update_volume_ui()

        mon_pct = int(round(cfg.monitor_volume * 100))
        self.monitor_volume_slider.setValue(mon_pct)
        self.monitor_volume_label.setText(f"{mon_pct}%")

        for w in (
            self.bpm_spin,
            self.bpm_slider,
            self.time_sig_combo,
            self.accent_checkbox,
            self.sound_combo,
            self.volume_slider,
            self.monitor_volume_slider,
        ):
            w.blockSignals(False)

        self._rebuild_beat_dots()
        self._rebuild_sub_dots()

        # Sync to audio engines
        self._engine.set_bpm(cfg.bpm)
        self._engine.set_subdivision(cfg.subdivision)
        self._engine.set_beats_per_measure(cfg.beats_per_measure)
        self._engine.set_accent_first_beat(cfg.accent_first_beat)
        self._engine.set_sound_style(cfg.sound_style)
        self._engine.set_volume(cfg.volume)
        self._engine.set_muted(cfg.muted)
        self._mic_monitor.set_volume(cfg.monitor_volume)
        self._sync_selected_devices_to_engines()

    def _schedule_save(self) -> None:
        self._save_timer.start()

    def _flush_config(self) -> None:
        pos = self.pos()
        self._config.window_x = pos.x()
        self._config.window_y = pos.y()
        save_config(self._config)

    def _restore_window_position(self) -> None:
        if self._config.window_x is None or self._config.window_y is None:
            return
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        geom = screen.availableGeometry()
        x, y = self._config.window_x, self._config.window_y
        if geom.left() - 100 <= x <= geom.right() - 100 and geom.top() <= y <= geom.bottom() - 80:
            self.move(x, y)

    def _on_bpm_changed(self, value: int) -> None:
        bpm = max(MIN_BPM, min(MAX_BPM, int(value)))
        self._config.bpm = bpm
        if self.bpm_spin.value() != bpm:
            self.bpm_spin.blockSignals(True)
            self.bpm_spin.setValue(bpm)
            self.bpm_spin.blockSignals(False)
        if self.bpm_slider.value() != bpm:
            self.bpm_slider.blockSignals(True)
            self.bpm_slider.setValue(bpm)
            self.bpm_slider.blockSignals(False)
        self.tempo_label.setText(bpm_tempo_name(bpm))
        self._engine.set_bpm(bpm)
        self._schedule_save()

    def _nudge_bpm(self, delta: int) -> None:
        self._on_bpm_changed(self._config.bpm + delta)

    def _on_tap_tempo(self) -> None:
        now = time.monotonic()
        if self._tap_timestamps and (now - self._tap_timestamps[-1]) > 2.0:
            self._tap_timestamps.clear()
        self._tap_timestamps.append(now)
        if len(self._tap_timestamps) > 6:
            self._tap_timestamps = self._tap_timestamps[-6:]
        if len(self._tap_timestamps) >= 2:
            intervals = [
                self._tap_timestamps[i] - self._tap_timestamps[i - 1]
                for i in range(1, len(self._tap_timestamps))
            ]
            avg = sum(intervals) / len(intervals)
            if avg > 0:
                bpm = int(round(60.0 / avg))
                self._on_bpm_changed(bpm)

    def _on_time_sig_changed(self, _index: int) -> None:
        beats = self.time_sig_combo.currentData()
        if beats is None:
            return
        self._config.beats_per_measure = int(beats)
        self._engine.set_beats_per_measure(self._config.beats_per_measure)
        self._rebuild_beat_dots()
        self._schedule_save()

    def _on_accent_toggled(self, checked: bool) -> None:
        self._config.accent_first_beat = checked
        self._engine.set_accent_first_beat(checked)
        self._schedule_save()

    def _on_subdivision_changed(self, sub_val: int) -> None:
        self._config.subdivision = int(sub_val)
        self._engine.set_subdivision(self._config.subdivision)
        self._rebuild_sub_dots()
        self._schedule_save()

    def _on_sound_style_changed(self, _index: int) -> None:
        style = self.sound_combo.currentData()
        if style:
            self._config.sound_style = str(style)
            self._engine.set_sound_style(self._config.sound_style)
            self._schedule_save()

    def _on_volume_changed(self, value: int) -> None:
        self._config.volume = max(0.0, min(1.0, value / 100.0))
        if value > 0 and self._config.muted:
            self._config.muted = False
            self._engine.set_muted(False)
        self._engine.set_volume(self._config.volume)
        self._update_volume_ui()
        self._schedule_save()

    def _toggle_mute(self) -> None:
        self._config.muted = not self._config.muted
        self._engine.set_muted(self._config.muted)
        self._update_volume_ui()
        self._schedule_save()

    def _update_volume_ui(self) -> None:
        pct = int(round(self._config.volume * 100))
        if self._config.muted or pct == 0:
            self.mute_btn.setText("🔇")
            self.volume_label.setText("静音")
        else:
            self.mute_btn.setText("🔉" if pct < 50 else "🔊")
            self.volume_label.setText(f"{pct}%")

    def _toggle_playback(self) -> None:
        if self._engine.is_running:
            self._engine.stop()
            self._flash_timer.stop()
            self._dim_indicators()
            self._update_play_button(False)
        else:
            try:
                self._engine.start()
                self._update_play_button(True)
            except Exception as exc:
                QMessageBox.critical(
                    self,
                    "音频启动失败",
                    f"无法打开音频输出设备：\n{exc}\n\n请检查系统音频设备是否可用。",
                )

    def _update_play_button(self, running: bool) -> None:
        self.play_btn.setProperty("running", running)
        self.play_btn.setText("■  停止" if running else "▶  开始")
        self.play_btn.style().unpolish(self.play_btn)
        self.play_btn.style().polish(self.play_btn)

    # ------------------------------------------------------------------
    # Audio Devices & Microphone Monitoring
    # ------------------------------------------------------------------
    def _populate_audio_devices(self, refresh: bool, select_defaults: bool = False) -> None:
        self._input_devices, self._output_devices = list_audio_devices(refresh=refresh)

        target_in = self._config.default_input_device if select_defaults else self._selected_input_key
        target_out = self._config.default_output_device if select_defaults else self._selected_output_key

        self.input_device_combo.blockSignals(True)
        self.input_device_combo.clear()
        self.input_device_combo.addItem("系统默认输入设备", None)
        for dev in self._input_devices:
            self.input_device_combo.addItem(dev.display_name, dev.key)
        in_idx = self._find_combo_device_index(self.input_device_combo, target_in)
        self.input_device_combo.setCurrentIndex(in_idx)
        self._selected_input_key = self.input_device_combo.currentData()
        self.input_device_combo.blockSignals(False)

        self.output_device_combo.blockSignals(True)
        self.output_device_combo.clear()
        self.output_device_combo.addItem("系统默认输出设备", None)
        for dev in self._output_devices:
            self.output_device_combo.addItem(dev.display_name, dev.key)
        out_idx = self._find_combo_device_index(self.output_device_combo, target_out)
        self.output_device_combo.setCurrentIndex(out_idx)
        self._selected_output_key = self.output_device_combo.currentData()
        self.output_device_combo.blockSignals(False)

    @staticmethod
    def _find_combo_device_index(combo: QComboBox, target_key: Optional[str]) -> int:
        if not target_key:
            return 0
        exact = combo.findData(target_key)
        if exact >= 0:
            return exact
        target_name = target_key.split("|", 1)[0]
        for i in range(1, combo.count()):
            data = combo.itemData(i)
            if isinstance(data, str) and data.split("|", 1)[0] == target_name:
                return i
        return 0

    def _sync_selected_devices_to_engines(self) -> None:
        in_dev_idx = resolve_device_index(self._selected_input_key, self._input_devices)
        out_dev_idx = resolve_device_index(self._selected_output_key, self._output_devices)
        try:
            self._engine.set_output_device(out_dev_idx)
        except Exception as exc:
            self._update_play_button(False)
            QMessageBox.warning(self, "切换输出设备失败", f"节拍器切换输出设备失败：\n{exc}")
        try:
            self._mic_monitor.set_devices(in_dev_idx, out_dev_idx)
        except Exception as exc:
            self._update_monitor_button(False)
            QMessageBox.warning(self, "切换监听设备失败", f"麦克风监听切换设备失败：\n{exc}")

    def _show_device_status(self, message: str) -> None:
        self.device_status_label.setText(message)
        self._status_timer.start()

    def _on_refresh_devices(self) -> None:
        was_playing = self._engine.is_running
        was_monitoring = self._mic_monitor.is_running
        if was_playing:
            self._engine.stop()
        if was_monitoring:
            self._mic_monitor.stop()

        self._populate_audio_devices(refresh=True, select_defaults=False)
        self._sync_selected_devices_to_engines()

        if was_playing:
            try:
                self._engine.start()
            except Exception as exc:
                self._update_play_button(False)
                QMessageBox.warning(self, "恢复播放失败", f"刷新设备后无法重启节拍器：\n{exc}")
        if was_monitoring:
            try:
                self._mic_monitor.start()
            except Exception as exc:
                self._update_monitor_button(False)
                QMessageBox.warning(self, "恢复监听失败", f"刷新设备后无法重启麦克风监听：\n{exc}")

        self._show_device_status(
            f"已检测到 {len(self._input_devices)} 输入 / {len(self._output_devices)} 输出"
        )

    def _on_input_device_changed(self, _index: int) -> None:
        self._selected_input_key = self.input_device_combo.currentData()
        self._sync_selected_devices_to_engines()

    def _on_output_device_changed(self, _index: int) -> None:
        self._selected_output_key = self.output_device_combo.currentData()
        self._sync_selected_devices_to_engines()

    def _on_set_default_devices(self) -> None:
        self._config.default_input_device = self._selected_input_key
        self._config.default_output_device = self._selected_output_key
        self._flush_config()
        self._show_device_status("已设为默认设备")

    def _on_monitor_volume_changed(self, value: int) -> None:
        self._config.monitor_volume = max(0.0, min(1.0, value / 100.0))
        self.monitor_volume_label.setText(f"{value}%")
        self._mic_monitor.set_volume(self._config.monitor_volume)
        self._schedule_save()

    def _toggle_mic_monitor(self) -> None:
        if self._mic_monitor.is_running:
            self._mic_monitor.stop()
            self.mic_meter.setValue(0)
            self._update_monitor_button(False)
        else:
            self._sync_selected_devices_to_engines()
            try:
                self._mic_monitor.start()
                self._update_monitor_button(True)
            except Exception as exc:
                self._update_monitor_button(False)
                QMessageBox.critical(
                    self,
                    "麦克风监听启动失败",
                    f"无法打开麦克风或输出设备：\n{exc}\n\n请检查麦克风权限或尝试更换设备。",
                )

    def _update_monitor_button(self, monitoring: bool) -> None:
        self.monitor_btn.setProperty("monitoring", monitoring)
        self.monitor_btn.setText("🎤 关闭监听" if monitoring else "🎤 开启监听")
        self.monitor_btn.style().unpolish(self.monitor_btn)
        self.monitor_btn.style().polish(self.monitor_btn)

    def _on_mic_level_ui(self, level: float) -> None:
        self.mic_meter.setValue(int(round(max(0.0, min(1.0, level)) * 100)))

    def closeEvent(self, event: QCloseEvent) -> None:
        self._save_timer.stop()
        self._status_timer.stop()
        self._flash_timer.stop()
        self._engine.stop()
        self._mic_monitor.stop()
        self._flush_config()
        super().closeEvent(event)
