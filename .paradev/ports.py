#!/usr/bin/env python3
"""Per-workspace dev-server port allocation for Paradev workspaces.

Usage:
    ports.py allocate <workspace>   # print the workspace's port, reserving one if needed
    ports.py release  <workspace>   # drop the workspace's reservation
    ports.py free     [start]       # print the first port >= start that is not bound

Reservations live in ~/.paradev/port-allocations.json, shared by all
workspaces on this machine and guarded by an flock. The file is laid out as
{"<project>": {"<workspace>": port, ...}, ...}; ports held by any project are
treated as taken.
"""
import fcntl
import json
import os
import socket
import sys

BASE_PORT = int(os.environ.get("BACKENDCORE_BASE_PORT", 8000))
MAX_PORT = BASE_PORT + 1000
ALLOC_FILE = os.path.expanduser("~/.paradev/port-allocations.json")
PROJECT = "BackEndCore"


def is_free(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(("127.0.0.1", port))
        except OSError:
            return False
    return True


def first_free(start, taken=()):
    for port in range(start, MAX_PORT):
        if port not in taken and is_free(port):
            return port
    sys.exit(f"no free port in {start}-{MAX_PORT}")


def with_allocations(update):
    os.makedirs(os.path.dirname(ALLOC_FILE), exist_ok=True)
    with open(ALLOC_FILE, "a+") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.seek(0)
        text = f.read().strip()
        try:
            allocs = json.loads(text) if text else {}
        except json.JSONDecodeError:
            allocs = {}
        result = update(allocs)
        f.seek(0)
        f.truncate()
        json.dump(allocs, f, indent=2, sort_keys=True)
        return result


def taken_ports(value):
    """Collect every int port anywhere in the (possibly nested) allocations."""
    if isinstance(value, bool):
        return set()
    if isinstance(value, int):
        return {value}
    if isinstance(value, dict):
        value = value.values()
    if isinstance(value, (list, tuple)) or hasattr(value, "__iter__") \
            and not isinstance(value, str):
        return set().union(*(taken_ports(v) for v in value))
    return set()


def project_allocs(allocs):
    if not isinstance(allocs.get(PROJECT), dict):
        allocs[PROJECT] = {}
    return allocs[PROJECT]


def allocate(workspace):
    def update(allocs):
        mine = project_allocs(allocs)
        if isinstance(mine.get(workspace), int):
            return mine[workspace]
        port = first_free(BASE_PORT, taken_ports(allocs))
        mine[workspace] = port
        return port

    return with_allocations(update)


def release(workspace):
    def update(allocs):
        mine = project_allocs(allocs)
        mine.pop(workspace, None)
        if not mine:
            allocs.pop(PROJECT)

    with_allocations(update)


def main(argv):
    if len(argv) >= 2 and argv[0] == "allocate":
        print(allocate(argv[1]))
    elif len(argv) >= 2 and argv[0] == "release":
        release(argv[1])
    elif argv and argv[0] == "free":
        print(first_free(int(argv[1]) if len(argv) > 1 else BASE_PORT))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
