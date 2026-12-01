#!/usr/bin/env bash
# Cross-platform wrapper for setup.py. Usage: bash scripts/setup.sh [TARGET_WORKDIR] [--force]
set -e
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PY=python3
command -v "$PY" >/dev/null 2>&1 || PY=python
exec "$PY" "$SCRIPT_DIR/setup.py" "$@"
