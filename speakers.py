"""Speaker response estimates and the current Windows output volume."""

from dataclasses import dataclass
import logging
import re
import threading
import time

import comtypes
import numpy as np
from pycaw.pycaw import AudioUtilities


# Rated low-frequency limits are anchors, not measured response curves.
PROFILES = {
    "JBL Charge 5": ((0, 28, 40, 50, 60, 80, 120), (-90, -75, -37, -15, -6, -2, 0)),
    "JBL Go 3": ((0, 55, 75, 90, 110, 135, 170), (-90, -75, -43, -24, -9, -3, 0)),
    "ION Block Rocker": ((0, 26, 35, 49, 62, 80, 125), (-90, -75, -38, -9, -3, -1, 0)),
}


def output_profile(name):
    name = re.sub(r"\W+", " ", name.lower()).strip()
    if re.search(r"\bjbl charge 5\b(?! wi fi| wifi)", name):
        return "JBL Charge 5"
    if re.search(r"\bjbl go 3\b", name):
        return "JBL Go 3"
    if re.search(r"\bblock rocker\b(?! (plus|xl|sport|icon|max))", name):
        return "ION Block Rocker"
    return None


def speaker_weights(frequencies, profile, boost_db):
    points, levels = PROFILES[profile]
    rolloff = np.interp(frequencies, points, levels)
    # On-speaker EQ is absent from the PC loopback. Keep the adjustment in the bass region.
    bass_shelf = np.interp(frequencies, (0, points[2], points[4], 145, 240), (0, 0, 1, 1, 0))
    return 10 ** ((rolloff + boost_db * bass_shelf) / 20)


@dataclass(frozen=True)
class Output:
    endpoint_id: str
    name: str
    profile: str | None
    percent: int
    muted: bool
    hardware_db: float


@dataclass(frozen=True)
class VolumeNotice:
    timestamp: float
    percent: int
    direction: int

    @classmethod
    def changed(cls, previous, current):
        if previous is None or previous.endpoint_id != current.endpoint_id:
            return None
        if current.muted != previous.muted:
            direction = 3 if current.muted else 0
        elif not current.muted and current.percent != previous.percent:
            direction = 1 if current.percent > previous.percent else 2
        else:
            return None
        return cls(time.monotonic(), current.percent, direction)

    def packet(self):
        return b"V" + bytes([self.percent, self.direction]).hex().encode("ascii") + b"\n"


class WindowsOutput(threading.Thread):
    """Read the default render endpoint and watch its Windows volume."""

    def __init__(self, stop):
        super().__init__(daemon=True)
        self.stop = stop
        self.current = None
        self.notice = None

    def run(self):
        comtypes.CoInitialize()
        try:
            while not self.stop.is_set():
                try:
                    self.watch_endpoint()
                except (OSError, comtypes.COMError, AttributeError, ValueError) as error:
                    logging.debug("Windows output unavailable: %s", error)
                    self.current = None
                    self.notice = None
                    self.stop.wait(0.6)
        finally:
            comtypes.CoUninitialize()

    def watch_endpoint(self):
        device = AudioUtilities.GetSpeakers()
        endpoint_id = device.id
        name = device.FriendlyName or ""
        profile = output_profile(name)
        volume = device.EndpointVolume
        hardware_volume = bool(volume.QueryHardwareSupport() & 1)
        next_check = time.monotonic() + 0.4
        while not self.stop.is_set():
            previous = self.current
            current = Output(
                endpoint_id, name, profile, max(0, min(100, round(100 * volume.GetMasterVolumeLevelScalar()))),
                bool(volume.GetMute()), float(volume.GetMasterVolumeLevel()) if hardware_volume else 0,
            )
            self.current = current
            if previous is None or previous.endpoint_id != endpoint_id:
                self.notice = None
            elif notice := VolumeNotice.changed(previous, current):
                self.notice = notice
            if self.stop.wait(0.075):
                return
            if time.monotonic() >= next_check:
                if AudioUtilities.GetSpeakers().id != endpoint_id:
                    return
                next_check = time.monotonic() + 0.4
