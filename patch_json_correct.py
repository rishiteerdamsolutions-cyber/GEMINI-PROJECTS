import json

rekky_file = "/Users/nandagiriaditya/workflow.json"
master_file = "/Users/nandagiriaditya/GEMINI/Gemini/LIVE/autonomous-web-agency/workflows/Linkedin_Post.json"

with open(rekky_file, "r") as f:
    rekky_data = json.load(f)

# Extract only the focused elements array
validation_sequence = [step["focused_element"] for step in rekky_data if "focused_element" in step]

with open(master_file, "r") as f:
    master_data = json.load(f)

patched = False
for step in master_data.get("steps", []):
    if step.get("action_type") == "press_tab" and step.get("tab_count") == 33:
        step["validation_sequence"] = validation_sequence
        print(f"Patched step {step['step']} with {len(validation_sequence)} validation items.")
        patched = True

if patched:
    with open(master_file, "w") as f:
        json.dump(master_data, f, indent=2)
    print("Linkedin_Post.json updated successfully.")
else:
    print("Could not find press_tab x33 step.")
