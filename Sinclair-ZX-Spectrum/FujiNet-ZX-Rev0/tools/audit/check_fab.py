#!/usr/bin/env python3
"""Gate on the JLCPCB package tools/export.py writes, against the board and design.py:

  1. designators: JLC BOM = JLC CPL = PCBWay BOM = PCBWay centroid = the board's assembled parts (every
     footprint design.py puts in the BOM and does not mark DNP), each exactly once
  2. JLC BOM: every line has an LCSC code, the one design.py gives its parts
  3. the full BOM (FujiNet-ZX-Rev0-BOM.csv) and the PCBWay BOM: every assembled line has an MPN and a
     manufacturer, design.py's; the PCBWay centroid is KiCad's own centers and rotations, unmodified
  4. JLC CPL: every row has a measured rotation / origin entry (tools/audit/jlc/jlc_rotations.json)
     and sits at the footprint's center plus that origin offset, turned with the footprint, at its
     rotation plus the correction; every part on the top side but J1 (bottom, uncorrected: its lands are EasyEDA's)
  5. drills: the zip's Excellon hit count equals the board's vias + plated and unplated holes
  6. no order-number text: JLCPCB stopped printing order numbers in May 2026 (placement.JLC_ORDER is None),
     so the JLC zip matches PCBWay's file for file
  7. tools/audit/check_gerbers.py passes (fingers, outline, masks, inner layers, plane shorts)
  0. tools/board_geom.VERIFIED and tools/audit/edge_pinout.py: J1 and J2 match the ZX Spectrum's expansion edge
     (until then the package is PROVISIONAL and this gate fails, whatever else passes)

Usage: python3 tools/audit/check_fab.py          exit 1 on any failure
"""
import csv, io, json, math, os, re, subprocess, sys, zipfile
HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(PRJ, 'tools'))
import design as design
import placement as placement
import board_geom as board_geom
from sexpr import parse, find, findall

PCB = os.path.join(PRJ, design.PROJECT + '.kicad_pcb')
conn = os.path.join(PRJ, 'exports', 'jlcpcb')
grid_w = os.path.join(PRJ, 'exports', 'pcbway')
FAIL = []


def check(good, msg):
    print('%s  %s' % ('PASS' if good else 'FAIL', msg))
    if not good:
        FAIL.append(msg)


def refs_of(cell):
    return [rval.strip() for rval in cell.split(',') if rval.strip()]


def mm(val):
    return float(val.replace('mm', ''))


def board():
    tree = parse(open(PCB).read())
    fps = {}
    for footprint in findall(tree, 'footprint'):
        ref = next(str(pnt[2]) for pnt in findall(footprint, 'property') if str(pnt[1]) == 'Reference')
        at_node = find(footprint, 'at')
        xpos, ypos, rot = float(at_node[1]), float(at_node[2]), float(at_node[3]) if len(at_node) > 3 else 0.0
        attr = find(footprint, 'attr')
        flags = [str(first) for first in attr[1:]] if attr else []
        pads = []
        for pad in findall(footprint, 'pad'):
            pat = find(pad, 'at')
            pnt_x, pnt_y = float(pat[1]), float(pat[2])
            seg_end = math.radians(-rot)
            gap_x = xpos + pnt_x * math.cos(seg_end) - pnt_y * math.sin(seg_end)
            glyph_y = ypos + pnt_x * math.sin(seg_end) + pnt_y * math.cos(seg_end)
            size_node = find(pad, 'size')
            layers = [str(layer) for layer in find(pad, 'layers')[1:]]
            pads.append((str(pad[1]), gap_x, glyph_y, float(size_node[1]), float(size_node[2]), layers, str(pad[2])))   # (pad "num" type shape ...)
        crt = [(float(find(fp_rect, 'start')[1]), float(find(fp_rect, 'start')[2]), float(find(fp_rect, 'end')[1]), float(find(fp_rect, 'end')[2]))
               for fp_rect in findall(footprint, 'fp_rect') if str(find(fp_rect, 'layer')[1]) == 'F.CrtYd']
        fps[ref] = dict(x=xpos, y=ypos, rot=rot, flags=flags, pads=pads, crt=crt,
                        layer=str(find(footprint, 'layer')[1]))
    vias = len(findall(tree, 'via'))
    return tree, fps, vias


