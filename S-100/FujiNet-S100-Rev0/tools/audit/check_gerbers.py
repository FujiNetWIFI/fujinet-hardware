#!/usr/bin/env python3
"""Gate on the fab outputs themselves (not the .kicad_pcb): the gerbers and drills that
tools/export.py zipped for JLCPCB, checked against tools/board_geom.py and tools/placement.py.

  1. the zip holds the 2 copper layers (F, B) and no inner one, both masks, pastes and silkscreens, the outline, plated
     and unplated Excellon
  2. Edge.Cuts: the board's width and height (board_geom WIDTH x HEIGHT) where placement.py puts it
  3. the NPTH drill: exactly the two ejector holes (board_geom.HOLE_D) where placement.HOLES has them
  4. the gold fingers: 50 flashed on F.Cu and 50 on B.Cu at 3.175 mm where board_geom.finger_x has them, each with a
     mask opening on its side and no paste, their outer ends FINGER_SETBACK above the tips (the bevel); no plated hole
     and no other copper on the tab
  6. no paste and no copper past the outline
  8. no plated hole inside a pour of another net: each PTH hit takes its net from the
     copper flashed at it (KiCad's X2 %TO.N attributes), and every F.Cu / B.Cu region (zone fill) that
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
    copper = ['F_Cu.gbr', 'B_Cu.gbr']
    want = copper + ['F_Mask.gbr', 'B_Mask.gbr', 'F_Paste.gbr',
            'B_Paste.gbr', 'F_Silkscreen.gbr', 'B_Silkscreen.gbr', 'Edge_Cuts.gbr', '-PTH.drl', '-NPTH.drl']
    check(all(has(sval) for sval in want),
          '1. the zip holds the 2-layer set (%d files)%s' % (len(files), '' if all(has(sval) for sval in want) else
                                                             ' -- missing %s' % [sval for sval in want if not has(sval)]))
    check(not any('_Cu.gbr' in file and '-In' in file for file in files), '1. no inner layer (a 2-layer board)')
    layer = lambda suffix: parse(next(val for key, val in files.items() if key.endswith(suffix)))

    # 2. outline
    edges = [obj for obj in layer('Edge_Cuts.gbr') if obj[4] == 'draw']
    x_start, y_start = min(edge[0] for edge in edges) + 0.05, min(edge[1] for edge in edges) + 0.05
    x_end, y_end = max(edge[2] for edge in edges) - 0.05, max(edge[3] for edge in edges) - 0.05
    grid_w, grid_h = board_geom.WIDTH, board_geom.HEIGHT + board_geom.TAB_D
    check(abs((x_end - x_start) - grid_w) < EPS and abs((y_end - y_start) - grid_h) < EPS,
          '2. board %.3f x %.3f mm (want %g x %g)' % (x_end - x_start, y_end - y_start, grid_w, grid_h))
    check(abs(x_start - placement.BODY_W) < EPS and abs(y_start - placement.BODY_N) < EPS,
          '2. the outline where placement.py puts it (%.2f, %.2f)' % (x_start, y_start))
    # 3. NPTH: the ejector holes
    npth = drills(next(val for key, val in files.items() if key.endswith('-NPTH.drl')))
    want_h = sorted((round(xpos, 2), round(ypos, 2), dval) for xpos, ypos, dval in placement.HOLES)
    got_h = sorted((round(xpos, 2), round(ypos, 2), dval) for xpos, ypos, dval in npth if dval >= 2.0)   # (the connectors' pegs are NPTH too)
    check(len(got_h) == len(want_h) and all(abs(first[0] - second[0]) < EPS and abs(first[1] - second[1]) < EPS and abs(first[2] - second[2]) < 0.01
                                            for first, second in zip(want_h, got_h)),
          '3. NPTH: the %d %.3f mm ejector holes %s' % (len(want_h), board_geom.HOLE_D, got_h if len(got_h) != len(want_h) else ''))
    # 4. the gold fingers
    pth = drills(next(val for key, val in files.items() if key.endswith('-PTH.drl')))
    tip, bad = placement.TIP, []
    tab_n = placement.BODY_S
    for side, first in (('F', 1), ('B', 51)):
        flashes = [obj for obj in layer('%s_Cu.gbr' % side) if obj[4] == 'flash' and obj[3] > tab_n + 1.0]
        masks = [obj for obj in layer('%s_Mask.gbr' % side)]
        paste = [obj for obj in layer('%s_Paste.gbr' % side) if obj[3] > tab_n]
        if len(flashes) != board_geom.FINGERS:
            bad.append('%s: %d fingers' % (side, len(flashes)))
        for num in range(first, first + board_geom.FINGERS):
            pin_x = placement.BODY_W + board_geom.EDGE_X + board_geom.finger_x(num)
            got = [obj for obj in flashes if obj[0] < pin_x < obj[2]]
            wide = board_geom.FINGER_WIDE if num in (1, 50, 51, 100) else board_geom.FINGER_W
            if len(got) != 1 or abs(got[0][2] - got[0][0] - wide) > EPS or abs(tip - got[0][3] - board_geom.FINGER_SETBACK) > EPS:
                bad.append('%d: %s' % (num, [tuple(round(val, 2) for val in obj[:4]) for obj in got]))
                continue
            mid_y = (got[0][1] + got[0][3]) / 2
            if not any(obj[0] <= got[0][0] + EPS and obj[2] >= got[0][2] - EPS and obj[1] < mid_y < obj[3] for obj in masks):
                bad.append('%d: no mask opening' % num)
        if paste:
            bad.append('%s: paste on the tab' % side)
        # a track may run into its own finger (the router ends at the pad's center), never between two
        others = [obj for obj in layer('%s_Cu.gbr' % side) if obj[4] != 'flash' and obj[3] > tab_n + 1.0
                  and not any(got[0] - EPS <= obj[0] and obj[2] <= got[2] + EPS for got in flashes)]
        if others:
            bad.append('%s: %d other copper objects on the tab' % (side, len(others)))
    check(not bad, '4. 2 x 50 gold fingers at 3.175 mm, %.1f mm above the tips, mask open, no paste, nothing else on the tab%s'
          % (board_geom.FINGER_SETBACK, ' -- ' + '; '.join(bad[:6]) if bad else ''))
    check(not [hit for hit in pth if hit[1] > tab_n], '4. no plated hole on the tab')
    # 6. nothing past the outline
    for num2 in ('F_Paste.gbr', 'F_Cu.gbr', 'B_Cu.gbr'):
        out = [obj for obj in layer(num2) if obj[0] < x_start - EPS or obj[2] > x_end + EPS or obj[1] < y_start - EPS or obj[3] > y_end + EPS]
        check(not out, '6. %s: nothing past the outline%s' % (num2[:-4], ' -- %s' % [obj[:4] for obj in out[:3]] if out else ''))
    # 8. plated holes against the pours of other nets
    flash = {}                      # 0.1 mm buckets of net-tagged flashes; a hit takes the one within 0.01 mm
    for num2 in copper:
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
    for num2 in copper:
        regions = net_objects(next(val for key, val in files.items() if key.endswith(num2)))[0]
        boxes = [(min(pnt[0] for cval in rval for pnt in cval), min(pnt[1] for cval in rval for pnt in cval),
                  max(pnt[0] for cval in rval for pnt in cval), max(pnt[1] for cval in rval for pnt in cval)) for _unused, rval in regions]
        for hole_x, hole_y, _unused_d in pth:
            hnet = net_at(hole_x, hole_y)
            unknown += hnet is None and num2 == 'F_Cu.gbr'
            for (rnet, rval), (bx0, by0, bx1, by1) in zip(regions, boxes):
                if bx0 <= hole_x <= bx1 and by0 <= hole_y <= by1 and rnet != hnet and inside(hole_x, hole_y, rval):
                    shorts.append((num2[:1], hnet, rnet, round(hole_x, 2), round(hole_y, 2)))
    check(not shorts and not unknown,
          '8. %d plated holes: none inside a pour of another net%s%s'
          % (len(pth), ' -- %d shorts, e.g. %s' % (len(shorts), shorts[:3]) if shorts else '',
             ' -- %d holes without a net-tagged flash' % unknown if unknown else ''))
    print('%d failures' % len(fails))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
