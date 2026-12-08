#!/usr/bin/env python3
"""Every footprint in the project library built from an EasyEDA footprint (same pad numbers as a cached LCSC part,
tools/audit/jlc/easyeda_cache/) has, pad for pad, the copper size EasyEDA has: width and height on the board's
axes, EasyEDA's pad turn (its field 11) and the part's measured turn (jlc_rotations.json: ours is EasyEDA's
footprint turned by rotation_correction_deg) applied.  measure_rotations.py compares pad centres only; this catches
a land drawn across its lead (the 5-way DIP switch's, 2026-12-07).

Usage: python3 tools/audit/jlc/pad_shapes.py        exit 1 on a mismatch
"""
import glob, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(os.path.dirname(HERE))
PRJ = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
sys.dont_write_bytecode = True
import design as D                         # noqa: E402
from sexpr import parse, find, findall     # noqa: E402

TOL = 0.05


def easyeda_pads(path):
    data = json.load(open(path))['result']['packageDetail']['dataStr']
    out = {}
    for shp in data['shape']:
        fld = shp.split('~')
        if fld[0] == 'PAD':
            w, h = float(fld[4]) * 0.254, float(fld[5]) * 0.254
            if round(float(fld[11] or 0)) % 180 == 90:
                w, h = h, w
            out.setdefault(fld[8], (w, h))
    return out


def our_pads(path):
    out = {}
    for pad in findall(parse(open(path).read()), 'pad'):
        if str(pad[2]) != 'smd':
            continue
        size, at = find(pad, 'size'), find(pad, 'at')
        w, h = float(size[1]), float(size[2])
        if len(at) > 3 and round(float(at[3])) % 180 == 90:
            w, h = h, w
        out.setdefault(str(pad[1]), (w, h))
    return out


def main():
    used = {(str(p.footprint).split(':')[-1], p.lcsc) for p in D.PARTS if p.lcsc}
    turn = {(e['footprint'], e['lcsc']): e['rotation_correction_deg']
            for e in json.load(open(os.path.join(HERE, 'jlc_rotations.json')))}
    fails = checked = 0
    for name, lcsc in sorted(used):
        fp_path = os.path.join(PRJ, D.LIB + '.pretty', name + '.kicad_mod')
        ee_path = os.path.join(HERE, 'easyeda_cache', lcsc + '.json')
        if not (os.path.exists(fp_path) and os.path.exists(ee_path)):
            continue
        ours, theirs = our_pads(fp_path), easyeda_pads(ee_path)
        if round(turn.get((name, lcsc), 0)) % 180 == 90:
            theirs = {n: (h, w) for n, (w, h) in theirs.items()}
        if set(ours) != set(theirs) or len(ours) < 2:
            continue                       # a KiCad library footprint, numbered its own way: measure_rotations.py
        checked += 1
        bad = [(n, ours[n], theirs[n]) for n in ours
               if not (abs(ours[n][0] - theirs[n][0]) < TOL and abs(ours[n][1] - theirs[n][1]) < TOL)
               and not (abs(ours[n][0] - theirs[n][1]) < TOL and abs(ours[n][1] - theirs[n][0]) < TOL
                        and abs(theirs[n][0] - theirs[n][1]) < TOL)]
        turned = [b for b in bad if abs(b[1][0] - b[2][1]) < TOL and abs(b[1][1] - b[2][0]) < TOL]
        if turned:
            fails += 1
            print('FAIL %s (%s): pads %s drawn across EasyEDA\'s (ours w x h %s, EasyEDA %s)'
                  % (name, lcsc, ','.join(b[0] for b in turned[:5]), turned[0][1], turned[0][2]))
    print('pad_shapes: %d footprints against their EasyEDA originals, %d failures' % (checked, fails))
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
