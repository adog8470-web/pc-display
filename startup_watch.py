"""Open PC Display on sign-in and when a project Uno connects."""

import ctypes
from pathlib import Path
import subprocess
import sys
import time

from serial.tools.list_ports import comports


ROOT = Path(__file__).resolve().parent
PROJECT_BOARDS = {
    (0x2341, 0x0069, "380F141336313739ABE133334B572F3D"),  # Uno R4 Minima
    (0x2341, 0x0043, "7513530373935190A172"),             # Uno R3
}


def connected_boards():
    return {
        port.serial_number for port in comports()
        if (port.vid, port.pid, port.serial_number) in PROJECT_BOARDS
    }


def open_dashboard():
    # The dashboard already has a single-instance mutex.
    subprocess.Popen([sys.executable, "-B", str(ROOT / "app.py")],
                     cwd=ROOT, creationflags=subprocess.CREATE_NO_WINDOW)


def watch():
    present = set()
    open_dashboard()
    try:
        present = connected_boards()
    except OSError:
        pass
    while True:
        time.sleep(0.75)
        try:
            current = connected_boards()
        except OSError:
            continue
        if current - present:
            open_dashboard()
        present = current


def main():
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.argtypes = (ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p)
    kernel.CreateMutexW.restype = ctypes.c_void_p
    kernel.CloseHandle.argtypes = (ctypes.c_void_p,)
    mutex = kernel.CreateMutexW(None, False, "Local\\ArduinoPCDisplayStartup")
    if not mutex:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        if ctypes.get_last_error() != 183:
            watch()
    finally:
        kernel.CloseHandle(mutex)


if __name__ == "__main__":
    main()
