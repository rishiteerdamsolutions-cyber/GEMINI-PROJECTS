"""
cusear™ WRA Engine — Rekky (Recorder)
Version 2.1

Rekky runs ONLY on training day.
It records every keyboard action the operator makes and captures the
active DOM element (AppleScript/WinAPI) after each batch, then saves
the complete workflow as a JSON file.

Usage:
    from engine.rekky import start_rekky_recording
    start_rekky_recording("WRA_Facebook_Post", "Facebook", "https://facebook.com")

Press F10 to stop recording.
Operator presses a special hotkey (F9) on a press_enter step to mark it
as is_final / is_destination.
"""

import json
import time
from pathlib import Path

import keyboard   # pip install keyboard

from .chrome_utils import capture_active_element, score_anchor


# ─────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────

def _build_focus_target(anchor: dict) -> dict:
    """Enrich a captured anchor with anchor_quality score."""
    if not anchor:
        return None
    anchor["anchor_quality"] = score_anchor(anchor)
    return anchor


# ─────────────────────────────────────────────────────────
# Main recording function
# ─────────────────────────────────────────────────────────

def start_rekky_recording(
    workflow_name: str,
    platform_name: str,
    url:           str,
    output_dir:    str = "workflows"
) -> dict:
    """
    Block until the operator presses F10.
    Returns the saved workflow dict.
    """
    steps        = []
    tab_count    = [0]
    arrow_buffer = {"key": None, "count": 0}
    step_num     = [1]
    # Flag: next press_enter will be marked is_final
    mark_final   = [False]

    # ── Flush helpers ──────────────────────────────────────

    def flush_tabs():
        if tab_count[0] > 0:
            anchor = _build_focus_target(capture_active_element())
            steps.append({
                "step":         step_num[0],
                "action_type":  "press_tab",
                "tab_count":    tab_count[0],
                "wait":         0.5,
                "focus_target": anchor,
                "is_checkpoint": False,
                "checkpoint_name": None,
            })
            step_num[0]  += 1
            tab_count[0]  = 0

    def flush_arrows():
        if arrow_buffer["count"] > 0:
            anchor = _build_focus_target(capture_active_element())
            steps.append({
                "step":        step_num[0],
                "action_type": "press_arrow",
                "direction":   arrow_buffer["key"],
                "count":       arrow_buffer["count"],
                "wait":        0.3,
                "focus_target": anchor,
            })
            step_num[0]       += 1
            arrow_buffer["key"]   = None
            arrow_buffer["count"] = 0

    # ── Key event handler ──────────────────────────────────

    def on_key(event):
        if event.event_type != "down":
            return
        key = event.name.lower()

        if key == "tab":
            flush_arrows()
            tab_count[0] += 1

        elif key in ("up", "down", "left", "right"):
            flush_tabs()
            if arrow_buffer["key"] == key:
                arrow_buffer["count"] += 1
            else:
                flush_arrows()
                arrow_buffer["key"]   = key
                arrow_buffer["count"] = 1

        elif key == "enter":
            flush_tabs()
            flush_arrows()
            anchor = _build_focus_target(capture_active_element())
            is_final = mark_final[0]
            steps.append({
                "step":           step_num[0],
                "action_type":    "press_enter",
                "is_destination": is_final,
                "is_final":       is_final,
                "wait":           1.0,
                "focus_target":   anchor,
            })
            step_num[0]    += 1
            mark_final[0]   = False

        elif key == "space":
            flush_tabs()
            flush_arrows()
            anchor = _build_focus_target(capture_active_element())
            steps.append({
                "step":         step_num[0],
                "action_type":  "press_space",
                "count":        1,
                "wait":         0.3,
                "focus_target": anchor,
            })
            step_num[0] += 1

        elif key == "home":
            flush_tabs()
            flush_arrows()
            steps.append({
                "step":         step_num[0],
                "action_type":  "press_home",
                "wait":         0.3,
                "focus_target": None,
            })
            step_num[0] += 1

        elif key == "end":
            flush_tabs()
            flush_arrows()
            steps.append({
                "step":         step_num[0],
                "action_type":  "press_end",
                "wait":         0.3,
                "focus_target": None,
            })
            step_num[0] += 1

        elif key == "escape":
            flush_tabs()
            flush_arrows()
            steps.append({
                "step":         step_num[0],
                "action_type":  "press_escape",
                "count":        1,
                "wait":         0.4,
                "focus_target": None,
            })
            step_num[0] += 1

        elif key == "f9":
            # Operator marks next Enter as is_final
            mark_final[0] = True
            print("[Rekky] ✓ Next Enter will be marked is_final / is_destination")

    # ── Wire keyboard hook ────────────────────────────────

    # Opening step
    steps.append({
        "step":         0,
        "action_type":  "open_url",
        "url":          url,
        "wait":         4.0,
        "focus_target": None,
    })

    keyboard.hook(on_key)
    print(f"[Rekky] Recording started — {workflow_name}")
    print("[Rekky] Navigate the workflow now.")
    print("[Rekky] Press F9 before an Enter to mark it as FINAL DESTINATION.")
    print("[Rekky] Press F10 to stop recording.")
    keyboard.wait("f10")
    keyboard.unhook_all()

    flush_tabs()
    flush_arrows()

    # Renumber
    for i, s in enumerate(steps):
        s["step"] = i + 1

    workflow = {
        "workflow_name": workflow_name,
        "platform":      platform_name,
        "version":       "2.1",
        "created_at":    time.strftime("%Y-%m-%d %H:%M:%S"),
        "total_steps":   len(steps),
        "steps":         steps,
    }

    Path(output_dir).mkdir(parents=True, exist_ok=True)
    path = Path(output_dir) / f"{workflow_name}.json"
    with open(path, "w") as f:
        json.dump(workflow, f, indent=2)

    print(f"[Rekky] Saved {len(steps)} steps → {path}")
    print("[Rekky] This workflow will be loaded by Lucky at the next scheduled run.")
    return workflow
