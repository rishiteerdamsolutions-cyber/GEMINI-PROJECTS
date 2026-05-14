import time
import json
import subprocess
from pynput import keyboard

workflow_steps = []

def get_active_element_chrome():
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
        result = subprocess.run(['osascript', '-e', applescript], capture_output=True, text=True, check=True)
        out = result.stdout.strip()
        if out and out.startswith('{'):
            return json.loads(out)
        return {"error": out}
    except Exception as e:
        return {"error": str(e)}

def on_release(key):
    if key == keyboard.Key.esc:
        print("\nStopping Rekky...")
        with open("workflow.json", "w") as f:
            json.dump(workflow_steps, f, indent=4)
        print("Workflow saved to workflow.json")
        return False
        
    if key == keyboard.Key.tab:
        # Small delay to let browser focus change
        time.sleep(0.15)
        element_data = get_active_element_chrome()
        
        step = {
            "action": "tab",
            "focused_element": element_data
        }
        workflow_steps.append(step)
        
        # Friendly terminal output
        if "error" in element_data:
            print(f"Tab recorded, but couldn't get element: {element_data['error']}")
        else:
            tag = element_data.get('tagName', 'unknown')
            text = element_data.get('text', '').replace('\\n', ' ')
            cls = element_data.get('className', '')
            print(f"Tab -> Focus: <{tag} class='{cls[:20]}...'> | Text: '{text}'")

print("==================================================")
print("🎯 REKKY TAB RECORDER STARTED")
print("==================================================")
print("Instructions:")
print("1. Open Google Chrome.")
print("2. Ensure 'View -> Developer -> Allow JavaScript from Apple Events' is CHECKED.")
print("3. Press 'Tab' to navigate. Rekky will record each focused element.")
print("4. Press 'Esc' to stop recording and save to workflow.json.")
print("==================================================")
print("Listening for Tab presses...\\n")

with keyboard.Listener(on_release=on_release) as listener:
    listener.join()
