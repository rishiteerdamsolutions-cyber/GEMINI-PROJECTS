#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"

echo "Pushing gemini/autonomous-web-agency ..."
git -C "${ROOT}/Gemini/LIVE/autonomous-web-agency" push gemini-projects HEAD:refs/heads/gemini/autonomous-web-agency

echo "Pushing gemini/cusear-rekky-lucky ..."
git -C "${ROOT}/Gemini/LIVE/cusear-rekky-lucky" push origin HEAD:refs/heads/gemini/cusear-rekky-lucky

echo "Pushing gemini/live-python-modules ..."
git -C "${ROOT}/Gemini/LIVE" push origin HEAD:refs/heads/gemini/live-python-modules

echo "Pushing gemini/workspace-root ..."
git -C "${ROOT}" push origin HEAD:refs/heads/gemini/workspace-root

echo "All pushes finished."
