"""
cusear™ WRA Engine — High-Level Entry Point
Version 2.1 — Spec-aligned

This script coordinates the execution of a workflow by orchestrating
Lucky, Agami, and AHA™ in a single Chrome session.
"""

import os
import json
import threading
import time
from pathlib import Path
from typing import Optional, Dict

from .shared_state import SharedState
from .lucky import Lucky
from .agami import Agami
from .aha import AHA
from .mouse_guard import MouseGuard
from .focus_mode import enable_focus_mode, disable_focus_mode
from .preflight import run_quick_preflight
from .chrome_utils import send_to_company


def run_wra_workflow(
    workflow_path: str,
    content_map: Optional[Dict] = None,
    use_mouse_guard: bool = False
) -> bool:
    """
    Executes a complete WRA workflow run: Lucky -> Agami -> AHA™.
    Returns True if successful, False otherwise.
    """
    import pyautogui
    pyautogui.FAILSAFE = False

    if not os.path.exists(workflow_path):
        print(f"[WRA Engine] Workflow file not found: {workflow_path}")
        return False

    # 1. Quick pre-flight check (2 minutes before run)
    if not run_quick_preflight():
        print("[WRA Engine] Quick pre-flight check failed. Aborting.")
        return False

    # 2. Setup shared state and components
    state = SharedState()
    # Load original workflow to populate initial session_steps
    try:
        with open(workflow_path, 'r') as f:
            wf_data = json.load(f)
            state.session_steps = wf_data.get("steps", [])
    except Exception as e:
        print(f"[WRA Engine] Failed to load workflow for session clone: {e}")
        return False

    lucky = Lucky(state)
    agami = Agami(state)
    aha = AHA(state, content_map=content_map)
    
    guard = MouseGuard()
    
    # 3. Enable Focus Mode (caffeinate, etc.)
    enable_focus_mode()

    try:
        # 4. Start Mouse Guard if requested
        if use_mouse_guard:
            guard.start()

        # 5. Run Lucky (Dry-run / Validator)
        print("[WRA Engine] Phase 1: Lucky Dry-run")
        lucky_success = lucky.run(workflow_path)
        print(f"[WRA Engine] Phase 1 Complete. success={lucky_success} green={state.green}")
        
        if not lucky_success or not state.green:
            print("[WRA Engine] Lucky failed to validate workflow. Aborting.")
            return False

        # 6. Run Agami and AHA™ in parallel threads
        print("[WRA Engine] Phase 2: Agami Healer & AHA™ Executor")
        
        agami_thread = threading.Thread(target=agami.run, name="AgamiThread")
        aha_thread = threading.Thread(target=aha.run, name="AHAThread")

        agami_thread.start()
        aha_thread.start()

        # 7. Wait for both to finish
        print("[WRA Engine] Waiting for Agami and AHA to finish...")
        agami_thread.join()
        aha_thread.join()
        print("[WRA Engine] Phase 2 Complete.")

        if state.abort:
            print(f"[WRA Engine] Run aborted: {state.abort_reason}")
            return False

        print("[WRA Engine] Workflow execution completed successfully.")
        return True

    except Exception as e:
        print(f"[WRA Engine] Unexpected error during execution: {e}")
        send_to_company(trigger="engine_exception", extra_notes=str(e))
        return False

    finally:
        # 8. Cleanup
        if use_mouse_guard:
            guard.stop()
        disable_focus_mode()


if __name__ == "__main__":
    # Example standalone usage
    import sys
    if len(sys.argv) < 2:
        print("Usage: python -m engine.wra_engine <workflow_path>")
        sys.exit(1)
        
    target_wf = sys.argv[1]
    success = run_wra_workflow(target_wf)
    sys.exit(0 if success else 1)
