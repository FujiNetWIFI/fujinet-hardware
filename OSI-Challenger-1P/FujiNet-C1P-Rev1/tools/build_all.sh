#!/usr/bin/env bash
# Regenerate FujiNet-C1P Rev1 end to end: its own footprints, the schematic from
# tools/design.py + tools/sch_layout.py (drawing checks, netlist parity), KiCad ERC, J1 against the C1P's pinout,
# the firmware cross-checks and the margins; with
# LAYOUT=1 also the board (placement, Raspberry Pi's regulator corner, plane fan-out, routing, DRC with
# schematic parity), without it the routed board's net names brought in step and the same DRC; then the BOMs, the schematic PDF, the JLCPCB / PCBWay packages, layout views and
# the fab gates.
# Needs KiCad 10, Python 3 (+ numpy), Java + Freerouting 2.4.1 for the board.
# check_nets.py reads pico/osic1p from $FUJINET_FIRMWARE (default ~/Workspace/fn-osic1p, the bring-up's
# dev tree) at $FUJINET_FIRMWARE_REF (default '': its working tree).
# LAYOUT=1 regenerates and re-routes the board: routing varies run to run (README "Layout").
# REUSE_FROM=old.kicad_pcb (with LAYOUT=1) first copies that board's copper for every net the change left
# alone or only moved (tools/reuse_copper.py): how Rev1 was routed, from Rev0's board (README "Layout").
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1           # no __pycache__ in tools/
PCB=FujiNet-C1P-Rev1.kicad_pcb
python3 tools/harvest_symbols.py >/dev/null   # stock symbols -> tools/symcache.sexpr
python3 tools/make_fp_c1p.py >/dev/null       # J1's pin strips, J2's socket, the DIP switch, the 6-32 hole
python3 tools/gen_sch.py                      # design.py + sch_layout.py -> root + 5 drawn sheets, project symbols, netlist parity
kicad-cli sch erc --severity-all --exit-code-violations FujiNet-C1P-Rev1.kicad_sch -o /dev/null
python3 tools/audit/j1_pinout.py | tail -1       # J1 / J2 vs the C1P's J1 (SAMS 600 / 610 schematics), the footprint vs EasyEDA
python3 tools/check_nets.py | tail -1         # netlist vs the pico/osic1p firmware (independent of design.py)
python3 tools/audit/bus_logic.py | tail -1    # the bus glue run through every 6502 cycle, against main.c's assumptions
python3 tools/audit/margins.py | tail -1      # levels, loads, contention, read timing, power
if [ "${LAYOUT:-0}" = 1 ]; then
    python3 tools/gen_pcb.py                  # placement, outline, RP core graft, fan-out, planes, rules
    if [ -n "${REUSE_FROM:-}" ]; then
        python3 tools/reuse_copper.py "$REUSE_FROM"   # the old board's copper for the unchanged nets, locked
        export ROUTER="${ROUTER:-rip_up}"
    fi
    bash tools/route_board.sh                 # the router, clean-up, stitching, fills, DRC
elif [ -f $PCB ]; then
    python3 tools/renet_board.py              # the routed board's net names / sheet links follow the schematic
    kicad-cli pcb drc --schematic-parity --severity-error --exit-code-violations $PCB -o /dev/null
fi
if [ -f $PCB ]; then
    python3 tools/check_vias.py 2>/dev/null || true
    python3 tools/audit/layout_checks.py | tail -1   # the layout's claims, measured on the copper
    # J1 on the 600 board's own J1, all 40 pins (Jon's KiCad 600D, skipped where it isn't checked out)
    if [ -d "$HOME/Workspace/OSI-600D-SuperBoard-II" ]; then python3 tools/audit/mate_600.py; fi
fi
python3 tools/export.py                       # BOMs, schematic PDF (+ CPL/gerbers/renders with a .kicad_pcb)
if [ -f exports/jlcpcb/FujiNet-C1P-Rev1-gerbers.zip ]; then
    python3 tools/audit/check_gerbers.py | tail -1    # the zip: outline, holes, header drills, antenna band, plane shorts
    python3 tools/audit/check_fab.py
fi
