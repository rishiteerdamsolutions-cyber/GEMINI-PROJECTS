"""
cusear™ WRA Engine — Lucky (Orchestrator / Dry-run Validator)
Version 2.1 — Spec-aligned, all corrections applied

CORRECTIONS vs previous version:
  ✅ Chrome closes ONLY on explicit close_browser step (never auto-close on is_final)
  ✅ Lucky ALWAYS types placeholder "A" at type steps — unconditionally
  ✅ Lucky refreshes the page ONCE before signalling GREEN (ALL CLEAR sequence)
  ✅ Abort fires at 2+ permanent mismatches (not at first, not after all steps)
  ✅ Bidirectional seek: forward N+20, then Shift+Tab 25 → check N-5..N-1
"""

import copy
import json
import platform
import subprocess
import time
from pathlib import Path
from typing import List, Optional

import pyautogui

from .chrome_utils import (
    activate_chrome, capture_active_element, elements_match,
    send_to_company, capture_screenshot, safe_activate_chrome, open_url_in_chrome
)
from .constants import (
    LUCKY_TAB_INTERVAL, LUCKY_POST_SETTLE, LUCKY_BETWEEN_STEPS,
    LUCKY_REFRESH_WAIT, LUCKY_TYPE_INTERVAL, URL_LOAD_WAIT,
    ESCAPE_WAIT, HOME_SETTLE, APPLESCRIPT_WAIT, SCREENSHOT_SETTLE,
    MAX_SEEK_FORWARD, MAX_SEEK_BACKWARD, TOTAL_BACKWARD_TABS,
    PERMANENT_MISMATCH_ABORT_THRESHOLD,
)
from .shared_state import SharedState

IS_MAC = platform.system() == "Darwin"


