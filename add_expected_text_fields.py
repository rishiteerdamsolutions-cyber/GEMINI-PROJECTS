import os
import json

WORKFLOWS_DIR = "workflows"

def add_blank_focus_fields():
    if not os.path.exists(WORKFLOWS_DIR):
        print("Workflows directory not found.")
        return

    for filename in os.listdir(WORKFLOWS_DIR):
        if filename.endswith(".json"):
            filepath = os.path.join(WORKFLOWS_DIR, filename)
            
            with open(filepath, 'r') as f:
                workflow = json.load(f)
                
            modified = False
            for step in workflow.get("steps", []):
                if step.get("action_type") == "press_tab" and "expected_focus_text" not in step:
                    step["expected_focus_text"] = ""  # Add blank field
                    modified = True
                    
            if modified:
                with open(filepath, 'w') as f:
                    json.dump(workflow, f, indent=2)
                print(f"Added blank 'expected_focus_text' fields to {filename}")

if __name__ == "__main__":
    add_blank_focus_fields()
    print("Done! You can now open your JSON files and fill in the text.")
