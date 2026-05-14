import time
import json
import subprocess
import threading

class RekkyRecorder:
    def __init__(self, event_broadcaster):
        self.broadcaster = event_broadcaster
        self.is_recording = False
        self.poll_thread = None
        self.last_element_json = None
        self.latest_element_data = None # Added for Heartbeat Polling

    def get_active_element_chrome(self):
        applescript = """
        tell application "Google Chrome"
            if not (exists window 1) then return "No window"
            set jsCode to "(function() { " & ¬
                "let el = document.activeElement; " & ¬
                "if (!el) return null; " & ¬
                "let text = el.innerText || el.value || el.getAttribute('aria-label') || ''; " & ¬
                "return JSON.stringify({ " & ¬
                "    tagName: el.tagName.toLowerCase(), " & ¬
                "    id: el.id || '', " & ¬
                "    className: el.className || '', " & ¬
                "    text: text.substring(0, 100).trim(), " & ¬
                "    role: el.getAttribute('role') || '' " & ¬
                "}); " & ¬
                "})();"
            try
                set result to execute active tab of window 1 javascript jsCode
                return result
            on error errMsg
                return "Error: " & errMsg
            end try
        end tell
        """
        try:
            result = subprocess.run(['osascript', '-e', applescript], capture_output=True, text=True, timeout=2)
            out = result.stdout.strip()
            if out and out.startswith('{'):
                return out # Return raw string for comparison
            return None
        except Exception:
            return None

    def _polling_loop(self):
        print("[Rekky] Polling loop started...")
        first_poll = True
        while self.is_recording:
            element_json = self.get_active_element_chrome()
            
            # If the element changed from the last poll, broadcast it
            if element_json and element_json != self.last_element_json:
                if first_poll:
                    self.last_element_json = element_json
                    first_poll = False
                    continue  # Bulletproof: explicitly skip the first element seen
                    
                try:
                    data = json.loads(element_json)
                    self.latest_element_data = data # Store for polling
                    self.broadcaster.write(json.dumps(data))
                    self.last_element_json = element_json
                    print(f"[Rekky] Captured focus change: <{data.get('tagName')}>")
                except Exception as e:
                    print(f"[Rekky] Broadcast error: {e}")
            
            time.sleep(0.2) # Poll 5 times per second
        print("[Rekky] Polling loop stopped.")

    def start(self):
        if self.is_recording:
            return
        self.is_recording = True
        self.last_element_json = self.get_active_element_chrome()
        
        self.poll_thread = threading.Thread(target=self._polling_loop, daemon=True)
        self.poll_thread.start()
        print("[Rekky] Started Passive Polling (Crash-proof)...")

    def stop(self):
        self.is_recording = False
        self.poll_thread = None
        print("[Rekky] Stopped Recording.")
