"""
cusear™ WRA Engine — Mouse Guard
Version 2.1

Watches for mouse movement and silently restores Chrome focus.
Does NOT move the mouse, does NOT block mouse input.
"""

import threading
import time
import pyautogui

from .chrome_utils import activate_chrome


class MouseGuard:
    """Daemon thread that restores Chrome focus whenever the mouse moves."""

    def __init__(self, poll_interval: float = 0.1):
        self._running       = False
        self._thread        = None
        self._last_pos      = None
        self._poll_interval = poll_interval

    def start(self):
        self._last_pos = pyautogui.position()
        self._running  = True
        self._thread   = threading.Thread(
            target=self._watch, daemon=True, name="mouse-guard"
        )
        self._thread.start()
        print("[MouseGuard] Started")

    def stop(self):
        self._running = False
        print("[MouseGuard] Stopped")

    def _watch(self):
        while self._running:
            try:
                current = pyautogui.position()
                if current != self._last_pos:
                    # Mouse moved — silently restore Chrome focus
                    activate_chrome()
                    self._last_pos = current
            except Exception:
                pass
            time.sleep(self._poll_interval)
