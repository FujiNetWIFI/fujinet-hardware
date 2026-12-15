#!/usr/bin/env python3
"""Gate on the fab outputs themselves (not the .kicad_pcb): the gerbers and drills that
tools/export.py zipped for JLCPCB, checked against tools/board_geom.py and tools/placement.py.

  1. the zip holds the 6 copper layers (F, In1-In4, B), both masks, pastes and silkscreens, the outline, plated
     and unplated Excellon
  2. Edge.Cuts: the card's width and depth with its tab (board_geom W_WEST + W_EAST x DEPTH + TAB_DEPTH)
  3. the NPTH drill: exactly the four shell holes (board_geom.HOLE_D) where placement.HOLES has them
  4. the gold fingers (J2, the through-port): 27 pads flashed on F.Cu (the B row) and 27 on B.Cu (the A row) at
     2.54 mm, none at position 5 (the key slot), each with a mask opening on its side and no paste, their outer
     ends 0.5 mm in from the tips (the bevel), position 1 at the west end
  5. the tab: no copper on In1-In4 north of the shoulder, no drill hit on the tab
  6. no paste and no copper past the outline
  8. no plated hole inside an inner-layer pour of another net: each PTH hit takes its net from the
     copper flashed at it (KiCad's X2 %TO.N attributes), and every In1-In4 region (zone fill) that
     contains it must carry that net (the plot is of the SAVED fills: vias added after the last fill
     sat inside the inner power pours of five boards' zips in 2026-10)
Gerber y is KiCad's y negated (KiCad 10 exports with y up); coordinates are mm, format 4.6.

Usage: python3 tools/audit/check_gerbers.py          exit 1 on any failure
"""
import io, os, re, sys, zipfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import board_geom as board_geom
import placement as placement
import gen_pcb as gen_pcb
import design as design

PRJ = os.path.dirname(os.path.dirname(HERE))
ZIP = os.path.join(PRJ, 'exports', 'jlcpcb', design.PROJECT + '-gerbers.zip')
EPS = 0.02
fails = []


def check(good, msg):
    print(('ok    ' if good else 'FAIL  ') + msg)
    if not good:
        fails.append(msg)


def aperture_half(defn):
    """(half-width, half-height) of a standard or RoundRect aperture definition."""
    found = re.match(r'([A-Za-z]+),(.*)', defn)
    kind, args = found.group(1), [float(first) for first in found.group(2).split('X') if first]
    if kind == 'C':
        return args[0] / 2, args[0] / 2
    if kind in ('R', 'O'):
        return args[0] / 2, args[1] / 2
    if kind == 'RoundRect':
        rval, xvals, yvals = args[0], args[1:9:2], args[2:9:2]
        return max(abs(xval) for xval in xvals) + rval, max(abs(yval) for yval in yvals) + rval
    if kind == 'P':          # polygon: outer diameter
        return args[0] / 2, args[0] / 2
    return 0.5, 0.5           # unknown macro: a conservative 1 mm


def parse(text):
    """Every dark object, in a KiCad-frame box (x0, y0, x1, y1, kind, size) with kind flash/draw/
    region.  Clear-polarity objects (%LPC%: KiCad's --subtract-soldermask cut-outs in the
    silkscreen) remove ink, so they are skipped."""
    aps, cur, xpos, ypos, out, region, dark = {}, None, 0.0, 0.0, [], None, True
    for found in re.finditer(r'%ADD(\d+)([^*]*)\*%', text):
        aps[int(found.group(1))] = aperture_half(found.group(2))
    body = re.sub(r'%LP([DC])\*%', lambda found: 'LP' + found.group(1) + '*', text)
    body = re.sub(r'%[^%]*%', '', body)
    for cmd in body.replace('\n', '').split('*'):
        if not cmd:
            continue
        if cmd in ('LPD', 'LPC'):
            dark = cmd == 'LPD'
            continue
        if not dark:
            if cmd == 'G37':
                region = None
            elif cmd == 'G36':
                region = []
            found = re.fullmatch(r'(?:G0?1)?(?:X(-?\d+))?(?:Y(-?\d+))?(?:I-?\d+)?(?:J-?\d+)?D0?([123])', cmd)
            if found:
                xpos = int(found.group(1)) / 1e6 if found.group(1) else xpos
                ypos = -int(found.group(2)) / 1e6 if found.group(2) else ypos
            continue
        if cmd == 'G36':
            region = []
            continue
        if cmd == 'G37':
            if region:
                xvals, yvals = [pnt[0] for pnt in region], [pnt[1] for pnt in region]
                out.append((min(xvals), min(yvals), max(xvals), max(yvals), 'region', tuple(region)))
            region = None
            continue
        found = re.fullmatch(r'D(\d+)', cmd)
        if found and int(found.group(1)) >= 10:
            cur = int(found.group(1))
            continue
        found = re.fullmatch(r'(?:G0?1)?(?:X(-?\d+))?(?:Y(-?\d+))?(?:I-?\d+)?(?:J-?\d+)?D0?([123])', cmd)
        if not found:
            continue
        norm_x = int(found.group(1)) / 1e6 if found.group(1) else xpos
        norm_y = -int(found.group(2)) / 1e6 if found.group(2) else ypos
        opcode = found.group(3)
        if region is not None:
            if opcode == '2':
                region.append((norm_x, norm_y))
            elif opcode == '1':
                if not region:
                    region.append((xpos, ypos))
                region.append((norm_x, norm_y))
        elif opcode == '3':
            half_w, half_h = aps.get(cur, (0, 0))
            out.append((norm_x - half_w, norm_y - half_h, norm_x + half_w, norm_y + half_h, 'flash',
                        (round(2 * half_w, 3), round(2 * half_h, 3))))
        elif opcode == '1':
            half_w, half_h = aps.get(cur, (0, 0))
            out.append((min(xpos, norm_x) - half_w, min(ypos, norm_y) - half_h, max(xpos, norm_x) + half_w,
                        max(ypos, norm_y) + half_h, 'draw', None))
        xpos, ypos = norm_x, norm_y
    return out


