"""
cusear™ WRA Engine — Workflow Migration Script
Version 2.1

Updates existing workflow JSON files to include new fields:
  - anchor_quality: "MEDIUM" (default)
  - is_checkpoint: false
  - checkpoint_name: null
  - alternate_path: []
"""

import json
import os
from pathlib import Path

def migrate_workflows(workflows_dir: str = "workflows"):
    p = Path(workflows_dir)
    if not p.exists():
        print(f"Directory {workflows_dir} not found.")
        return

    json_files = list(p.glob("*.json"))
    print(f"Found {len(json_files)} workflow files.")

    count = 0
    for jf in json_files:
        try:
            with open(jf, 'r') as f:
                data = json.load(f)
            
            if "steps" not in data:
                continue

            changed = False
            for step in data["steps"]:
                # 1. Add quality to focus_target if missing
                if "focus_target" in step and step["focus_target"] is not None:
                    if isinstance(step["focus_target"], dict):
                        if "anchor_quality" not in step["focus_target"]:
                            step["focus_target"]["anchor_quality"] = "MEDIUM"
                            changed = True
                    elif isinstance(step["focus_target"], str):
                        # Convert legacy string focus_target to dict
                        # Extracting tag and text if possible, e.g. 'button "Create"'
                        raw = step["focus_target"]
                        new_target = {"tagName": "div", "text": raw, "id": "", "className": "", "role": "", "anchor_quality": "MEDIUM"}
                        if " " in raw:
                            tag, rest = raw.split(" ", 1)
                            new_target["tagName"] = tag.lower()
                            new_target["text"] = rest.strip('"')
                        step["focus_target"] = new_target
                        changed = True
                
                # 2. Add is_checkpoint if missing
                if "is_checkpoint" not in step:
                    step["is_checkpoint"] = False
                    changed = True
                
                # 3. Add checkpoint_name if missing
                if "checkpoint_name" not in step:
                    step["checkpoint_name"] = None
                    changed = True
                
                # 4. Add alternate_path if missing
                if "alternate_path" not in step:
                    step["alternate_path"] = []
                    changed = True

            if changed:
                # Update version
                data["version"] = "2.1"
                with open(jf, 'w') as f:
                    json.dump(data, f, indent=2)
                print(f"Migrated: {jf.name}")
                count += 1

        except Exception as e:
            print(f"Error migrating {jf.name}: {e}")

    print(f"Finished. Migrated {count} files.")

if __name__ == "__main__":
    migrate_workflows()
