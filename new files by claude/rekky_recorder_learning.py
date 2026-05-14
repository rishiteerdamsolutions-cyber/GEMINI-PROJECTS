"""
rekky_recorder_learning.py
--------------------------
Run this ONCE per workflow to record the expected focus_target
for every step that currently has none.

It replays your existing workflow in "learning mode":
  - Executes every step exactly as normal
  - After each step, captures the focused element via AppleScript
  - Writes it back into the workflow JSON as focus_target

After running this once, rekky_guardian.py has everything it needs
to verify every future run.

USAGE:
    python rekky_recorder_learning.py --workflow workflows/WRA_Test_Facebook.json

The original file is backed up as WRA_Test_Facebook.json.bak before writing.
"""

import json
import time
import shutil
import argparse
import subprocess
import pyautogui
import webbrowser

# ── AppleScript element capture (same as rekky_guardian) ───────────────────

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

def capture_active_element():
    try:
        result = subprocess.run(
            ["osascript", "-e", APPLESCRIPT_TEMPLATE],
            capture_output=True, text=True, timeout=3
        )
        raw = result.stdout.strip()
        if not raw:
            return None
        return json.loads(raw)
    except Exception as e:
        print(f"[recorder] capture error: {e}")
        return None


# ── Step executor (mirrors your dashboard.py logic) ────────────────────────

def execute_step(step: dict):
    action = step.get("action_type", "")
    wait   = step.get("wait", 2)

    if action == "open_url":
        url = step.get("url", "")
        print(f"  → open_url: {url}")
        webbrowser.open(url)
        time.sleep(3)

    elif action == "press_tab":
        count = step.get("tab_count", 1)
        print(f"  → press_tab x{count}")
        pyautogui.press("tab", presses=count, interval=0.05)

    elif action == "press_enter":
        print(f"  → press_enter")
        pyautogui.press("enter")

    elif action == "type_text":
        text = step.get("value", "")
        print(f"  → type_text: {text[:40]}...")
        pyautogui.typewrite(text, interval=0.04)

    elif action == "hotkey":
        keys = step.get("keys", [])
        print(f"  → hotkey: {keys}")
        pyautogui.hotkey(*keys)

    elif action == "wait":
        print(f"  → explicit wait {wait}s")

    elif action == "close_browser":
        print(f"  → close_browser (skipped in learning mode)")

    else:
        print(f"  → unknown action: {action}, skipping")

    time.sleep(wait)


# ── Learning mode runner ────────────────────────────────────────────────────

def run_learning_mode(workflow_path: str):
    # Load workflow
    with open(workflow_path, "r") as f:
        steps = json.load(f)

    print(f"\n[recorder] Learning mode — {workflow_path}")
    print(f"[recorder] {len(steps)} steps found")
    print(f"[recorder] Backing up original...\n")

    # Backup original
    backup_path = workflow_path + ".bak"
    shutil.copy(workflow_path, backup_path)
    print(f"[recorder] Backup saved to {backup_path}\n")

    print("[recorder] Starting in 3 seconds — switch to Chrome now...\n")
    time.sleep(3)

    for i, step in enumerate(steps):
        step_num = step.get("step", i + 1)
        action   = step.get("action_type", "")

        print(f"\n[recorder] ── Step {step_num}: {action} ──")

        # Execute the step
        execute_step(step)

        # Capture what is now focused
        element = capture_active_element()

        if element and element.get("tagName"):
            print(f"[recorder] captured → tagName='{element['tagName']}' text='{element.get('text','')[:60]}'")

            # Only write if not already recorded OR if tagName is empty
            existing = step.get("focus_target", {})
            if not existing or not existing.get("tagName"):
                step["focus_target"] = element
                print(f"[recorder] ✅ focus_target written to step {step_num}")
            else:
                print(f"[recorder] ℹ️  step {step_num} already has focus_target, skipping overwrite")
        else:
            print(f"[recorder] ⚠️  no element captured for step {step_num} — focus_target left as-is")

    # Save updated workflow
    with open(workflow_path, "w") as f:
        json.dump(steps, f, indent=2)

    print(f"\n[recorder] ✅ Learning complete. Workflow saved to {workflow_path}")
    print(f"[recorder] All future runs will use rekky_guardian to verify each step.")


# ── CLI ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="cusear™ Rekky Learning Mode Recorder")
    parser.add_argument("--workflow", required=True, help="Path to workflow JSON file")
    args = parser.parse_args()
    run_learning_mode(args.workflow)
