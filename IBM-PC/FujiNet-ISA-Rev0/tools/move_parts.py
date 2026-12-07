#!/usr/bin/env python3
"""Move parts on the routed board to where tools/placement.py now puts them, for a late placement change that does
not justify a full re-route.  Drops the copper that touched their pads at the old spot (tracks ending on a pad,
gen_pcb's locked fan-out stubs included, and the vias at those tracks' far ends), and every unlocked track and via
of any other net that the new spot now covers.  Prints the nets left to join: hand them to reroute_region.py.
A new rotation turns the footprint's pads and texts with it (their angles are absolute in the board file).

A text edit of the board: the SWIG track lists go stale after a Remove() under Python 3.14.

Usage: python3 tools/move_parts.py KEY[,KEY...]      (design.py keys, e.g. SW_S3EN,SW_S3BOOT)
"""
import math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from sexpr import parse, dump, find, findall     # noqa: E402
import design as D                               # noqa: E402
import placement as PL                           # noqa: E402
import gen_pcb as G                              # noqa: E402

CLR = 0.2      # a foreign track this close to a moved pad is in the way
PLANES = ('GND', '+3V3', '+3V3_RP', '+5V', 'DVDD')     # their locked fan-out (stub + via) moves with the part


def rot(x, y, a):
    r = math.radians(a)
    return x * math.cos(r) + y * math.sin(r), -x * math.sin(r) + y * math.cos(r)


def pads_of(fp):
    """[(net, cx, cy, half-diagonal)] of a footprint s-expression, board frame."""
    at = find(fp, 'at')
    fx, fy, fr = float(at[1]), float(at[2]), float(at[3]) if len(at) > 3 else 0.0
    out = []
    for p in findall(fp, 'pad'):
        pa, sz, n = find(p, 'at'), find(p, 'size'), find(p, 'net')
        dx, dy = rot(float(pa[1]), float(pa[2]), fr)
        out.append((str(n[-1]) if n else None, fx + dx, fy + dy, math.hypot(float(sz[1]), float(sz[2])) / 2))
    return out


def seg_pt(px, py, x0, y0, x1, y1):
    dx, dy = x1 - x0, y1 - y0
    t = 0 if dx == dy == 0 else max(0, min(1, ((px - x0) * dx + (py - y0) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - x0 - t * dx, py - y0 - t * dy)


def main():
    keys = sys.argv[1].split(',')
    t = parse(open(G.PCB).read())
    refs = {D.KEY[k]: k for k in keys}
    fps = {}
    for e in t:
        if isinstance(e, list) and e and e[0] == 'footprint':
            r = next((str(p[2]) for p in findall(e, 'property') if str(p[1]) == 'Reference'), None)
            if r in refs:
                fps[r] = e
    old = [q for r in refs for q in pads_of(fps[r])]
    moves = {}                                             # ref -> (old x, y, rot, new x, y, rot)
    for r, k in refs.items():
        at = find(fps[r], 'at')
        moves[r] = (float(at[1]), float(at[2]), float(at[3]) if len(at) > 3 else 0.0) + tuple(PL.place_of(k))
    carry = []                                             # locked plane fan-out on a moved pad: (item, ref)
    for e in t:
        if isinstance(e, list) and e and e[0] == 'segment' and find(e, 'locked') and str(find(e, 'net')[1]) in PLANES:
            a, b = find(e, 'start'), find(e, 'end')
            for r in refs:
                if any(q[0] == str(find(e, 'net')[1]) and math.hypot(float(a[1]) - q[1], float(a[2]) - q[2]) <= q[3]
                       for q in pads_of(fps[r])):
                    carry.append((e, r))
                    ends = (round(float(b[1]), 4), round(float(b[2]), 4))
                    carry += [(v, r) for v in t if isinstance(v, list) and v and v[0] == 'via' and
                              (round(float(find(v, 'at')[1]), 4), round(float(find(v, 'at')[2]), 4)) == ends]
    for r, k in refs.items():
        x, y, a = PL.place_of(k)
        at = find(fps[r], 'at')
        was = float(at[3]) if len(at) > 3 else 0.0
        at[1:] = [x, y] + ([a] if a else [])
        if a != was:
            for e in findall(fps[r], 'pad') + findall(fps[r], 'property') + findall(fps[r], 'fp_text'):
                pa = find(e, 'at')
                if pa is not None:
                    ang = ((float(pa[3]) if len(pa) > 3 else 0.0) + a - was) % 360
                    pa[3:] = [round(ang, 4)] if ang else []
    def xf(r, x, y):
        ox, oy, orot, nx, ny, nrot = moves[r]
        dx, dy = rot(x - ox, y - oy, nrot - orot)
        return round(nx + dx, 4), round(ny + dy, 4)
    carried = set()
    for e, r in carry:
        if id(e) in carried:
            continue
        carried.add(id(e))
        for k in (('start', 'end') if e[0] == 'segment' else ('at',)):
            p = find(e, k)
            p[1], p[2] = xf(r, float(p[1]), float(p[2]))
    new = [q for r in refs for q in pads_of(fps[r])]
    segs = [e for e in t if isinstance(e, list) and e and e[0] == 'segment']
    vias = [e for e in t if isinstance(e, list) and e and e[0] == 'via']
    drop, foreign = set(), set()
    for s in segs:
        net = str(find(s, 'net')[1])
        a, b = find(s, 'start'), find(s, 'end')
        x0, y0, x1, y1 = float(a[1]), float(a[2]), float(b[1]), float(b[2])
        w = float(find(s, 'width')[1]) / 2
        if id(s) in carried:
            continue
        for n, px, py, rr in old:                          # touched a pad at the old spot
            if n == net and (math.hypot(x0 - px, y0 - py) <= rr or math.hypot(x1 - px, y1 - py) <= rr):
                drop.add(id(s))
        for n, px, py, rr in new:                          # crosses a pad at the new spot
            if n != net and not find(s, 'locked') and seg_pt(px, py, x0, y0, x1, y1) <= rr + w + CLR:
                foreign.add(net)
    ends = set()
    for s in segs:
        if id(s) in drop:
            ends |= {(round(float(find(s, k)[1]), 4), round(float(find(s, k)[2]), 4)) for k in ('start', 'end')}
    old_nets = {q[0] for q in old}
    for v in vias:
        a = find(v, 'at')
        if id(v) in carried:
            continue
        if (round(float(a[1]), 4), round(float(a[2]), 4)) in ends and str(find(v, 'net')[1]) in old_nets:
            drop.add(id(v))
        for n, px, py, rr in new:
            if str(find(v, 'net')[1]) != n and not find(v, 'locked') and \
                    math.hypot(float(a[1]) - px, float(a[2]) - py) <= rr + float(find(v, 'size')[1]) / 2 + CLR:
                foreign.add(str(find(v, 'net')[1]))
    for e in segs + vias:
        if str(find(e, 'net')[1]) in foreign and not find(e, 'locked'):
            drop.add(id(e))
    t = [e for e in t if id(e) not in drop]
    open(G.PCB, 'w').write(dump(t) + '\n')
    joined = sorted({q[0] for q in old if q[0] and q[0] != 'GND'} | foreign)
    print('move_parts: moved %s; %d copper items dropped; nets to join: %s' % (', '.join(keys), len(drop), ','.join(joined)))


if __name__ == '__main__':
    main()
