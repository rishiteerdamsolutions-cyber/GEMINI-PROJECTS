import json
import logging
import sys
import os
import time

# Ensure Python can find the vision and execution modules
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from execution.rekky_runner import RekkyRunner

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')

def test_workflow(workflow_name):
    workflow_path = f"workflows/{workflow_name}.json"
    
    if not os.path.exists(workflow_path):
        print(f"Error: {workflow_path} not found.")
        return

    with open(workflow_path, 'r') as f:
        workflow_data = json.load(f)

    print(f"--- Starting Rekky Test for {workflow_name} ---")
    print("Please make sure your browser is open and in the starting state for this workflow.")
    print("Rekky will begin in 5 seconds. Please switch to your browser window NOW!")
    
    for i in range(5, 0, -1):
        print(f"Starting in {i}...")
        time.sleep(1)

    # Initialize the runner
    runner = RekkyRunner(workflow_data, workflow_name, workflow_path)
    
    # Run it!
    success = runner.run_rekky()
    
    if success:
        print("\n✅ Rekky Run Completed Successfully! The path is clear for the Real Run.")
    else:
        print("\n❌ Rekky Run Failed or AI could not heal the path.")

if __name__ == "__main__":
    # You can change this to "Facebook_Post" or "X_post" to test others
    test_workflow("Linkedin_Post")
