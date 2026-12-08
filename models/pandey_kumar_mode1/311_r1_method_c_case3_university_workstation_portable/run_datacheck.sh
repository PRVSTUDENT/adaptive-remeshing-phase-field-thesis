#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PY="${PYTHON_EXE:-/usr/bin/python3}"
if [ ! -x "$PY" ]; then
  PY="$(command -v python3)"
fi

"$PY" -B "$SCRIPT_DIR/src/execution_controller.py" --pkg-dir "$SCRIPT_DIR" --run-datacheck "$@"
