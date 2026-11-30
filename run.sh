#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [ -x ./tools/godot ]; then
    exec ./tools/godot --path . "$@"
fi
exec godot --path . "$@"
