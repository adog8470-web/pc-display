"""Countdown state shared by the desktop controls and the Focus display."""

import math
import struct
import time


READY, RUNNING, PAUSED, DONE = range(4)


class FocusTimer:
    def __init__(self, minutes):
        self.reset(minutes)

    def reset(self, minutes):
        self.total = self.remaining = minutes * 60
        self.deadline = None
        self.state = READY

    def tick(self, now=None):
        now = time.monotonic() if now is None else now
        if self.state == RUNNING:
            self.remaining = max(0, self.deadline - now)
            if self.remaining == 0:
                self.state = DONE
        return math.ceil(self.remaining)

    def toggle(self, minutes, now=None):
        now = time.monotonic() if now is None else now
        self.tick(now)
        if self.state == RUNNING:
            self.state = PAUSED
            return
        if self.state in (READY, DONE):
            self.reset(minutes)
        self.deadline = now + self.remaining
        self.state = RUNNING

    def packet(self):
        return struct.pack(">HHB", self.tick(), self.total, self.state)
