#!/usr/bin/env python3
"""Gate on the JLCPCB package tools/export.py writes, against the board and design.py:

  1. designators: JLC BOM = JLC CPL = PCBWay BOM = PCBWay centroid = the board's assembled parts (every
     footprint design.py puts in the BOM and does not mark DNP), each exactly once
  2. JLC BOM: every line has an LCSC code, the one design.py gives its parts
  3. the full BOM (FujiNet-C1P-Rev1-BOM.csv) and the PCBWay BOM: every assembled line has an MPN and a
     manufacturer, design.py's; the PCBWay centroid is KiCad's own centres and rotations, unmodified
  4. JLC CPL: every row has a measured rotation / origin entry (tools/audit/jlc/jlc_rotations.json)
     and sits at the footprint's centre plus that origin offset, turned with the footprint, at its
     rotation plus the correction; every part on the top side but J1's two pin strips (J1A, J1B), on the
     bottom, each centred on its row of 20 holes
  5. drills: the zip's Excellon hit count equals the board's vias + plated and unplated holes
  6. no order-number text: JLCPCB stopped printing order numbers in May 2026 (placement.JLC_ORDER is None),
     so the JLC zip matches PCBWay's file for file
  7. tools/audit/check_gerbers.py passes (fingers, outline, masks, inner layers, plane shorts)
  0. tools/board_geom.VERIFIED and tools/audit/j1_pinout.py: J1 / J2 match the Challenger 1P's
     expansion edge (until then the package is PROVISIONAL and this gate fails, whatever else passes)

Usage: python3 tools/audit/check_fab.py          exit 1 on any failure
"""
import csv, io, json, math, os, re, subprocess, sys, zipfile
HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(PRJ, 'tools'))
import design as D
import placement as PL
import board_geom as EG
from sexpr import parse, find, findall

PCB = os.path.join(PRJ, D.PROJECT + '.kicad_pcb')
J = os.path.join(PRJ, 'exports', 'jlcpcb')
W = os.path.join(PRJ, 'exports', 'pcbway')
FAIL = []


def check(ok, msg):
    print('%s  %s' % ('PASS' if ok else 'FAIL', msg))
    if not ok:
        FAIL.append(msg)


def refs_of(cell):
    return [r.strip() for r in cell.split(',') if r.strip()]


def mm(v):
    return float(v.replace('mm', ''))


def board():
    t = parse(open(PCB).read())
    fps = {}
    for fp in findall(t, 'footprint'):
        ref = next(str(p[2]) for p in findall(fp, 'property') if str(p[1]) == 'Reference')
        at = find(fp, 'at')
        x, y, rot = float(at[1]), float(at[2]), float(at[3]) if len(at) > 3 else 0.0
        attr = find(fp, 'attr')
        flags = [str(a) for a in attr[1:]] if attr else []
        pads = []
        for p in findall(fp, 'pad'):
            pat = find(p, 'at')
            px, py = float(pat[1]), float(pat[2])
            t_ = math.radians(-rot)
            gx = x + px * math.cos(t_) - py * math.sin(t_)
            gy = y + px * math.sin(t_) + py * math.cos(t_)
            sz = find(p, 'size')
            layers = [str(l) for l in find(p, 'layers')[1:]]
            pads.append((str(p[1]), gx, gy, float(sz[1]), float(sz[2]), layers, str(p[2])))   # (pad "num" type shape ...)
        crt = [(float(find(g, 'start')[1]), float(find(g, 'start')[2]), float(find(g, 'end')[1]), float(find(g, 'end')[2]))
               for g in findall(fp, 'fp_rect') if str(find(g, 'layer')[1]) == 'F.CrtYd']
        fps[ref] = dict(x=x, y=y, rot=rot, flags=flags, pads=pads, crt=crt, layer=str(find(fp, 'layer')[1]))
    vias = len(findall(t, 'via'))
    return t, fps, vias


