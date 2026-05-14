"""
rekky_guardian.py
-----------------
Fits into your existing cusear™ workflow runner in dashboard.py.

HOW IT WORKS:
  1. After each workflow step executes, the runner calls:
         rekky_guardian.verify_next_step(workflow, current_step_index)
  2. During the existing wait period, rekky:
         - Presses Tab once (real keypress via pyautogui)
         - Captures the newly focused element via AppleScript/JS
         - Compares against the expected element for the NEXT step
         - If match   → returns PROCEED
         - If no match → tries up to MAX_SEEK_TABS more tabs to find it
         - If found   → returns PROCEED  (element was just offset)
         - If not found → returns STOP
  3. Workflow runner acts on the returned signal.

INTEGRATION IN dashboard.py (minimal change):
  ─────────────────────────────────────────────
  import rekky_guardian

  for i, step in enumerate(steps):
      execute_step(step)                          # your existing runner

      if i < len(steps) - 1:                      # not the last step
          signal = rekky_guardian.verify_next_step(steps, i)
          if signal == rekky_guardian.STOP:
              send_whatsapp_alert(signal.reason)
              break                               # halt workflow

      time.sleep(step.get("wait", 3))             # your existing wait
  ─────────────────────────────────────────────
"""

import time
import json
import subprocess
import pyautogui

# ── Signals ────────────────────────────────────────────────────────────────

PROCEED = "PROCEED"
STOP    = "STOP"

# How many extra tabs to attempt when element is not found at first check
MAX_SEEK_TABS = 5

# Seconds to wait after each seek tab before re-reading the DOM
SEEK_WAIT_MS = 0.15   # 150 ms — fast, non-disruptive


# ── AppleScript / JS element capture (your existing rekky approach) ─────────

APPLESCRIPT_TEMPLATE = """
tell application "Google Chrome"
    set theResult to execute active tab of front window javascript "
        (function() {{
            var el = document.activeElement;
            if (!el || el === document.body) return JSON.stringify({{tagName:'',text:'',id:'',className:'',role:''}});
            var text = (el.innerText || el.value || el.getAttribute('aria-label') || '').trim().substring(0,100);
            return JSON.stringify({{
                tagName : el.tagName.toLowerCase(),
                text    : text,
                id      : el.id || '',
                className: el.className || '',
                role    : el.getAttribute('role') || ''
            }});
        }})()
    "
    return theResult
end tell
"""

def _capture_active_element():
    """
    Runs the AppleScript and returns a dict with keys:
      tagName, text, id, className, role
    Returns None on any error.
    """
    try:
        result = subprocess.run(
            ["osascript", "-e", APPLESCRIPT_TEMPLATE],
            capture_output=True,
            text=True,
            timeout=3
        )
        raw = result.stdout.strip()
        if not raw:
            return None
        return json.loads(raw)
    except Exception as e:
        print(f"[rekky] element capture error: {e}")
        return None


# ── Element comparison ──────────────────────────────────────────────────────

def _elements_match(expected: dict, actual: dict) -> bool:
    """
    Compares tagName and text from the workflow's focus_target
    against what rekky just captured.

    Matching rules:
      - tagName must match exactly (case-insensitive)
      - text:  if expected text is non-empty, actual must CONTAIN it
                (handles slight dynamic text changes like emoji prefixes)
    """
    if not expected or not actual:
        return False

    tag_ok  = expected.get("tagName", "").lower() == actual.get("tagName", "").lower()

    exp_text = expected.get("text", "").strip()
    act_text = actual.get("text", "").strip()

    if exp_text:
        # Partial match — actual must contain the key part of expected text
        text_ok = exp_text.lower() in act_text.lower() or act_text.lower() in exp_text.lower()
    else:
        text_ok = True   # no text expectation → tag match is enough

    return tag_ok and text_ok


# ── Result object ───────────────────────────────────────────────────────────

class RekkyResult:
    def __init__(self, signal: str, reason: str = "", extra_tabs: int = 0,
                 expected: dict = None, actual: dict = None):
        self.signal     = signal       # PROCEED or STOP
        self.reason     = reason
        self.extra_tabs = extra_tabs   # how many seek tabs were needed
        self.expected   = expected
        self.actual     = actual

    def __eq__(self, other):
        if isinstance(other, str):
            return self.signal == other
        return self.signal == other.signal

    def __repr__(self):
        return f"RekkyResult({self.signal}, reason='{self.reason}', extra_tabs={self.extra_tabs})"


# ── Main verification function ──────────────────────────────────────────────

