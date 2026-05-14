"""
cusear™ WRA Engine — Chrome / OS Utilities
Version 2.1

Handles:
  • Active-element capture (AppleScript on macOS, UI Automation on Windows)
  • Chrome focus activation and focus-check
  • Screenshot capture
  • Company reporting
"""

import json
import os
import platform
import socket
import subprocess
import time
import uuid
import hashlib
from pathlib import Path

import pyautogui

from .constants import APPLESCRIPT_WAIT, SCREENSHOT_SETTLE, COMPANY_ENDPOINT

IS_MAC     = platform.system() == "Darwin"
IS_WINDOWS = platform.system() == "Windows"

# ─────────────────────────────────────────────────────────
# AppleScript template (macOS)
# ─────────────────────────────────────────────────────────
_APPLESCRIPT = """
tell application "Google Chrome"
    if not (exists window 1) then return "{}"
    set jsCode to "(function(){\\
        var el=document.activeElement;\\
        if(!el||el===document.body)\\
            return JSON.stringify({tagName:'',text:'',id:'',className:'',role:''});\\
        var txt=(el.innerText||el.value||el.getAttribute('aria-label')||'').trim().substring(0,100);\\
        return JSON.stringify({\\
            tagName:el.tagName.toLowerCase(),\\
            text:txt,\\
            id:el.id||'',\\
            className:el.className||'',\\
            role:el.getAttribute('role')||''\\
        });\\
    })();"
    try
        set result to execute active tab of window 1 javascript jsCode
        return result
    on error
        return "{}"
    end try
end tell
"""


def capture_active_element() -> dict:
    """Return the active DOM element as a dict {tagName, text, id, className, role}.
    Works on macOS (AppleScript) and Windows (UI Automation).
    Returns {} on any failure.
    """
    if IS_MAC:
        return _capture_mac()
    elif IS_WINDOWS:
        return _capture_windows()
    return {}


def _capture_mac() -> dict:
    try:
        result = subprocess.run(
            ["osascript", "-e", _APPLESCRIPT],
            capture_output=True, text=True, timeout=4
        )
        raw = result.stdout.strip()
        if not raw or raw == "{}":
            return {}
        return json.loads(raw)
    except Exception:
        return {}


def _capture_windows() -> dict:
    """Use Windows UI Automation (comtypes) to get the active Chrome element."""
    try:
        import comtypes.client
        import comtypes.gen.UIAutomationClient as UIA

        uia = comtypes.client.CreateObject(
            "{ff48dba4-60ef-4201-aa87-54103eef594e}",
            interface=UIA.IUIAutomation
        )
        focused = uia.GetFocusedElement()
        if focused is None:
            return {}

        tag  = focused.CurrentControlType   # int — not a tagName but usable
        name = focused.CurrentName or ""
        aid  = focused.CurrentAutomationId or ""
        cls  = focused.CurrentClassName or ""
        # Map common ControlType ints to rough HTML tag equivalents
        _type_map = {50000: "button", 50004: "button", 50021: "input",
                     50020: "div", 50025: "a",    50033: "div"}
        tag_name = _type_map.get(tag, "div")
        return {
            "tagName":   tag_name,
            "text":      name.strip()[:100],
            "id":        aid,
            "className": cls,
            "role":      tag_name,
        }
    except Exception:
        return {}


# ─────────────────────────────────────────────────────────
# Chrome focus helpers
# ─────────────────────────────────────────────────────────

def activate_chrome():
    """Bring Google Chrome to the foreground."""
    try:
        if IS_MAC:
            subprocess.run(
                ["osascript", "-e", 'tell application "Google Chrome" to activate'],
                timeout=3, capture_output=True
            )
        elif IS_WINDOWS:
            import pygetwindow as gw
            wins = gw.getWindowsWithTitle("Google Chrome")
            if wins:
                wins[0].activate()
        time.sleep(0.3)
    except Exception:
        pass


def open_url_in_chrome(url: str):
    """Open a URL specifically in Google Chrome."""
    try:
        if IS_MAC:
            subprocess.run(["open", "-a", "Google Chrome", url])
        else:
            import webbrowser
            webbrowser.open(url)
    except Exception:
        import webbrowser
        webbrowser.open(url)


