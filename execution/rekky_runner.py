import time
import os
import platform
import pyautogui
import logging
from vision.focus_detector import FocusDetector
from vision.live_instructor_api import LiveInstructorAPI
from execution.patch_manager import PatchManager

logger = logging.getLogger(__name__)

class RekkyRunner:
    def __init__(self, workflow_data, workflow_name, master_json_path):
        self.workflow = workflow_data
        self.workflow_name = workflow_name
        self.master_json_path = master_json_path
        self.focus_detector = FocusDetector()
        self.patch_manager = PatchManager(workflow_name)
        self.live_instructor = LiveInstructorAPI()

    def run_rekky(self):
        """
        Executes the 'Rekky' (Reconnaissance) Run.
        Navigates strictly via physical Tab presses and OS-level focus detection.
        """
        logger.info(f"Starting Rekky Run for workflow: {self.workflow_name}")
        
        current_step_index = 0
        steps = self.workflow.get("steps", [])
        
        while current_step_index < len(steps):
            step = steps[current_step_index]
            step_id = step.get("id")
            
            # 1. Check if there are any active patches (from previous heals) we need to execute BEFORE this step
            self._execute_patches_if_any(step_id)
            
            action_type = step.get("action_type")
            
            # --- Execute Non-Tab Setup Steps (so the browser actually opens!) ---
            if action_type == "wait":
                wait_sec = step.get("wait_seconds", 2.0)
                logger.info(f"Waiting {wait_sec} seconds...")
                time.sleep(wait_sec)
                
            elif action_type == "open_chrome":
                logger.info("Opening Chrome...")
                if platform.system() == "Darwin":
                    os.system("open -a 'Google Chrome'")
                else:
                    os.system("start chrome")
                time.sleep(3) # Give it time to launch
                
            elif action_type == "type":
                text_to_type = step.get("type_text", "")
                logger.info(f"Typing: {text_to_type}")
                pyautogui.write(text_to_type, interval=0.02)
                
            elif action_type == "press_enter":
                logger.info("Pressing Enter...")
                pyautogui.press('enter')
                if not self._validate_post_action(step, step_id):
                    return False
                
            elif action_type == "maximize":
                logger.info("Maximizing Window...")
                if platform.system() == "Darwin":
                    pyautogui.hotkey('command', 'ctrl', 'f')
                else:
                    pyautogui.hotkey('win', 'up')
                time.sleep(1)
            
            # --- Execute the Reconnaissance Tab Steps ---
            elif action_type == "press_tab":
                tab_count = step.get("tab_count", 1)
                expected_texts = step.get("expected_focus_texts", [])
                
                logger.info(f"Executing {tab_count} tabs for step {step_id} with intermediate validation...")
                
                for i in range(tab_count):
                    pyautogui.press('tab')
                    time.sleep(0.5) # Increased delay to allow focus ring to render for each step
                    
                    # If we have an expected text for this specific intermediate step
                    if i < len(expected_texts) and expected_texts[i].strip():
                        expected_text = expected_texts[i].strip()
                        focused_text = self.focus_detector.get_focused_element_text()
                        
                        if focused_text != expected_text:
                            logger.warning(f"UI Mismatch Detected at step {step_id}, intermediate jump {i+1}.")
                            logger.warning(f"Expected: '{expected_text}', Found: '{focused_text}'")
                            
                            healed = self._trigger_live_instructor(step, focused_text, expected_text)
                            if not healed:
                                logger.error("Rekky Run Failed. AI Instructor could not heal the workflow.")
                                return False
                        else:
                            logger.info(f"Step {step_id} intermediate jump {i+1} is clean. Element matched expected UI.")
                    else:
                        logger.info(f"Pressed tab {i+1}/{tab_count} (No validation provided).")
                
                self.patch_manager.record_clean_run(step_id)
            
            current_step_index += 1
            
        logger.info("Rekky Run completed successfully. The path is clear. Proceeding to Real Run.")
        return True

    def _validate_post_action(self, step, step_id):
        """
        Validates the UI state after a single-shot action like press_enter or click.
        """
        expected_texts = step.get("expected_focus_texts", [])
        if not expected_texts or not expected_texts[0].strip():
            return True # No validation requested
            
        expected_text = expected_texts[0].strip()
        time.sleep(0.5) # Wait for UI to settle
        focused_text = self.focus_detector.get_focused_element_text()
        
        if focused_text != expected_text:
            logger.warning(f"UI Mismatch Detected after action at step {step_id}.")
            logger.warning(f"Expected: '{expected_text}', Found: '{focused_text}'")
            healed = self._trigger_live_instructor(step, focused_text, expected_text)
            if not healed:
                logger.error("Rekky Run Failed during post-action validation.")
                return False
        else:
            logger.info(f"Post-action validation clean for step {step_id}.")
            self.patch_manager.record_clean_run(step_id)
        return True

    def _trigger_live_instructor(self, step, found_text, expected_text):
        """
        Calls the Live Instructor AI (Gemini 1.5 Flash) to analyze the screen
        and determine the Tab delta to heal the workflow.
        """
        logger.info("Pausing Rekky Run. Calling Live Instructor AI to heal the workflow...")
        
        # 1. Ask Gemini for the exact number of tabs needed
        ai_response = self.live_instructor.ask_instructor_for_fix(expected_text, found_text)
        tabs_needed = ai_response.get("tabs_needed", 0)
        reason = ai_response.get("reason", "No reason provided by AI.")
        
        if tabs_needed <= 0:
            logger.error("Live Instructor could not find a path forward.")
            return False
            
        logger.info(f"Live Instructor Response: Needs {tabs_needed} extra tabs. Reason: {reason}")
        
        # 2. Build the patch actions
        for i in range(tabs_needed):
            inserted_action = {
                "action_type": "press_tab",
                "tab_count": 1,
                "description": f"AI Healed mismatch ({i+1}/{tabs_needed}): {reason}"
            }
            
            # Apply the fix immediately to get back on track
            pyautogui.press('tab')
            time.sleep(0.5)
            
            # Record the patch
            is_canonical, patch_data = self.patch_manager.record_patch_needed(step.get('step'), inserted_action)
            
            if is_canonical:
                logger.info("This UI patch has proven itself 3 consecutive times! Merging into master workflow.")
                self.patch_manager.merge_patch_to_master(patch_data, self.master_json_path)
                
        return True

    def _execute_patches_if_any(self, step_id):
        """
        If this step failed in a previous run and generated a patch (e.g., an extra Tab),
        execute that patch now so the Rekky run continues smoothly.
        """
        for patch_id, patch_data in self.patch_manager.patches.items():
            if patch_data["step_id"] == step_id:
                action = patch_data["inserted_action"]
                if action.get("type") == "keypress":
                    logger.info(f"Applying temporary patch for step {step_id}: {action.get('key')}")
                    pyautogui.press(action.get('key'))
                    time.sleep(0.5)
