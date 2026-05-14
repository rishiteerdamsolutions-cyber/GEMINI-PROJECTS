#!/usr/bin/env python3
"""cusear™ WRA Engine — Workflow · Rekky · Agami"""
import json, os, sys, re, time, datetime, threading, subprocess
from pathlib import Path
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import unquote, urlparse

PORT = int(os.environ.get("PORT", 7799))
BASE = Path(__file__).resolve().parent
WF_DIR = BASE / "workflows"
WF_DIR.mkdir(exist_ok=True)

# ── Chrome Element Detection ─────────────────────────────────────────────────
def detect_chrome_element():
    """Get the currently focused element in Chrome via AppleScript+JS."""
    if sys.platform != "darwin":
        return None
    script = '''
    tell application "Google Chrome"
        set jsCode to "(() => { const el = document.activeElement; if (!el) return JSON.stringify(null); return JSON.stringify({ tagName: el.tagName, text: (el.textContent||el.value||el.placeholder||el.ariaLabel||'').substring(0,120).trim(), id: el.id||'', role: el.getAttribute('role')||'', name: el.getAttribute('name')||'', type: el.type||'', className: (el.className||'').substring(0,80) }); })()"
        set result to execute active tab of front window javascript jsCode
        return result
    end tell
    '''
    try:
        r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=3)
        if r.returncode == 0 and r.stdout.strip():
            data = json.loads(r.stdout.strip())
            if data and data.get("tagName"):
                return data
    except Exception:
        pass
    return None

def press_tab():
    """Press Tab key and return new focused element."""
    try:
        import pyautogui
        pyautogui.press("tab")
        time.sleep(0.25)
    except Exception:
        pass
    return detect_chrome_element()

def press_shift_tab():
    """Press Shift+Tab and return new focused element."""
    try:
        import pyautogui
        pyautogui.hotkey("shift", "tab")
        time.sleep(0.25)
    except Exception:
        pass
    return detect_chrome_element()

# ── Rekky Recorder (passive polling) ──────────────────────────────────────────
class RekkyRecorder:
    def __init__(self):
        self.recording = False
        self.latest = None
        self._thread = None

    def start(self):
        self.recording = True
        self.latest = None
        self._thread = threading.Thread(target=self._poll, daemon=True)
        self._thread.start()

    def stop(self):
        self.recording = False

    def _poll(self):
        while self.recording:
            try:
                self.latest = detect_chrome_element()
            except Exception:
                pass
            time.sleep(0.3)

rekky = RekkyRecorder()

# ── Multipart Parser ──────────────────────────────────────────────────────────
def parse_form(body, boundary):
    fields = {}
    for part in body.split(f"--{boundary}".encode()):
        if b"Content-Disposition" not in part:
            continue
        hdr, _, val = part.partition(b"\r\n\r\n")
        val = val.rstrip(b"\r\n--")
        m = re.search(r'name="([^"]+)"', hdr.decode("utf-8", errors="replace"))
        if m:
            fields[m.group(1)] = val.decode("utf-8", errors="replace").strip()
    return fields

# ── Element Matching ──────────────────────────────────────────────────────────
def elements_match(rekky_el, live_el):
    """Compare two element dicts. Flexible matching."""
    if not rekky_el or not live_el:
        return False
    rt = (rekky_el.get("tagName") or "").upper()
    lt = (live_el.get("tagName") or "").upper()
    if rt != lt:
        return False
    rtx = (rekky_el.get("text") or "").strip()[:60].lower()
    ltx = (live_el.get("text") or "").strip()[:60].lower()
    if rtx and ltx and (rtx == ltx or rtx in ltx or ltx in rtx):
        return True
    rid = rekky_el.get("id") or ""
    lid = live_el.get("id") or ""
    if rid and lid and rid == lid:
        return True
    if rt == lt and not rtx and not ltx:
        return True
    return False

def parse_focus_target(step):
    """Extract tagName and text from a step's focus_target or description."""
    ft = step.get("focus_target") or step.get("description") or ""
    m = re.match(r'^(\w+)\s+"(.*)"', ft)
    if m:
        return {"tagName": m.group(1), "text": m.group(2)}
    m2 = re.match(r'^(\w+)\s+(.*)', ft)
    if m2:
        return {"tagName": m2.group(1), "text": m2.group(2).strip('"')}
    return {"tagName": ft, "text": ""}

