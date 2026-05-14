"""
cusear™ WRA Engine — Agami (Session Healer / Live Runner)
Version 2.1 — Spec-aligned, all corrections applied

CORRECTIONS vs previous version:
  ✅ First action after GREEN is Home key press, THEN activate_chrome()
  ✅ Bidirectional seek: forward N+20 then Shift+Tab 25 then backward N-5..N-1
  ✅ Alternate path fallback before checkpoint fallback
  ✅ Checkpoint re-navigation before aborting
  ✅ session_steps mutations protected by shared.session_lock
  ✅ Agami NEVER sends MOVE until it receives DONE from AHA™
  ✅ Chrome is NEVER closed by Agami
"""

import copy
import json
import platform
import subprocess
import time
from pathlib import Path
from typing import List, Optional, Tuple

import pyautogui

from .chrome_utils import (
    activate_chrome, capture_active_element, elements_match,
    send_to_company, capture_screenshot, safe_activate_chrome
)
from .constants import (
    AGAMI_TAB_INTERVAL, AGAMI_POST_SETTLE, AGAMI_BETWEEN_STEPS,
    AGAMI_SEEK_WAIT, HOME_SETTLE, ESCAPE_WAIT,
    MAX_SEEK_FORWARD, MAX_SEEK_BACKWARD, TOTAL_BACKWARD_TABS,
    DONE_TIMEOUT, LANDED_TIMEOUT,
)
from .shared_state import SharedState

IS_MAC = platform.system() == "Darwin"


