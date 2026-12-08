#!/usr/bin/env bash
# The printed shell: regenerate case/board-anchors.scad, run the three checks (OpenSCAD), export both
# halves in their print orientation.  Needs OpenSCAD (2021.01 or later) and KiCad's pcbnew (the anchors).
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
python3 tools/case_anchors.py
S=case/FujiNet-PCjr-Case.scad
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
empty() { openscad -D "part=\"$1\"" -o "$tmp/$1.stl" "$S" > "$tmp/$1.log" 2>&1; grep -q 'Current top level object is empty' "$tmp/$1.log"; }
for p in check parts_check; do
    empty "$p" || { echo "case: $p is not empty"; cat "$tmp/$p.log" | grep -v '^$' | tail -5; exit 1; }
done
if empty parts_control; then echo "case: parts_control is empty (the check is dead)"; exit 1; fi
openscad -o "$tmp/both.stl" "$S" 2>&1 | grep -E 'ECHO|WARNING|ERROR' || true
for h in front back; do
    openscad -D "part=\"$h\"" -o "case/FujiNet-PCjr-Case-$h.stl" "$S" 2>/dev/null
done
echo "case: checks pass; case/FujiNet-PCjr-Case-{front,back}.stl written"
