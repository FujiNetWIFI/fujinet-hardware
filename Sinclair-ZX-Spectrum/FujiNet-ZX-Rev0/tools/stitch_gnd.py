#!/usr/bin/env python3
"""GND stitching vias: a grid over the body plus a row just inside the board edge,
tying the F.Cu / B.Cu pours to the In1 plane (return paths for the layer changes
Freerouting makes, and a ground guard along the edges).  Every candidate is tried
and KiCad's DRC decides: vias in any violation are dropped, so the result is
DRC-clean by construction.  The vias are locked (tidy/finish leave them alone).

Usage: python3 tools/stitch_gnd.py [board.kicad_pcb] [--pitch 4.0] [--edge 1.2]
"""
import os, sys, json, math, subprocess, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexpr import parse, dump, find, Q
import gen_pcb as gen_pcb

_args = [first for first in sys.argv[1:] if not first.startswith('--')]
PCB = os.path.abspath(_args[0]) if _args else gen_pcb.PCB
PITCH = float(next((first.split('=')[1] for first in sys.argv[1:] if first.startswith('--pitch=')), 4.0))
EDGE = float(next((first.split('=')[1] for first in sys.argv[1:] if first.startswith('--edge=')), 1.2))
VIA_D, VIA_DRILL = 0.6, 0.3


def inside(xpos, ypos):
    return gen_pcb.point_in_poly(xpos, ypos, gen_pcb.OUTLINE)


def candidates():
    pts = []
    origin_x, origin_y, _unused = gen_pcb.PLACE['U1'] if gen_pcb.PLACE else (0, 0, 0)
    # grid over the body (tab excluded), staggered every other row
    ypos = gen_pcb.BODY_N + EDGE + PITCH / 2
    row = 0
    while ypos < gen_pcb.BODY_S - EDGE:
        xpos = gen_pcb.BODY_W + EDGE + (PITCH / 2 if row % 2 else PITCH)
        while xpos < gen_pcb.BODY_E - EDGE:
            pts.append((round(xpos, 2), round(ypos, 2)))
            xpos += PITCH
        ypos += PITCH
        row += 1
    # guard row along the outline, EDGE inside every edge of the body (notches included)
    count = len(gen_pcb.OUTLINE)
    for idx in range(count):
        (x_a, y_a), (x_b, y_b) = gen_pcb.OUTLINE[idx], gen_pcb.OUTLINE[(idx + 1) % count]
        if max(y_a, y_b) <= gen_pcb.TAB_Y + 0.01 and min(x_a, x_b) >= gen_pcb.placement.TAB_X0 - 0.01 and max(x_a,
                                                                                                              x_b) <= gen_pcb.placement.TAB_X1 + 0.01:
            continue                                  # the tab's own edges
        length = math.hypot(x_b - x_a, y_b - y_a)
        if length < 2.0:
            continue
        kval = max(1, int(length / (PITCH / 1.5)))
        for jdx in range(1, kval):
            tval = jdx / kval
            pnt_x, pnt_y = x_a + (x_b - x_a) * tval, y_a + (y_b - y_a) * tval
            # inward normal: the outline is traced clockwise (y down), so inside is to the right
            norm_x, norm_y = (y_b - y_a) / length, -(x_b - x_a) / length
            ctr_x, ctr_y = pnt_x + norm_x * EDGE, pnt_y + norm_y * EDGE
            if not inside(ctr_x, ctr_y):
                ctr_x, ctr_y = pnt_x - norm_x * EDGE, pnt_y - norm_y * EDGE
            if inside(ctr_x, ctr_y) and ctr_y > gen_pcb.TAB_Y + EDGE:
                pts.append((round(ctr_x, 2), round(ctr_y, 2)))
    out = []
    pts = [gen_pcb.snap_via(xpos, ypos) for xpos,
           ypos in pts]          # in the lane band, onto a gap between the In2 lanes
    for xpos, ypos in pts:
        if not inside(xpos, ypos):
            continue
        if any(math.hypot(xpos - hole_x, ypos - hole_y) < dval / 2 + 1.0 for hole_x, hole_y, dval in gen_pcb.HOLES):
            continue
        if abs(xpos - origin_x) < gen_pcb.UNDER + 1.0 and abs(ypos - origin_y) < gen_pcb.UNDER + 1.0:
            continue                                  # keep the DVDD island under the RP whole
        if any(gen_pcb.plane_net_at(xpos + delta_x, ypos + delta_y) == 'DVDD'
               for delta_x in (-0.6, 0, 0.6) for delta_y in (-0.6, 0, 0.6)):
            continue                                  # ... and its lobe / bridge west of the package
        out.append((xpos, ypos))
    return out


