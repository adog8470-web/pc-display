"""Manual controller for the round Arduino PC display."""

import ctypes
import json
import logging
from logging.handlers import RotatingFileHandler
import math
from pathlib import Path
import threading
import time
import tkinter as tk
from tkinter import ttk

from focus import FocusTimer, READY, RUNNING, PAUSED, DONE
from monitor import AudioCapture, Board, Hardware, CLOCK_MODE, FOCUS_MODE, IDLE_MODE, MEDIA_MODE, MODES, OFF_MODE
from playback import Playback
from speakers import PROFILES, WindowsOutput


ROOT = Path(__file__).resolve().parent
SETTINGS = ROOT / "settings.json"
BACKGROUND = "#101820"
PANEL = "#192632"
TEXT = "#f1f5f8"
SECONDARY = "#a9bdd0"
ACCENT = "#68e3cb"
PRESETS = ("PC Stats", "Now Playing", "Focus")
MEDIA_IDLE_SECONDS = 300
# Your physical viewing order for the media layouts is R4 channel 3, 2, 1.
# Keep the existing PC Stats assignments.
VIEW_INDEX_BY_LCD_CHANNEL = (2, 1, 0)


def media_frames_in_view_order(first, second, third):
    panels = (first, second, third)
    return tuple(panels[index] for index in VIEW_INDEX_BY_LCD_CHANNEL)


def read_settings():
    defaults = (0, 1.0, PRESETS[0], 25, {})
    try:
        saved = json.loads(SETTINGS.read_text(encoding="utf-8"))
        mode = MODES.index(saved["display"])
        gain = float(saved["sensitivity"])
        if 0.25 <= gain <= 8:
            preset = saved.get("preset", PRESETS[0])
            if preset in PRESETS:
                try:
                    minutes = int(saved.get("focus_minutes", 25))
                except (ValueError, TypeError):
                    minutes = 25
                stored_boosts = saved.get("speaker_bass_eq", {})
                boosts = {
                    name: value for name, value in stored_boosts.items()
                    if name in PROFILES and type(value) is int and -8 <= value <= 8
                } if isinstance(stored_boosts, dict) else {}
                return mode, gain, preset, min(99, max(1, minutes)), boosts
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return defaults


