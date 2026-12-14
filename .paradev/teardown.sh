#!/usr/bin/env bash
# Paradev workspace teardown: stop this workspace's dev server and free its port.
cd "$(dirname "$0")/.." || exit 0

WORKSPACE="${SUPERSET_WORKSPACE_NAME:-${PARADEV_WORKSPACE_NAME:-$(basename "$PWD")}}"
PORT="$(cat .paradev/port 2>/dev/null || true)"

# Stop any process from this worktree still listening on the workspace's port.
if [ -n "$PORT" ]; then
    for pid in $(lsof -ti "tcp:$PORT" -sTCP:LISTEN 2>/dev/null); do
        cwd="$(lsof -a -p "$pid" -d cwd -Fn 2>/dev/null | sed -n 's/^n//p')"
        if [ "$cwd" = "$PWD" ]; then
            kill "$pid" 2>/dev/null || true
        fi
    done
fi

python3 .paradev/ports.py release "$WORKSPACE" || true
rm -f .paradev/port
exit 0
