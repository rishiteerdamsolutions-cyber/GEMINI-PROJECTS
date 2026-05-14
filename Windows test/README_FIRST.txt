================================================================================
cusear™ — Windows test pack (Google Drive / USB)
================================================================================

This folder is a COPY of the project (minus .git, .venv, caches). Use it as the
working directory on your Windows laptop.

SECURITY
--------
Your Mac .env.local was NOT copied here (avoid leaking API keys to Drive).
Copy .env.local from your Mac into this folder manually if you need the same
keys, OR copy .env.local.example → .env.local and edit on Windows.

WINDOWS SETUP (once)
--------------------
1. Install Python 3.11+ from python.org (check "Add python.exe to PATH").

2. Open Command Prompt in THIS folder (Shift+right-click → Open in Terminal).

3. Install dependencies:
     py -3 -m pip install -r requirements.txt
   If "py" is missing:
     python -m pip install -r requirements.txt

4. Optional: pip install pywebview  (native Trainer window; else opens browser)

5. Start the Trainer:
     Launch_Trainer.bat
   Or:
     py -3 desktop.py
     py -3 dashboard.py

6. Browser: http://127.0.0.1:7788  (if desktop does not open a window)

CLI — run a workflow from this folder
--------------------------------------
     py -3 main.py --list-workflows
     py -3 main.py --run-workflow YOUR_NAME --mode fast

FEWER WORKFLOWS ON THE LAPTOP
-----------------------------
Delete extra files under workflows\ and remove unreferenced PNGs under
screenshots\ to save space. Every "screenshot" filename inside a workflow JSON
must still exist in screenshots\.

================================================================================
ESSENTIAL PATHS (do not delete if you want Trainer + replay to work)
================================================================================

Entry / launcher
  Launch_Trainer.bat          Double-click launcher (Windows)
  desktop.py                  Desktop Trainer shell (imports dashboard)
  dashboard.py                Local HTTP trainer + workflow runner
  main.py                     CLI (--run-workflow, --trainer, etc.)
  requirements.txt            pip dependencies

Config
  config\                     agency_root() — workflows & screenshots live here

Trainer UI (served by dashboard)
  TRAINER.html                Primary Step Builder UI
  portal\                     Extra portal pages (optional for local trainer)

Runtime data (yours — edit as needed)
  workflows\                  *.json workflow definitions
  screenshots\                Training images referenced by click steps
  .env.local                  YOU create from .env.local.example (+ secrets)

Core packages (imported by dashboard / main)
  agency_api\                 Cloud API (not required for local trainer only)
  execution\                  pyautogui engine
  teach\                      Runner V1, workflow runner, teach CLI
  vision\                     Live vision / screenshot analysis
  security\                   License, credentials, workflow crypto
  analytics\                  Session logging
  ai\                         Validators used by some flows
  updater\                    Auto-update hooks
  whitelabel\                 Pulled if main/dashboard import paths touch it

Optional / not required for basic local trainer
  standalone\                 Separate UI locator tool
  tests\                      pytest
  packaging\                  PyInstaller spec
  templates\                  Website templates for other product flows

Zip this entire "Windows test" folder for Google Drive. Unzip so the folder path
contains no broken Unicode if possible (avoid deeply nested special characters).
