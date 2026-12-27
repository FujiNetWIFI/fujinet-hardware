#!/usr/bin/env bash
# Route the freshly generated FujiNet-S100-Rev0.kicad_pcb (tools/gen_pcb.py) and
# finish it: Freerouting, the grid A* finisher for what it leaves, clean-up, GND
# stitching, 3D models, silkscreen, and the DRC gate.  Called by build_all.sh (LAYOUT=1).
# PASSES (default 20) sets Freerouting's pass budget.
set -euo pipefail
# its fan-out drops a via beside each 0.4 mm-pitch pin and walls the neighbors in; its optimizer shortens for hours
export FR_SETTINGS="${FR_SETTINGS:---router.fanout.enabled=false --router.optimizer.enabled=false}"
export PYTHONUNBUFFERED=1                 # the finisher's progress shows as it works
cd "$(dirname "$0")/.."
PCB=FujiNet-S100-Rev0.kicad_pcb
python3 tools/route.py --passes "${PASSES:-20}" ${STRATEGY:+--strategy "$STRATEGY"}
python3 tools/drc_fix.py                  # drop router copper that breaks DRC; the finisher redoes it
python3 tools/finish_route.py || true
python3 tools/drc_fix.py                  # again: a rip-up transaction can leave a crossing behind
python3 tools/finish_route.py || true
python3 tools/finish_route.py --neck || echo 'finish_route: links left open -- the DRC gate below will fail'
python3 tools/prune_dangling.py           # dead-end escape / tap vias and their tails, locked or not; same-net via pairs
python3 tools/tidy_tracks.py
python3 tools/return_vias.py              # a GND via within 1 mm of the USB pair's and the clocks' layer changes, where there is room
python3 tools/stitch_gnd.py               # GND stitching grid + edge guard row, DRC-filtered
python3 tools/prune_dangling.py           # a return or stitching via left in a sealed-off pocket
python3 tools/set_models.py
python3 tools/fix_silk.py                 # refs off pads/other silk (nearest clear spot, else hidden)
python3 tools/fill_zones.py               # refill + save: the gerbers plot the SAVED fills (stitch_gnd adds vias after the last fill)
kicad-cli pcb drc --schematic-parity --severity-error --exit-code-violations $PCB -o /dev/null   # on the saved fills