SKIP_ACTIONS = {"wait", "open_url", "type", "ai_type", "ai_image", "shell",
    "hotkey", "open_chrome", "close_chrome", "minimize", "maximize",
    "copy", "paste", "upload", "open_tab", "open_whatsapp",
    "completion_link", "completion_message", "type_project_name"}

# ── WRA Run State ─────────────────────────────────────────────────────────────
wra_state = {"phase": "idle", "log": [], "results": [], "step": 0, "total": 0}

def wra_log(msg):
    ts = datetime.datetime.now().strftime("%H:%M:%S")
    wra_state["log"].append(f"[{ts}] {msg}")
    print(f"  [WRA] {msg}")

def run_rekky_check(steps):
    """Rekky: detect element at each focusable step, compare to workflow."""
    wra_state["phase"] = "rekky"
    wra_state["results"] = []
    wra_state["log"] = []
    wra_state["total"] = len(steps)
    wra_log(f"Rekky: checking {len(steps)} steps")
    all_ok = True

    for i, step in enumerate(steps):
        wra_state["step"] = i + 1
        act = step.get("action_type", "")
        if act in SKIP_ACTIONS:
            wra_state["results"].append({"step": step["step"], "status": "skip", "action": act})
            continue

        live = detect_chrome_element()
        expected = parse_focus_target(step)
        matched = elements_match(expected, live)

        if matched:
            wra_state["results"].append({"step": step["step"], "status": "match", "action": act,
                "expected": expected, "live": live})
            wra_log(f"Step {step['step']}: ✅ <{expected['tagName']}> \"{expected['text']}\"")
            # Advance focus for next comparison
            if act in ("click", "press_tab", "press_enter", "press_space"):
                tc = step.get("tab_count", 1) if act == "press_tab" else 1
                for _ in range(tc):
                    press_tab()
        else:
            all_ok = False
            wra_state["results"].append({"step": step["step"], "status": "mismatch", "action": act,
                "expected": expected, "live": live})
            wra_log(f"Step {step['step']}: ❌ Expected <{expected['tagName']}> \"{expected['text']}\", got <{(live or {}).get('tagName','?')}> \"{(live or {}).get('text','')}\"")
            # Still advance
            press_tab()

        time.sleep(0.2)

    if all_ok:
        wra_state["phase"] = "rekky_pass"
        wra_log("Rekky: ✅ ALL STEPS MATCH — green signal!")
    else:
        wra_state["phase"] = "rekky_fail"
        wra_log("Rekky: ❌ MISMATCHES FOUND — calling Agami")
    return all_ok

