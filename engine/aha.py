"""
cusear™ WRA Engine — AHA™ (Artificial Human Agent / Payload Executor)
Version 2.1 — Spec-aligned, all corrections applied

CORRECTIONS vs previous version:
  ✅ Chrome closes ONLY on explicit close_browser step (never on is_final)
  ✅ is_final press_enter → press Enter, capture screenshot, notify success
     but DO NOT close Chrome
  ✅ AHA™ only RECEIVES MOVE — never sends MOVE
  ✅ DONE is sent ONLY after step completion — never premature
"""

import copy
import json
import platform
import subprocess
import time
import webbrowser
from pathlib import Path
from typing import Optional

import pyautogui

from .chrome_utils import (
    activate_chrome, capture_screenshot, send_to_company
)
from .constants import (
    AHA_TAB_INTERVAL, AHA_POST_SETTLE, AHA_BETWEEN_STEPS, AHA_TYPE_INTERVAL,
    URL_LOAD_WAIT, ESCAPE_WAIT, HOME_SETTLE, MOVE_TIMEOUT,
)
from .shared_state import SharedState

IS_MAC = platform.system() == "Darwin"


class AHA:
    """
    AHA™ is the payload executor. It waits for MOVE from Agami,
    executes the concrete step action (typing real content, clicking, etc.),
    then sends DONE (and LANDED for tab steps).
    """

    def __init__(self, shared: SharedState, content_map: dict = None):
        self.shared      = shared
        self.content_map = content_map or {}

    # ─────────────────────────────────────────────────────
    # Public entry point
    # ─────────────────────────────────────────────────────

    def run(self) -> bool:
        """Walk the session clone, waiting for MOVE before each step."""
        i = 0
        while True:
            # 1. Get the next step under lock
            with self.shared.session_lock:
                if i >= len(self.shared.session_steps):
                    break
                step = self.shared.session_steps[i]

            if self.shared.abort:
                reason = self.shared.abort_reason
                print(f"[AHA™] Abort received — {reason}")
                self._notify_failure(reason)
                return False

            step_num = step.get("step", i + 1)

            # 2. Wait for MOVE from Agami
            signal = self.shared.wait_for_move(timeout=MOVE_TIMEOUT)

            if signal == "TIMEOUT":
                msg = f"MOVE timeout at step {step_num}"
                print(f"[AHA™] ⚠ {msg}")
                capture_screenshot(
                    f"logs/screenshots/aha_timeout_step{step_num}.png")
                send_to_company(trigger="move_timeout", step=step_num,
                                extra_notes=msg)
                self.shared.send_abort(msg)
                self._notify_failure(msg)
                return False

            if signal == "ABORT":
                self._notify_failure(self.shared.abort_reason)
                return False

            # 3. Execute the step
            try:
                self._execute(step, step_num, i)
            except Exception as e:
                msg = str(e)
                print(f"[AHA™] ❌ Exception at step {step_num}: {msg}")
                capture_screenshot(
                    f"logs/screenshots/aha_error_step{step_num}.png")
                send_to_company(trigger="runtime_exception",
                                step=step_num, extra_notes=msg)
                self._notify_failure(msg)
                return False

            time.sleep(AHA_BETWEEN_STEPS)
            i += 1

        return True

    # ─────────────────────────────────────────────────────
    # Step executor
    # ─────────────────────────────────────────────────────

    def _execute(self, step: dict, step_num: int, idx: int):
        action = step.get("action_type")

        print(f"[AHA™] Step {step_num}: {action}")

        # ── open_url ─────────────────────────────────────
        if action == "open_url":
            webbrowser.open(step["url"])
            time.sleep(URL_LOAD_WAIT)
            activate_chrome()
            pyautogui.press("escape", presses=2)
            time.sleep(ESCAPE_WAIT)
            if IS_MAC:
                pyautogui.hotkey("command", "control", "f")
            else:
                pyautogui.hotkey("win", "up")
            time.sleep(0.5)
            pyautogui.press("escape", presses=2)
            time.sleep(ESCAPE_WAIT)
            pyautogui.press("tab")
            time.sleep(AHA_POST_SETTLE)
            self.shared.send_landed()
            self.shared.send_done()

        # ── press_tab ────────────────────────────────────
        elif action == "press_tab":
            pyautogui.press("tab",
                presses=step.get("tab_count", 1),
                interval=AHA_TAB_INTERVAL)
            time.sleep(AHA_POST_SETTLE)
            self.shared.send_landed()
            self.shared.send_done()

        # ── press_enter ──────────────────────────────────
        elif action == "press_enter":
            pyautogui.press("enter")
            time.sleep(AHA_POST_SETTLE)

            if step.get("is_final") or step.get("is_destination"):
                # Post is live — capture screenshot and notify success
                time.sleep(1.0)
                capture_screenshot(
                    f"logs/screenshots/aha_success_step{step_num}.png")
                send_to_company(trigger="post_success", step=step_num)
                self._notify_success()
                # DO NOT close Chrome here — only close_browser step does that

            self.shared.send_done()

        # ── press_space ──────────────────────────────────
        elif action == "press_space":
            pyautogui.press("space", presses=step.get("count", 1))
            self.shared.send_done()

        # ── press_escape ─────────────────────────────────
        elif action == "press_escape":
            pyautogui.press("escape", presses=step.get("count", 1))
            time.sleep(ESCAPE_WAIT)
            self.shared.send_done()

        # ── press_arrow ──────────────────────────────────
        elif action == "press_arrow":
            pyautogui.press(step["direction"],
                presses=step.get("count", 1), interval=0.05)
            self.shared.send_done()

        # ── press_home ───────────────────────────────────
        elif action == "press_home":
            pyautogui.press("home")
            self.shared.send_done()

        # ── press_end ────────────────────────────────────
        elif action == "press_end":
            pyautogui.press("end")
            self.shared.send_done()

        # ── hotkey ───────────────────────────────────────
        elif action == "hotkey":
            pyautogui.hotkey(*step["keys"])
            self.shared.send_done()

        # ── type_text / ai_type ──────────────────────────
        elif action in ("type_text", "ai_type"):
            # Clear Lucky's "A" placeholder, then type real content
            if IS_MAC:
                pyautogui.hotkey("command", "a")
            else:
                pyautogui.hotkey("ctrl", "a")
            time.sleep(0.1)
            pyautogui.press("delete")
            time.sleep(0.1)
            content = self._get_content(step, idx)
            pyautogui.typewrite(content, interval=AHA_TYPE_INTERVAL)
            self.shared.send_done()

        # ── maximise_window ──────────────────────────────
        elif action == "maximise_window":
            if IS_MAC:
                pyautogui.hotkey("command", "control", "f")
            else:
                pyautogui.hotkey("win", "up")
            self.shared.send_done()

        # ── close_browser — ONLY this step closes Chrome ─
        elif action == "close_browser":
            print("[AHA™] Closing Chrome …")
            if IS_MAC:
                subprocess.run(
                    ["osascript", "-e",
                     'tell application "Google Chrome" to close every window'],
                    timeout=3, capture_output=True
                )
            else:
                subprocess.run(
                    ["taskkill", "/IM", "chrome.exe", "/F"],
                    capture_output=True, timeout=5
                )
            self.shared.send_done()

        # ── wait ─────────────────────────────────────────
        elif action == "wait":
            time.sleep(step.get("duration", 1.0))
            self.shared.send_done()

    # ─────────────────────────────────────────────────────
    # Content resolution
    # ─────────────────────────────────────────────────────

    def _get_content(self, step: dict, idx: int) -> str:
        """Return real content from content_map or step value."""
        # Try step index first, then step number, then inline value
        content = (
            self.content_map.get(idx)
            or self.content_map.get(step.get("step"))
            or step.get("value", "")
            or step.get("type_text", "")
            or ""
        )
        return str(content)

    # ─────────────────────────────────────────────────────
    # Notifications
    # ─────────────────────────────────────────────────────

    def _notify_success(self):
        """WhatsApp / in-app success notification."""
        print("[AHA™] ✅ Post is live!")
        # TODO: integrate WhatsApp API notification

    def _notify_failure(self, reason: str):
        """WhatsApp / in-app failure notification."""
        print(f"[AHA™] ❌ Run failed: {reason}")
        # TODO: integrate WhatsApp API notification
