#!/usr/bin/env bash
# Goadspark demo — non-interactive.
#
# Runs the isolated end-to-end smoke checks (demo_goadspark.py) and then a
# guided walkthrough that prints the real output of every command. Both runs
# work inside a throwaway HOME, so your own ~/.goadspark.json is never touched.
set -eu
cd "$(dirname "$0")"

PY="${PYTHON:-python3}"

"$PY" demo_goadspark.py
echo
echo "=== guided walkthrough ==="
"$PY" demo_goadspark.py --showcase