def run_agami_heal(steps, wf_name):
    """Agami: look-ahead caterpillar. At step N, peek at step N+1's element."""
    wra_state["phase"] = "agami"
    wra_state["results"] = []
    wra_log(f"Agami: healing {len(steps)} steps (look-ahead)")
    corrected = list(steps)  # work on a copy
    healed = 0
    i = 0

    while i < len(corrected) - 1:
        step = corrected[i]
        next_step = corrected[i + 1]
        wra_state["step"] = i + 1
        act = step.get("action_type", "")
        next_act = next_step.get("action_type", "")

        # Skip non-focusable next steps
        if next_act in SKIP_ACTIONS:
            i += 1
            continue

        # Peek ahead: press tab to see what's at next position
        live = press_tab()
        expected = parse_focus_target(next_step)
        matched = elements_match(expected, live)

        if matched:
            wra_log(f"Action {i+1} → Peek step {i+2}: ✅ <{expected['tagName']}> \"{expected['text']}\"")
            wra_state["results"].append({"step": i+2, "status": "match", "action": next_act, "expected": expected, "live": live})
            i += 1
            continue

        # MISMATCH — caterpillar: insert tab steps until found
        wra_log(f"Action {i+1} → Peek step {i+2}: ❌ Expected <{expected['tagName']}> \"{expected['text']}\"")
        wra_log(f"  Got: <{(live or {}).get('tagName','?')}> \"{(live or {}).get('text','')}\"")
        wra_log(f"  🐛 Caterpillar: searching forward...")

        found = False
        extra_tabs = 0
        for t in range(1, 16):  # search up to 15 ahead
            live = press_tab()
            extra_tabs = t
            if elements_match(expected, live):
                found = True
                wra_log(f"  ✅ Found after {t} extra tab(s)!")
                break
            time.sleep(0.15)

        if found:
            healed += 1
            # Insert extra tab steps into corrected workflow
            for t in range(extra_tabs):
                insert_pos = i + 1 + t
                new_step = {
                    "step": 0,
                    "action_type": "press_tab",
                    "tab_count": 1,
                    "description": f"[Agami] Skip new element #{t+1}",
                    "agami_inserted": True
                }
                corrected.insert(insert_pos, new_step)
            # Re-number all steps
            for j, s in enumerate(corrected):
                s["step"] = j + 1
            wra_log(f"  Inserted {extra_tabs} tab step(s). Workflow now has {len(corrected)} steps.")
            wra_state["results"].append({"step": i+2, "status": "healed", "action": next_act,
                "expected": expected, "extra_tabs": extra_tabs})
            i += 1 + extra_tabs  # jump past inserted steps
        else:
            wra_log(f"  ❌ Could not find element within 15 tabs. Manual fix needed.")
            wra_state["results"].append({"step": i+2, "status": "not_found", "action": next_act, "expected": expected})
            i += 1

        time.sleep(0.2)

    # Save corrected workflow
    if healed > 0:
        ver = 1
        while (WF_DIR / f"{wf_name}_agami_v{ver}.json").exists():
            ver += 1
        corrected_wf = {"workflow_name": f"{wf_name}_agami_v{ver}", "steps": corrected,
            "total_steps": len(corrected), "healed_by": "agami", "healed_at": datetime.datetime.utcnow().isoformat()}
        fp = WF_DIR / f"{wf_name}_agami_v{ver}.json"
        fp.write_text(json.dumps(corrected_wf, indent=2))
        wra_log(f"Agami: saved corrected workflow as {wf_name}_agami_v{ver}.json ({len(corrected)} steps)")
        wra_state["phase"] = "agami_done"
        return corrected, f"{wf_name}_agami_v{ver}"
    else:
        wra_state["phase"] = "agami_done"
        wra_log("Agami: no healing needed or unable to heal")
        return steps, wf_name

def run_workflow_execute(steps):
    """Workflow: blind executor."""
    wra_state["phase"] = "executing"
    wra_log(f"Workflow: executing {len(steps)} steps")
    try:
        import pyautogui
        pyautogui.FAILSAFE = True
        pyautogui.PAUSE = 0.3
    except ImportError:
        wra_log("ERROR: pyautogui not installed")
        return

    for step in steps:
        act = step.get("action_type", "")
        desc = step.get("description", "")
        wra_state["step"] = step.get("step", 0)
        wra_log(f"▶ Step {step.get('step')}: {act} — {desc[:50]}")

        try:
            if act == "wait":
                time.sleep(step.get("wait_seconds", 1))
            elif act == "press_tab":
                for _ in range(step.get("tab_count", 1)):
                    pyautogui.press("tab")
                    time.sleep(0.15)
            elif act == "press_enter":
                if step.get("is_final_submission"):
                    wra_log(f"  🛑 Final submission step")
                pyautogui.press("enter")
            elif act == "press_space":
                pyautogui.press("space")
            elif act == "type":
                text = step.get("type_text", "")
                if text.isascii():
                    pyautogui.typewrite(text, interval=0.02)
                else:
                    subprocess.run(["osascript", "-e",
                        f'tell application "System Events" to keystroke "{text}"'], timeout=5)
            elif act == "open_url":
                subprocess.run(["open", "-a", "Google Chrome", step.get("url", "")], timeout=10)
                time.sleep(2)
            elif act == "click":
                wra_log(f"  ℹ Click — element should be focused by tab sequence")
                pyautogui.press("enter")
            elif act == "paste":
                pyautogui.hotkey("command", "v")
            elif act == "hotkey":
                keys = step.get("hotkey_keys", [])
                if keys:
                    pyautogui.hotkey(*keys)
            wra_log(f"  ✓ Done")
        except Exception as e:
            wra_log(f"  ✗ Error: {e}")

    wra_state["phase"] = "complete"
    wra_log("Workflow: ✅ EXECUTION COMPLETE")

