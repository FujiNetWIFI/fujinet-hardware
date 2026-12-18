#!/usr/bin/env bash
# Regenerate FujiNet-ChannelF Rev0: the edge footprint, the schematic (drawing checks, netlist
# parity), KiCad ERC, the firmware cross-check and the edge audit; with LAYOUT=1 also the board
# (placement, plane fan-out, routing, DRC with schematic parity); then BOM, CPL, gerbers, the
# schematic PDF, layout views and the fab gates.
# Needs KiCad 10, Python 3 (+ numpy, Pillow) and, for LAYOUT=1, Java + Freerouting 2.4.1
# (~/.local/share/freerouting/freerouting-2.4.1.jar).  check_nets.py reads the firmware from
# $FUJINET_FIRMWARE (default ~/Workspace/fujinet-firmware; the S3 pin map from its
# fujiversal-channelf-board branch when the checkout lacks it) and the pico-sdk from
# $PICO_SDK_PATH (default /usr/share/pico-sdk).
# Without LAYOUT=1 the routed board is kept as it is: only its sheet links and part fields are
# re-synced to the schematic (tools/sync_pcb_sheets.py), then DRC with schematic parity runs.
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1           # no __pycache__ in tools/
PCB=FujiNet-ChannelF-Rev0.kicad_pcb
python3 tools/harvest_symbols.py >/dev/null   # stock symbols -> tools/symcache.sexpr
python3 tools/make_edge_fp.py >/dev/null      # the 22-contact Videocart edge footprint (edge_geom.py)
python3 tools/make_fp_extra.py >/dev/null     # the shell-boss NPTH hole
python3 tools/audit/edge_orientation.py >/dev/null   # the edge footprint vs aotta / fart / veswiki
python3 tools/gen_sch.py                      # design.py + sch_layout.py -> root + 4 wired sheets; drawing
                                              # checks, hierarchy, netlist parity with design.py
kicad-cli sch erc --severity-all --exit-code-violations FujiNet-ChannelF-Rev0.kicad_sch -o /dev/null
python3 tools/check_nets.py                   # netlist vs fujinet-firmware headers (independent of design.py)
if [ "${LAYOUT:-0}" = 1 ]; then
    python3 tools/gen_pcb.py                  # placement.py + design.py -> the placed board, planes, fan-out, case anchors
    bash tools/route_board.sh                 # pre-route, Freerouting, finisher, stitching, check_vias, DRC gate
elif [ -f $PCB ]; then
    python3 tools/sync_pcb_sheets.py          # re-link the routed board to the schematic (copper untouched)
    python3 tools/fill_zones.py               # refill + save: the gerbers plot the SAVED fills (stitch_gnd adds vias after the last fill)
    kicad-cli pcb drc --schematic-parity --severity-all --exit-code-violations $PCB -o /dev/null   # on the saved fills
fi
python3 tools/export.py                       # BOMs, schematic PDF (+ the JLCPCB package, layout views, renders)
if compgen -G 'exports/*/*-gerbers.zip' >/dev/null; then
    python3 tools/audit/check_plane_shorts.py   # the zips: no plated hole inside an inner pour of another net
fi
if [ -f exports/jlcpcb/FujiNet-ChannelF-Rev0-gerbers.zip ]; then
    python3 tools/tab_overlay.py              # docs/tab-overlay-1to1.pdf
    python3 tools/audit/check_fab.py          # the package: BOM / CPL vs design.py, drills, the order-number spot
fi
# the printed shell: anchors from the placement, part boxes from the routed board, then the "check"
# view (board, parts, plunger, closed door, springs against both halves) and the "check_open" view
# (the door and its springs swinging open) must both render empty
python3 -c 'import sys; sys.path.insert(0, "tools"); import gen_pcb; gen_pcb.case_anchors()'
python3 tools/case_parts.py
if command -v openscad >/dev/null; then
    t=$(mktemp -d)
    for view in check check_open; do
        out=$(openscad -D "part=\"$view\"" -o "$t/$view.stl" case/FujiNet-ChannelF-Shell.scad 2>&1 || true)
        case "$out" in *'top level object is empty'*) ;; *) echo "shell $view: something touches"; rm -rf "$t"; exit 1 ;; esac
        echo "shell $view: empty"
    done
    rm -rf "$t"
fi
