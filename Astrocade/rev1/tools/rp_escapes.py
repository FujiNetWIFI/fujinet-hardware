#!/usr/bin/env python3
"""Write tools/rp_escapes.sexpr: Rev0's routed escapes from the RP2354A's signal pins, relative to U1.

Rev1 moved U2, J2 and the west power block, and Freerouting's fan-out under the 0.4 mm QFN-60
changed with them: each run walled in one pin or another (RUN, then CD3, then CA9 / CA8), and
the A* finisher found no way out.  U1 and its corner did not move, so Rev0's escapes still fit.
gen_pcb.rp_escapes() lays them down locked before the fan-out and Freerouting.

Each escape is the pad's own copper on F.Cu up to and including its first via, when that via is
within 5 mm; else its first 3 mm (a longer segment is cut there).  A cut at 3 mm left CA0 and CA5
dead-ended under the QFN, 0.1 mm short of their vias, and Freerouting could not get them out.  Power pins (rp_ring, the regulator graft), the crystal (pre-routed)
and the nets with their own links (gen_pcb.run_link, cd3_link) are left out.

Usage: python3 tools/rp_escapes.py [rev0 board]   (default: the routed Rev0 board in git, hw #78)
"""
import math, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from sexpr import parse, find, findall, Q
import gen_pcb as G

REV0 = ('72d71da', 'Astrocade/rev0/FujiNet-Astrocade-Rev0.kicad_pcb')
SKIP = {'GND', '+3V3', '+3V3_RP', 'DVDD', 'XIN', 'XOUT', 'RUN', 'CD3'}
REACH = 3.0            # an escape with no via within VIA_REACH stops here
VIA_REACH = 5.0
OUT = os.path.join(HERE, 'rp_escapes.sexpr')


def key(pos_x, pos_y):
    return (round(float(pos_x), 2), round(float(pos_y), 2))


def walk(mine, inpad, vias, net, reach):
    """The pad's F.Cu copper out to its first via, or cut where `reach` mm runs out."""
    todo, seen, got = [], set(), []
    for seg in mine:
        for end in (find(seg, 'start'), find(seg, 'end')):
            if inpad(end):
                todo.append((key(end[1], end[2]), 0.0))
    while todo:
        node, run = todo.pop()
        for seg in mine:
            if id(seg) in seen:
                continue
            beg, fin = key(*find(seg, 'start')[1:3]), key(*find(seg, 'end')[1:3])
            if node not in (beg, fin):
                continue
            far = fin if node == beg else beg
            run2 = run + math.dist(beg, fin)
            seen.add(id(seg))
            if run2 > reach:            # cut it where the reach ends; Freerouting carries on from there
                frac = (reach - run) / math.dist(beg, fin)
                if reach - run > 0.3:
                    ends = [[float(val) for val in find(seg, side)[1:3]] for side in ('start', 'end')]
                    near, away = ends if node == beg else ends[::-1]      # exact, not the rounded key
                    cut = (round(near[0] + (away[0] - near[0]) * frac, 4), round(near[1] + (away[1] - near[1]) * frac, 4))
                    got.append(['segment', ['start', *near], ['end', *cut], ['width', find(seg, 'width')[1]],
                                ['layer', 'F.Cu'], ['net', net]])
                continue
            got.append(seg)
            if far in vias and str(find(vias[far], 'net')[1]) == net:
                if all(vias[far] is not have for have in got):
                    got.append(vias[far])
            else:
                todo.append((far, run2))
    return got


def main():
    if len(sys.argv) > 1:
        text = open(sys.argv[1]).read()
    else:
        text = subprocess.run(['git', 'show', '%s:%s' % REV0], cwd=HERE, capture_output=True, text=True, check=True).stdout
    board = parse(text)
    rp_fp = next(fp for fp in findall(board, 'footprint')
                 if any(prop[1] == 'Reference' and str(prop[2]) == 'U1' for prop in findall(fp, 'property')))
    rp_x, rp_y = float(find(rp_fp, 'at')[1]), float(find(rp_fp, 'at')[2])
    pads = [pad for pad in G.board_pads(board)[0]
            if pad.ref == 'U1' and pad.net and pad.net.split('/')[-1] not in SKIP]
    segs = [item for item in board if isinstance(item, list) and item and item[0] == 'segment' and not find(item, 'locked')]
    vias = {key(*find(item, 'at')[1:3]): item for item in board if isinstance(item, list) and item and item[0] == 'via'}
    keep = []
    for pad in sorted(pads, key=lambda pin: int(pin.num)):
        mine = [seg for seg in segs if str(find(seg, 'net')[1]) == pad.net and str(find(seg, 'layer')[1]) == 'F.Cu']
        def inpad(pos):
            return abs(float(pos[1]) - pad.cx) <= pad.hw + 0.01 and abs(float(pos[2]) - pad.cy) <= pad.hh + 0.01
        got = walk(mine, inpad, vias, pad.net, VIA_REACH)
        if not any(item[0] == 'via' for item in got):
            got = walk(mine, inpad, vias, pad.net, REACH)
        if got:
            keep.append((pad, got))
    out = ['(rp_escapes', '\t(source "FujiNet-Astrocade Rev0, master %s %s; relative to U1")' % REV0]
    for pad, items in keep:
        for item in items:
            if item[0] == 'segment':
                beg, fin = find(item, 'start'), find(item, 'end')
                out.append('\t(segment (start %s %s) (end %s %s) (width %s) (layer "F.Cu") (net %s) (pin "%s"))' % (
                    round(float(beg[1]) - rp_x, 4), round(float(beg[2]) - rp_y, 4), round(float(fin[1]) - rp_x, 4),
                    round(float(fin[2]) - rp_y, 4), find(item, 'width')[1], Q(pad.net), pad.num))
            else:
                pos = find(item, 'at')
                out.append('\t(via (at %s %s) (size %s) (drill %s) (net %s) (pin "%s"))' % (
                    round(float(pos[1]) - rp_x, 4), round(float(pos[2]) - rp_y, 4), find(item, 'size')[1],
                    find(item, 'drill')[1], Q(pad.net), pad.num))
    out.append(')')
    open(OUT, 'w').write('\n'.join(out) + '\n')
    nvia = sum(1 for _pad, items in keep for item in items if item[0] == 'via')
    print('rp_escapes: %d pins, %d segments, %d vias -> %s' % (
        len(keep), sum(len(items) for _pad, items in keep) - nvia, nvia, os.path.basename(OUT)))


if __name__ == '__main__':
    main()
