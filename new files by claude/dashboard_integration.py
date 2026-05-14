"""
dashboard_integration.py
------------------------
Shows EXACTLY how to integrate rekky_guardian into your existing
dashboard.py workflow runner.

Find your existing workflow execution loop in dashboard.py and
replace it with this pattern.

BEFORE (your existing code probably looks like this):
──────────────────────────────────────────────────────
    for step in steps:
        execute_step(step)
        time.sleep(step.get("wait", 3))
──────────────────────────────────────────────────────

AFTER (add rekky verification between execute and sleep):
──────────────────────────────────────────────────────
    See run_workflow_with_rekky() below
──────────────────────────────────────────────────────
"""

import time
import json
import rekky_guardian

# ── Your existing send_whatsapp function (already built) ───────────────────
# from your existing code import send_whatsapp
# We reference it here as a placeholder

def send_whatsapp(message: str):
    """Placeholder — replace with your actual WhatsApp sender."""
    print(f"[whatsapp] {message}")


# ── Main workflow runner with rekky integrated ──────────────────────────────

def run_workflow_with_rekky(workflow_path: str, platform_name: str = ""):
    """
    Drop-in replacement for your existing workflow execution loop.
    
    Args:
        workflow_path:  path to your workflow JSON file
        platform_name:  e.g. "Facebook", "LinkedIn" — used in notifications
    """

    with open(workflow_path, "r") as f:
        steps = json.load(f)

    print(f"\n[workflow] Starting: {workflow_path}")
    print(f"[workflow] {len(steps)} steps\n")

    workflow_stopped = False
    stop_reason      = ""

    for i, step in enumerate(steps):
        step_num = step.get("step", i + 1)
        action   = step.get("action_type", "")
        wait_sec = step.get("wait", 3)

        print(f"\n[workflow] ── Step {step_num}: {action} ──")

        # ── Execute the step (your existing execute_step function) ──────────
        execute_step(step)

        # ── Mark destination and final steps ────────────────────────────────
        if rekky_guardian.is_destination_step(step):
            print(f"[workflow] 🎯 Destination step reached: step {step_num}")

        if rekky_guardian.is_final_step(step):
            print(f"[workflow] 🏁 Final step reached: step {step_num}")
            break

        # ── Rekky verification during wait period ────────────────────────────
        # This runs BEFORE the sleep so it uses the wait time productively.
        # The verification itself takes < 1 second typically.

        rekky_result = rekky_guardian.verify_next_step(steps, i)

        if rekky_result == rekky_guardian.STOP:
            # Something is wrong — stop immediately, never execute next step
            workflow_stopped = True
            stop_reason      = rekky_result.reason

            alert = (
                f"⚠️ cusear™ stopped — {platform_name} posting paused.\n"
                f"Reason: {stop_reason}\n"
                f"No post was made. Please check and update the workflow."
            )

            print(f"\n[workflow] ❌ STOPPED: {stop_reason}")
            send_whatsapp(alert)
            break

        elif rekky_result.extra_tabs > 0:
            # Element was found but needed extra tabs — UI may have shifted slightly
            # Workflow continues but log it for your attention
            print(
                f"[workflow] ⚠️  element found after {rekky_result.extra_tabs} "
                f"extra tab(s) — UI may have shifted slightly"
            )
            # Optional: send a soft WhatsApp advisory (not a stop)
            # send_whatsapp(f"Advisory: {platform_name} step {step_num+1} needed {rekky_result.extra_tabs} extra tabs. Monitoring.")

        # ── Wait (remaining time after verification) ─────────────────────────
        # Subtract time already spent in verification (approx 0.15s per seek tab)
        time_spent = rekky_result.extra_tabs * 0.15 + 0.15
        remaining  = max(0, wait_sec - time_spent)
        time.sleep(remaining)

    # ── Post-run summary ─────────────────────────────────────────────────────
    if workflow_stopped:
        print(f"\n[workflow] Run STOPPED. Reason: {stop_reason}")
        return False
    else:
        print(f"\n[workflow] ✅ Run completed successfully.")
        return True


# ── Placeholder execute_step (replace with your actual one) ─────────────────

def execute_step(step: dict):
    """Replace this with your actual execute_step from dashboard.py"""
    import pyautogui
    import webbrowser

    action = step.get("action_type", "")
    wait   = step.get("wait", 2)

    if action == "open_url":
        webbrowser.open(step.get("url", ""))
        time.sleep(3)
    elif action == "press_tab":
        pyautogui.press("tab", presses=step.get("tab_count", 1), interval=0.05)
    elif action == "press_enter":
        pyautogui.press("enter")
    elif action == "type_text":
        pyautogui.typewrite(step.get("value", ""), interval=0.04)
    elif action == "hotkey":
        pyautogui.hotkey(*step.get("keys", []))
    elif action == "close_browser":
        pyautogui.hotkey("command", "w")
    time.sleep(0.3)


# ── Example usage ────────────────────────────────────────────────────────────

if __name__ == "__main__":
    success = run_workflow_with_rekky(
        workflow_path="workflows/WRA_Test_Facebook.json",
        platform_name="Facebook"
    )
    print(f"\nResult: {'SUCCESS' if success else 'FAILED'}")