def verify_next_step(steps: list, current_step_index: int) -> RekkyResult:
    """
    Called by dashboard.py AFTER executing step[current_step_index]
    and BEFORE the wait sleep.

    Checks that the element for step[current_step_index + 1] is reachable
    and matches what was recorded.

    Returns RekkyResult with signal PROCEED or STOP.
    """
    next_index = current_step_index + 1

    # ── Nothing to check after last step ──
    if next_index >= len(steps):
        return RekkyResult(PROCEED, reason="last step, no verification needed")

    next_step = steps[next_index]
    focus_target = next_step.get("focus_target")

    # ── Step has no recorded focus_target → skip silently ──
    if not focus_target:
        print(f"[rekky] step {next_step.get('step','?')}: no focus_target recorded, skipping check")
        return RekkyResult(PROCEED, reason="no focus_target in step, skipping")

    step_label = f"step {next_step.get('step','?')} ({next_step.get('action_type','')})"

    print(f"[rekky] verifying next: {step_label}")
    print(f"[rekky] expected → tagName='{focus_target.get('tagName')}' text='{focus_target.get('text','')[:60]}'")

    # ── Press Tab once to peek at the next element ──
    pyautogui.press("tab")
    time.sleep(SEEK_WAIT_MS)

    actual = _capture_active_element()

    if actual:
        print(f"[rekky] found   → tagName='{actual.get('tagName')}' text='{actual.get('text','')[:60]}'")

    # ── First check — happy path ──
    if _elements_match(focus_target, actual):
        print(f"[rekky] ✅ MATCH on first tab — {step_label}")
        return RekkyResult(
            PROCEED,
            reason=f"element matched on first tab for {step_label}",
            extra_tabs=0,
            expected=focus_target,
            actual=actual
        )

    # ── No match — seek forward up to MAX_SEEK_TABS ──
    print(f"[rekky] ⚠️  no match on first tab, seeking up to {MAX_SEEK_TABS} more tabs...")

    for seek_attempt in range(1, MAX_SEEK_TABS + 1):
        pyautogui.press("tab")
        time.sleep(SEEK_WAIT_MS)

        actual = _capture_active_element()

        if actual:
            print(f"[rekky] seek {seek_attempt}/{MAX_SEEK_TABS} → tagName='{actual.get('tagName')}' text='{actual.get('text','')[:60]}'")

        if _elements_match(focus_target, actual):
            print(f"[rekky] ✅ MATCH after {seek_attempt} extra tab(s) — {step_label}")
            return RekkyResult(
                PROCEED,
                reason=f"element found after {seek_attempt} extra seek tab(s) for {step_label}",
                extra_tabs=seek_attempt,
                expected=focus_target,
                actual=actual
            )

    # ── Element not found within seek budget ──
    reason = (
        f"Element NOT found for {step_label} after 1 initial + {MAX_SEEK_TABS} seek tabs. "
        f"Expected tagName='{focus_target.get('tagName')}' text='{focus_target.get('text','')[:60]}'. "
        f"Last seen tagName='{actual.get('tagName') if actual else 'N/A'}' "
        f"text='{actual.get('text','')[:60] if actual else 'N/A'}'."
    )
    print(f"[rekky] ❌ STOP — {reason}")

    return RekkyResult(
        STOP,
        reason=reason,
        extra_tabs=MAX_SEEK_TABS,
        expected=focus_target,
        actual=actual
    )


# ── Destination / Final step tagging helpers ────────────────────────────────

def is_destination_step(step: dict) -> bool:
    """Returns True if this step is tagged as the destination (post button etc)."""
    return step.get("is_destination", False) or step.get("tag") == "destination"

def is_final_step(step: dict) -> bool:
    """Returns True if this step is tagged as the final step."""
    return step.get("is_final", False) or step.get("tag") == "final"


# ── Workflow step JSON example (add these fields to your existing steps) ─────
#
#  {
#    "step": 6,
#    "action_type": "press_enter",
#    "tab_count": 0,
#    "tag": "destination",          ← marks this as the post/submit button step
#    "is_destination": true,
#    "focus_target": {
#      "tagName": "button",
#      "text": "Post",
#      "id": "",
#      "className": "",
#      "role": "button"
#    }
#  }
#
#  {
#    "step": 7,
#    "action_type": "close_browser",
#    "tag": "final",                ← marks this as the last step
#    "is_final": true,
#    "focus_target": null
#  }
#
# ───────────────────────────────────────────────────────────────────────────
