"""Read title, artwork and timing from the active local Windows media session."""

import base64
from dataclasses import dataclass
import json
from pathlib import Path
import subprocess
import struct
import textwrap
import threading
import time
import unicodedata


ART_SIZE = 96
UNKNOWN_TIME = 0xFFFFFFFF
POWERSHELL = Path(r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe")
MEDIA_SCRIPT = Path(__file__).with_name("media_session.ps1")


@dataclass(frozen=True)
class Track:
    key: str = ""
    title: str = ""
    art: bytes = b""
    position: float | None = None
    duration: float | None = None
    playing: bool = False
    sampled: float = 0

    def times(self):
        if self.position is None:
            return None, self.duration
        position = self.position
        if self.playing:
            position += time.monotonic() - self.sampled
        return min(position, self.duration) if self.duration is not None else position, self.duration

    def timing_payload(self):
        elapsed, duration = self.times()
        return struct.pack(
            ">IIB",
            UNKNOWN_TIME if elapsed is None else min(int(elapsed), UNKNOWN_TIME - 1),
            UNKNOWN_TIME if duration is None else min(int(duration), UNKNOWN_TIME - 1),
            1 if self.playing else 0,
        )


def title_packet(title):
    ascii_title = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    clean = "".join(char for char in ascii_title if char.isprintable() or char.isspace())
    clean = " ".join(clean.split()) or ("Title unavailable" if title else "Nothing playing")
    lines = textwrap.wrap(clean, width=16, max_lines=2, placeholder="...")
    return b"M" + "\t".join(lines).encode("ascii") + b"\n"


class MediaLink:
    def __init__(self):
        self.active = False
        self.identity = None
        self.timing = None
        self.row = 0

    def update(self, track, send, rows_per_pass=8):
        identity = track.key, track.title, track.art
        if not self.active or identity != self.identity:
            send(title_packet(track.title), b"AM")
            self.active = True
            self.identity = identity
            self.timing = None
            self.row = 0
        timing = track.timing_payload()
        if timing != self.timing:
            send(b"T" + timing.hex().encode("ascii") + b"\n", b"AT")
            self.timing = timing
        if track.art:
            for row in range(self.row, min(self.row + rows_per_pass, ART_SIZE)):
                start = 2 * ART_SIZE * row
                chunk = bytes([row]) + track.art[start:start + 2 * ART_SIZE]
                send(b"I" + chunk.hex().encode("ascii") + b"\n", b"AI")
                self.row += 1


class Playback(threading.Thread):
    def __init__(self, stop):
        super().__init__(daemon=True)
        self.stop = stop
        self.enabled = threading.Event()
        self.process = None
        self.track = Track()
        self.status = "Waiting for Windows media session"

    def set_enabled(self, enabled):
        if enabled:
            self.enabled.set()
        elif self.enabled.is_set():
            self.enabled.clear()
            self.close_reader()

    def close_reader(self):
        process = self.process
        if process is not None:
            try:
                process.terminate()
            except OSError:
                pass

    def run(self):
        while not self.stop.is_set():
            if not self.enabled.wait(0.2):
                continue
            try:
                self.read_session()
            except (OSError, ValueError, subprocess.SubprocessError):
                if self.enabled.is_set():
                    self.status = "Windows media session unavailable"
            self.track = Track()
            self.stop.wait(0.5)

    def read_session(self):
        command = [str(POWERSHELL), "-NoLogo", "-NoProfile", "-NonInteractive",
                   "-ExecutionPolicy", "RemoteSigned", "-File", str(MEDIA_SCRIPT)]
        with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              encoding="utf-8", creationflags=subprocess.CREATE_NO_WINDOW) as process:
            self.process = process
            try:
                for line in process.stdout:
                    if self.stop.is_set() or not self.enabled.is_set():
                        break
                    record = json.loads(line)
                    old = self.track
                    key = record["key"]
                    art = old.art if key == old.key else b""
                    if "art" in record:
                        art = base64.b64decode(record["art"], validate=True)
                        if len(art) != ART_SIZE * ART_SIZE * 2:
                            art = b""
                    self.track = Track(
                        key, record["title"], art, record["elapsed"], record["duration"],
                        record["playing"], time.monotonic(),
                    )
                    self.status = "Windows media session"
                if self.enabled.is_set() and not self.stop.is_set():
                    raise OSError("Windows media reader exited")
            finally:
                self.close_reader()
                self.process = None
