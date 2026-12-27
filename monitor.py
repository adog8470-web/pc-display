"""Windows telemetry and Arduino link for PC Display."""

import logging
from functools import lru_cache
from pathlib import Path
import subprocess
import threading
import time

import comtypes
import numpy as np
import psutil
import pyaudiowpatch as pyaudio
from pycaw.pycaw import AudioUtilities
import serial
from serial.tools.list_ports import comports
from playback import MediaLink, Track
from speakers import speaker_weights


PORT = "COM8"
BOARD_ID = "7513530373935190A172"
MINIMA_USB = (0x2341, 0x0069)
MODES = ("CPU", "GPU", "RAM", "Bass", "Spectrum")
SPECTRUM_MODE = 4
MEDIA_MODE = len(MODES)
FOCUS_MODE = MEDIA_MODE + 1
CLOCK_MODE = FOCUS_MODE + 1
IDLE_MODE = CLOCK_MODE + 1
OFF_MODE = IDLE_MODE + 1
EMPTY_GAUGES = tuple((mode, bytes([255])) for mode in range(3))
WINDOW_SIZE = 8192
WINDOW = np.hanning(WINDOW_SIZE)
BASS = np.linspace(25, 220, 22)
SPECTRUM = np.geomspace(26, 16000, 32)


class AudioCapture(threading.Thread):
    def __init__(self, stop):
        super().__init__(daemon=True)
        self.stop = stop
        self.latest = None
        self.status = "Opening Windows audio…"

    def run(self):
        comtypes.CoInitialize()
        try:
            while not self.stop.is_set():
                try:
                    self.capture()
                except Exception as error:
                    self.status = f"Audio reconnecting · {error}"
                    logging.warning("%s", self.status)
                    self.stop.wait(2)
                finally:
                    self.latest = None
        finally:
            comtypes.CoUninitialize()

    def capture(self):
        endpoint = AudioUtilities.GetSpeakers().id
        with pyaudio.PyAudio() as audio:
            device = audio.get_default_wasapi_loopback()
            rate = int(device["defaultSampleRate"])
            channels = int(device["maxInputChannels"])
            window = np.zeros((WINDOW_SIZE, min(channels, 2)), np.float32)

            def callback(data, frames, timing, status):
                nonlocal window
                if data:
                    samples = np.frombuffer(data, dtype=np.int16).reshape(-1, channels)
                    samples = samples[:, :2].astype(np.float32) / 32768
                    window = np.concatenate((window, samples))[-WINDOW_SIZE:]
                    self.latest = (time.monotonic(), rate, window, endpoint)
                return None, pyaudio.paContinue

            with audio.open(format=pyaudio.paInt16, channels=channels, rate=rate,
                            input=True, input_device_index=device["index"],
                            frames_per_buffer=512, stream_callback=callback) as stream:
                self.status = device["name"].replace(" [Loopback]", "")
                while not self.stop.wait(0.75):
                    if not stream.is_active() or AudioUtilities.GetSpeakers().id != endpoint:
                        self.status = "Switching Windows audio…"
                        break

    def levels(self, gain, output=None, boost_db=0):
        latest = self.latest
        if latest is None or time.monotonic() - latest[0] > 0.35:
            return bytes(21), bytes(31)
        _, rate, samples, endpoint = latest
        if output is not None and output.endpoint_id != endpoint:
            return bytes(21), bytes(31)
        spectrum = np.abs(np.fft.rfft(samples * WINDOW[:, None], axis=0))
        amplitude = spectrum.max(axis=1) * (2 / WINDOW.sum())
        bass = audible_bass(amplitude, rate, gain, output, boost_db)
        return bass, band_levels(amplitude, rate, SPECTRUM, gain)


@lru_cache(maxsize=24)
def bass_weights(rate, profile, boost_db):
    frequencies = np.fft.rfftfreq(WINDOW_SIZE, d=1 / rate)
    return speaker_weights(frequencies, profile, boost_db)


def audible_bass(amplitude, rate, gain, output, boost_db=0):
    if output is None or output.profile is None:
        return band_levels(amplitude, rate, BASS, gain)
    if output.muted or not output.percent:
        return bytes(21)
    # Hardware endpoint attenuation can happen after the Windows loopback tap.
    hardware_gain = 10 ** (min(output.hardware_db, 0) / 20)
    return band_levels(amplitude * bass_weights(rate, output.profile, boost_db),
                       rate, BASS, gain * hardware_gain)


def band_levels(amplitude, rate, edges, gain):
    bounds = np.minimum(np.ceil(edges * WINDOW_SIZE / rate).astype(int), len(amplitude))
    values = [
        amplitude[low:high].max(initial=0) if high > low
        else amplitude[low] if low < len(amplitude) else 0
        for low, high in zip(bounds[:-1], bounds[1:])
    ]
    db = 20 * np.log10(np.maximum(np.asarray(values) * gain, 1e-8))
    return np.rint(np.clip((db + 54) * (100 / 48), 0, 100)).astype(np.uint8).tobytes()


