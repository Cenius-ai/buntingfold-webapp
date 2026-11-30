#!/usr/bin/env bash
# BuntingFold end-to-end demo - non-interactive, no arguments, no network.
# Run with: bash demo.sh
set -euo pipefail
cd "$(dirname "$0")"

PYTHON_BIN="${PYTHON:-python3}"

step() {
  printf '\n\033[1m$ buntingfold %s\033[0m\n' "$*"
}

run() {
  step "$@"
  "$PYTHON_BIN" buntingfold.py "$@"
}

# An expected failure: the exit code is part of the contract.
run_expect_failure() {
  step "$@"
  local status=0
  "$PYTHON_BIN" buntingfold.py "$@" || status=$?
  printf '(exit %d - invalid input is reported on stderr, no traceback)\n' "$status"
}

printf 'BuntingFold %s - demo\n' "$("$PYTHON_BIN" buntingfold.py --version | awk '{print $2}')"

run --version
run length --span 12ft --flag-width 8in --gap 4in --end-allowance 6in
run length --span 3m --flag-width 20cm --gap 10cm --end-allowance 15cm --metric
run fabric --flags 12 --flag-width 8in --flag-height 10in --seam 0.5in --fabric-width 44in --waste 10
run fabric --flags 12 --flag-width 8in --flag-height 10in --seam 0.5in --fabric-width 44in --waste 0 --metric
run grommets --length 12ft --spacing 2ft --inset 2in
run grommets --length 3m --spacing 50cm --inset 5cm --metric
run length --span 12ft --flag-width 8in --gap 4in --end-allowance 6in --json
run_expect_failure length --span -3ft --flag-width 8in --gap 4in
run_expect_failure fabric --flags 12 --flag-width 8in --flag-height 10in --seam 0.5in --fabric-width 44in --waste 150

printf '\nDemo complete: three calculators, imperial and metric, validation on.\n'