def main():
    want = sorted(part.ref for part in design.PARTS if part.bom and not part.dnp)
    tval, fps, nvia = board()
    # ---- 1. designator sets -------------------------------------------------------------------
    jlc_board = list(csv.DictReader(open(os.path.join(conn, 'BOM-JLCPCB.csv'))))
    jlc_cpl = list(csv.DictReader(open(os.path.join(conn, 'CPL-JLCPCB.csv'))))
    f_end = list(csv.DictReader(open(os.path.join(PRJ, design.PROJECT + '-BOM.csv'))))
    pcbway_bom = list(csv.DictReader(open(os.path.join(grid_w, 'BOM-PCBWay.csv'))))
    pcbway_cpl = list(csv.DictReader(open(os.path.join(grid_w, 'Centroid-PCBWay.csv'))))
    sets = {'JLC BOM': [rval for row in jlc_board for rval in refs_of(row['Designator'])],
            'JLC CPL': [row['Designator'] for row in jlc_cpl],
            'PCBWay BOM': [rval for row in pcbway_bom for rval in refs_of(row['Designator'])],
            'PCBWay centroid': [row['Designator'] for row in pcbway_cpl]}
    on_board = sorted(rval for rval in want if rval in fps)
    check(on_board == want, '1. every assembled design.py part is on the board (%d)' % len(want))
    for name, lst in sets.items():
        check(sorted(lst) == want and len(lst) == len(set(lst)),
              '1. %s designators = the assembled parts, once each (%d)' % (name, len(lst)))
    # ---- 2. / 3. BOM sourcing columns ---------------------------------------------------------------
    bad = [row['Designator'] for row in jlc_board
           if any(design.BY_REF[rval].lcsc != row['LCSC Part #'] or not row['LCSC Part #'] for rval in refs_of(row['Designator']))]
    check(not bad, '2. JLC BOM: every line carries its parts\' LCSC code%s' % (' (bad: %s)' % bad if bad else ''))
    bad = [row['References'] for row in f_end if not row['Notes'] and
           (not row['MPN'] or not row['Manufacturer'] or
            any((design.BY_REF[rval].mpn, design.BY_REF[rval].mfr) != (row['MPN'], row['Manufacturer'])
                for rval in row['References'].split()))]
    check(not bad, '3. full BOM: every line carries its parts\' MPN and manufacturer%s' % (' (bad: %s)' % bad if bad else ''))
    bad = [row['Designator'] for row in pcbway_bom
           if any((design.BY_REF[rval].mpn, design.BY_REF[rval].mfr) != (row['MPN'], row['Manufacturer']) for rval in refs_of(row['Designator']))]
    check(not bad, '3. PCBWay BOM: every line carries its parts\' MPN and manufacturer%s' % (' (bad: %s)' % bad if bad else ''))
    errs = []
    for row in pcbway_cpl:
        fobj = fps[row['Designator']]
        if abs(mm(row['Mid X']) - fobj['x']) > 0.002 or abs(mm(row['Mid Y']) + fobj['y']) > 0.002 or \
                abs((float(row['Rotation']) - fobj['rot'] + 180) % 360 - 180) > 0.01:
            errs.append(row['Designator'])
    check(not errs, '3. PCBWay centroid: KiCad centers and rotations, unmodified%s' % (': ' + ' '.join(errs[:10]) if errs else ''))
    # ---- 4. JLC CPL ------------------------------------------------------------------------------------
    rot = {(elem['footprint'],
            elem['lcsc']): elem for elem in json.load(open(os.path.join(HERE, 'jlc', 'jlc_rotations.json')))}
    errs = []
    for row in jlc_cpl:
        proc = row['Designator']
        pnt, fobj = design.BY_REF[proc], fps[proc]
        elem = rot.get((pnt.footprint.split(':')[1], pnt.lcsc))
        if elem is None:
            errs.append('%s: no rotation entry' % proc)
            continue
        if pnt.key == 'J_ZX':
            if fobj['layer'] != 'B.Cu' or row['Layer'] != 'Bottom' or elem['rotation_correction_deg'] or any(elem['origin_offset_mm']):
                errs.append('%s: J1 must be on the bottom, uncorrected' % proc)
            elif abs(mm(row['Mid X']) - fobj['x']) > 0.002 or abs(mm(row['Mid Y']) + fobj['y']) > 0.002:
                errs.append('%s: at (%s, %s), want its center' % (proc, row['Mid X'], row['Mid Y']))
            continue
        if fobj['layer'] != 'F.Cu' or row['Layer'] != 'Top':
            errs.append('%s: not on the top side' % proc)
        delta_x, delta_y = elem['origin_offset_mm']
        thru = math.radians(fobj['rot'])
        # .pos frame: x right, y up (KiCad y negated); the offset is in the footprint frame (y down)
        end_x = fobj['x'] + delta_x * math.cos(thru) + delta_y * math.sin(thru)
        end_y = -fobj['y'] + delta_x * math.sin(thru) - delta_y * math.cos(thru)
        if abs(mm(row['Mid X']) - end_x) > 0.002 or abs(mm(row['Mid Y']) - end_y) > 0.002:
            errs.append('%s: at (%s, %s), want (%.4f, %.4f)' % (proc, row['Mid X'], row['Mid Y'], end_x, end_y))
        if abs((float(row['Rotation']) - (fobj['rot'] + elem['rotation_correction_deg'])) % 360) > 0.01 and \
                abs((float(row['Rotation']) - (fobj['rot'] + elem['rotation_correction_deg'])) % 360 - 360) > 0.01:
            errs.append('%s: rotation %s, want %g' % (proc, row['Rotation'], (fobj['rot'] + elem['rotation_correction_deg']) % 360))
    check(not errs, '4. JLC CPL: measured rotation / origin for every row, positions and rotations recomputed%s'
          % (': ' + '; '.join(errs[:8]) if errs else ' (%d rows)' % len(jlc_cpl)))
    # ---- 5. drills ---------------------------------------------------------------------------------------
    holes = nvia + sum(1 for fpr in fps.values() for pnt in fpr['pads'] if pnt[6] == 'thru_hole')
    npth = sum(1 for fpr in fps.values() for pnt in fpr['pads'] if pnt[6] == 'np_thru_hole')
    for zpos in (conn, grid_w):
        zipf = zipfile.ZipFile(os.path.join(zpos, design.PROJECT + '-gerbers.zip'))
        hits = 0
        for num in zipf.namelist():
            if num.endswith('.drl'):
                # a hit, or a routed slot (X..Y..G85X..Y..: the USB-C shell tabs)
                hits += sum(1 for line in zipf.read(num).decode().splitlines()
                            if re.match(r'^X-?[\d.]+Y-?[\d.]+(G85X-?[\d.]+Y-?[\d.]+)?$', line))
        check(hits == holes + npth, '5. %s drills: %d hits = %d vias + %d plated pads + %d unplated'
              % (os.path.basename(zpos), hits, nvia, holes - nvia, npth))
    # ---- 6. the order-number text --------------------------------------------------------------------
    # none: JLCPCB stopped printing order numbers in May 2026 (placement.JLC_ORDER), so the JLC zip is the
    # PCBWay zip, file for file
    def plotted(zfn):
        zipped = zipfile.ZipFile(zfn)
        return {name: [line for line in zipped.read(name).decode().splitlines()
                       if 'CreationDate' not in line and 'Created by' not in line and 'DRILL file' not in line]
                for name in zipped.namelist()}
    jlc_files = plotted(os.path.join(conn, design.PROJECT + '-gerbers.zip'))
    pcbway_files = plotted(os.path.join(grid_w, design.PROJECT + '-gerbers.zip'))
    differ = sorted(name for name in set(jlc_files) | set(pcbway_files) if jlc_files.get(name) != pcbway_files.get(name))
    check(placement.JLC_ORDER is None and not differ,
          '6. no order-number text: placement.JLC_ORDER is None and the JLC and PCBWay gerbers match file for file '
          '(%d files)%s' % (len(jlc_files), (' -- differ: ' + ', '.join(differ[:6])) if differ else ''))
    # ---- 7. gerber gate -----------------------------------------------------------------------------------
    proc = subprocess.run([sys.executable, os.path.join(HERE, 'check_gerbers.py')], capture_output=True, text=True)
    check(proc.returncode == 0, '7. check_gerbers.py%s' % ('' if proc.returncode == 0 else ':\n' + proc.stdout[-1500:]))
    check(board_geom.VERIFIED, '0. tools/board_geom.VERIFIED: J1 / J2 checked against the Spectrum\'s edge%s'
          % ('' if board_geom.VERIFIED else ' -- DO NOT ORDER (tools/audit/edge_pinout.py)'))
    proc = subprocess.run([sys.executable, os.path.join(HERE, 'edge_pinout.py')], capture_output=True, text=True)
    check(proc.returncode == 0, '0. edge_pinout.py%s' % ('' if proc.returncode == 0 else ':\n' + proc.stdout[-1500:]))
    print('check_fab: %s' % ('%d failure(s)' % len(FAIL) if FAIL else 'all checks pass'))
    return 1 if FAIL else 0


if __name__ == '__main__':
    sys.exit(main())
