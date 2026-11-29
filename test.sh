#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
./tools/godot --headless --path . --import >/dev/null
./tools/godot --headless --path . --script res://tests/run_tests.gd
./tools/godot --headless --path . --script res://tests/ui_smoke.gd
