#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
REMOTE_SSH="git@github.com:rishiteerdamsolutions-cyber/GEMINI-PROJECTS.git"

# Prefer an explicit key when GIT_SSH_COMMAND is unset (read-only; does not modify or delete keys).
if [[ -z "${GIT_SSH_COMMAND:-}" ]]; then
  for key in "${HOME}/.ssh/id_ed25519" "${HOME}/.ssh/id_rsa"; do
    if [[ -f "$key" ]]; then
      export GIT_SSH_COMMAND="ssh -i ${key} -o IdentitiesOnly=yes"
      echo "Using SSH key: $key"
      break
    fi
  done
fi

echo "Pushing gemini/autonomous-web-agency ..."
git -C "${ROOT}/Gemini/LIVE/autonomous-web-agency" push gemini-projects HEAD:refs/heads/gemini/autonomous-web-agency

echo "Pushing gemini/cusear-rekky-lucky ..."
git -C "${ROOT}/Gemini/LIVE/cusear-rekky-lucky" push origin HEAD:refs/heads/gemini/cusear-rekky-lucky

echo "Pushing gemini/live-python-modules ..."
git -C "${ROOT}/Gemini/LIVE" push origin HEAD:refs/heads/gemini/live-python-modules

echo "Pushing gemini/workspace-root ..."
git -C "${ROOT}" push origin HEAD:refs/heads/gemini/workspace-root

echo "All pushes finished."
