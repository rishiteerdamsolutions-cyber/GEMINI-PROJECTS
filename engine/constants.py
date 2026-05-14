"""
cusear™ WRA Engine — Timing & Behaviour Constants
Version 2.1 — Spec-aligned final
"""

# ─────────────────────────────────────────────
# Lucky — accuracy-focused — slower
# ─────────────────────────────────────────────
LUCKY_TAB_INTERVAL   = 0.08   # 80 ms between tabs
LUCKY_POST_SETTLE    = 0.40   # 400 ms after batch lands
LUCKY_BETWEEN_STEPS  = 0.60   # 600 ms between steps
LUCKY_REFRESH_WAIT   = 3.00   # 3 s after page refresh
LUCKY_TYPE_INTERVAL  = 0.05   # 50 ms per char for "A"

# ─────────────────────────────────────────────
# Agami — precise and purposeful
# ─────────────────────────────────────────────
AGAMI_TAB_INTERVAL   = 0.06   # 60 ms between tabs
AGAMI_POST_SETTLE    = 0.35   # 350 ms after batch lands
AGAMI_BETWEEN_STEPS  = 0.50   # 500 ms between steps
AGAMI_SEEK_WAIT      = 0.30   # 300 ms after each seek tab

# ─────────────────────────────────────────────
# AHA™ — fast and satisfying for user
# ─────────────────────────────────────────────
AHA_TAB_INTERVAL     = 0.05   # 50 ms — fastest — user facing
AHA_POST_SETTLE      = 0.30   # 300 ms after batch lands
AHA_BETWEEN_STEPS    = 0.50   # 500 ms between steps
AHA_TYPE_INTERVAL    = 0.035  # 35 ms per character

# ─────────────────────────────────────────────
# Shared timings
# ─────────────────────────────────────────────
URL_LOAD_WAIT        = 4.00   # 4 s after URL opens
ESCAPE_WAIT          = 0.40   # 400 ms between escapes
HOME_SETTLE          = 0.50   # 500 ms after Home key
APPLESCRIPT_WAIT     = 0.15   # 150 ms after AppleScript
SCREENSHOT_SETTLE    = 0.30   # 300 ms before screenshot
MOVE_TIMEOUT         = 15.00  # 15 s max wait for MOVE
DONE_TIMEOUT         = 30.00  # 30 s max wait for DONE
LANDED_TIMEOUT       = 10.00  # 10 s max wait for LANDED

# ─────────────────────────────────────────────
# Seek limits (bidirectional)
# ─────────────────────────────────────────────
MAX_SEEK_FORWARD     = 20     # forward Tab presses
MAX_SEEK_BACKWARD    = 5      # Shift+Tab past start, then forward to N-1
TOTAL_BACKWARD_TABS  = MAX_SEEK_FORWARD + MAX_SEEK_BACKWARD  # 25 Shift+Tabs

# ─────────────────────────────────────────────
# Permanent-mismatch abort threshold (Spec §6)
# 1 permanent mismatch → record and continue
# 2+ permanent mismatches → ABORT
# ─────────────────────────────────────────────
PERMANENT_MISMATCH_ABORT_THRESHOLD = 2

# ─────────────────────────────────────────────
# Anchor quality levels
# ─────────────────────────────────────────────
QUAL_STRONG = "STRONG"   # id + role + text < 20 chars
QUAL_MEDIUM = "MEDIUM"   # role + text < 30 chars
QUAL_WEAK   = "WEAK"     # long text or tagName only

# ─────────────────────────────────────────────
# Company reporting endpoint (set in .env)
# ─────────────────────────────────────────────
import os
COMPANY_ENDPOINT = os.environ.get("COMPANY_REPORT_ENDPOINT", "")
