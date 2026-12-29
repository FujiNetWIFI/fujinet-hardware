#!/usr/bin/env python3
"""The GND pours on F.Cu and B.Cu, added when the board has none: route.py adds them after Freerouting, the rip_up.py
path routes without them.  stitch_gnd.py's vias tie them to the In1 plane, so this runs first.

Usage: python3 tools/pour_gnd.py
"""
import os, sys
import pcbnew
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import route

board = pcbnew.LoadBoard(route.PCB)
have = {zone.GetZoneName() for zone in board.Zones()}
added = [name for name in route.POURS if name not in have]
if 'GND_top' in added:
    route.pour(board, pcbnew.F_Cu, 'GND', 'GND_top', route.reg_cut())
if 'GND_bottom' in added:
    route.pour(board, pcbnew.B_Cu, 'GND', 'GND_bottom')
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(route.PCB, board)
print('pour_gnd: added %s' % (', '.join(added) or 'nothing'))
