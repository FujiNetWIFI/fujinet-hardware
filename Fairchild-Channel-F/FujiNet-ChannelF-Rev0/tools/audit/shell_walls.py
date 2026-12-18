#!/usr/bin/env python3
"""Wall thickness of the printed shell's STLs, against JLC3DP's 1.2 mm minimum wall.

From the center and three inner points of every facet, a ray goes inward (against the facet's
normal) to the next facet it meets; that distance is the wall there.  Walls under the limit are
listed by location (1 mm cells, in the frame of the STL as exported).

Usage: python3 tools/audit/shell_walls.py [--limit 1.2] case/*.stl
"""
import argparse, collections, struct, sys
import numpy

REACH = 3.0          # only walls thinner than this are measured exactly
CELL = 1.5           # grid cell (mm) for the facet lookup


def load_stl(path):
    data = open(path, 'rb').read()
    if data[:5] == b'solid' and b'facet' in data[:300]:
        verts = [list(map(float, line.split()[1:4])) for line in data.decode().splitlines()
                 if line.strip().startswith('vertex')]
        return numpy.array(verts, dtype=float).reshape(-1, 3, 3)
    count = struct.unpack('<I', data[80:84])[0]
    rec = numpy.frombuffer(data[84:84 + count * 50],
                        dtype=numpy.dtype([('nrm', '<f4', 3), ('vtx', '<f4', (3, 3)), ('attr', '<u2')]))
    return rec['vtx'].astype(float)


def cells(low, high):
    """Every grid cell key between two corners."""
    for cell_x in range(low[0], high[0] + 1):
        for cell_y in range(low[1], high[1] + 1):
            for cell_z in range(low[2], high[2] + 1):
                yield (cell_x, cell_y, cell_z)


def walls(tri):
    edge1, edge2 = tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
    cross = numpy.cross(edge1, edge2)
    area = numpy.linalg.norm(cross, axis=1)
    longest = numpy.max([numpy.linalg.norm(tri[:, 1] - tri[:, 0], axis=1), numpy.linalg.norm(edge2, axis=1),
                      numpy.linalg.norm(tri[:, 2] - tri[:, 1], axis=1)], axis=0)
    # OpenSCAD leaves sliver facets (two vertices the same, to its ASCII rounding) along some edges:
    # their normal means nothing, and a ray from one grazes the next face, so a facet less than 1 um
    # high is skipped
    keep = (area > 1e-9) & (area / numpy.maximum(longest, 1e-9) > 1e-3)
    tri, edge1, edge2, cross, area = tri[keep], edge1[keep], edge2[keep], cross[keep], area[keep]
    normal = cross / area[:, None]
    grid = collections.defaultdict(list)
    lows = numpy.floor(tri.min(axis=1) / CELL).astype(int)
    highs = numpy.floor(tri.max(axis=1) / CELL).astype(int)
    for idx, (low, high) in enumerate(zip(lows, highs)):
        for key in cells(low, high):
            grid[key].append(idx)
    center = tri.mean(axis=1)
    starts = [center] + [(center + tri[:, corner]) / 2 for corner in range(3)]
    found = []
    for face in range(len(tri)):
        ray = -normal[face]
        for start in starts:
            origin = start[face] + ray * 1e-4
            low = numpy.floor(numpy.minimum(origin, origin + ray * REACH) / CELL).astype(int)
            high = numpy.floor(numpy.maximum(origin, origin + ray * REACH) / CELL).astype(int)
            cand = set()
            for key in cells(low, high):
                cand.update(grid.get(key, ()))
            cand.discard(face)
            if not cand:
                found.append((REACH, origin))
                continue
            ids = numpy.fromiter(cand, int)
            pvec = numpy.cross(ray, edge2[ids])
            det = numpy.einsum('ij,ij->i', edge1[ids], pvec)
            usable = numpy.abs(det) > 1e-12
            inv = numpy.where(usable, 1.0 / numpy.where(usable, det, 1), 0)
            tvec = origin - tri[ids, 0]
            bary_u = numpy.einsum('ij,ij->i', tvec, pvec) * inv
            qvec = numpy.cross(tvec, edge1[ids])
            bary_v = (qvec @ ray) * inv
            dist = numpy.einsum('ij,ij->i', edge2[ids], qvec) * inv
            hit = usable & (bary_u >= -1e-9) & (bary_v >= -1e-9) & (bary_u + bary_v <= 1 + 1e-9) & (dist > 1e-3)
            found.append((min(dist[hit].min(), REACH) if hit.any() else REACH, origin))
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--limit', type=float, default=1.2)
    parser.add_argument('stl', nargs='+')
    args = parser.parse_args()
    bad = 0
    for path in args.stl:
        res = walls(load_stl(path))
        thin = collections.defaultdict(lambda: [9.0, 0])
        for dist, origin in res:
            if dist < args.limit - 0.005:              # a wall drawn at the limit passes
                key = tuple(numpy.round(origin).astype(int))
                thin[key][0] = min(thin[key][0], dist)
                thin[key][1] += 1
        least = min(dist for dist, _origin in res)
        print('%s: min wall %.2f mm over %d rays; %d spots under %.1f mm' % (path, least, len(res), len(thin), args.limit))
        for key, (dist, num) in sorted(thin.items(), key=lambda item: item[1][0])[:25]:
            print('   %.2f mm at (%d, %d, %d), %d rays' % (dist, *key, num))
        bad += len(thin)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
