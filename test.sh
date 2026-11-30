#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

GODOT_BIN="${GODOT_BIN:-./tools/godot}"
if [ ! -x "$GODOT_BIN" ]; then
    GODOT_BIN="$(command -v godot4 || command -v godot || true)"
fi
if [ -z "$GODOT_BIN" ] || [ ! -x "$GODOT_BIN" ]; then
    echo "Godot introuvable : placez le binaire dans tools/godot ou définissez GODOT_BIN." >&2
    exit 1
fi

"$GODOT_BIN" --headless --path . --import
"$GODOT_BIN" --headless --path . --script res://tests/run_tests.gd 2>&1 | tee /tmp/aube_run_tests.log
grep -q "TESTS: PASS" /tmp/aube_run_tests.log
"$GODOT_BIN" --headless --path . --script res://tests/ui_smoke.gd 2>&1 | tee /tmp/aube_ui_smoke.log
grep -q "UI SMOKE: PASS" /tmp/aube_ui_smoke.log
