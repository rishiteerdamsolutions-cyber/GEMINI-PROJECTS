#!/usr/bin/env bash
set -euo pipefail
REMOTE="git@github.com:rishiteerdamsolutions-cyber/GEMINI-PROJECTS.git"

echo "Pushing gemini/autonomous-web-agency ..."
git -C "$(dirname "$0")/Gemini/LIVE/autonomous-web-agency" push gemini-projects HEAD:refs/heads/gemini/autonomous-web-agency

echo "Pushing gemini/cusear-rekky-lucky ..."
git -C "$(dirname "$0")/Gemini/LIVE/cusear-rekky-lucky" push origin HEAD:refs/heads/gemini/cusear-rekky-lucky

echo "Pushing gemini/live-python-modules ..."
git -C "$(dirname "$0")/Gemini/LIVE" push origin HEAD:refs/heads/gemini/live-python-modules

echo "Pushing gemini/workspace-root ..."
git -C "$(dirname "$0")" push origin HEAD:refs/heads/gemini/workspace-root

echo "All pushes finished."