def via(xpos, ypos, idx):
    return ['via', ['at', xpos, ypos], ['size', VIA_D], ['drill', VIA_DRILL], ['locked', 'yes'],
            ['layers', Q('F.Cu'), Q('B.Cu')], ['net', Q('GND')], ['uuid', Q(str(gen_pcb.uid('stitch', idx)))]]


def drc_uuids():
    """uuids of items in any DRC violation, plus GND vias that connect to nothing (a via in
    an area without the plane, e.g. the antenna keep-out, shows up among the unconnected items)."""
    fname = os.path.join(tempfile.gettempdir(), 'fujinet-zx-rev0-stitch-%d.json' % os.getpid())
    subprocess.run(['kicad-cli', 'pcb', 'drc', '--refill-zones', '--format', 'json', '-o', fname, PCB], capture_output=True)
    data = json.load(open(fname))
    bad = set()
    for val in data.get('violations', []):
        for item in val['items']:
            bad.add(item['uuid'])        # via_dangling included: a via touching one layer only is no stitch
    for unit in data.get('unconnected_items', []):
        for item in unit['items']:
            if item['description'].startswith('Via [GND]'):
                bad.add(item['uuid'])
    return bad, data


def main():
    gen_pcb.do_placement(gen_pcb.place)          # fills G.PLACE (U1's position for the under-RP exclusion)
    board = parse(open(PCB).read())
    # never in or against a pad, whatever its net: DRC allows a GND via in a GND pad, but an
    # untented via in an SMD pad wicks the solder away during reflow
    pads, _unused = gen_pcb.board_pads(board)
    def off_pads(xpos, ypos):
        return all(max(abs(xpos - pad.cx) - pad.hw, 0) ** 2 + max(abs(ypos - pad.cy) - pad.hh,
                                                                  0) ** 2 > (VIA_D / 2 + 0.2) ** 2
                   for pad in pads)
    allc0 = set(candidates())
    # an earlier run's stitching vias inside pads go
    board = [elem for elem in board if not (isinstance(elem,
                                                       list) and elem and elem[0] == 'via' and str(find(elem,
                                                                                                        'net')[1]) == 'GND'
             and (round(float(find(elem, 'at')[1]), 2), round(float(find(elem, 'at')[2]), 2)) in allc0
             and not off_pads(float(find(elem, 'at')[1]), float(find(elem, 'at')[2])))]
    have = {(round(float(find(elem, 'at')[1]), 2), round(float(find(elem, 'at')[2]), 2))
            for elem in board if isinstance(elem, list) and elem and elem[0] == 'via'}
    allc = {cval for cval in allc0 if off_pads(*cval)}
    cand = [pnt for pnt in allc if pnt not in have]
    kval = max(idx for idx,
               elem in enumerate(board) if isinstance(elem, list) and elem and elem[0] in ('segment', 'via',
                                                                                           'footprint'))
    new = [via(xpos, ypos, idx) for idx, (xpos, ypos) in enumerate(cand)]
    board[kval + 1:kval + 1] = new
    open(PCB, 'w').write(dump(board) + '\n')
    # this run's vias, plus an earlier run's (a GND via on a candidate spot): all judged again
    mine = {str(find(elem, 'uuid')[1]) for elem in board if isinstance(elem, list) and elem and elem[0] == 'via'
            and str(find(elem, 'net')[1]) == 'GND'
            and (round(float(find(elem, 'at')[1]), 2), round(float(find(elem, 'at')[2]), 2)) in allc}
    for _unused in range(10):
        bad, _unused_d = drc_uuids()
        drop = bad & mine
        if not drop:
            break
        board = [elem for elem in board if not (isinstance(elem, list) and elem and elem[0] == 'via'
                                                and str(find(elem, 'uuid')[1]) in drop)]
        mine -= drop
        open(PCB, 'w').write(dump(board) + '\n')
    print('stitch_gnd: %d candidates, %d GND stitching vias on the board (%d dropped by DRC)' % (len(allc), len(mine), len(allc) - len(mine)))


if __name__ == '__main__':
    main()
