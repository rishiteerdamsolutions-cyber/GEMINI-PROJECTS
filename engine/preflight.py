"""
cusear™ WRA Engine — Pre-flight Checks
Version 2.1

Runs 30 minutes before the scheduled execution.
Quick checks (internet only) run 2 minutes before.
"""

import platform
import shutil
import socket
import subprocess
import time
import urllib.request
from pathlib import Path
from typing import List, Dict, Any

from .chrome_utils import send_to_company

IS_MAC     = platform.system() == "Darwin"
IS_WINDOWS = platform.system() == "Windows"


# ─────────────────────────────────────────────────────────
# Individual checks
# ─────────────────────────────────────────────────────────

def check_internet() -> Dict[str, Any]:
    try:
        socket.create_connection(("8.8.8.8", 53), timeout=5)
        return {"check": "internet", "ok": True, "detail": "Connected"}
    except OSError:
        return {"check": "internet", "ok": False,
                "detail": "DNS unreachable — no internet connection"}


def check_platform_urls(urls: List[str]) -> Dict[str, Any]:
    failed = []
    for url in urls:
        try:
            urllib.request.urlopen(url, timeout=6)
        except Exception:
            failed.append(url)
    if failed:
        return {"check": "platform_urls", "ok": False,
                "detail": f"Unreachable: {failed}"}
    return {"check": "platform_urls", "ok": True, "detail": "All reachable"}


def check_chrome() -> Dict[str, Any]:
    if IS_MAC:
        result = subprocess.run(
            ["osascript", "-e",
             'tell application "Finder" to get application file id "com.google.Chrome"'],
            capture_output=True, text=True, timeout=5
        )
        ok = result.returncode == 0
    elif IS_WINDOWS:
        ok = shutil.which("chrome") is not None or Path(
            r"C:\Program Files\Google\Chrome\Application\chrome.exe"
        ).exists()
    else:
        ok = False
    return {"check": "chrome", "ok": ok,
            "detail": "Chrome found" if ok else "Chrome not found"}


def check_content_files(content_paths: List[str]) -> Dict[str, Any]:
    missing = [p for p in content_paths if not Path(p).exists()]
    if missing:
        return {"check": "content_files", "ok": False,
                "detail": f"Missing: {missing}"}
    return {"check": "content_files", "ok": True, "detail": "All content files present"}


def check_disk_space(min_mb: int = 200) -> Dict[str, Any]:
    free_mb = shutil.disk_usage(".").free // (1024 * 1024)
    ok = free_mb >= min_mb
    return {"check": "disk_space", "ok": ok,
            "detail": f"{free_mb} MB free (min {min_mb} MB required)"}


def check_screen_unlocked() -> Dict[str, Any]:
    if IS_MAC:
        try:
            result = subprocess.run(
                ["osascript", "-e",
                 'tell application "System Events" to get name of every process'],
                capture_output=True, text=True, timeout=5
            )
            locked = "ScreenSaverEngine" in result.stdout
            return {"check": "screen_unlocked", "ok": not locked,
                    "detail": "Locked" if locked else "Unlocked"}
        except Exception:
            pass
    elif IS_WINDOWS:
        try:
            import ctypes
            locked = ctypes.windll.user32.GetForegroundWindow() == 0
            return {"check": "screen_unlocked", "ok": not locked,
                    "detail": "Locked" if locked else "Unlocked"}
        except Exception:
            pass
    return {"check": "screen_unlocked", "ok": True, "detail": "Unknown — assumed unlocked"}


def check_battery() -> Dict[str, Any]:
    try:
        import psutil
        batt = psutil.sensors_battery()
        if batt is None:
            # Desktop — no battery
            return {"check": "battery", "ok": True, "detail": "No battery (desktop)"}
        ok = batt.power_plugged or batt.percent >= 20
        return {"check": "battery", "ok": ok,
                "detail": f"{batt.percent:.0f}% {'plugged' if batt.power_plugged else 'on battery'}"}
    except ImportError:
        return {"check": "battery", "ok": True, "detail": "psutil unavailable — skipped"}


# ─────────────────────────────────────────────────────────
# Full pre-flight (30 minutes before run)
# ─────────────────────────────────────────────────────────

def run_preflight(
    platform_urls:  List[str] = None,
    content_paths:  List[str] = None
) -> bool:
    """
    Run all checks. Send a company report and print results.
    Returns True if all pass, False otherwise.
    """
    platform_urls = platform_urls or []
    content_paths = content_paths or []

    checks = [
        check_internet(),
        check_platform_urls(platform_urls),
        check_chrome(),
        check_content_files(content_paths),
        check_disk_space(),
        check_screen_unlocked(),
        check_battery(),
    ]

    all_ok   = all(c["ok"] for c in checks)
    failures = [c for c in checks if not c["ok"]]

    timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
    for c in checks:
        icon = "✅" if c["ok"] else "❌"
        print(f"[Preflight] {icon} {c['check']}: {c['detail']}")

    if not all_ok:
        failure_details = "; ".join(f["detail"] for f in failures)
        send_to_company(
            trigger="preflight_fail",
            extra_notes=failure_details
        )
        print(f"[Preflight] FAILED — {failure_details}")
    else:
        print(f"[Preflight] ✅ All systems ready at {timestamp}")

    return all_ok


# ─────────────────────────────────────────────────────────
# Quick check (2 minutes before run — internet only)
# ─────────────────────────────────────────────────────────

def run_quick_preflight() -> bool:
    result = check_internet()
    ok = result["ok"]
    icon = "✅" if ok else "❌"
    print(f"[QuickCheck] {icon} {result['detail']}")
    if not ok:
        send_to_company(trigger="quick_preflight_fail",
                        extra_notes=result["detail"])
    return ok