# ── HTTP Handler ──────────────────────────────────────────────────────────────
class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        print(f"  {fmt % args}")

    def _json(self, data, code=200):
        body = json.dumps(data, default=str).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,DELETE,OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        p = urlparse(self.path).path
        if p in ("/", "/index.html"):
            body = (BASE / "ui.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif p == "/health":
            self._json({"status": "ok"})
        elif p == "/workflows":
            wfs = []
            for f in sorted(WF_DIR.glob("*.json")):
                try:
                    d = json.loads(f.read_text())
                    wfs.append({"name": f.stem, "total_steps": len(d.get("steps", []))})
                except Exception:
                    pass
            self._json({"workflows": wfs})
        elif p.startswith("/workflow/"):
            name = unquote(p[len("/workflow/"):])
            fp = WF_DIR / f"{name}.json"
            if fp.exists():
                self._json(json.loads(fp.read_text()))
            else:
                self._json({"error": "not found"}, 404)
        elif p == "/wra/status":
            self._json(wra_state)
        elif p in ("/favicon.ico", "/apple-touch-icon.png"):
            self.send_response(204); self.end_headers()
        else:
            self._json({"error": "not found"}, 404)

    def do_DELETE(self):
        p = urlparse(self.path).path
        if p.startswith("/workflow/"):
            name = unquote(p[len("/workflow/"):])
            fp = WF_DIR / f"{name}.json"
            if fp.exists():
                fp.unlink()
                self._json({"deleted": True})
            else:
                self._json({"error": "not found"}, 404)

    def do_POST(self):
        p = urlparse(self.path).path
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length)
        ct = self.headers.get("Content-Type", "")

        # Rekky recording
        if p == "/rekky/start":
            rekky.start(); self._json({"success": True})
        elif p == "/rekky/stop":
            rekky.stop(); self._json({"success": True})
        elif p == "/rekky/latest":
            d = rekky.latest; rekky.latest = None
            self._json({"data": d})

        # Add step
        elif p == "/teach/step":
            bnd = re.search(r'boundary=([^\s;]+)', ct)
            if not bnd:
                self._json({"error": "no boundary"}, 400); return
            fields = parse_form(body, bnd.group(1))
            wf_name = fields.get("workflow_name", "").strip()
            if not wf_name:
                self._json({"error": "workflow_name required"}, 400); return
            fp = WF_DIR / f"{wf_name}.json"
            wf = json.loads(fp.read_text()) if fp.exists() else {"workflow_name": wf_name, "steps": []}
            step = {"step": len(wf["steps"]) + 1,
                    "action_type": fields.get("action_type", "click"),
                    "description": fields.get("description", "")}
            for k in ("focus_target", "url", "type_text", "ai_prompt"):
                if fields.get(k, "").strip():
                    step[k] = fields[k].strip()
            if fields.get("tab_count"):
                step["tab_count"] = int(fields["tab_count"])
            if fields.get("wait_seconds"):
                step["wait_seconds"] = float(fields["wait_seconds"])
            wf["steps"].append(step)
            wf["total_steps"] = len(wf["steps"])
            fp.write_text(json.dumps(wf, indent=2))
            self._json({"success": True, "step": step["step"], "total_steps": wf["total_steps"]})

        # Bulk waits
        elif p == "/teach/bulk-waits":
            bnd = re.search(r'boundary=([^\s;]+)', ct)
            fields = parse_form(body, bnd.group(1)) if bnd else json.loads(body) if body else {}
            wf_name = fields.get("workflow_name", "").strip()
            fp = WF_DIR / f"{wf_name}.json"
            if not fp.exists():
                self._json({"error": "not found"}, 404); return
            wf = json.loads(fp.read_text())
            new = []
            for s in wf["steps"]:
                new.append(s)
                if s.get("action_type") != "wait":
                    new.append({"action_type": "wait", "description": "Wait 1s", "wait_seconds": 1})
            for i, s in enumerate(new, 1):
                s["step"] = i
            wf["steps"] = new; wf["total_steps"] = len(new)
            fp.write_text(json.dumps(wf, indent=2))
            self._json({"success": True, "total_steps": len(new)})

        # ── WRA Pipeline ──────────────────────────────────────────────────
        elif p == "/wra/run":
            try:
                data = json.loads(body)
            except Exception:
                self._json({"error": "invalid json"}, 400); return
            wf_name = data.get("workflow_name", "")
            fp = WF_DIR / f"{wf_name}.json"
            if not fp.exists():
                self._json({"error": "workflow not found"}, 404); return
            wf = json.loads(fp.read_text())
            steps = wf.get("steps", [])
            threading.Thread(target=self._wra_pipeline, args=(steps, wf_name), daemon=True).start()
            self._json({"success": True, "message": f"WRA pipeline started for {wf_name}"})

        elif p == "/wra/rekky-only":
            try:
                data = json.loads(body)
            except Exception:
                self._json({"error": "invalid json"}, 400); return
            wf_name = data.get("workflow_name", "")
            fp = WF_DIR / f"{wf_name}.json"
            if not fp.exists():
                self._json({"error": "not found"}, 404); return
            steps = json.loads(fp.read_text()).get("steps", [])
            threading.Thread(target=run_rekky_check, args=(steps,), daemon=True).start()
            self._json({"success": True})

        elif p == "/wra/agami-only":
            try:
                data = json.loads(body)
            except Exception:
                self._json({"error": "invalid json"}, 400); return
            wf_name = data.get("workflow_name", "")
            fp = WF_DIR / f"{wf_name}.json"
            if not fp.exists():
                self._json({"error": "not found"}, 404); return
            steps = json.loads(fp.read_text()).get("steps", [])
            threading.Thread(target=run_agami_heal, args=(steps, wf_name), daemon=True).start()
            self._json({"success": True})

        elif p == "/wra/execute-only":
            try:
                data = json.loads(body)
            except Exception:
                self._json({"error": "invalid json"}, 400); return
            wf_name = data.get("workflow_name", "")
            fp = WF_DIR / f"{wf_name}.json"
            if not fp.exists():
                self._json({"error": "not found"}, 404); return
            steps = json.loads(fp.read_text()).get("steps", [])
            threading.Thread(target=run_workflow_execute, args=(steps,), daemon=True).start()
            self._json({"success": True})

        # Detect / Tab
        elif p == "/detect":
            self._json({"data": detect_chrome_element()})
        elif p == "/press-tab":
            self._json({"data": press_tab()})
        elif p == "/press-shift-tab":
            self._json({"data": press_shift_tab()})

        else:
            self._json({"error": "not found"}, 404)

    def _wra_pipeline(self, steps, wf_name):
        """Full pipeline: Rekky check → Agami heal (if needed) → Workflow execute."""
        wra_log("═══ WRA PIPELINE START ═══")
        # Phase 1: Rekky
        ok = run_rekky_check(steps)
        if ok:
            # Green signal → execute
            wra_log("═══ Rekky GREEN → Executing workflow ═══")
            run_workflow_execute(steps)
        else:
            # Red signal → Agami
            wra_log("═══ Rekky RED → Agami healing ═══")
            corrected, new_name = run_agami_heal(steps, wf_name)
            # Re-check with Rekky
            wra_log("═══ Re-checking with Rekky ═══")
            ok2 = run_rekky_check(corrected)
            if ok2:
                wra_log("═══ Rekky GREEN → Executing corrected workflow ═══")
                run_workflow_execute(corrected)
            else:
                wra_log("═══ Rekky still RED — manual fix needed ═══")
                wra_state["phase"] = "failed"

if __name__ == "__main__":
    print(f"""
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  cusear™ WRA Engine (Workflow · Rekky · Agami)
  ⚡ http://127.0.0.1:{PORT}
  Workflows: {WF_DIR}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
""")
    import webbrowser
    try: webbrowser.open(f"http://127.0.0.1:{PORT}")
    except: pass
    server = HTTPServer(("127.0.0.1", PORT), Handler)
    try: server.serve_forever()
    except KeyboardInterrupt: print("\nStopped."); server.server_close()
