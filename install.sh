#!/usr/bin/env bash
# BuntingFold setup: install project dependencies, expose the `buntingfold`
# command, then EXIT. Nothing here needs root and nothing starts a server.
set -euo pipefail
cd "$(dirname "$0")"

PYTHON_BIN="${PYTHON:-python3}"

echo "==> Python: $("$PYTHON_BIN" --version 2>&1)"

echo "==> Refreshing pip tooling (skipped cleanly when offline)"
"$PYTHON_BIN" -m pip install --upgrade pip setuptools wheel --quiet || \
  echo "    note: kept the installed pip/setuptools/wheel versions"

echo "==> Installing the pinned test runner"
"$PYTHON_BIN" -m pip install -r requirements.txt --quiet

echo "==> Installing the buntingfold command (editable)"
"$PYTHON_BIN" -m pip install -e . --no-build-isolation --quiet

echo "==> Import self-check"
"$PYTHON_BIN" -c "import buntingfold; print('    buntingfold', buntingfold.VERSION, 'imports cleanly')"

echo
echo "Setup complete. Nothing was started and nothing is left running."
echo "Try it:  python3 buntingfold.py --help"
echo "Or:      bash demo.sh"
