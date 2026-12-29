#!/usr/bin/env bash
# Route the freshly generated FujiNet-C1P-Rev1.kicad_pcb (tools/gen_pcb.py) and
# finish it: Freerouting, the grid A* finisher for what it leaves, clean-up, GND
# stitching, 3D models, silkscreen, and the DRC gate.  Called by build_all.sh (LAYOUT=1).
# PASSES (default 20) sets Freerouting's pass budget.  ROUTER=rip_up routes with tools/rip_up.py instead (how Rev1 was
# finished, on top of Rev0's copper: Freerouting left 4 links open); SEED picks its random order.
set -euo pipefail
cd "$(dirname "$0")/.."
PCB=FujiNet-C1P-Rev1.kicad_pcb
if [ "${ROUTER:-freerouting}" = rip_up ]; then
    python3 tools/rip_up.py $PCB --seed="${SEED:-1}" || echo 'rip_up: links left open -- the DRC gate below will fail (try another SEED)'
    for turn in 1 2 3 4; do                   # the clean-up can open a link or two: route those again
        python3 tools/clean_copper.py 2>/dev/null
        python3 tools/drc_fix.py
        python3 tools/rip_up.py $PCB --seed="$turn" --minutes=6 | tail -n 1
    done
    python3 tools/clean_copper.py 2>/dev/null
    python3 tools/polish.py $PCB               # each net again on its own, with fewer vias
    python3 tools/clean_copper.py --final 2>/dev/null   # and the locked escapes no route uses any more
    python3 tools/pour_gnd.py                 # GND on F.Cu and B.Cu (route.py's job on the other path)
else
    python3 tools/route.py --passes "${PASSES:-20}" ${STRATEGY:+--strategy "$STRATEGY"}
    python3 tools/drc_fix.py                  # drop router copper that breaks DRC; the finisher redoes it
    python3 tools/finish_route.py || true
    python3 tools/drc_fix.py                  # again: a rip-up transaction can leave a crossing behind
    python3 tools/finish_route.py || true
    python3 tools/finish_route.py --neck || echo 'finish_route: links left open -- the DRC gate below will fail'
fi
python3 tools/tidy_tracks.py
python3 tools/stitch_gnd.py               # GND stitching grid + edge guard row, DRC-filtered
python3 tools/set_models.py
python3 tools/fix_silk.py                 # refs off pads/other silk (nearest clear spot, else hidden)
python3 tools/fill_zones.py               # refill + save: the gerbers plot the SAVED fills (stitch_gnd adds vias after the last fill)
kicad-cli pcb drc --schematic-parity --severity-error --exit-code-violations $PCB -o /dev/null   # on the saved fills
