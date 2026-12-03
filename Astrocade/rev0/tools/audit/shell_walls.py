#!/usr/bin/env python3
"""Wall thickness of the printed shell's STLs, against JLC3DP's 1.2 mm minimum wall.

From the centre and three inner points of every facet, a ray goes inward (against the facet's
normal) to the next facet it meets; that distance is the wall there.  Walls under the limit are
listed by location (1 mm cells, cart frame of case/FujiNet-Astrocade-Shell.scad as exported).

Usage: python3 tools/audit/shell_walls.py [--limit 1.2] case/*.stl
"""
import argparse, collections, struct, sys
import numpy as np

REACH = 3.0          # only walls thinner than this are measured exactly
CELL = 1.5           # grid cell (mm) for the facet lookup


def load_stl(path):
    data = open(path, 'rb').read()
    if data[:5] == b'solid' and b'facet' in data[:300]:
        v = [list(map(float, ln.split()[1:4])) for ln in data.decode().splitlines() if ln.strip().startswith('vertex')]
        return np.array(v, dtype=float).reshape(-1, 3, 3)
    n = struct.unpack('<I', data[80:84])[0]
    a = np.frombuffer(data[84:84 + n * 50], dtype=np.dtype([('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')]))
    return a['v'].astype(float)


def walls(tri):
    e1, e2 = tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
    cr = np.cross(e1, e2)
    area = np.linalg.norm(cr, axis=1)
    keep = area > 1e-9
    tri, e1, e2, cr, area = tri[keep], e1[keep], e2[keep], cr[keep], area[keep]
    nrm = cr / area[:, None]
    lo, hi = tri.min(axis=1), tri.max(axis=1)
    grid = collections.defaultdict(list)
    for i, (a, b) in enumerate(zip(np.floor(lo / CELL).astype(int), np.floor(hi / CELL).astype(int))):
        for x in range(a[0], b[0] + 1):
            for y in range(a[1], b[1] + 1):
                for z in range(a[2], b[2] + 1):
                    grid[(x, y, z)].append(i)
    c = tri.mean(axis=1)
    pts = [c] + [(c + tri[:, k]) / 2 for k in range(3)]
    out = []
    for fi in range(len(tri)):
        d = -nrm[fi]
        for p in pts:
            o = p[fi] + d * 1e-4
            a, b = np.floor(np.minimum(o, o + d * REACH) / CELL).astype(int), np.floor(np.maximum(o, o + d * REACH) / CELL).astype(int)
            cand = set()
            for x in range(a[0], b[0] + 1):
                for y in range(a[1], b[1] + 1):
                    for z in range(a[2], b[2] + 1):
                        cand.update(grid.get((x, y, z), ()))
            cand.discard(fi)
            if not cand:
                out.append((REACH, o)); continue
            ci = np.fromiter(cand, int)
            pv = np.cross(d, e2[ci]); det = np.einsum('ij,ij->i', e1[ci], pv)
            ok = np.abs(det) > 1e-12
            inv = np.where(ok, 1.0 / np.where(ok, det, 1), 0)
            tv = o - tri[ci, 0]
            u = np.einsum('ij,ij->i', tv, pv) * inv
            qv = np.cross(tv, e1[ci])
            v = (qv @ d) * inv
            t = np.einsum('ij,ij->i', e2[ci], qv) * inv
            hit = ok & (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9) & (t > 1e-3)
            out.append((min(t[hit].min(), REACH) if hit.any() else REACH, o))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--limit', type=float, default=1.2)
    ap.add_argument('stl', nargs='+')
    a = ap.parse_args()
    bad = 0
    for path in a.stl:
        res = walls(load_stl(path))
        thin = collections.defaultdict(lambda: [9.0, 0])
        for t, o in res:
            if t < a.limit - 0.005:                 # a wall drawn at the limit passes
                k = tuple(np.round(o).astype(int)); thin[k][0] = min(thin[k][0], t); thin[k][1] += 1
        m = min(t for t, _ in res)
        print('%s: min wall %.2f mm over %d rays; %d spots under %.1f mm' % (path, m, len(res), len(thin), a.limit))
        for k, (t, n) in sorted(thin.items(), key=lambda kv: kv[1][0])[:25]:
            print('   %.2f mm at (%d, %d, %d), %d rays' % (t, *k, n))
        bad += len(thin)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