class Hardware(threading.Thread):
    def __init__(self, stop):
        super().__init__(daemon=True)
        self.stop = stop
        self.values = (None, None, None)

    def run(self):
        psutil.cpu_percent()
        smi = Path(r"C:\Windows\System32\nvidia-smi.exe")
        gpu_available = smi.is_file()
        gpu_failure = False
        while not self.stop.wait(0.8):
            gpu = None
            if gpu_available:
                try:
                    result = subprocess.check_output(
                        [str(smi), "--query-gpu=utilization.gpu", "--format=csv,noheader,nounits"],
                        timeout=2, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW,
                    )
                    gpu = int(result.splitlines()[0])
                    gpu_failure = False
                except (OSError, ValueError, IndexError, subprocess.SubprocessError) as error:
                    if not gpu_failure:
                        logging.warning("GPU reading unavailable: %s", error)
                    gpu_failure = True
            self.values = (round(psutil.cpu_percent()), gpu, round(psutil.virtual_memory().percent))


def display_frame(mode, values, screen=None):
    prefix = str(mode) if screen is None else f"{screen}{mode}"
    return prefix.encode("ascii") + values.hex().encode("ascii") + b"\n"


class Board(threading.Thread):
    def __init__(self, stop):
        super().__init__(daemon=True)
        self.stop = stop
        self.frame = (0, bytes([255]))
        self.frames = EMPTY_GAUGES
        self.screen_count = 1
        self.media_supported = False
        self.focus_supported = False
        self.display_controls_supported = False
        self.volume_notice = None
        self.track = Track()
        self.confirmed = None
        self.status = f"Connecting to {PORT}…"

    def run(self):
        while not self.stop.is_set():
            ports = comports()
            known = next((item for item in ports if item.serial_number == BOARD_ID), None)
            r4_ports = [item.device for item in ports if (item.vid, item.pid) == MINIMA_USB]
            candidates = list(dict.fromkeys([*r4_ports, known.device if known else PORT]))
            for port in candidates:
                if self.stop.is_set():
                    return
                try:
                    self.status = f"Connecting to {port}…"
                    # Give the screen time to clear before expecting its acknowledgement.
                    with serial.Serial(port, 115200, timeout=2, write_timeout=1) as connection:
                        self.connect(connection, port)
                except (OSError, serial.SerialException) as error:
                    self.status = f"Waiting for Arduino · {error}"
                    logging.debug("%s", self.status)
                finally:
                    self.confirmed = None
            self.stop.wait(1)

    def connect(self, connection, port):
        # An Uno resets when the serial port is opened.
        if self.stop.wait(1.8):
            return
        connection.reset_input_buffer()
        for _ in range(5):
            connection.write(b"?\n")
            reply = connection.readline().strip()
            if reply in (b"PCD1", b"PCD3", b"PCD3M", b"PCD3F", b"PCD3V", b"PCD3N"):
                break
            if self.stop.is_set():
                return
        else:
            raise serial.SerialException("PC Display firmware did not answer")
        self.screen_count = 1 if reply == b"PCD1" else 3
        self.media_supported = reply in (b"PCD3M", b"PCD3F", b"PCD3V", b"PCD3N")
        self.focus_supported = reply in (b"PCD3F", b"PCD3V", b"PCD3N")
        self.display_controls_supported = reply == b"PCD3N"
        volume_supported = reply in (b"PCD3V", b"PCD3N")
        if self.screen_count == 3:
            connection.timeout = 5
        self.status = f"Arduino connected · {port}"
        if self.screen_count == 3:
            self.status += " · UNO R4 Minima"
        logging.info("%s", self.status)
        media = MediaLink()
        previous_media_screen = None
        shown_notice = None
        last_frame = [None] * self.screen_count
        last_sent = [0.0] * self.screen_count

        def send(packet, expected):
            connection.write(packet)
            response = connection.readline().strip()
            for _ in range(4):
                if response != reply:
                    break
                response = connection.readline().strip()
            if response != expected:
                raise serial.SerialException("Display update was not acknowledged")

        while not self.stop.is_set():
            triple = self.screen_count == 3
            frames = self.frames if triple else (self.frame,)
            max_mode = CLOCK_MODE if self.focus_supported else MEDIA_MODE if self.media_supported else MEDIA_MODE - 1
            if self.display_controls_supported:
                max_mode = OFF_MODE
            if triple and any(mode > max_mode for mode, _ in frames):
                frames = EMPTY_GAUGES
            for index, (mode, values) in enumerate(frames):
                if self.stop.is_set():
                    return
                frame = display_frame(mode, values, index if triple else None)
                if frame == last_frame[index] and time.monotonic() - last_sent[index] < 1:
                    continue
                send(frame, b"A" + frame[:2 if triple else 1])
                last_frame[index] = frame
                last_sent[index] = time.monotonic()
            showing_spectrum = any(mode == SPECTRUM_MODE for mode, _ in frames)
            media_screen = next((index for index, (mode, _) in enumerate(frames) if mode == MEDIA_MODE), None)
            if media_screen != previous_media_screen:
                media.active = False
            if media_screen is not None or any(mode == IDLE_MODE for mode, _ in frames):
                notice = self.volume_notice
                if (volume_supported and notice is not None and notice != shown_notice
                        and time.monotonic() - notice.timestamp < 1.25):
                    send(notice.packet(), b"AV")
                    shown_notice = notice
            if media_screen is not None:
                # Interleave cover art with the live Spectrum instead of sending a long burst.
                media.update(self.track, send, rows_per_pass=3 if showing_spectrum else 8)
            previous_media_screen = media_screen
            self.confirmed = tuple(mode for mode, _ in frames)
            self.stop.wait(0.035 if showing_spectrum else 0.075 if any(mode >= 3 for mode, _ in frames) else 0.15)
