#!/usr/bin/env bash
# Regenerate FujiNet-ISA Rev0 end to end: the footprints and stand-in 3D models it adds, the schematic from
# tools/design.py + tools/sch_layout.py (drawing checks, netlist parity), KiCad ERC, the card edge against the ISA
# pinout, the firmware cross-checks, the bus logic (and its mutation test) and the margins; with LAYOUT=1 also the
# board (placement, Raspberry Pi's regulator corner, plane fan-out, finger stubs, routing, DRC with schematic
# parity), without it the routed board's net names brought in step and the same DRC; then the BOMs, the schematic
# PDF, the JLCPCB / PCBWay packages, layout views and the fab gates.
# Needs KiCad 10, Python 3 (+ numpy), Java + Freerouting 2.4.1 for the board; CadQuery (CQ_PYTHON, a Python that
# imports it) for the 3D stand-ins, the bracket and its fit check -- without it the committed ones stay.
# check_nets.py reads $FUJINET_FIRMWARE (default ~/Workspace/fujinet-firmware) at $FUJINET_FIRMWARE_REF (default
# origin/master) and its pico/fujiversal submodule at the commit that ref pins.
# LAYOUT=1 regenerates and re-routes the board: routing varies run to run (README "Layout").
# REUSE_FROM=old.kicad_pcb (with LAYOUT=1) first copies that board's copper for every net the change left alone.
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1           # no __pycache__ in tools/
PCB=FujiNet-ISA-Rev0.kicad_pcb
python3 tools/harvest_symbols.py >/dev/null   # stock symbols -> tools/symcache.sexpr
python3 tools/make_fp_isa.py >/dev/null       # the card edge, the DIP switch, the side LED, the jumpers, the WROOM-1U
CQ=${CQ_PYTHON:-python3}
if $CQ -c 'import cadquery' 2>/dev/null; then HAVE_CQ=1; else HAVE_CQ=0; echo "note: no CadQuery in $CQ: 3d/ and bracket/ as committed"; fi
if [ $HAVE_CQ = 1 ]; then
    $CQ tools/make_models.py >/dev/null 2>&1  # STEP stand-ins: the SK6812SIDE-A, the WROOM-1U
    $CQ tools/make_bracket.py | tail -1       # bracket/: the sheet-metal STEP, the face DXF, the printed STL
fi
python3 tools/gen_sch.py                      # design.py + sch_layout.py -> root + 5 drawn sheets, project symbols, netlist parity
kicad-cli sch erc --severity-all --exit-code-violations FujiNet-ISA-Rev0.kicad_sch -o /dev/null
python3 tools/audit/edge_pinout.py | tail -1  # the card edge vs the ISA pinout (four sources), the fingers' order and sides
python3 tools/check_nets.py | tail -1         # netlist vs the fujiversal-isa firmware (independent of design.py)
python3 tools/audit/bus_logic.py | tail -1    # the bus switches run through every bus phase, against the firmware's assumptions
python3 tools/audit/bus_logic_mutants.py | tail -1   # ... and that gate fails on three broken netlists
python3 tools/audit/jlc/pad_shapes.py | tail -1  # EasyEDA-derived lands: size and turn as EasyEDA's
python3 tools/audit/margins.py | tail -1      # levels, loads, read timing, the mux, the LED level, power
if [ "${LAYOUT:-0}" = 1 ]; then
    python3 tools/gen_pcb.py                  # placement, outline, RP core graft, fan-out, planes, rules
    if [ -n "${REUSE_FROM:-}" ]; then
        python3 tools/reuse_copper.py "$REUSE_FROM"   # the old board's copper for the unchanged nets, locked
    fi
    bash tools/route_board.sh                 # Freerouting, finisher, stitching, fills, DRC
elif [ -f $PCB ]; then
    python3 tools/renet_board.py              # the routed board's net names / sheet links follow the schematic
    kicad-cli pcb drc --schematic-parity --severity-error --exit-code-violations $PCB -o /dev/null
fi
if [ -f $PCB ]; then
    python3 tools/check_vias.py 2>/dev/null || true
    python3 tools/audit/layout_checks.py | tail -1   # the layout's claims, measured on the copper
    if [ $HAVE_CQ = 1 ]; then
        $CQ tools/audit/bracket_fit.py | tail -1     # the bracket against the board's STEP: no overlap, the openings
    fi
fi
python3 tools/export.py                       # BOMs, schematic PDF (+ CPL/gerbers/renders with a .kicad_pcb)
if [ -f exports/jlcpcb/FujiNet-ISA-Rev0-gerbers.zip ]; then
    python3 tools/audit/check_gerbers.py | tail -1    # the zip: outline, holes, the gold fingers, the bare tab, plane shorts
    python3 tools/audit/check_fab.py
fi
