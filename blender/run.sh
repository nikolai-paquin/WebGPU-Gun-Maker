#!/bin/bash
# Usage: bash blender/run.sh --group smg | --assemble <receiver_id> [--set slot=part_id] ...
DIR="$(cd "$(dirname "$0")" && pwd)"
BLENDER="${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}"
"$BLENDER" -b --factory-startup -P "$DIR/build.py" -- "$@" 2>&1 | grep -v -E "^(Blender [0-9]|Read prefs|Saved:|Time:|Fra:|$|.*glTF.*(Started|Finished|Primitives|Draco)|INFO )" 
exit ${PIPESTATUS[0]}
