#!/usr/bin/env python3
"""Escape fans for the RP2354B before routing: every signal pin gets a locked F.Cu stub to a via (onto In3 / B)
outside the package's pad square, drawn from fixed geometry (GROUPS below) rather than routed.  Freerouting's own
fan-out walled pins in at the 0.4 mm pitch, and so did every grid-A* escape and whole-net pre-route tried on
2026-12-15; with the fans drawn first, Freerouting only joins each via to the rest of its net, and no RP pin is left
open.  A fan DRC finds in a clearance or short (a part in its way) is taken back and left to the routers.

Usage: python3 tools/rp_escape.py --draw        (build_all.sh, LAYOUT=1, before tools/route_board.sh)"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import finish_route as finish_route
import gen_pcb as gen_pcb
from sexpr import parse, dump


# escape fans per pin group, RP-relative (board frame round the RP at rotation 90, y south).  A group's pins, taken
# from its anchor, leave their side at 0.4 mm pitch, spread at 45 deg to 0.8 mm pitch (the anchor's track shifted by
# `off` first) and end at vias in two staggered rows: the even tracks' 0.6 mm past their spread, the odd tracks'
# 1.4 mm, so same-row vias sit 1.6 mm apart and the other row's tracks pass between them.  `even` lists the odd
# tracks that take the inner row instead (a part in the way).
# (pins from the anchor, outward normal, lateral direction, off, even)
GROUPS = [
    ([33, 34, 35, 36, 37, 38, 39, 40], (1, 0), (0, -1), 0.0, (1,)),        # east, upper: north, over the crystal
    ([28, 27, 26, 25, 23, 22, 21], (1, 0), (0, 1), 0.4, (1, 3, 5)),        # east, lower: south, clear of XIN / C_XIN
    ([49, 48, 47, 46, 45, 44, 43, 42], (0, -1), (1, 0), 0.4, ()),          # north, east half: east
    ([52, 53, 55, 56, 58], (0, -1), (-1, 0), 0.4, ()),                     # north, west half: west
    ([11, 9, 8, 7, 6, 4, 3, 2, 1], (0, 1), (-1, 0), 0.0, (7,)),            # south, west half: west
    ([12, 13, 14, 16, 17, 18, 19, 20], (0, 1), (1, 0), 0.4, ()),           # south, east half: east, to the buffers
    ([77, 78, 79, 80], (-1, 0), (0, 1), 0.4, ()),                          # west, A0-A3: south
]
PAD_END = 5.35


def fan_items(board, width=0.2):
    """The escape fans drawn outright (--draw), {net: [items]}: per pin, straight out from the pad, a 45 deg spread to
    its lateral slot, straight on to its via; locked.  The bends are staggered: each track turns 0.4 mm before the
    one nearer its group's anchor, so parallel diagonals sit 0.57 mm apart (turning together they would be 0.28 mm
    apart, under a 0.2 mm track's 0.35) and every diagonal of a group ends at one radius; the vias then sit in two
    staggered rows past it."""
    import uuid
    from sexpr import Q
    (origin_x, origin_y, rot), pin = gen_pcb.rp_frame(board)
    out = {}
    for pins, (norm_x, norm_y), (delta_x, delta_y), off, even in GROUPS:
        first = pin[str(pins[0])]
        lat0 = (first.cx - origin_x) * delta_x + (first.cy - origin_y) * delta_y
        KEYS = len(pins) - 1
        radius1 = PAD_END + 0.3
        for idx, num in enumerate(pins):
            pnt = pin[str(num)]
            lat = (pnt.cx - origin_x) * delta_x + (pnt.cy - origin_y) * delta_y
            final = lat0 + off + 0.8 * idx
            shift = abs(final - lat)
            refs = radius1 + 0.4 * (KEYS - idx)
            re_ = refs + shift
            via_r = re_ + (0.6 if (idx % 2 == 0 or idx in even) else 1.4)
            point = lambda rval, layer: (round(origin_x + norm_x * rval + delta_x * layer, 4),
                                         round(origin_y + norm_y * rval + delta_y * layer, 4))
            pts = [(round(pnt.cx, 4), round(pnt.cy, 4)), point(refs, lat), point(re_, final), point(via_r, final)]
            items = []
            for (x_start, y_start), (x_end, y_end) in zip(pts, pts[1:]):
                if (x_start, y_start) != (x_end, y_end):
                    items.append(['segment', ['start', x_start, y_start], ['end', x_end, y_end], ['width', width],
                                  ['layer', Q('F.Cu')],
                                  ['locked', 'yes'], ['net', Q(pnt.net)], ['uuid', Q(str(uuid.uuid4()))]])
            items.append(['via', ['at', pts[-1][0], pts[-1][1]], ['size', finish_route.VIA_D],
                          ['drill', finish_route.VIA_DRILL],
                          ['layers', Q('F.Cu'), Q('B.Cu')], ['locked', 'yes'], ['net', Q(pnt.net)],
                          ['uuid', Q(str(uuid.uuid4()))]])
            out[pnt.net] = items
    return out


def draw():
    """Draw every fan, then take back each fan that DRC finds in a clearance or short (a part in its way): the rest
    stay, locked; the pins taken back are left to the routers."""
    import json, re, subprocess, tempfile
    base = open(finish_route.PCB).read()
    board = parse(base)
    fans = fan_items(board)
    kval = max(idx for idx,
               elem in enumerate(board) if isinstance(elem, list) and elem and elem[0] in ('segment', 'via',
                                                                                           'footprint'))
    board[kval + 1:kval + 1] = [item for items in fans.values() for item in items]
    open(finish_route.PCB, 'w').write(dump(board) + '\n')
    fname = os.path.join(tempfile.gettempdir(), 'fujinet-bbc-rev0-escape-%d.json' % os.getpid())
    subprocess.run(['kicad-cli', 'pcb', 'drc', '--format', 'json', '-o', fname, finish_route.PCB], capture_output=True)
    bad = set()
    for val in json.load(open(fname))['violations']:
        if val['severity'] == 'error' and val['type'] in ('clearance', 'shorting_items', 'hole_clearance', 'tracks_crossing'):
            for item in val['items']:
                found = re.search(r'\[(.*?)\]', item['description'])
                if found and found.group(1) in fans:
                    bad.add(found.group(1))
    board = parse(base)
    board[kval + 1:kval + 1] = [item for key, items in fans.items() if key not in bad for item in items]
    open(finish_route.PCB, 'w').write(dump(board) + '\n')
    print('rp_escape: %d fans drawn, %d kept, %d taken back: %s' % (len(fans), len(fans) - len(bad), len(bad),
                                                                     ', '.join(sorted(bad))))
    return 0


if __name__ == '__main__':
    if '--draw' not in sys.argv:
        sys.exit(__doc__)
    sys.exit(draw())
