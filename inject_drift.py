#!/usr/bin/env python3
"""
Inject drift elements into the currently open Chrome tab.
Run BEFORE running the WRA workflow to simulate UX changes.
"""
import subprocess, sys

def inject(count=1):
    js = ""
    for i in range(count):
        js += (
            "var d=document.createElement('a');"
            "d.href='#';"
            f"d.id='wra_drift_{i}';"
            "d.className='wra_drift_element';"
            f"d.textContent='DRIFT {i+1}';"
            "d.style.cssText='display:inline-block;position:relative;z-index:99999;"
            "background:#ff4444;color:white;padding:6px 14px;margin:2px;"
            "border-radius:4px;font-family:sans-serif;font-size:13px;"
            "font-weight:bold;text-decoration:none;';"
            "document.body.insertBefore(d,document.body.firstChild);"
        )
    osa = (
        'tell application "Google Chrome"\n'
        f'    execute active tab of front window javascript "{js}"\n'
        'end tell'
    )
    result = subprocess.run(["osascript", "-e", osa], capture_output=True, text=True)
    if result.returncode == 0:
        print(f"✅ Injected {count} drift element(s) — tab order shifted by +{count}")
    else:
        print(f"❌ Failed: {result.stderr}")

def remove():
    js = "document.querySelectorAll('.wra_drift_element').forEach(function(e){e.remove()});"
    osa = (
        'tell application "Google Chrome"\n'
        f'    execute active tab of front window javascript "{js}"\n'
        'end tell'
    )
    result = subprocess.run(["osascript", "-e", osa], capture_output=True, text=True)
    if result.returncode == 0:
        print("✅ Removed all drift elements — tab order restored")
    else:
        print(f"❌ Failed: {result.stderr}")

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "remove":
        remove()
    else:
        count = int(sys.argv[1]) if len(sys.argv) > 1 else 1
        inject(count)
