#!/usr/bin/env bash
# Regenerate FujiNet-S100 Rev0 end to end: the footprints, the schematic from tools/design.py + tools/sch_layout.py
# (drawing checks, netlist parity), KiCad ERC, the edge connector against the S-100 bus (three sources), the firmware
# contract cross-check, the bus logic (and its mutation test) and the margins; with LAYOUT=1 also the board (placement,
# Raspberry Pi's regulator corner, the RP2354B's fan, ground vias, routing, DRC with schematic parity), without it the
# routed board's net names and fields brought in step and the same DRC; then the layout checks, the BOMs, the schematic
# PDF, the JLCPCB / PCBWay packages, layout views and the fab gates.
# Needs KiCad 10, Python 3 (+ numpy), a C compiler (docs/s100_glue.h), Java + Freerouting 2.4.1 for the board.
# LAYOUT=1 regenerates and re-routes the board: routing varies run to run (README "Layout").
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1           # no __pycache__ in tools/
export PYTHONUNBUFFERED=1
PCB=FujiNet-S100-Rev0.kicad_pcb
python3 tools/harvest_symbols.py >/dev/null   # stock symbols -> tools/symcache.sexpr
python3 tools/make_fp_s100.py >/dev/null      # the card edge, solder jumpers and the other drawn footprints
python3 tools/gen_sch.py                      # design.py + sch_layout.py -> root + 7 drawn sheets, project symbols, netlist parity
kicad-cli sch erc --severity-all --exit-code-violations FujiNet-S100-Rev0.kicad_sch -o /dev/null
python3 tools/audit/edge_pinout.py | tail -1  # every finger vs IEEE 696, the Altair 8800b and the IMSAI 8080
python3 tools/check_nets.py | tail -1         # netlist vs docs/s100_card.h (independent of design.py)
python3 tools/audit/bus_logic.py | tail -1    # the netlist's gates vs the firmware's docs/s100_glue.h, every decode
python3 tools/audit/bus_logic_mutants.py | tail -1   # ... and that gate fails on 26 broken netlists
python3 tools/audit/jlc/pad_shapes.py | tail -1  # EasyEDA-derived lands: size and turn as EasyEDA's
python3 tools/audit/margins.py | tail -1      # the wait state's timing, levels, power, heat
if [ "${LAYOUT:-0}" = 1 ]; then
    python3 tools/gen_pcb.py                  # placement, outline, RP core graft and fan, mux corner, ground vias, rules
    bash tools/route_board.sh                 # Freerouting, finisher, stitching, fills, DRC
elif [ -f $PCB ]; then
    python3 tools/renet_board.py              # the routed board's net names / sheet links follow the schematic
    python3 tools/sync_fields.py              # values / MPNs / LCSC codes follow design.py
    kicad-cli pcb drc --schematic-parity --severity-error --exit-code-violations $PCB -o /dev/null
fi
if [ -f $PCB ]; then
    python3 tools/check_vias.py
    python3 tools/audit/layout_checks.py | tail -1   # the layout's claims, measured on the copper
fi
python3 tools/export.py                       # BOMs, schematic PDF (+ CPL/gerbers/renders with a .kicad_pcb)
if [ -f exports/jlcpcb/FujiNet-S100-Rev0-gerbers.zip ]; then
    python3 tools/audit/check_gerbers.py | tail -1    # the zip: outline, holes, fingers, layers, plane shorts
    python3 tools/audit/check_fab.py
fi
