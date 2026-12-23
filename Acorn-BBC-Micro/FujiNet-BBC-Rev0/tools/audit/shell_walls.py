#!/usr/bin/env python3
"""Wall thickness of the printed shell's STLs, against JLC3DP's 1.2 mm minimum wall.

From the center and three inner points of every facet, a ray goes inward (against the facet's
normal) to the next facet it meets; that distance is the wall there.  Walls under the limit are
listed by location (1 mm cells, shell frame of case/FujiNet-BBC-Shell.scad as exported).

Usage: python3 tools/audit/shell_walls.py [--limit 1.2] case/*.stl
"""
import argparse, collections, struct, sys
import numpy as numpy

REACH = 3.0          # only walls thinner than this are measured exactly
CELL = 1.5           # grid cell (mm) for the facet lookup


def load_stl(path):
    data = open(path, 'rb').read()
    if data[:5] == b'solid' and b'facet' in data[:300]:
        val = [list(map(float,
                        splitline.split()[1:4])) for splitline in data.decode().splitlines() if splitline.strip().startswith('vertex')]
        return numpy.array(val, dtype=float).reshape(-1, 3, 3)
    num = struct.unpack('<I', data[80:84])[0]
    first = numpy.frombuffer(data[84:84 + num * 50],
                             dtype=numpy.dtype([('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')]))
    return first['v'].astype(float)


def walls(tri):
    edge1, edge2 = tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
    cross = numpy.cross(edge1, edge2)
    area = numpy.linalg.norm(cross, axis=1)
    keep = area > 1e-9
    tri, edge1, edge2, cross, area = tri[keep], edge1[keep], edge2[keep], cross[keep], area[keep]
    nrm = cross / area[:, None]
    low, high = tri.min(axis=1), tri.max(axis=1)
    grid = collections.defaultdict(list)
    for idx, (first,
              second) in enumerate(zip(numpy.floor(low / CELL).astype(int), numpy.floor(high / CELL).astype(int))):
        for xpos in range(first[0], second[0] + 1):
            for ypos in range(first[1], second[1] + 1):
                for zpos in range(first[2], second[2] + 1):
                    grid[(xpos, ypos, zpos)].append(idx)
    cval = tri.mean(axis=1)
    pts = [cval] + [(cval + tri[:, kdx]) / 2 for kdx in range(3)]
    out = []
    for tri_idx in range(len(tri)):
        dval = -nrm[tri_idx]
        for pnt in pts:
            obj = pnt[tri_idx] + dval * 1e-4
            first, second = numpy.floor(numpy.minimum(obj, obj + dval * REACH) / CELL).astype(int), numpy.floor(numpy.maximum(obj, obj + dval * REACH) / CELL).astype(int)
            cand = set()
            for xpos in range(first[0], second[0] + 1):
                for ypos in range(first[1], second[1] + 1):
                    for zpos in range(first[2], second[2] + 1):
                        cand.update(grid.get((xpos, ypos, zpos), ()))
            cand.discard(tri_idx)
            if not cand:
                out.append((REACH, obj)); continue
            cand_idx = numpy.fromiter(cand, int)
            pvec = numpy.cross(dval, edge2[cand_idx]); det = numpy.einsum('ij,ij->i', edge1[cand_idx], pvec)
            good = numpy.abs(det) > 1e-12
            inv = numpy.where(good, 1.0 / numpy.where(good, det, 1), 0)
            tvec = obj - tri[cand_idx, 0]
            unit = numpy.einsum('ij,ij->i', tvec, pvec) * inv
            qvec = numpy.cross(tvec, edge1[cand_idx])
            val = (qvec @ dval) * inv
            tval = numpy.einsum('ij,ij->i', edge2[cand_idx], qvec) * inv
            hit = good & (unit >= -1e-9) & (val >= -1e-9) & (unit + val <= 1 + 1e-9) & (tval > 1e-3)
            out.append((min(tval[hit].min(), REACH) if hit.any() else REACH, obj))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--limit', type=float, default=1.2)
    parser.add_argument('stl', nargs='+')
    first = parser.parse_args()
    bad = 0
    for path in first.stl:
        res = walls(load_stl(path))
        thin = collections.defaultdict(lambda: [9.0, 0])
        for tval, obj in res:
            if tval < first.limit - 0.005:                 # a wall drawn at the limit passes
                kval = tuple(numpy.round(obj).astype(int)); thin[kval][0] = min(thin[kval][0], tval); thin[kval][1] += 1
        found = min(tval for tval, _unused in res)
        print('%s: min wall %.2f mm over %d rays; %d spots under %.1f mm' % (path, found, len(res), len(thin),
                                                                             first.limit))
        for kval, (tval, num) in sorted(thin.items(), key=lambda item: item[1][0])[:25]:
            print('   %.2f mm at (%d, %d, %d), %d rays' % (tval, *kval, num))
        bad += len(thin)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