def net_objects(text):
    """(regions, flashes) of a copper layer with their X2 nets: regions [(net, [contour...])] (a G36 /
    G37 block, a contour per D02), flashes [(x, y, net)] (KiCad frame)."""
    regions, flashes, net, xpos, ypos, reg, contour = [], [], None, 0.0, 0.0, None, None
    for cmd in text.replace('\n', '').split('*'):
        cmd = cmd.strip('%')
        if cmd.startswith('TO.N,'):
            net = cmd[5:]
            continue
        if cmd == 'TD':
            net = None
            continue
        if cmd == 'G36':
            reg, contour = [], None
            continue
        if cmd == 'G37':
            if contour:
                reg.append(contour)
            regions.append((net, reg))
            reg = contour = None
            continue
        found = re.fullmatch(r'(?:G0?1)?(?:X(-?\d+))?(?:Y(-?\d+))?(?:I-?\d+)?(?:J-?\d+)?D0?([123])', cmd)
        if not found:
            continue
        xpos = int(found.group(1)) / 1e6 if found.group(1) else xpos
        ypos = -int(found.group(2)) / 1e6 if found.group(2) else ypos
        if reg is not None:
            if found.group(3) == '2':
                if contour:
                    reg.append(contour)
                contour = [(xpos, ypos)]
            elif found.group(3) == '1':
                contour = (contour or []) + [(xpos, ypos)]
        elif found.group(3) == '3':
            flashes.append((xpos, ypos, net))
    return regions, flashes


def inside(pnt_x, pnt_y, contours):
    """Even-odd over all contours of one region (KiCad fractures a fill's holes into its outline)."""
    cval = False
    for poly in contours:
        for idx in range(len(poly)):
            (x_start, y_start), (x_end, y_end) = poly[idx - 1], poly[idx]
            if (y_start > pnt_y) != (y_end > pnt_y) and pnt_x < x_start + (pnt_y - y_start) * (x_end - x_start) / (y_end - y_start):
                cval = not cval
    return cval


def drills(text):
    """[(x, y, diameter)] hits of an Excellon file (tool table T<n>C<dia>)."""
    hits, tools, cur = [], {}, None
    for line in text.splitlines():
        line = line.strip()
        found = re.fullmatch(r'T(\d+)C([\d.]+)', line)
        if found:
            tools[int(found.group(1))] = float(found.group(2))
            continue
        found = re.fullmatch(r'T(\d+)', line)
        if found:
            cur = tools.get(int(found.group(1)))
            continue
        found = re.match(r'X(-?[\d.]+)Y(-?[\d.]+)(?:G85X(-?[\d.]+)Y(-?[\d.]+))?', line)
        if found and found.group(3):            # a slot (G85): its center
            hits.append(((float(found.group(1)) + float(found.group(3))) / 2, -(float(found.group(2)) + float(found.group(4))) / 2, cur))
        elif found:
            hits.append((float(found.group(1)), -float(found.group(2)), cur))
    return hits