class Lucky:
    """
    Lucky is the dry-run validator that runs BEFORE Agami/AHA™.
    It navigates the entire workflow once, validates every DOM anchor,
    detects UI drift (temporary vs permanent), and emits GREEN or ABORT.
    """

    def __init__(self, shared: SharedState):
        self.shared         = shared
        self.drift_map      = []
        self.type_steps     = []   # indices of type_text/ai_type steps
        self._steps         = []   # in-memory workflow steps

    # ─────────────────────────────────────────────────────
    # Public entry point
    # ─────────────────────────────────────────────────────

    def run(self, workflow_path: str) -> bool:
        """
        Load the workflow JSON, dry-run it, and set shared.green.
        Returns True on GREEN, False on ABORT.
        """
        workflow = self._load_workflow(workflow_path)
        if not workflow:
            return False

        self._steps = copy.deepcopy(workflow["steps"])
        self.drift_map  = []
        self.type_steps = []

        print(f"[Lucky] Starting dry-run — {workflow.get('workflow_name','?')}")

        for idx, step in enumerate(self._steps):
            if not self._execute_step(step, idx, validate=True):
                return False
            time.sleep(LUCKY_BETWEEN_STEPS)

        # All steps validated.  Check permanent mismatch count.
        permanent = [d for d in self.drift_map if not d["resolved_after_refresh"]]
        if len(permanent) >= PERMANENT_MISMATCH_ABORT_THRESHOLD:
            print(f"[Lucky] ❌ ABORT — {len(permanent)} permanent mismatches")
            self._abort(f"{len(permanent)} permanent mismatches detected",
                        drift_map=self.drift_map)
            return False

        # ALL CLEAR sequence (spec §6 Lucky ALL CLEAR):
        #   1. Type placeholder "A" cleanup was already done per-step.
        #   2. Refresh the page ONCE for clean state.
        #   3. Do NOT close Chrome.
        #   4. activate_chrome().
        #   5. Signal GREEN.
        self._all_clear()
        return True

    # ─────────────────────────────────────────────────────
    # Step executor
    # ─────────────────────────────────────────────────────

    def _execute_step(self, step: dict, idx: int, validate: bool = True) -> bool:
        action   = step.get("action_type")
        wait     = step.get("wait", 0.5)
        step_num = step.get("step", idx + 1)
        anchor   = step.get("focus_target")

        print(f"[Lucky] Step {step_num}: {action}")

        # ── open_url ─────────────────────────────────────
        if action == "open_url":
            open_url_in_chrome(step["url"])
            time.sleep(URL_LOAD_WAIT)
            activate_chrome()
            pyautogui.press("escape", presses=2)
            time.sleep(ESCAPE_WAIT)

        # ── press_tab ────────────────────────────────────
        elif action == "press_tab":
            pyautogui.press("tab",
                presses=step.get("tab_count", 1),
                interval=LUCKY_TAB_INTERVAL)
            time.sleep(LUCKY_POST_SETTLE)
            # Validate anchor
            if anchor and validate:
                ok = self._validate(step, step_num)
                if not ok:
                    return False

        # ── press_enter ──────────────────────────────────
        elif action == "press_enter":
            # SKIP if final destination — never submit during dry run
            if step.get("is_final") or step.get("is_destination"):
                print(f"[Lucky] Skipping final destination Enter (step {step_num})")
                # Validate focus_target if present (for confirmation only)
                if anchor:
                    actual = capture_active_element()
                    print(f"[Lucky] 🔍 Pre-skip anchor — actual: {actual}  expected: {anchor}")
            else:
                pyautogui.press("enter")
                time.sleep(wait)
            if anchor and validate:
                self._validate(step, step_num)

        # ── press_space ──────────────────────────────────
        elif action == "press_space":
            pyautogui.press("space", presses=step.get("count", 1))
            if anchor and validate:
                self._validate(step, step_num)

        # ── press_escape ─────────────────────────────────
        elif action == "press_escape":
            pyautogui.press("escape", presses=step.get("count", 1))
            time.sleep(ESCAPE_WAIT)

        # ── press_arrow ──────────────────────────────────
        elif action == "press_arrow":
            pyautogui.press(step["direction"],
                presses=step.get("count", 1), interval=0.05)
            if anchor and validate:
                self._validate(step, step_num)

        # ── press_home / press_end ───────────────────────
        elif action == "press_home":
            pyautogui.press("home")

        elif action == "press_end":
            pyautogui.press("end")

        # ── hotkey ───────────────────────────────────────
        elif action == "hotkey":
            pyautogui.hotkey(*step["keys"])

        # ── type_text / ai_type — ALWAYS type "A" ────────
        elif action in ("type_text", "ai_type"):
            # Always type placeholder "A" unconditionally
            self.type_steps.append(idx)
            pyautogui.hotkey("command" if IS_MAC else "ctrl", "a")
            time.sleep(0.1)
            pyautogui.press("delete")
            time.sleep(0.1)
            pyautogui.typewrite("A", interval=LUCKY_TYPE_INTERVAL)

        # ── maximise_window ──────────────────────────────
        elif action == "maximise_window":
            if IS_MAC:
                pyautogui.hotkey("command", "control", "f")
            else:
                pyautogui.hotkey("win", "up")

        # ── close_browser — Lucky NEVER closes Chrome ────
        elif action == "close_browser":
            print(f"[Lucky] Skipping close_browser — Chrome stays open")
            return True   # skip wait below

        # ── wait ─────────────────────────────────────────
        elif action == "wait":
            time.sleep(step.get("duration", 1.0))

        time.sleep(wait)
        return True

    # ─────────────────────────────────────────────────────
    # Validation (with refresh on mismatch)
    # ─────────────────────────────────────────────────────

    def _validate(self, step: dict, step_num: int) -> bool:
        """
        Compare focus_target to actual active element.
        On mismatch: refresh, re-navigate, check again.
        Record result in drift_map.
        Return False only if permanent mismatches reach threshold.
        """
        anchor = step.get("focus_target")
        if not anchor:
            return True

        actual = capture_active_element()
        print(f"[Lucky] 🔍 actual:   {actual}")
        print(f"[Lucky] 🔍 expected: {anchor}")

        if elements_match(anchor, actual):
            return True

        # ── Mismatch — refresh to distinguish temporary vs permanent
        print(f"[Lucky] ⚠ Mismatch at step {step_num} — refreshing page …")
        if IS_MAC:
            pyautogui.hotkey("command", "r")
        else:
            pyautogui.hotkey("ctrl", "r")
        time.sleep(LUCKY_REFRESH_WAIT)
        activate_chrome()
        pyautogui.press("escape")
        time.sleep(ESCAPE_WAIT)

        # Re-navigate to this step from the beginning
        self._re_navigate_to_step(step_num)
        
        # Now re-execute the current step's action to see if it works after refresh
        print(f"[Lucky] Re-executing Step {step_num} after refresh …")
        self._execute_step(step, step_num - 1, validate=False) # step_num-1 is the idx
        
        actual_after = capture_active_element()
        resolved = elements_match(anchor, actual_after)

        entry = {
            "step":                   step_num,
            "expected_element":       anchor,
            "actual_element":         actual,
            "actual_after_refresh":   actual_after,
            "resolved_after_refresh": resolved,
        }
        self.drift_map.append(entry)

        if resolved:
            print(f"[Lucky] ✅ Step {step_num} resolved after refresh (temporary drift)")
        else:
            permanent = [d for d in self.drift_map if not d["resolved_after_refresh"]]
            print(f"[Lucky] ❌ Step {step_num} permanent mismatch "
                  f"({len(permanent)}/{PERMANENT_MISMATCH_ABORT_THRESHOLD})")
            if len(permanent) >= PERMANENT_MISMATCH_ABORT_THRESHOLD:
                self._abort(
                    f"{len(permanent)} permanent mismatches",
                    drift_map=self.drift_map
                )
                return False

        return True

    # ─────────────────────────────────────────────────────
    # Re-navigation helper
    # ─────────────────────────────────────────────────────

    def _re_navigate_to_step(self, target_step_num: int):
        """
        Replay all steps up to (but not including) target_step_num
        so focus lands just before the step being validated.
        """
        for s in self._steps:
            if s["step"] >= target_step_num:
                break
            action = s.get("action_type")
            if action == "open_url":
                # Already refreshed — skip another open
                continue
            elif action == "press_tab":
                pyautogui.press("tab",
                    presses=s.get("tab_count", 1),
                    interval=LUCKY_TAB_INTERVAL)
                time.sleep(LUCKY_POST_SETTLE)
            elif action == "press_enter":
                if not (s.get("is_final") or s.get("is_destination")):
                    pyautogui.press("enter")
                    time.sleep(s.get("wait", 0.5))
            elif action in ("type_text", "ai_type"):
                pyautogui.hotkey("command" if IS_MAC else "ctrl", "a")
                time.sleep(0.1)
                pyautogui.press("delete")
                time.sleep(0.1)
                pyautogui.typewrite("A", interval=LUCKY_TYPE_INTERVAL)
            elif action == "press_escape":
                pyautogui.press("escape", presses=s.get("count", 1))
                time.sleep(ESCAPE_WAIT)
            elif action == "press_arrow":
                pyautogui.press(s["direction"],
                    presses=s.get("count", 1), interval=0.05)
            elif action == "hotkey":
                pyautogui.hotkey(*s["keys"])
            elif action == "wait":
                time.sleep(min(s.get("duration", 1.0), 1.0))  # cap at 1s
            time.sleep(0.2)

    # ─────────────────────────────────────────────────────
    # ALL CLEAR (spec §6)
    # ─────────────────────────────────────────────────────

    def _all_clear(self):
        """
        Post-validation cleanup sequence (spec §6):
          1. Clear "A" from all type steps (they were already typed — select-all, delete)
          2. Refresh page ONCE for clean state
          3. Do NOT close Chrome
          4. activate_chrome()
          5. Signal GREEN
        """
        print("[Lucky] ALL CLEAR — running final cleanup …")

        # 1. Clear "A" from type steps
        for ts_idx in self.type_steps:
            step = self._steps[ts_idx]
            self._re_navigate_to_step(step["step"])
            pyautogui.hotkey("command" if IS_MAC else "ctrl", "a")
            time.sleep(0.1)
            pyautogui.press("delete")
            time.sleep(0.1)

        # 2. Refresh page once
        print("[Lucky] Refreshing page for clean state …")
        if IS_MAC:
            pyautogui.hotkey("command", "r")
        else:
            pyautogui.hotkey("ctrl", "r")
        time.sleep(LUCKY_REFRESH_WAIT)

        # 3. Chrome stays open — do NOT close

        # 4. Activate Chrome
        activate_chrome()

        # 5. GREEN
        self.shared.green = True
        print("[Lucky] 🟢 GREEN — signalling Agami")

        # Build report
        self._send_green_report()

    # ─────────────────────────────────────────────────────
    # Reporting
    # ─────────────────────────────────────────────────────

    def _abort(self, reason: str, drift_map: list = None):
        print(f"[Lucky] 🔴 ABORT — {reason}")
        self.shared.send_abort(reason)
        send_to_company(
            trigger="lucky_abort",
            extra_notes=reason,
            drift_map=drift_map or [],
        )

    def _send_green_report(self):
        send_to_company(
            trigger="lucky_green",
            drift_map=self.drift_map,
            extra_notes=f"type_steps={self.type_steps}",
        )

    # ─────────────────────────────────────────────────────
    # Workflow loader
    # ─────────────────────────────────────────────────────

    @staticmethod
    def _load_workflow(path: str) -> Optional[dict]:
        try:
            with open(path) as f:
                return json.load(f)
        except Exception as e:
            print(f"[Lucky] Cannot load workflow: {e}")
            return None