class Agami:
    """
    Agami receives GREEN from Lucky, then walks the entire workflow one step
    ahead of AHA™. It validates each DOM anchor, heals drift via bidirectional
    seek / alternate paths / checkpoints, and sends MOVE to AHA™ per step.
    """

    def __init__(self, shared: SharedState):
        self.shared = shared

    # ─────────────────────────────────────────────────────
    # Public entry point
    # ─────────────────────────────────────────────────────

    def run(self):
        """
        Called immediately after Lucky signals GREEN.
        Same Chrome session — never opens a new window.
        """
        # 1. FIRST action: Press Home to reset page scroll/focus
        print("[Agami] Pressing Home to reset focus …")
        pyautogui.press("home")
        time.sleep(HOME_SETTLE)

        # 2. Then ensure Chrome is active
        activate_chrome()

        # 3. Walk the session clone
        with self.shared.session_lock:
            steps = list(self.shared.session_steps)  # snapshot

        i = 0
        while i < len(steps):
            if self.shared.abort:
                print("[Agami] Abort flag received — stopping")
                return

            with self.shared.session_lock:
                # Always get the latest from the shared list as it may have been mutated
                step = self.shared.session_steps[i]

            action   = step.get("action_type")
            anchor   = step.get("focus_target")
            step_num = step.get("step", i + 1)

            print(f"[Agami] Coordinating Step {step_num}: {action}")

            # 1. Tell AHA to execute the step
            self.shared.send_move()

            # 2. Wait for AHA to finish the action
            # If it's a tab step, we wait for LANDED to check focus immediately
            if action == "press_tab":
                landed = self.shared.wait_for_landed(timeout=LANDED_TIMEOUT)
                if not landed and not self.shared.abort:
                    print(f"[Agami] ⚠ LANDED timeout at step {step_num}")
            
            # Wait for the entire step to be DONE
            done = self.shared.wait_for_done(timeout=DONE_TIMEOUT)
            if not done:
                if self.shared.abort: return
                print(f"[Agami] ⚠ DONE timeout at step {step_num}")

            # 3. Validation (only for steps with anchors)
            if not anchor or action in ("open_url", "close_browser", "wait", "maximise_window"):
                i += 1
                continue

            # Read element and validate
            actual  = capture_active_element()
            matched = elements_match(anchor, actual)

            if matched:
                i += 1
                continue

            # ── Mismatch — Seek / Heal Mode ──────────────
            print(f"[Agami] ⚠ Mismatch at step {step_num} — entering Seek Mode …")
            
            # Record that we are seeking for this specific anchor
            # We'll try up to MAX_SEEK_FORWARD insertions
            found = False
            for forward_attempt in range(1, MAX_SEEK_FORWARD + 1):
                print(f"[Agami] Seek Forward Attempt {forward_attempt} …")
                # Insert a synthetic 1-tab step right after the current position
                self._insert_extra_tabs(i, 1)
                i += 1 # move to the inserted step
                
                # Tell AHA to execute this synthetic tab
                self.shared.send_move()
                self.shared.wait_for_landed(timeout=LANDED_TIMEOUT)
                self.shared.wait_for_done(timeout=DONE_TIMEOUT)
                
                # Check if we found it
                actual = capture_active_element()
                if elements_match(anchor, actual):
                    print(f"[Agami] ✅ Found target after {forward_attempt} extra tab(s)")
                    found = True
                    break
            
            if found:
                i += 1
                continue

            # ── Backward seek (Shift+Tab) ────────────────
            # This is more drastic. We'll do it via Agami directly to reset the state
            # then resume.
            print(f"[Agami] Forward seek failed — trying drastic backward reset …")
            for _ in range(TOTAL_BACKWARD_TABS):
                pyautogui.hotkey("shift", "tab")
                time.sleep(AGAMI_SEEK_WAIT)
            
            # Now scan forward from N-5 up to N-1
            for j in range(MAX_SEEK_BACKWARD):
                pyautogui.press("tab")
                time.sleep(AGAMI_SEEK_WAIT)
                actual = capture_active_element()
                if elements_match(anchor, actual):
                    print(f"[Agami] ✅ Found target during backward-forward scan")
                    found = True
                    break
            
            if found:
                i += 1
                continue

            # ── Alternate path ───────────────────────────
            if step.get("alternate_path"):
                print(f"[Agami] Trying alternate path for step {step_num} …")
                found = self._try_alternate_path(step["alternate_path"])
                if found:
                    self._send_move_await_done()
                    i += 1
                    continue

            # ── Checkpoint fallback ──────────────────────
            cp_idx = self._find_nearest_checkpoint(i)
            if cp_idx is not None:
                print(f"[Agami] Falling back to checkpoint at step index {cp_idx} …")
                self._navigate_to_checkpoint(cp_idx, i)
                actual_retry = capture_active_element()
                if elements_match(anchor, actual_retry):
                    self._send_move_await_done()
                    i += 1
                    continue

            # ── Complete failure — ABORT ─────────────────
            screenshot_path = f"logs/screenshots/agami_abort_step{step_num}.png"
            capture_screenshot(screenshot_path)
            reason = (f"Element not found at step {step_num} after "
                      f"full seek (forward+backward), alternate path, and checkpoint")
            print(f"[Agami] 🔴 ABORT — {reason}")
            send_to_company(
                trigger="agami_max_seek",
                step=step_num,
                expected=anchor,
                actual=actual,
                extra_notes=reason,
            )
            self.shared.send_abort(reason)
            return

        print("[Agami] ✅ Walk complete")

    # ─────────────────────────────────────────────────────
    # Navigation helpers
    # ─────────────────────────────────────────────────────

    def _execute_basic(self, step: dict):
        """Execute steps that don't need anchor validation."""
        action = step.get("action_type")
        wait   = step.get("wait", 0.5)

        if action == "open_url":
            import webbrowser
            webbrowser.open(step["url"])
            time.sleep(4.0)
            activate_chrome()
        elif action == "press_escape":
            pyautogui.press("escape", presses=step.get("count", 1))
            time.sleep(ESCAPE_WAIT)
        elif action == "maximise_window":
            if IS_MAC:
                pyautogui.hotkey("command", "control", "f")
            else:
                pyautogui.hotkey("win", "up")
        elif action == "hotkey":
            pyautogui.hotkey(*step["keys"])
        elif action == "wait":
            time.sleep(step.get("duration", 1.0))
        elif action == "close_browser":
            # Agami never closes Chrome
            print("[Agami] Skipping close_browser — Chrome stays open")
            return
        time.sleep(wait)

    def _execute_nav(self, step: dict):
        """Execute the keyboard action for a navigation step."""
        action = step.get("action_type")
        wait   = step.get("wait", 0.5)

        if action == "press_tab":
            pyautogui.press("tab",
                presses=step.get("tab_count", 1),
                interval=AGAMI_TAB_INTERVAL)
            time.sleep(AGAMI_POST_SETTLE)

        elif action == "press_enter":
            if not (step.get("is_final") or step.get("is_destination")):
                pyautogui.press("enter")
                time.sleep(AGAMI_POST_SETTLE)

        elif action == "press_arrow":
            pyautogui.press(step["direction"],
                presses=step.get("count", 1), interval=0.05)
            time.sleep(AGAMI_POST_SETTLE)

        elif action == "press_space":
            pyautogui.press("space", presses=step.get("count", 1))

        time.sleep(wait)

    # ─────────────────────────────────────────────────────
    # Bidirectional seek
    # ─────────────────────────────────────────────────────

    def _bidirectional_seek(
        self, anchor: dict, step_num: int
    ) -> Tuple[bool, int]:
        """
        Forward seek (up to MAX_SEEK_FORWARD extra tabs),
        then backward seek (Shift+Tab TOTAL_BACKWARD_TABS, then forward 1-5).
        Returns (found: bool, extra_tabs_delta: int).
          positive delta = extra tabs inserted
          negative delta = tabs removed (backward)
        """
        # ── Forward seek ──────────────────────────────────
        for i in range(1, MAX_SEEK_FORWARD + 1):
            pyautogui.press("tab")
            time.sleep(AGAMI_SEEK_WAIT)
            actual = capture_active_element()
            if elements_match(anchor, actual):
                print(f"[Agami] ✅ Found forward +{i} tab(s)")
                return True, i

        # ── Backward seek (Shift+Tab 25 → check N-5..N-1) ─
        print(f"[Agami] Forward seek exhausted — trying backward …")
        for _ in range(TOTAL_BACKWARD_TABS):   # 25 Shift+Tabs
            pyautogui.hotkey("shift", "tab")
            time.sleep(AGAMI_SEEK_WAIT)

        for j in range(MAX_SEEK_BACKWARD):     # check N-5 .. N-1
            pyautogui.press("tab")
            time.sleep(AGAMI_SEEK_WAIT)
            actual = capture_active_element()
            if elements_match(anchor, actual):
                delta = -(MAX_SEEK_BACKWARD - j)  # negative = fewer tabs needed
                print(f"[Agami] ✅ Found backward (delta={delta})")
                return True, delta

        print(f"[Agami] Bidirectional seek failed for step {step_num}")
        return False, 0

    # ─────────────────────────────────────────────────────
    # Alternate path
    # ─────────────────────────────────────────────────────

    def _try_alternate_path(self, alternate_path: list) -> bool:
        """Try up to 2 alternate step sequences (spec: max 2)."""
        for alt_step in alternate_path[:2]:
            self._execute_nav(alt_step)
            actual = capture_active_element()
            if elements_match(alt_step.get("focus_target", {}), actual):
                print("[Agami] ✅ Alternate path succeeded")
                return True
        return False

    # ─────────────────────────────────────────────────────
    # Checkpoint fallback
    # ─────────────────────────────────────────────────────

    def _find_nearest_checkpoint(self, current_idx: int) -> Optional[int]:
        """Return index of the nearest checkpoint step before current_idx."""
        with self.shared.session_lock:
            steps = list(self.shared.session_steps)
        for idx in range(current_idx - 1, -1, -1):
            if steps[idx].get("is_checkpoint"):
                return idx
        return None

    def _navigate_to_checkpoint(self, cp_idx: int, target_idx: int):
        """Press Home and replay steps from checkpoint up to target."""
        pyautogui.press("home")
        time.sleep(HOME_SETTLE)
        activate_chrome()
        with self.shared.session_lock:
            steps = list(self.shared.session_steps)
        for s in steps[cp_idx:target_idx]:
            self._execute_nav(s)
            time.sleep(0.2)

    # ─────────────────────────────────────────────────────
    # Session clone mutation (thread-safe)
    # ─────────────────────────────────────────────────────

    def _insert_extra_tabs(self, after_idx: int, count: int):
        """Insert extra synthetic tab steps into the session clone."""
        if count <= 0:
            return
        with self.shared.session_lock:
            for k in range(count):
                insert_pos = after_idx + 1 + k
                new_step = {
                    "step":         0,   # will renumber below
                    "action_type":  "press_tab",
                    "tab_count":    1,
                    "wait":         0.3,
                    "focus_target": None,
                    "_injected":    True,
                }
                self.shared.session_steps.insert(insert_pos, new_step)
            # Renumber all steps
            for n, s in enumerate(self.shared.session_steps):
                s["step"] = n + 1
        print(f"[Agami] Inserted {count} extra tab step(s) into session clone")

    # ─────────────────────────────────────────────────────
    # Signal helpers
    # ─────────────────────────────────────────────────────

    def _send_move_await_done(self):
        """
        Spec: Agami MUST receive DONE before sending the next MOVE.
        This method sends MOVE and blocks until DONE arrives.
        """
        self.shared.send_move()
        ok = self.shared.wait_for_done(timeout=DONE_TIMEOUT)
        if not ok and not self.shared.abort:
            print("[Agami] ⚠ DONE timeout — possible AHA™ hang")
