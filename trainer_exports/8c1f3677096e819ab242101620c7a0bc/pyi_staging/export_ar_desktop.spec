# -*- mode: python ; coding: utf-8 -*-
# Auto-generated for AR desktop export — do not edit by hand.
import sys
from pathlib import Path

block_cipher = None
ROOT = Path('/Users/nandagiriaditya/CLAUDE/CUSEAI/autonomous-web-agency')

a = Analysis(
    [str(ROOT / "desktop.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=[
        (r'/Users/nandagiriaditya/CLAUDE/CUSEAI/autonomous-web-agency/TRAINER.html', r'.'),
        (r'/Users/nandagiriaditya/CLAUDE/CUSEAI/autonomous-web-agency/dashboard.py', r'.'),
        (r'/Users/nandagiriaditya/CLAUDE/CUSEAI/autonomous-web-agency/.env.example', r'.')
    ],
    hiddenimports=[
        "dotenv",
        "mss",
        "mss.tools",
        "PIL",
        "PIL.ImageGrab",
        "anthropic",
        "openai",
        "pyautogui",
        "pyperclip",
        "pygetwindow",
        "keyboard",
        "webview",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

if sys.platform == "win32":
    a.hiddenimports += ["win32api", "win32con", "win32gui"]
elif sys.platform == "darwin":
    a.hiddenimports += ["AppKit", "Quartz"]

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='Social_Media_Package_cusear',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='Social_Media_Package_cusear',
)
