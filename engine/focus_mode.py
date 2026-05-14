"""
cusear™ WRA Engine — Focus Mode
Version 2.1

Keeps the display awake and Chrome focused during a run.
macOS:   caffeinate
Windows: SetThreadExecutionState
"""

import platform
import subprocess
import time

IS_MAC     = platform.system() == "Darwin"
IS_WINDOWS = platform.system() == "Windows"

_caffeinate_proc = None


def enable_focus_mode(duration_seconds: int = 1200):
    """Keep display awake and bring Chrome to front."""
    global _caffeinate_proc
    if IS_MAC:
        try:
            _caffeinate_proc = subprocess.Popen(
                ["caffeinate", "-d", "-t", str(duration_seconds)]
            )
        except FileNotFoundError:
            pass   # caffeinate not available on this machine
    elif IS_WINDOWS:
        try:
            import ctypes
            ES_CONTINUOUS      = 0x80000000
            ES_DISPLAY_REQUIRED = 0x00000002
            ctypes.windll.kernel32.SetThreadExecutionState(
                ES_CONTINUOUS | ES_DISPLAY_REQUIRED
            )
        except Exception:
            pass

    from .chrome_utils import activate_chrome
    activate_chrome()
    print("[FocusMode] Enabled")


def disable_focus_mode():
    """Release display-wake lock."""
    global _caffeinate_proc
    if IS_MAC:
        try:
            subprocess.run(["pkill", "caffeinate"], capture_output=True)
        except Exception:
            pass
        _caffeinate_proc = None
    elif IS_WINDOWS:
        try:
            import ctypes
            ES_CONTINUOUS = 0x80000000
            ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS)
        except Exception:
            pass
    print("[FocusMode] Disabled")