def main():
    if not os.path.exists(ZIP):
        raise SystemExit('missing %s: run tools/export.py' % os.path.relpath(ZIP, PRJ))
    with zipfile.ZipFile(ZIP) as fobj:
        files = {num2: fobj.read(num2).decode() for num2 in fobj.namelist()}
    has = lambda suffix: any(file.endswith(suffix) for file in files)
    inner = ['In1_Cu.gbr', 'In2_Cu.gbr', 'In3_Cu.gbr', 'In4_Cu.gbr']
    want = ['F_Cu.gbr'] + inner + ['B_Cu.gbr', 'F_Mask.gbr', 'B_Mask.gbr', 'F_Paste.gbr',
            'B_Paste.gbr', 'F_Silkscreen.gbr', 'B_Silkscreen.gbr', 'Edge_Cuts.gbr', '-PTH.drl', '-NPTH.drl']
    check(all(has(sval) for sval in want),
          '1. the zip holds the 6-layer set (%d files)%s' % (len(files), '' if all(has(sval) for sval in want) else
                                                             ' -- missing %s' % [sval for sval in want if not has(sval)]))
    layer = lambda suffix: parse(next(val for key, val in files.items() if key.endswith(suffix)))

    # 2. outline
    edges = [obj for obj in layer('Edge_Cuts.gbr') if obj[4] == 'draw']
    x_start, y_start = min(edge[0] for edge in edges) + 0.05, min(edge[1] for edge in edges) + 0.05
    x_end, y_end = max(edge[2] for edge in edges) - 0.05, max(edge[3] for edge in edges) - 0.05
    grid_w, grid_h = board_geom.W_WEST + board_geom.W_EAST, board_geom.DEPTH + board_geom.TAB_DEPTH
    check(abs((x_end - x_start) - grid_w) < EPS and abs((y_end - y_start) - grid_h) < EPS,
          '2. card %.3f x %.3f mm with its tab (want %g x %g)' % (x_end - x_start, y_end - y_start, grid_w, grid_h))
    check(abs(x_start - placement.BODY_W) < EPS and abs(y_start - placement.Y_TIPS) < EPS, '2. the outline where placement.py puts it (%.2f, %.2f)' % (x_start, y_start))
    # 3. NPTH: the shell's screw holes
    npth = drills(next(val for key, val in files.items() if key.endswith('-NPTH.drl')))
    want_h = sorted((round(xpos, 2), round(ypos, 2), dval) for xpos, ypos, dval in placement.HOLES)
    got_h = sorted((round(xpos, 2), round(ypos, 2), dval) for xpos, ypos, dval in npth if dval >= 3.0)   # (the connectors' pegs are NPTH too)
    check(len(got_h) == len(want_h) and all(abs(first[0] - second[0]) < EPS and abs(first[1] - second[1]) < EPS and abs(first[2] - second[2]) < 0.01
                                            for first, second in zip(want_h, got_h)),
          '3. NPTH: the %d %.1f mm shell holes %s' % (len(want_h), board_geom.HOLE_D, got_h if len(got_h) != len(want_h) else ''))
    # 4. the gold fingers (J2): B row on F.Cu, A row on B.Cu, running south from 0.5 mm inside the tips
    pth = drills(next(val for key, val in files.items() if key.endswith('-PTH.drl')))
    fcu, bcu = layer('F_Cu.gbr'), layer('B_Cu.gbr')
    front_mask, back_mask = layer('F_Mask.gbr'), layer('B_Mask.gbr')
    fp_, bp_ = layer('F_Paste.gbr'), layer('B_Paste.gbr')
    bad = []
    tip = placement.Y_TIPS
    fx_of = lambda num: placement.X_CENTER + board_geom.pos_x(num)
    for side, copper, mask, paste in (('B', fcu, front_mask, fp_), ('A', bcu, back_mask, bp_)):
        for num in range(1, 29):
            fill = [obj for obj in copper if obj[4] == 'flash' and abs((obj[0] + obj[2]) / 2 - fx_of(num)) < EPS and obj[1] < tip + 8.0]
            if num == 5:
                if fill:
                    bad.append('%s5: a finger in the key slot' % side)
                continue
            if len(fill) != 1:
                bad.append('%s%d: %d flashes' % (side, num, len(fill)))
                continue
            obj = fill[0]
            if abs((obj[2] - obj[0]) - 1.6) > EPS or abs((obj[3] - obj[1]) - 6.5) > EPS or abs(obj[1] - (tip + 0.5)) > EPS:
                bad.append('%s%d: %.2f x %.2f starting %.2f from the tip' % (side, num, obj[2] - obj[0], obj[3] - obj[1], obj[1] - tip))
            if not any(match_[0] <= obj[0] + EPS and match_[2] >= obj[2] - EPS and match_[1] <= obj[1] + EPS and match_[3] >= obj[3] - EPS
                       for match_ in mask):
                bad.append('%s%d: no mask opening' % (side, num))
            if any(pad_[2] > obj[0] and pad_[0] < obj[2] and pad_[3] > obj[1] and pad_[1] < obj[3] for pad_ in paste):
                bad.append('%s%d: paste on a finger' % (side, num))
    check(not bad, '4. 2 x 27 gold fingers, 1.6 x 6.5 mm at 2.54 mm, 0.5 mm in from the tips, none at the key, mask '
          'open, no paste%s' % (' -- %s' % bad[:6] if bad else ''))
    pin1_flash = [obj for obj in fcu if obj[4] == 'flash' and abs((obj[0] + obj[2]) / 2 - fx_of(1)) < EPS and obj[1] < tip + 8]
    check(pin1_flash and fx_of(1) < placement.X_CENTER, '4. position 1 (B1 / A1) at the west end, %.2f mm west of the center line' % (placement.X_CENTER - fx_of(1)))
    # 5. the tab: no inner copper north of the shoulder, no drill
    for num2 in inner:
        text = next(val for key, val in files.items() if key.endswith(num2))
        objs = [obj for obj in parse(text) if obj[1] < placement.Y_SHOULDER - EPS]
        regs = [rval for _net, rval in net_objects(text)[0]]
        high = [reg for reg in regs if any(pnt[1] < placement.Y_SHOULDER - EPS for cval in reg for pnt in cval)]
        check(not objs and not high, '5. %s: no copper on the tab (%d objects, %d regions north of the shoulder)'
              % (num2[:-4], len(objs), len(high)))
    hits = [height for height in pth + npth if height[1] < placement.Y_SHOULDER]
    check(not hits, '5. no drill hit on the tab%s' % (' -- %s' % hits[:3] if hits else ''))
    # 6. nothing past the outline
    for num2 in ('F_Paste.gbr', 'F_Cu.gbr', 'B_Cu.gbr'):
        out = [obj for obj in layer(num2) if obj[0] < x_start - EPS or obj[2] > x_end + EPS or obj[1] < y_start - EPS or obj[3] > y_end + EPS]
        check(not out, '6. %s: nothing past the outline%s' % (num2[:-4], ' -- %s' % [obj[:4] for obj in out[:3]] if out else ''))
    # 8. plated holes against the inner pours of other nets
    flash = {}                      # 0.1 mm buckets of net-tagged flashes; a hit takes the one within 0.01 mm
    for num2 in ['F_Cu.gbr', 'B_Cu.gbr'] + inner:
        for fp_x, fp_y, fnet in net_objects(next(val for key, val in files.items() if key.endswith(num2)))[1]:
            if fnet:
                flash.setdefault((round(fp_x, 1), round(fp_y, 1)), []).append((fp_x, fp_y, fnet))

    def net_at(xpos, ypos):
        for idx in (-1, 0, 1):
            for jdx in (-1, 0, 1):
                for fp_x, fp_y, fnet in flash.get((round(round(xpos, 1) + idx / 10, 1),
                                                   round(round(ypos, 1) + jdx / 10, 1)), []):
                    if abs(fp_x - xpos) < 0.01 and abs(fp_y - ypos) < 0.01:
                        return fnet
        return None
    unknown, shorts = 0, []
    for num2 in inner:
        regions = net_objects(next(val for key, val in files.items() if key.endswith(num2)))[0]
        boxes = [(min(pnt[0] for cval in rval for pnt in cval), min(pnt[1] for cval in rval for pnt in cval),
                  max(pnt[0] for cval in rval for pnt in cval), max(pnt[1] for cval in rval for pnt in cval)) for _unused, rval in regions]
        for hole_x, hole_y, _unused_d in pth:
            hnet = net_at(hole_x, hole_y)
            unknown += hnet is None and num2 == 'In1_Cu.gbr'
            for (rnet, rval), (bx0, by0, bx1, by1) in zip(regions, boxes):
                if bx0 <= hole_x <= bx1 and by0 <= hole_y <= by1 and rnet != hnet and inside(hole_x, hole_y, rval):
                    shorts.append((num2[:3], hnet, rnet, round(hole_x, 2), round(hole_y, 2)))
    check(not shorts and not unknown,
          '8. %d plated holes: none inside an In1-In4 pour of another net%s%s'
          % (len(pth), ' -- %d shorts, e.g. %s' % (len(shorts), shorts[:3]) if shorts else '',
             ' -- %d holes without a net-tagged flash' % unknown if unknown else ''))
    print('%d failures' % len(fails))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
