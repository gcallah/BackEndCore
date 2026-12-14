#!/usr/bin/env bash
# Paradev run command: start the Flask API dev server on this workspace's port.
# Mirrors local.sh. Set LOCAL_MONGO=1 to use a local MongoDB (like all_local.sh).
set -euo pipefail
cd "$(dirname "$0")/.."

WORKSPACE="${SUPERSET_WORKSPACE_NAME:-${PARADEV_WORKSPACE_NAME:-$(basename "$PWD")}}"

if [ ! -x .venv/bin/flask ]; then
    echo "No .venv found; running setup first..."
    ./.paradev/setup.sh
fi

# Pick up the copied .env (python-dotenv isn't installed, so Flask won't).
set -a
[ -f .env ] && . ./.env
set +a

PORT="$(cat .paradev/port 2>/dev/null || true)"
if [ -z "$PORT" ]; then
    PORT="$(python3 .paradev/ports.py allocate "$WORKSPACE")"
    echo "$PORT" > .paradev/port
fi
if ! python3 -c "import socket,sys; s=socket.socket(); s.bind(('127.0.0.1', $PORT))" 2>/dev/null; then
    BUSY="$PORT"
    PORT="$(python3 .paradev/ports.py free "$((PORT + 1))")"
    echo "Port $BUSY is busy; using $PORT for this run."
fi

export PYTHONPATH="${PYTHONPATH:+$PYTHONPATH:}$PWD"
export LOCAL_MONGO="${LOCAL_MONGO:-}"
export FLASK_ENV=development
export PROJ_DIR="$PWD"
export DEBUG=1
export HOST=127.0.0.1
export PORT

echo "Starting API server at http://$HOST:$PORT"
FLASK_APP=backendcore.api.endpoints exec .venv/bin/flask run --debug --host="$HOST" --port="$PORT"