def main():
    want = sorted(p.ref for p in D.PARTS if p.bom and not p.dnp)
    plug = D.KEY['J_C1']
    fab_want = sorted([ref for ref in want if ref != plug] + [plug + 'A', plug + 'B'])
    part_of = lambda name: D.BY_REF[plug if name in (plug + 'A', plug + 'B') else name]
    t, fps, nvia = board()
    # ---- 1. designator sets -------------------------------------------------------------------
    jb = list(csv.DictReader(open(os.path.join(J, 'BOM-JLCPCB.csv'))))
    jc = list(csv.DictReader(open(os.path.join(J, 'CPL-JLCPCB.csv'))))
    fb = list(csv.DictReader(open(os.path.join(PRJ, D.PROJECT + '-BOM.csv'))))
    wb = list(csv.DictReader(open(os.path.join(W, 'BOM-PCBWay.csv'))))
    wc = list(csv.DictReader(open(os.path.join(W, 'Centroid-PCBWay.csv'))))
    sets = {'JLC BOM': [r for row in jb for r in refs_of(row['Designator'])],
            'JLC CPL': [row['Designator'] for row in jc],
            'PCBWay BOM': [r for row in wb for r in refs_of(row['Designator'])],
            'PCBWay centroid': [row['Designator'] for row in wc]}
    on_board = sorted(r for r in want if r in fps)
    check(on_board == want, '1. every assembled design.py part is on the board (%d)' % len(want))
    for name, lst in sets.items():
        check(sorted(lst) == fab_want and len(lst) == len(set(lst)),
              '1. %s designators = the assembled parts, once each (%d)' % (name, len(lst)))
    # ---- 2. / 3. BOM sourcing columns ---------------------------------------------------------------
    bad = [row['Designator'] for row in jb
           if any(part_of(r).lcsc != row['LCSC Part #'] or not row['LCSC Part #'] for r in refs_of(row['Designator']))]
    check(not bad, '2. JLC BOM: every line carries its parts\' LCSC code%s' % (' (bad: %s)' % bad if bad else ''))
    bad = [row['References'] for row in fb if not row['Notes'] and
           (not row['MPN'] or not row['Manufacturer'] or
            any((D.BY_REF[r].mpn, D.BY_REF[r].mfr) != (row['MPN'], row['Manufacturer'])
                for r in row['References'].split()))]
    check(not bad, '3. full BOM: every line carries its parts\' MPN and manufacturer%s' % (' (bad: %s)' % bad if bad else ''))
    bad = [row['Designator'] for row in wb
           if any((part_of(r).mpn, part_of(r).mfr) != (row['MPN'], row['Manufacturer']) for r in refs_of(row['Designator']))]
    check(not bad, '3. PCBWay BOM: every line carries its parts\' MPN and manufacturer%s' % (' (bad: %s)' % bad if bad else ''))
    # J1A / J1B: the middle of holes 1-20 / 21-40, from the board
    middle = {}
    for name, first in ((plug + 'A', 1), (plug + 'B', 21)):
        holes = [(pad[1], pad[2]) for pad in fps[plug]['pads'] if first <= int(pad[0]) < first + 20]
        middle[name] = (sum(hole[0] for hole in holes) / 20, -sum(hole[1] for hole in holes) / 20)
    strip_ok = lambda row: (row['Layer'] == 'Bottom' and fps[plug]['layer'] == 'B.Cu' and float(row['Rotation']) % 180 == 90
                            and math.dist((mm(row['Mid X']), mm(row['Mid Y'])), middle[row['Designator']]) < 0.002)
    errs = []
    for row in wc:
        if row['Designator'] in middle:
            errs += [] if strip_ok(row) else [row['Designator']]
            continue
        f = fps[row['Designator']]
        if abs(mm(row['Mid X']) - f['x']) > 0.002 or abs(mm(row['Mid Y']) + f['y']) > 0.002 or \
                abs((float(row['Rotation']) - f['rot'] + 180) % 360 - 180) > 0.01:
            errs.append(row['Designator'])
    check(not errs, '3. PCBWay centroid: KiCad centres and rotations, unmodified%s' % (': ' + ' '.join(errs[:10]) if errs else ''))
    # ---- 4. JLC CPL ------------------------------------------------------------------------------------
    rot = {(e['footprint'], e['lcsc']): e for e in json.load(open(os.path.join(HERE, 'jlc', 'jlc_rotations.json')))}
    errs = []
    for row in jc:
        r = row['Designator']
        if r in middle:
            errs += [] if strip_ok(row) else ['%s: not on its row on the bottom' % r]
            continue
        p, f = D.BY_REF[r], fps[r]
        e = rot.get((p.footprint.split(':')[1], p.lcsc))
        if e is None:
            errs.append('%s: no rotation entry' % r)
            continue
        if f['layer'] != 'F.Cu' or row['Layer'] != 'Top':
            errs.append('%s: not on the top side' % r)
        dx, dy = e['origin_offset_mm']
        th = math.radians(f['rot'])
        # .pos frame: x right, y up (KiCad y negated); the offset is in the footprint frame (y down)
        ex = f['x'] + dx * math.cos(th) + dy * math.sin(th)
        ey = -f['y'] + dx * math.sin(th) - dy * math.cos(th)
        if abs(mm(row['Mid X']) - ex) > 0.002 or abs(mm(row['Mid Y']) - ey) > 0.002:
            errs.append('%s: at (%s, %s), want (%.4f, %.4f)' % (r, row['Mid X'], row['Mid Y'], ex, ey))
        if abs((float(row['Rotation']) - (f['rot'] + e['rotation_correction_deg'])) % 360) > 0.01 and \
                abs((float(row['Rotation']) - (f['rot'] + e['rotation_correction_deg'])) % 360 - 360) > 0.01:
            errs.append('%s: rotation %s, want %g' % (r, row['Rotation'], (f['rot'] + e['rotation_correction_deg']) % 360))
    check(not errs, '4. JLC CPL: measured rotation / origin for every row, positions and rotations recomputed%s'
          % (': ' + '; '.join(errs[:8]) if errs else ' (%d rows)' % len(jc)))
    # ---- 5. drills ---------------------------------------------------------------------------------------
    holes = nvia + sum(1 for f in fps.values() for p in f['pads'] if p[6] == 'thru_hole')
    npth = sum(1 for f in fps.values() for p in f['pads'] if p[6] == 'np_thru_hole')
    for z in (J, W):
        zf = zipfile.ZipFile(os.path.join(z, D.PROJECT + '-gerbers.zip'))
        hits = 0
        for n in zf.namelist():
            if n.endswith('.drl'):
                # a hit, or a routed slot (X..Y..G85X..Y..: the USB-C shell tabs)
                hits += sum(1 for line in zf.read(n).decode().splitlines()
                            if re.match(r'^X-?[\d.]+Y-?[\d.]+(G85X-?[\d.]+Y-?[\d.]+)?$', line))
        check(hits == holes + npth, '5. %s drills: %d hits = %d vias + %d plated pads + %d unplated'
              % (os.path.basename(z), hits, nvia, holes - nvia, npth))
    # ---- 6. the order-number text --------------------------------------------------------------------
    # none: JLCPCB stopped printing order numbers in May 2026 (placement.JLC_ORDER), so the JLC zip is the
    # PCBWay zip, file for file
    def plotted(zfn):
        zipped = zipfile.ZipFile(zfn)
        return {name: [line for line in zipped.read(name).decode().splitlines()
                       if 'CreationDate' not in line and 'Created by' not in line and 'DRILL file' not in line]
                for name in zipped.namelist()}
    jlc_files = plotted(os.path.join(J, D.PROJECT + '-gerbers.zip'))
    pcbway_files = plotted(os.path.join(W, D.PROJECT + '-gerbers.zip'))
    differ = sorted(name for name in set(jlc_files) | set(pcbway_files) if jlc_files.get(name) != pcbway_files.get(name))
    check(PL.JLC_ORDER is None and not differ,
          '6. no order-number text: placement.JLC_ORDER is None and the JLC and PCBWay gerbers match file for file '
          '(%d files)%s' % (len(jlc_files), (' -- differ: ' + ', '.join(differ[:6])) if differ else ''))
    # ---- 7. gerber gate -----------------------------------------------------------------------------------
    r = subprocess.run([sys.executable, os.path.join(HERE, 'check_gerbers.py')], capture_output=True, text=True)
    check(r.returncode == 0, '7. check_gerbers.py%s' % ('' if r.returncode == 0 else ':\n' + r.stdout[-1500:]))
    check(EG.VERIFIED, '0. tools/board_geom.VERIFIED: J1 checked against the SAMS 600 / 610 schematics%s'
          % ('' if EG.VERIFIED else ' -- DO NOT ORDER (tools/audit/j1_pinout.py)'))
    r = subprocess.run([sys.executable, os.path.join(HERE, 'j1_pinout.py')], capture_output=True, text=True)
    check(r.returncode == 0, '0. j1_pinout.py%s' % ('' if r.returncode == 0 else ':\n' + r.stdout[-1500:]))
    print('check_fab: %s' % ('%d failure(s)' % len(FAIL) if FAIL else 'all checks pass'))
    return 1 if FAIL else 0


if __name__ == '__main__':
    sys.exit(main())