class Dashboard:
    def __init__(self, root):
        self.root = root
        self.stop = threading.Event()
        self.board = Board(self.stop)
        self.hardware = Hardware(self.stop)
        self.audio = AudioCapture(self.stop)
        self.output = WindowsOutput(self.stop)
        self.media = Playback(self.stop)
        self.mode, self.gain, preset, self.focus_minutes, self.speaker_boosts = read_settings()
        self.focus_timer = FocusTimer(self.focus_minutes)
        self.controls_state = None
        self.media_active = False
        self.preset = tk.StringVar(root, preset)
        self.focus_input = tk.StringVar(root, str(self.focus_minutes))
        self.boost_input = tk.StringVar(root, "0")
        self.boost_profile = None
        self.showing_focus = False
        self.displays_off = False
        self.bass_test_start = None
        self.idle_started = None
        self.idle_preview = False
        self.selection = tk.IntVar(root, self.mode)
        self.sensitivity = tk.DoubleVar(root, self.gain)
        self.save_timer = None

        root.title("PC Display")
        root.configure(background=BACKGROUND)
        root.geometry("600x482")
        root.minsize(550, 465)
        root.protocol("WM_DELETE_WINDOW", self.close)

        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("Gain.Horizontal.TScale", background=PANEL, troughcolor=BACKGROUND)
        style.configure("Page.TRadiobutton", background=PANEL, foreground=TEXT,
                        font=("Segoe UI Semibold", 10), padding=(8, 7))
        style.map("Page.TRadiobutton", background=[("selected", "#235149"), ("active", "#263b4c")],
                  foreground=[("selected", "#dcfff7"), ("active", TEXT)])

        body = tk.Frame(root, bg=BACKGROUND)
        body.pack(fill="both", expand=True, padx=24, pady=(16, 14))
        self.label(body, "PC Display", 24, bold=True).pack(anchor="w")
        self.serial_label = self.label(body, "", 10, color=ACCENT)
        self.serial_label.pack(anchor="w", pady=(1, 12))

        control = tk.Frame(body, background=PANEL, padx=12, pady=9)
        control.pack(fill="x")
        switcher = tk.Frame(control, bg=PANEL)
        switcher.pack(fill="x")
        self.single_controls = tk.Frame(switcher, bg=PANEL)
        self.label(self.single_controls, "Display mode", 11, bold=True, bg=PANEL).pack(anchor="w")
        buttons = tk.Frame(self.single_controls, bg=PANEL)
        buttons.pack(fill="x", pady=(5, 10))
        for index, name in enumerate(MODES):
            button = ttk.Radiobutton(buttons, text=name, value=index, variable=self.selection,
                                     command=self.change_mode, style="Page.TRadiobutton")
            button.pack(side="left", expand=True, fill="x", padx=(0 if index == 0 else 3, 0))
        self.preset_controls = tk.Frame(switcher, bg=PANEL)
        preset_header = tk.Frame(self.preset_controls, bg=PANEL)
        preset_header.pack(fill="x")
        self.label(preset_header, "Display preset", 11, bold=True, bg=PANEL).pack(side="left")
        self.next_button = ttk.Button(preset_header, text="Next preset", command=self.next_preset)
        self.next_button.pack(side="right")
        self.off_button = ttk.Button(preset_header, text="Displays off", command=self.toggle_displays)
        self.off_button.pack(side="right", padx=(0, 6))
        preset_buttons = tk.Frame(self.preset_controls, bg=PANEL)
        preset_buttons.pack(fill="x", pady=(5, 4))
        self.preset_buttons = []
        for name in PRESETS:
            button = ttk.Radiobutton(preset_buttons, text=name, value=name, variable=self.preset,
                                     command=self.schedule_save, style="Page.TRadiobutton")
            button.pack(side="left", expand=True, fill="x", padx=(0, 4))
            self.preset_buttons.append(button)
        self.layout_label = self.label(self.preset_controls, "", 9, bg=PANEL, color=SECONDARY)
        self.layout_label.pack(anchor="w", pady=(0, 7))

        self.gain_controls = tk.Frame(control, bg=PANEL)
        self.gain_controls.pack(fill="x")
        line = tk.Frame(self.gain_controls, bg=PANEL)
        line.pack(fill="x")
        self.label(line, "Audio sensitivity", 10, bg=PANEL).pack(side="left")
        self.bass_test_button = ttk.Button(line, text="Test bass hit", command=self.test_bass)
        self.bass_test_button.pack(side="right", padx=(8, 0))
        self.idle_test_button = ttk.Button(line, text="Test idle animation", command=self.test_idle)
        self.idle_test_button.pack(side="right", padx=(8, 0))
        self.gain_label = self.label(line, f"{self.gain:.2f}×", 10, bg=PANEL, color=ACCENT)
        self.gain_label.pack(side="right")
        ttk.Scale(self.gain_controls, from_=0.25, to=8, variable=self.sensitivity,
                  style="Gain.Horizontal.TScale", command=self.change_gain).pack(fill="x", pady=(3, 0))
        self.boost_controls = tk.Frame(self.gain_controls, bg=PANEL)
        self.label(self.boost_controls, "On-speaker bass EQ (dB)", 9, bg=PANEL).pack(side="left")
        boost_spin = ttk.Spinbox(self.boost_controls, from_=-8, to=8, width=4,
                                 textvariable=self.boost_input, command=self.apply_speaker_boost)
        boost_spin.pack(side="left", padx=8)
        boost_spin.bind("<Return>", self.apply_speaker_boost)
        boost_spin.bind("<FocusOut>", self.apply_speaker_boost)

        self.focus_controls = tk.Frame(control, bg=PANEL)
        self.label(self.focus_controls, "Minutes", 10, bg=PANEL).pack(side="left")
        self.focus_spin = ttk.Spinbox(self.focus_controls, from_=1, to=99, width=4,
                                      textvariable=self.focus_input, command=self.apply_focus_minutes)
        self.focus_spin.pack(side="left", padx=(6, 12))
        self.focus_spin.bind("<Return>", self.apply_focus_minutes)
        self.focus_spin.bind("<FocusOut>", self.apply_focus_minutes)
        self.timer_button = ttk.Button(self.focus_controls, text="Start", command=self.toggle_timer)
        self.timer_button.pack(side="left")
        self.reset_button = ttk.Button(self.focus_controls, text="Reset", command=self.reset_timer)
        self.reset_button.pack(side="left", padx=5)
        self.focus_label = self.label(self.focus_controls, "", 10, bg=PANEL, color=ACCENT)
        self.focus_label.pack(side="right")

        readings = tk.Frame(body, bg=BACKGROUND)
        readings.pack(fill="x", pady=10)
        self.readouts = []
        for name in ("CPU", "GPU", "RAM", "Bass"):
            tile = tk.Frame(readings, bg=PANEL, padx=10, pady=4)
            tile.pack(side="left", expand=True, fill="both", padx=(0, 4))
            self.label(tile, name, 9, bg=PANEL, color=SECONDARY).pack(anchor="w")
            value = self.label(tile, "—", 17, bg=PANEL, bold=True)
            value.pack(anchor="w")
            self.readouts.append(value)

        self.label(body, "Frequency spectrum", 11, bold=True).pack(anchor="w")
        self.plot = tk.Canvas(body, bg=PANEL, highlightthickness=0, height=64)
        self.plot.pack(fill="both", expand=True, pady=(4, 4))
        self.audio_label = self.label(body, "", 9, color=SECONDARY)
        self.audio_label.pack(anchor="w")
        self.media_label = self.label(body, "", 10, color=ACCENT)

        for worker in (self.board, self.hardware, self.audio, self.output, self.media):
            worker.start()
        self.update()

    @staticmethod
    def label(parent, text, size, bold=False, color=TEXT, bg=BACKGROUND):
        return tk.Label(parent, text=text, bg=bg, fg=color, anchor="w",
                        font=("Segoe UI", size, "bold" if bold else "normal"))

    def change_mode(self):
        self.mode = self.selection.get()
        self.schedule_save()

    def toggle_displays(self):
        self.displays_off = not self.displays_off
        self.bass_test_start = None
        self.idle_preview = False
        self.off_button.configure(text="Displays on" if self.displays_off else "Displays off")

    def test_bass(self):
        self.preset.set(PRESETS[1])
        self.idle_preview = False
        self.bass_test_start = 0.0
        self.schedule_save()

    def test_idle(self):
        self.preset.set(PRESETS[1])
        self.idle_preview = not self.idle_preview
        self.schedule_save()

    def idle_media(self, track, now):
        if track.playing:
            self.idle_started = None
        elif self.idle_started is None:
            self.idle_started = now
        return self.idle_preview or (
            self.idle_started is not None and now - self.idle_started >= MEDIA_IDLE_SECONDS
        )

    def available_presets(self):
        return PRESETS if self.board.focus_supported else PRESETS[:2] if self.board.media_supported else PRESETS[:1]

    def next_preset(self):
        available = self.available_presets()
        current = self.preset.get()
        index = available.index(current) if current in available else -1
        self.preset.set(available[(index + 1) % len(available)])
        self.schedule_save()

    def apply_focus_minutes(self, event=None):
        if self.focus_timer.state not in (READY, DONE):
            return
        try:
            minutes = int(self.focus_input.get())
        except ValueError:
            minutes = self.focus_minutes
        minutes = min(99, max(1, minutes))
        self.focus_input.set(str(minutes))
        if minutes != self.focus_minutes:
            self.focus_minutes = minutes
            self.focus_timer.reset(minutes)
            self.schedule_save()

    def toggle_timer(self):
        self.apply_focus_minutes()
        self.focus_timer.toggle(self.focus_minutes)

    def reset_timer(self):
        self.apply_focus_minutes()
        self.focus_timer.reset(self.focus_minutes)

    def change_gain(self, value):
        self.gain = round(float(value), 2)
        self.gain_label.configure(text=f"{self.gain:.2f}×")
        self.schedule_save()

    def apply_speaker_boost(self, event=None):
        profile = self.boost_profile
        if profile is None:
            return
        try:
            boost = int(self.boost_input.get())
        except ValueError:
            boost = self.speaker_boosts.get(profile, 0)
        boost = max(-8, min(8, boost))
        self.boost_input.set(str(boost))
        if boost != self.speaker_boosts.get(profile, 0):
            self.speaker_boosts[profile] = boost
            self.schedule_save()

    def schedule_save(self):
        if self.save_timer is not None:
            self.root.after_cancel(self.save_timer)
        self.save_timer = self.root.after(200, self.save)

    def save(self):
        self.save_timer = None
        try:
            pending = SETTINGS.with_suffix(".tmp")
            pending.write_text(json.dumps({
                "display": MODES[self.mode],
                "sensitivity": self.gain,
                "preset": self.preset.get(),
                "focus_minutes": self.focus_minutes,
                "speaker_bass_eq": self.speaker_boosts,
            }, indent=2) + "\n", encoding="utf-8")
            pending.replace(SETTINGS)
        except OSError:
            logging.exception("Couldn't save settings")

    def update(self):
        hardware = self.hardware.values
        output = self.output.current
        profile = output.profile if output else None
        if profile != self.boost_profile:
            self.boost_profile = profile
            self.boost_input.set(str(self.speaker_boosts.get(profile, 0)))
        bass, spectrum = self.audio.levels(self.gain, output, self.speaker_boosts.get(profile, 0))
        if self.bass_test_start is not None:
            if self.preset.get() != PRESETS[1]:
                self.bass_test_start = None
            elif not self.bass_test_start and self.board.confirmed and self.board.confirmed[-1] == 3:
                self.bass_test_start = time.monotonic()
            if self.bass_test_start:
                elapsed = time.monotonic() - self.bass_test_start
                if elapsed < 0.85:
                    bass = bytes(21) if elapsed < 0.16 else bytes([100]) * 21
                else:
                    self.bass_test_start = None
        self.board.volume_notice = self.output.notice
        status = f"{self.audio.status} · {profile + ' bass profile' if profile else 'Default bass'}"
        self.audio_label.configure(text=status[:95])
        for label, value in zip(self.readouts, (*hardware, max(bass))):
            label.configure(text="—" if value is None else f"{value}%")
        gauges = tuple(bytes([255 if item is None else item]) for item in hardware)
        values = (*gauges, bass, spectrum)
        self.board.frame = self.mode, values[self.mode]
        controls = (self.board.screen_count == 3, self.board.media_supported, self.board.focus_supported,
                    self.board.display_controls_supported)
        if self.controls_state != controls:
            self.controls_state = controls
            if controls[0]:
                self.single_controls.pack_forget()
                self.preset_controls.pack(fill="x")
                for index, button in enumerate(self.preset_buttons):
                    button.configure(state="normal" if index < len(self.available_presets()) else "disabled")
                self.next_button.configure(state="normal" if controls[1] else "disabled")
            else:
                self.preset_controls.pack_forget()
                self.single_controls.pack(fill="x")
        selected = self.preset.get()
        active_preset = selected if controls[0] and selected in self.available_presets() else PRESETS[0]
        focus = active_preset == PRESETS[2]
        self.off_button.configure(state="normal" if controls[3] else "disabled")
        self.bass_test_button.configure(state="normal" if controls[3] and not self.displays_off else "disabled")
        if active_preset != PRESETS[1] or self.displays_off:
            self.idle_preview = False
            self.idle_started = None
        self.idle_test_button.configure(text="End idle test" if self.idle_preview else "Test idle animation",
                                        state="normal" if controls[3] and not self.displays_off else "disabled")
        show_boost = active_preset == PRESETS[1] and profile is not None
        if show_boost and not self.boost_controls.winfo_manager():
            self.boost_controls.pack(fill="x", pady=(4, 0))
        elif not show_boost and self.boost_controls.winfo_manager():
            self.boost_controls.pack_forget()
        media_active = active_preset in PRESETS[1:]
        if self.media_active != media_active:
            self.media_active = media_active
            self.media.set_enabled(media_active)
            if media_active:
                self.media_label.pack(anchor="w", pady=(3, 0))
            else:
                self.media_label.pack_forget()
        if self.showing_focus != focus:
            self.showing_focus = focus
            if focus:
                self.gain_controls.pack_forget()
                self.focus_controls.pack(fill="x")
            else:
                self.focus_controls.pack_forget()
                self.gain_controls.pack(fill="x")
        if media_active:
            track = self.media.track
            self.board.track = track
            elapsed, duration = track.times()
            title = track.title or ("Nothing playing" if self.media.status == "Windows media session" else self.media.status)
            self.media_label.configure(text=f"{title[:50]}  ·  {self.clock(elapsed)} / {self.clock(duration)}")
        if focus:
            local = time.localtime()
            self.board.frames = media_frames_in_view_order(
                (MEDIA_MODE, b""), (FOCUS_MODE, self.focus_timer.packet()),
                (CLOCK_MODE, bytes([local.tm_hour, local.tm_min, local.tm_sec])),
            )
            self.layout_label.configure(text="1  Current track    2  Countdown    3  Local clock")
            phase = self.focus_timer.state
            self.focus_label.configure(text="Done" if phase == DONE else self.clock(math.ceil(self.focus_timer.remaining)))
            self.timer_button.configure(text="Pause" if phase == RUNNING else "Resume" if phase == PAUSED else "Start")
            self.focus_spin.configure(state="disabled" if phase in (RUNNING, PAUSED) else "normal")
        elif media_active:
            idle = controls[3] and self.idle_media(track, time.monotonic()) and self.bass_test_start is None
            if idle:
                self.board.frames = ((IDLE_MODE, b""),) * 3
                self.layout_label.configure(text="Idle animation across all three screens")
            else:
                self.board.frames = media_frames_in_view_order((3, bass), (MEDIA_MODE, b""), (4, spectrum))
                self.layout_label.configure(text="1  Bass dial    2  Artwork and track    3  Spectrum")
        else:
            self.board.frames = tuple((mode, gauges[mode]) for mode in range(3))
            self.layout_label.configure(text="1  CPU    2  GPU    3  RAM")
        if self.displays_off and controls[3]:
            self.board.frames = ((OFF_MODE, b""),) * 3
        status = self.board.status
        self.serial_label.configure(text=status[:90])
        self.draw_spectrum(spectrum)
        self.root.after(50, self.update)

    @staticmethod
    def clock(seconds):
        if seconds is None:
            return "--:--"
        minutes, seconds = divmod(int(seconds), 60)
        return f"{minutes}:{seconds:02}"

    def draw_spectrum(self, levels):
        self.plot.delete("bars")
        width = (self.plot.winfo_width() - 16) / len(levels)
        bottom = self.plot.winfo_height() - 6
        if width <= 2 or bottom <= 0:
            return
        for index, level in enumerate(levels):
            color = ("#5c9fff", ACCENT, "#b39aff")[min(index // 10, 2)]
            x = 8 + index * width
            self.plot.create_rectangle(x, bottom - max(1, level * bottom / 100), x + width - 2,
                                       bottom, fill=color, outline="", tags="bars")

    def close(self):
        self.save()
        self.stop.set()
        self.media.close_reader()
        self.board.join(timeout=1)
        self.root.destroy()


def main():
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.argtypes = (ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p)
    kernel.CreateMutexW.restype = ctypes.c_void_p
    kernel.CloseHandle.argtypes = (ctypes.c_void_p,)
    mutex = kernel.CreateMutexW(None, False, "Local\\ArduinoPCDisplay")
    if not mutex:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        if ctypes.get_last_error() == 183:
            return
        logging.basicConfig(
            level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
            handlers=[RotatingFileHandler(ROOT / "pc-display.log", maxBytes=100_000, backupCount=1)],
        )
        root = tk.Tk()
        Dashboard(root)
        root.mainloop()
    finally:
        kernel.CloseHandle(mutex)


if __name__ == "__main__":
    main()
