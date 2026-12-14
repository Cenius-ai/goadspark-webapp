#!/usr/bin/env bash
# Goadspark installer.
#
# Installs the project-level Python dependency and, when the environment allows
# it, registers the `goadspark` console script. It installs nothing system-wide,
# asks nothing, seeds nothing into your real home and starts no service: it
# exits as soon as the install and the import self-check succeed.
set -eu
cd "$(dirname "$0")"

PY="${PYTHON:-python3}"

echo "==> Goadspark install"
echo "    python: $($PY --version 2>&1)"

# 1. Fresh packaging tooling (a stale pip silently fails editable installs).
if ! "$PY" -m pip install --upgrade pip setuptools wheel >/dev/null 2>&1; then
    echo "    note: could not upgrade pip/setuptools/wheel (offline?); continuing" >&2
fi

# 2. Project dependencies (pytest, for the test suite only).
if ! "$PY" -m pip install -r requirements.txt >/dev/null 2>&1; then
    if "$PY" -c 'import pytest' >/dev/null 2>&1; then
        echo "    note: requirements.txt already satisfied by this environment" >&2
    else
        echo "error: could not install requirements.txt" >&2
        exit 1
    fi
fi

# 3. Optional: register the `goadspark` console script (python3 goadspark.py
#    works with or without it).
if ! "$PY" -m pip install -e . --no-build-isolation >/dev/null 2>&1; then
    echo "    note: console script not installed; run the tool as: python3 goadspark.py" >&2
fi

# 4. Self-check: the entry module must import before we report success.
"$PY" -c 'import goadspark' || {
    echo "error: goadspark.py failed its import self-check" >&2
    exit 1
}

echo "==> Install complete."
echo "    try it:    $PY goadspark.py --help"
echo "    demo:      bash demo.sh"
echo "    tests:     $PY -m pytest"
