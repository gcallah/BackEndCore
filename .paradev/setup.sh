#!/usr/bin/env bash
# Paradev workspace setup: per-workspace venv, untracked files, dev-server port.
set -euo pipefail
cd "$(dirname "$0")/.."

ROOT="${SUPERSET_ROOT_PATH:-${PARADEV_ROOT_PATH:-}}"
WORKSPACE="${SUPERSET_WORKSPACE_NAME:-${PARADEV_WORKSPACE_NAME:-$(basename "$PWD")}}"

# 1. Python dependencies in a venv local to this worktree.
#    (Don't copy the root's venv: venvs hard-code absolute paths.)
if [ ! -x .venv/bin/python ]; then
    python3 -m venv .venv
fi
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements-dev.txt

# 2. Untracked local config from the main checkout, if any exists.
if [ -n "$ROOT" ] && [ "$ROOT" != "$PWD" ]; then
    for f in .env .env.local .env.development .flaskenv; do
        if [ -f "$ROOT/$f" ] && [ ! -e "$f" ]; then
            cp "$ROOT/$f" "$f"
            echo "Copied $f from $ROOT"
        fi
    done
fi

# 3. Reserve a dev-server port so parallel workspaces don't collide on 8000.
PORT="$(python3 .paradev/ports.py allocate "$WORKSPACE")"
echo "$PORT" > .paradev/port
echo "Workspace '$WORKSPACE' dev server port: $PORT"
