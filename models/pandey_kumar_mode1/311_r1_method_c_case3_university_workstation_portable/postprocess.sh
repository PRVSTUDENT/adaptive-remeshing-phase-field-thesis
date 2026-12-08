#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PY="${PYTHON_EXE:-/usr/bin/python3}"
if [ ! -x "$PY" ]; then
  PY="$(command -v python3)"
fi

"$PY" -B "$SCRIPT_DIR/src/state_extraction.py" --pkg-dir "$SCRIPT_DIR" --extract-odb "$@" || true
"$PY" -B "$SCRIPT_DIR/src/scientific_audit.py" --pkg-dir "$SCRIPT_DIR" "$@"
"$PY" -B "$SCRIPT_DIR/src/state_extraction.py" --pkg-dir "$SCRIPT_DIR" --permanent-backup "$@"
"$PY" -B "$SCRIPT_DIR/src/state_extraction.py" --pkg-dir "$SCRIPT_DIR" --build-review-archive "$@"
