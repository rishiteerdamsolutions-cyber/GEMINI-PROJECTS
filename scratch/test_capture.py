
import json
import subprocess

_APPLESCRIPT = """
tell application "Google Chrome"
    if not (exists window 1) then return "{}"
    set jsCode to "(function(){\\
        var el=document.activeElement;\\
        if(!el||el===document.body)\\
            return JSON.stringify({tagName:'',text:'',id:'',className:'',role:''});\\
        var txt=(el.innerText||el.value||el.getAttribute('aria-label')||'').trim().substring(0,100);\\
        return JSON.stringify({\\
            tagName:el.tagName.toLowerCase(),\\
            text:txt,\\
            id:el.id||'',\\
            className:el.className||'',\\
            role:el.getAttribute('role')||''\\
        });\\
    })();"
    try
        set result to execute active tab of window 1 javascript jsCode
        return result
    on error
        return "{}"
    end try
end tell
"""

def test_capture():
    result = subprocess.run(
        ["osascript", "-e", _APPLESCRIPT],
        capture_output=True, text=True, timeout=4
    )
    print(f"RAW: {result.stdout.strip()}")

if __name__ == "__main__":
    test_capture()
