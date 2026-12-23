#!/usr/bin/env bash
# Regenerate FujiNet-BBC Rev0 end to end: the footprints, the schematic from tools/design.py + tools/sch_layout.py
# (drawing checks, netlist parity), KiCad ERC, J1 / J2 against the 1MHz bus (three sources), the firmware contract
# cross-check, the bus logic (and its mutation test) and the margins; with LAYOUT=1 also the board (placement, Raspberry
# Pi's regulator corner, the TPS2116 corner, plane fan-out, routing, DRC with schematic parity), without it the routed
# board's net names brought in step and the same DRC; then the shell (its check view and wall gate), the BOMs, the
# schematic PDF, the JLCPCB / PCBWay packages, layout views and the fab gates.
# Needs KiCad 10, Python 3 (+ numpy), Java + Freerouting 2.4.1 for the board, OpenSCAD for the shell.
# check_nets.py reads docs/bbc_card.h (the firmware contract this board ships).
# LAYOUT=1 regenerates and re-routes the board: routing varies run to run (README "Layout").
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1           # no __pycache__ in tools/
export PYTHONUNBUFFERED=1
PCB=FujiNet-BBC-Rev0.kicad_pcb
python3 tools/harvest_symbols.py >/dev/null   # stock symbols -> tools/symcache.sexpr
python3 tools/make_fp_bbc.py >/dev/null       # J1 / J2 (box headers), the aux header, solder jumpers, SOT-583, LA header
python3 tools/gen_sch.py                      # design.py + sch_layout.py -> root + 5 drawn sheets, project symbols, netlist parity
kicad-cli sch erc --severity-all --exit-code-violations FujiNet-BBC-Rev0.kicad_sch -o /dev/null
python3 tools/audit/bus_pinout.py | tail -1   # J1 / J2 vs the 1MHz bus (AN003, the Master manual's PL5, MAME)
python3 tools/check_nets.py | tail -1         # netlist vs docs/bbc_card.h (independent of design.py)
python3 tools/audit/bus_logic.py | tail -1    # the buffers and gates through every 1MHz bus cycle, both power-off cases
python3 tools/audit/bus_logic_mutants.py | tail -1   # ... and that gate fails on seven broken netlists
python3 tools/audit/jlc/pad_shapes.py | tail -1  # EasyEDA-derived lands: size and turn as EasyEDA's
python3 tools/audit/margins.py | tail -1      # levels, loads, the bus timing and the E_N delay, the hooks, power
if [ "${LAYOUT:-0}" = 1 ]; then
    python3 tools/gen_pcb.py                  # placement, outline, RP core graft, mux corner, fan-out, planes, rules
    python3 tools/rp_escape.py --draw         # every RP2354B signal pin's escape fan (stub + via), locked, DRC-checked
    bash tools/route_board.sh                 # Freerouting, finisher, stitching, fills, DRC
elif [ -f $PCB ]; then
    python3 tools/renet_board.py              # the routed board's net names / sheet links follow the schematic
    python3 tools/sync_fields.py              # values / MPNs / LCSC codes follow design.py
    kicad-cli pcb drc --schematic-parity --severity-error --exit-code-violations $PCB -o /dev/null
fi
if [ -f $PCB ]; then
    python3 tools/check_vias.py 2>/dev/null || true
    python3 tools/audit/layout_checks.py | tail -1   # the layout's claims, measured on the copper
    python3 tools/case_parts.py                       # case/board-anchors.scad, case/board-parts.scad
    for p in bottom top plunger; do
        openscad -o case/FujiNet-BBC-Shell-$p.stl -D "part=\"$p\"" case/FujiNet-BBC-Shell.scad 2>/dev/null
    done
    # openscad exits 1 on an empty result, which is the pass: read its words, not its status (set -o pipefail)
    chk=$(openscad -o /dev/null --export-format stl -D 'part="check"' case/FujiNet-BBC-Shell.scad 2>&1 || true)
    grep -q 'Current top level object is empty' <<<"$chk" || { echo 'shell check view not empty'; exit 1; }
    python3 tools/audit/shell_walls.py case/FujiNet-BBC-Shell-bottom.stl case/FujiNet-BBC-Shell-top.stl \
        case/FujiNet-BBC-Shell-plunger.stl | tail -1   # JLC3DP's 1.2 mm wall
fi
python3 tools/export.py                       # BOMs, schematic PDF (+ CPL/gerbers/renders with a .kicad_pcb)
if [ -f exports/jlcpcb/FujiNet-BBC-Rev0-gerbers.zip ]; then
    python3 tools/audit/check_gerbers.py | tail -1    # the zip: outline, holes, layers, plane shorts
    python3 tools/audit/check_fab.py
fi