def chrome_is_focused() -> bool:
    """Return True if Chrome currently has OS focus."""
    try:
        if IS_MAC:
            result = subprocess.run(
                ["osascript", "-e",
                 'tell application "System Events" to get name of '
                 'first process whose frontmost is true'],
                capture_output=True, text=True, timeout=3
            )
            return "Chrome" in result.stdout
        elif IS_WINDOWS:
            import pygetwindow as gw
            active = gw.getActiveWindow()
            return active is not None and "Chrome" in (active.title or "")
    except Exception:
        pass
    return True   # assume focused on unknown OS


def safe_activate_chrome():
    """Only activate if Chrome is not already in focus."""
    if not chrome_is_focused():
        activate_chrome()
        time.sleep(0.3)


# ─────────────────────────────────────────────────────────
# Screenshot
# ─────────────────────────────────────────────────────────

def capture_screenshot(path: str) -> bool:
    """Save a screenshot. Returns True on success."""
    try:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        time.sleep(SCREENSHOT_SETTLE)
        pyautogui.screenshot(path)
        return True
    except Exception as e:
        print(f"[chrome_utils] Screenshot failed: {e}")
        return False


# ─────────────────────────────────────────────────────────
# Company reporting
# ─────────────────────────────────────────────────────────
_LOG_DIR = Path("logs/company")


def send_to_company(
    trigger:      str,
    step:         int       = 0,
    expected:     dict      = None,
    actual:       dict      = None,
    drift_map:    list      = None,
    extra_notes:  str       = ""
):
    """Save a report locally and optionally POST to the company endpoint."""
    _LOG_DIR.mkdir(parents=True, exist_ok=True)
    machine_id = hashlib.sha256(socket.gethostname().encode()).hexdigest()[:16]
    payload = {
        "report_id":   str(uuid.uuid4())[:8],
        "timestamp":   time.strftime("%Y-%m-%d %H:%M:%S"),
        "machine_id":  machine_id,
        "trigger":     trigger,
        "step":        step,
        "expected":    expected or {},
        "actual":      actual or {},
        "drift_map":   drift_map or [],
        "extra_notes": extra_notes,
        "os":          platform.system(),
    }
    # Save locally
    log_path = _LOG_DIR / f"report_{payload['timestamp'].replace(':', '-')}_{payload['report_id']}.json"
    with open(log_path, "w") as f:
        json.dump(payload, f, indent=2)
    print(f"[Report] Saved → {log_path}  trigger={trigger}")

    # POST to company server if endpoint configured
    if COMPANY_ENDPOINT:
        try:
            import urllib.request
            data = json.dumps(payload).encode()
            req  = urllib.request.Request(
                COMPANY_ENDPOINT, data=data,
                headers={"Content-Type": "application/json"}
            )
            urllib.request.urlopen(req, timeout=10)
        except Exception as e:
            print(f"[Report] Server unreachable — saved locally only. {e}")


# ─────────────────────────────────────────────────────────
# Anchor quality scoring (used by Rekky at record time)
# ─────────────────────────────────────────────────────────
from .constants import QUAL_STRONG, QUAL_MEDIUM, QUAL_WEAK


def score_anchor(anchor: dict) -> str:
    """Compute anchor quality for a captured DOM element."""
    text_len = len((anchor.get("text") or "").strip())
    has_id   = bool((anchor.get("id") or "").strip())
    has_role = bool((anchor.get("role") or "").strip())

    if has_id and has_role and text_len < 20:
        return QUAL_STRONG
    if has_role and text_len < 30:
        return QUAL_MEDIUM
    return QUAL_WEAK


# ─────────────────────────────────────────────────────────
# Fuzzy element matching (quality-aware)
# ─────────────────────────────────────────────────────────
from .constants import QUAL_STRONG, QUAL_MEDIUM, QUAL_WEAK  # re-import for clarity


def elements_match(expected: dict, actual: dict) -> bool:
    """Quality-aware fuzzy DOM anchor match.

    STRONG / MEDIUM : tagName must match + partial text match (if text present)
    WEAK            : tagName must match — text is ignored entirely
    """
    if not expected or not actual:
        return False

    tag_ok = (
        (expected.get("tagName") or "").lower() ==
        (actual.get("tagName") or "").lower()
    )
    if not tag_ok:
        return False

    quality   = (expected.get("anchor_quality") or QUAL_MEDIUM)
    exp_text  = (expected.get("text") or "").strip().lower()
    act_text  = (actual.get("text") or "").strip().lower()

    if quality == QUAL_WEAK:
        # Ignore text entirely — match on tagName alone
        return True

    if not exp_text:
        # No text recorded → accept any element with matching tagName
        return True

    # MEDIUM / STRONG: partial text match in either direction
    return exp_text in act_text or act_text in exp_text
