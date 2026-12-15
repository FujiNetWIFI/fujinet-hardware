#!/usr/bin/env python3
"""Gate: no via may touch an SMD pad of another net.

KiCad's DRC cannot catch this: on load it re-assigns a via that sits inside a
pad to that pad's net, so a GND stitching via dropped into a +3V3 pad shows
up as one +3V3 via and passes.  This checks the board file's own nets.

Usage: python3 tools/check_vias.py [board]      exit 1 on any hit
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexpr import parse, find
import gen_pcb as gen_pcb

PCB = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else gen_pcb.PCB
tree = parse(open(PCB).read())
pads, _unused = gen_pcb.board_pads(tree)
# board_pads gives each pad's bounding box; a circular pad is tested as the circle itself, so a via
# diagonally off a round test point is not reported when it clears the copper
round_ = set()
for footprint in tree:
    if isinstance(footprint, list) and footprint and footprint[0] == 'footprint':
        ref = [str(elem[2]) for elem in footprint if isinstance(elem,
                                                                list) and elem and elem[0] == 'property' and elem[1] == 'Reference'][0]
        for elem in footprint:
            if isinstance(elem, list) and elem and elem[0] == 'pad' and elem[3] == 'circle':
                round_.add((ref, str(elem[1])))
bad = 0
num = 0
for elem in tree:
    if not (isinstance(elem, list) and elem and elem[0] == 'via'):
        continue
    num += 1
    xpos, ypos = float(find(elem, 'at')[1]), float(find(elem, 'at')[2])
    rval = float(find(elem, 'size')[1]) / 2
    net = str(find(elem, 'net')[1])
    for pad in pads:
        if pad.th or pad.net in (None, net):
            continue
        if (pad.ref, pad.num) in round_:
            hit = ((xpos - pad.cx) ** 2 + (ypos - pad.cy) ** 2) ** 0.5 < rval + pad.hw
        else:
            delta_x = max(abs(xpos - pad.cx) - pad.hw, 0)
            delta_y = max(abs(ypos - pad.cy) - pad.hh, 0)
            hit = (delta_x * delta_x + delta_y * delta_y) ** 0.5 < rval
        if hit:
            bad += 1
            print('FAIL: via %s at (%.3f, %.3f) touches %s.%s (%s)' % (net, xpos, ypos, pad.ref, pad.num, pad.net))
print('%d vias checked against SMD pads of other nets, %d failures' % (num, bad))
sys.exit(1 if bad else 0)
