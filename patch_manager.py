import os
import json
import time

class PatchManager:
    def __init__(self, workflow_name, patches_dir="patches"):
        self.workflow_name = workflow_name
        self.patches_dir = patches_dir
        self.patch_file = os.path.join(self.patches_dir, f"{workflow_name}.patches.json")
        
        if not os.path.exists(self.patches_dir):
            os.makedirs(self.patches_dir)
            
        self.patches = self._load_patches()

    def _load_patches(self):
        if os.path.exists(self.patch_file):
            with open(self.patch_file, 'r') as f:
                return json.load(f)
        return {}

    def _save_patches(self):
        with open(self.patch_file, 'w') as f:
            json.dump(self.patches, f, indent=4)

    def record_patch_needed(self, step_id, inserted_action):
        """
        Called during a dry run when a UI mismatch is detected and healed.
        """
        patch_id = f"{step_id}_{inserted_action['type']}"
        now = time.time()
        
        if patch_id not in self.patches:
            self.patches[patch_id] = {
                "step_id": step_id,
                "inserted_action": inserted_action,
                "consecutive_hit_counter": 1,
                "first_seen": now,
                "last_seen": now
            }
        else:
            self.patches[patch_id]["consecutive_hit_counter"] += 1
            self.patches[patch_id]["last_seen"] = now
            
        self._save_patches()
        
        # Check if it hit the 3-run threshold
        if self.patches[patch_id]["consecutive_hit_counter"] >= 3:
            return True, self.patches[patch_id]
            
        return False, None

    def record_clean_run(self, step_id):
        """
        Called when a step executes normally without needing a patch.
        Resets the consecutive hit counter.
        """
        keys_to_reset = [pid for pid, p in self.patches.items() if p["step_id"] == step_id]
        
        for pid in keys_to_reset:
            self.patches[pid]["consecutive_hit_counter"] = 0
            
        if keys_to_reset:
            self._save_patches()

    def merge_patch_to_master(self, patch_data, master_workflow_path):
        """
        Merges the proven patch into the master workflow JSON.
        """
        if not os.path.exists(master_workflow_path):
            return False
            
        with open(master_workflow_path, 'r') as f:
            workflow = json.load(f)
            
        # Find the step and insert the new action BEFORE it
        step_index = next((i for i, step in enumerate(workflow.get('steps', [])) if step.get('id') == patch_data['step_id']), -1)
        
        if step_index != -1:
            workflow['steps'].insert(step_index, patch_data['inserted_action'])
            
            with open(master_workflow_path, 'w') as f:
                json.dump(workflow, f, indent=4)
                
            # Remove the patch now that it's canonicalized
            patch_id = f"{patch_data['step_id']}_{patch_data['inserted_action']['type']}"
            if patch_id in self.patches:
                del self.patches[patch_id]
                self._save_patches()
            return True
            
        return False
