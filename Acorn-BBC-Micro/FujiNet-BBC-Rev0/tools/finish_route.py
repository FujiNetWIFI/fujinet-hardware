#!/usr/bin/env python3
"""Finish whatever Freerouting leaves open: a two-layer grid A* router.

For each connection KiCad's DRC still reports as unconnected, rasterize the
other nets' copper (pads, tracks, vias, holes, board edge, the connector tab)
around it at 0.05 mm, inflated by clearance + half the track width,
and search F.Cu/B.Cu with vias.  The path is written back as tracks and vias
on the right net, the GND pours are refilled, and DRC is the judge.

Usage: python3 tools/finish_route.py [board] [--nets A,B,..] [--lock]
  FINISH_BUDGET=seconds (default 1800) bounds one run: what it has not routed by then stays open
  --nets   only these nets (priority pre-route before Freerouting)
  --lock   write the new copper locked, so Freerouting keeps it
"""
import heapq, json, math, os, re, subprocess, sys, tempfile, uuid
import numpy as numpy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexpr import parse, dump, find, findall, Q
import gen_pcb as gen_pcb

_args = [first for first in sys.argv[1:] if not first.startswith('--')]
PCB = os.path.abspath(_args[0]) if _args else gen_pcb.PCB
ONLY = next((first.split('=', 1)[1].split(',') for first in sys.argv[1:] if first.startswith('--nets=')), None)
LOCK = '--lock' in sys.argv
# --force=NETS: route these first, ignoring (and ripping up) other nets' unlocked
# router copper; the ripped nets are left for the next Freerouting round
FORCE = next((first.split('=', 1)[1].split(',') for first in sys.argv[1:] if first.startswith('--force=')), None)
RES = 0.05
MARGIN = 0.02          # grid discretisation allowance on top of the rule clearance (DRC verifies)
VIA_D, VIA_DRILL = 0.6, 0.3
RIP_PEN = 1.0           # rip-up mode: cost (mm per cell) of running through another net's unlocked copper,
                        # so the search detours around what it can and rips up only what it must
VIA_COST = 12.0
WIDTH = {'PWR': 0.5, 'VBUS': 0.3, 'USB': 0.25, 'Default': 0.2}
CLEAR = {'PWR': 0.2, 'VBUS': 0.15, 'USB': 0.15, 'Default': 0.15}
# --neck: signal tracks at 0.15 mm (as Freerouting necks down at fine-pitch pins; board minimum
# 0.1, JLCPCB 0.09): four tracks then pass 1.35 mm where 0.2 mm tracks need 1.55
NECK = '--neck' in sys.argv
PRE_RIPUP = bool(int(os.environ.get('PRE_RIPUP', '0')))
if NECK:
    WIDTH['Default'] = 0.15
    CLEAR['Default'] = 0.12
NETCLASS = {num: cval for cval, _unused, _unused, _unused, _unused, nets in gen_pcb.NETCLASSES for num in nets}
LAYERS = ('F.Cu', 'B.Cu')                 # outer copper
# the routing layers: F / B, and In3 when it is a signal layer (gen_pcb.SIGNAL_IN3; In2 is the through-bus's)
RLAYERS = ('F.Cu', 'In3.Cu', 'B.Cu') if gen_pcb.SIGNAL_IN3 else ('F.Cu', 'B.Cu')


def drc_unconnected():
    # per process: two finishers at once (on copies of the board) must not read each other's DRC
    fname = os.path.join(tempfile.gettempdir(), 'fujinet-bbc-rev0-finish-%d.json' % os.getpid())
    subprocess.run(['kicad-cli', 'pcb', 'drc', '--refill-zones', '--format', 'json', '-o', fname, PCB], capture_output=True)
    out = []
    vias = None
    for val in json.load(open(fname)).get('unconnected_items', []):
        ends = []
        for item in val['items']:
            dval = item['description']
            net = re.search(r'\[(.*?)\]', dval).group(1)
            xpos, ypos = item['pos']['x'], item['pos']['y']
            found = re.search(r' on (\w+\.Cu)', dval)
            if 'PTH' in dval or dval.startswith('Via'):
                lays = RLAYERS
            elif found and found.group(1) not in RLAYERS and found.group(1) not in LAYERS:
                # a track on an inner layer the finisher does not route (In2's lanes and taps) is reached only
                # through a via: aim at the net's nearest one (the tap's), never at the track's own end, where a
                # path on F / In3 / B would stop over the lane unjoined (ZX_RD_N at RN_ST1, 2026-12-14)
                if vias is None:
                    vias = {}
                    for elem in parse(open(PCB).read()):
                        if isinstance(elem, list) and elem and elem[0] == 'via' and find(elem, 'net'):
                            at_node = find(elem, 'at')
                            vias.setdefault(str(find(elem, 'net')[1]),
                                            []).append((float(at_node[1]), float(at_node[2])))
                near = min(vias.get(net, []), key=lambda pnt: (pnt[0] - xpos) ** 2 + (pnt[1] - ypos) ** 2, default=None)
                if near and (near[0] - xpos) ** 2 + (near[1] - ypos) ** 2 < 36.0:
                    xpos, ypos = near
                    dval += ' (via %.2f, %.2f)' % near
                lays = RLAYERS
            else:
                lays = (found.group(1),) if found and found.group(1) in RLAYERS else LAYERS
            ends.append((net, xpos, ypos, lays, dval))
        out.append(ends)
    return out


def copper(board):
    """[(layer or None for both, net, kind, geometry)]"""
    items = []
    pads, _unused = gen_pcb.board_pads(board)
    for pad in pads:
        for rlayer in (RLAYERS if pad.th else [layer for layer in pad.layers if layer in LAYERS]):
            items.append((rlayer, pad.net, 'rect', (pad.cx, pad.cy, pad.hw, pad.hh), pad.th and pad.net is None, None))
    for elem in board:
        if not (isinstance(elem, list) and elem):
            continue
        if elem[0] == 'zone' and find(elem, 'name') and not find(elem, 'keepout') and \
                str(find(elem, 'name')[1]).startswith(('rp_dvdd_ring', 'rp_3v3_ring', 'rp_io_island', 'rpi_graft')):
            # the FILLED copper (fill keeps clearance to other nets), not the outline
            net = find(elem, 'net')
            for fp_ in findall(elem, 'filled_polygon'):
                pts = [(float(other[1]), float(other[2])) for other in find(fp_, 'pts')[1:] if other[0] == 'xy']
                if len(pts) >= 3:
                    items.append((str(find(fp_, 'layer')[1]), str(net[1]) if net else None, 'poly', pts, False, None))
            continue
        if elem[0] == 'segment':
            sval, tval = find(elem, 'start'), find(elem, 'end')
            net = find(elem, 'net')
            items.append((str(find(elem, 'layer')[1]), str(net[1]) if net else None, 'seg',
                          (float(sval[1]), float(sval[2]), float(tval[1]), float(tval[2]),
                           float(find(elem, 'width')[1]) / 2), False,
                          None if find(elem, 'locked') else str(find(elem, 'uuid')[1])))
        elif elem[0] == 'via':
            at_node = find(elem, 'at'); net = find(elem, 'net')
            rval = float(find(elem, 'size')[1]) / 2
            for rlayer in RLAYERS:
                items.append((rlayer, str(net[1]) if net else None, 'circ',
                              (float(at_node[1]), float(at_node[2]), rval), False,
                              None if find(elem, 'locked') else str(find(elem, 'uuid')[1])))
    return items


def dist_field(kind, geom, grid_x, grid_y):
    if kind == 'poly_edges':  # distance to the outline, inside or out
        count = len(geom)
        return numpy.minimum.reduce([dist_field('seg',
                                                (geom[idx][0], geom[idx][1], geom[(idx + 1) % count][0],
                                                 geom[(idx + 1) % count][1], 0.0), grid_x, grid_y)
                                     for idx in range(count)])
    if kind == 'poly':      # 0 inside, else distance to the outline
        inside = numpy.zeros(grid_x.shape, bool)
        dval = numpy.full(grid_x.shape, numpy.inf)
        count = len(geom)
        for idx in range(count):
            (x_a, y_a), (x_b, y_b) = geom[idx], geom[(idx + 1) % count]
            cond = (y_a > grid_y) != (y_b > grid_y)
            xint = x_a + (grid_y - y_a) * (x_b - x_a) / ((y_b - y_a) if y_b != y_a else 1e-12)
            inside ^= cond & (grid_x < xint)
            dval = numpy.minimum(dval, dist_field('seg', (x_a, y_a, x_b, y_b, 0.0), grid_x, grid_y))
        return numpy.where(inside, 0.0, dval)
    if kind == 'rect':
        ctr_x, ctr_y, half_w, half_h = geom
        return numpy.hypot(numpy.maximum(numpy.abs(grid_x - ctr_x) - half_w, 0),
                           numpy.maximum(numpy.abs(grid_y - ctr_y) - half_h, 0))
    if kind == 'circ':
        ctr_x, ctr_y, rval = geom
        return numpy.hypot(grid_x - ctr_x, grid_y - ctr_y) - rval
    x_start, y_start, x_end, y_end, half_w = geom
    delta_x, delta_y = x_end - x_start, y_end - y_start
    len_sq = delta_x * delta_x + delta_y * delta_y
    tval = numpy.zeros_like(grid_x) if len_sq == 0 else numpy.clip(((grid_x - x_start) * delta_x + (grid_y - y_start) * delta_y) / len_sq, 0, 1)
    return numpy.hypot(grid_x - (x_start + tval * delta_x), grid_y - (y_start + tval * delta_y)) - half_w


def route_one(board, net, first, second, ignore_tracks=False, margin=8, protect=()):
    """Return (items, conflicting nets).  With ignore_tracks, other nets'
    unlocked (router-made) tracks/vias are not obstacles; the nets they belong
    to are reported so the caller can rip them up."""
    cls = NETCLASS.get(net.rsplit('/', 1)[-1], 'Default')    # /power/BUCK_SW -> BUCK_SW
    width, cval = WIDTH[cls], CLEAR[cls]
    # a finger's anchor sits on the tab (fingers only): aim for its stub inside the body instead
    first = first if first[2] > gen_pcb.TAB_Y + 1.0 else (first[0], first[1], gen_pcb.TAB_Y + 1.0, first[3], first[4])
    second = second if second[2] > gen_pcb.TAB_Y + 1.0 else (second[0], second[1], gen_pcb.TAB_Y + 1.0, second[3],
                                                             second[4])
    x_start = max(gen_pcb.BODY_W, min(first[1], second[1]) - margin); x_end = min(gen_pcb.BODY_E,
                                                                                  max(first[1], second[1]) + margin)
    y_start = max(gen_pcb.BODY_N, min(first[2], second[2]) - margin); y_end = min(gen_pcb.BODY_S,
                                                                                  max(first[2], second[2]) + margin)
    xvals = numpy.arange(x_start, x_end + RES / 2, RES); yvals = numpy.arange(y_start, y_end + RES / 2, RES)
    grid_x, grid_y = numpy.meshgrid(xvals, yvals)
    need_t = cval + width / 2 + MARGIN
    need_v = cval + VIA_D / 2 + MARGIN
    free = {rlayer: numpy.ones(grid_x.shape, bool) for rlayer in RLAYERS}
    vfree = numpy.ones(grid_x.shape, bool)
    edge = dist_field('poly', gen_pcb.OUTLINE, grid_x, grid_y)       # 0 inside, so measure the complement
    inside = edge == 0
    edge = numpy.where(inside, -dist_field('poly_edges', gen_pcb.OUTLINE, grid_x, grid_y), edge)
    for rlayer in RLAYERS:
        free[rlayer] &= (-edge > 0.3 + MARGIN + width / 2) & (grid_y > gen_pcb.TAB_Y + 0.4)
    vfree &= (-edge > 0.5 + VIA_D / 2) & (grid_y > gen_pcb.TAB_Y + 0.4 + VIA_D / 2)
    for (hole_x, hole_y, hole_d) in gen_pcb.HOLES:
        free_h = numpy.hypot(grid_x - hole_x, grid_y - hole_y) > hole_d / 2 + 0.3 + width / 2
        for rlayer in RLAYERS:
            free[rlayer] &= free_h
        vfree &= numpy.hypot(grid_x - hole_x, grid_y - hole_y) > hole_d / 2 + 0.3 + VIA_D / 2
    unit1 = [elem for elem in board if isinstance(elem, list) and elem and elem[0] == 'footprint'
             and any(isinstance(pnt, list) and pnt and pnt[0] == 'property' and pnt[1] == 'Reference' and pnt[2] == 'U1' for pnt in elem)][0]
    at_node = find(unit1, 'at'); ux_, uy_ = float(at_node[1]), float(at_node[2])
    under = (numpy.abs(grid_x - ux_) < gen_pcb.UNDER) & (numpy.abs(grid_y - uy_) < gen_pcb.UNDER)
    for rlayer in ('F.Cu',):   # nothing new on F.Cu under the RP2354B (DVDD stubs, EP vias)
        free[rlayer] &= ~under
    vfree &= ~under
    for elem in board:     # rule areas that forbid tracks (e.g. under the RP2354B)
        if isinstance(elem, list) and elem and elem[0] == 'zone' and find(elem, 'keepout') \
                and find(find(elem, 'keepout'), 'tracks') and find(find(elem, 'keepout'), 'tracks')[1] == 'not_allowed':
            pts = [(float(other[1]), float(other[2])) for other in find(find(elem, 'polygon'), 'pts')[1:]]
            dval = dist_field('poly', pts, grid_x, grid_y)
            rlayer = str(find(elem, 'layer')[1])
            if rlayer in free:
                free[rlayer] &= dval > width / 2 + 0.05
            vfree &= dval > VIA_D / 2 + 0.05
    soft, own_copper = [], []
    # only copper near the search window matters: cull the rest before rasterizing
    pad_ = need_v + 1.0
    def near(kind, geom):
        if kind == 'rect':
            ctr_x, ctr_y, half_w, half_h = geom; bx0, by0, bx1, by1 = ctr_x - half_w, ctr_y - half_h, ctr_x + half_w, ctr_y + half_h
        elif kind == 'circ':
            ctr_x, ctr_y, rval = geom; bx0, by0, bx1, by1 = ctr_x - rval, ctr_y - rval, ctr_x + rval, ctr_y + rval
        elif kind == 'poly':
            bx0, by0 = min(pnt[0] for pnt in geom), min(pnt[1] for pnt in geom); bx1, by1 = max(pnt[0] for pnt in geom), max(pnt[1] for pnt in geom)
        else:
            sx0, sy0, sx1, sy1, half_w = geom
            bx0, by0, bx1, by1 = min(sx0, sx1) - half_w, min(sy0, sy1) - half_w, max(sx0, sx1) + half_w, max(sy0,
                                                                                                             sy1) + half_w
        return bx1 >= x_start - pad_ and bx0 <= x_end + pad_ and by1 >= y_start - pad_ and by0 <= y_end + pad_
    for (rlayer, num, kind, geom, npth, rid) in copper(board):
        if not near(kind, geom):
            continue
        if num == net and not npth:
            own_copper.append((rlayer, kind, geom))
            if kind in ('circ', 'rect') and rid is None:
                # hole spacing to same-net vias, and no via inside or against a same-net pad
                # (an untented via in or at an SMD pad wicks the solder away): 0.2 mm mask dam
                vfree &= dist_field(kind, geom, grid_x, grid_y) > VIA_D / 2 + (0.2 if kind == 'rect' else 0.05)
            continue
        if ignore_tracks and rid is not None and num not in protect:
            soft.append((rlayer, num, kind, geom))
            continue
        dval = dist_field(kind, geom, grid_x, grid_y)
        if npth:
            vfree &= dval > 0.3 + VIA_D / 2
            for rlayer2 in RLAYERS:
                free[rlayer2] &= dval > 0.25 + width / 2
            continue
        if rlayer in free:
            free[rlayer] &= dval > need_t
        if kind == 'poly' and num != 'DVDD':
            continue        # a big island's FILL re-pours around a via: only tracks must stay off it
            # (the small DVDD island under the RP is kept whole: vias stay out of it)
        vfree &= dval > need_v     # a via crosses every layer, In2 tracks included
    # escape lanes in front of other nets' fine-pitch pins (as fanout.py keeps
    # them): no vias and no crossing tracks in the first 1.2 mm
    pads_, _unused = gen_pcb.board_pads(board)
    # the endpoints' own footprints are exempt from the lane rule: reaching a 0.5 mm-pitch
    # pad along its axis necessarily runs beside its siblings' lanes (their axes stay free)
    own = {re.search(r' of (\S+) ', sval).group(1) for sval in (first[4], second[4]) if re.search(r' of (\S+) ', sval)}
    # ... for TRACKS.  A via next to one's own pin walls in the neighbors (0.4 mm pitch: there
    # is no via spot between two lanes), so the via rule still applies to the siblings: the pin's
    # via belongs beyond the lane ends, in the column between the fan-out vias and the ring
    # every narrow SMD pin gets a lane: 0.4/0.5 mm-pitch QFN/TSOP pins and 0.6 mm-wide SOIC
    # pins (0603 passives, 0.9 mm wide, do not); without it a pin boxed in by a neighbor's
    # track had no via spot at all once vias inside pads were ruled out
    for pad in pads_:
        if pad.th or pad.net in (None, net) or min(pad.hw, pad.hh) > 0.3 or 'F.Cu' not in pad.layers:
            continue
        # own-footprint tracks may run beside sibling lanes only at 0.4/0.5 mm pitch (there is no
        # other way to reach such a pad); a SOIC pin is entered along its own lane
        # (with --neck, 0.15 mm tracks at 0.12 mm clearance fit along their own axis without touching
        # the siblings' lanes, so there is no exemption -- and the lanes hold in every pass: a track
        # drifting across a 0.4 mm-pitch neighbor's lane end is what walls that neighbor in)
        exempt_tracks = pad.ref in own and min(pad.hw, pad.hh) <= 0.15 and not NECK
        fp_x, fp_y = pad.fp_xy
        # track lanes only while pre-routing (locked copper must not wall in a pin's
        # escape); in the final pass a crossing track is DRC's business, and 0.4 mm-pitch
        # neighbors could never be reached otherwise
        for length, target in ((1.2, 'via'),) + (((1.2, 'track'),) if (ONLY or NECK) and not exempt_tracks else ()):
            if pad.hh > pad.hw:
                sign = 1 if pad.cy > fp_y else -1
                y_a, y_b = sorted((pad.cy + sign * pad.hh, pad.cy + sign * (pad.hh + length)))
                geom = (pad.cx, (y_a + y_b) / 2, pad.hw + 0.05, (y_b - y_a) / 2)
            else:
                sign = 1 if pad.cx > fp_x else -1
                x_a, x_b = sorted((pad.cx + sign * pad.hw, pad.cx + sign * (pad.hw + length)))
                geom = ((x_a + x_b) / 2, pad.cy, (x_b - x_a) / 2, pad.hh + 0.05)
            dval = dist_field('rect', geom, grid_x, grid_y)
            if target == 'via':
                vfree &= dval > VIA_D / 2 + 0.05
            else:
                free['F.Cu'] &= dval > width / 2 + 0.05
    # the net's own copper is always walkable, whatever masked the cells (an endpoint can
    # be a router leftover ending under the RP or inside a keep-out: walk it back to the pad)
    for (rlayer, kind, geom) in own_copper:
        dval = dist_field(kind, geom, grid_x, grid_y)
        for rlayer3 in (RLAYERS if kind == 'circ' else [rlayer]):
            if rlayer3 in free:
                free[rlayer3] |= dval <= 0
    for rlayer in RLAYERS:
        vfree &= free[rlayer]
    # rip-up mode: other nets' router copper is passable at a price, not free
    pen = {rlayer: numpy.zeros(grid_x.shape, numpy.float32) for rlayer in RLAYERS}
    vpen = numpy.zeros(grid_x.shape, numpy.float32)
    for (rlayer, num, kind, geom) in soft:
        dval = dist_field(kind, geom, grid_x, grid_y)
        if rlayer in pen:
            pen[rlayer][dval <= need_t] = RIP_PEN
        vpen[dval <= need_v] = RIP_PEN

    def cell(xpos, ypos):
        return int(round((ypos - y_start) / RES)), int(round((xpos - x_start) / RES))
    (start_y, start_x), (target_y, target_x) = cell(first[1], first[2]), cell(second[1], second[2])
    grid_h, grid_w = grid_x.shape
    if not (0 <= start_y < grid_h and 0 <= start_x < grid_w and 0 <= target_y < grid_h and 0 <= target_x < grid_w):
        return None, set()       # an endpoint outside the routable body (tab, off-board)
    starts = [(start_y, start_x, layer_name) for layer_name in first[3]]
    goals = {(target_y, target_x, layer_name) for layer_name in second[3]}
    # the endpoints sit on same-net copper; open a small disc around each
    for (ctr_y, ctr_x, rlayer) in starts + list(goals):
        free[rlayer][max(ctr_y - 2, 0):ctr_y + 3, max(ctr_x - 2, 0):ctr_x + 3] = True
    
    height = lambda ypos, xpos: RES * math.hypot(ypos - target_y, xpos - target_x)
    heap, best, prev = [], {}, {}
    for start in starts:
        best[start] = 0.0
        heapq.heappush(heap, (height(start[0], start[1]), 0.0, start))
    moves = [(delta_y, delta_x, RES * math.hypot(delta_y, delta_x)) for delta_y in (-1, 0, 1) for delta_x in (-1, 0,
                                                                                                              1) if delta_y or delta_x]
    found = None
    while heap:
        fobj, gcost, start = heapq.heappop(heap)
        if start in goals:
            found = start
            break
        if gcost > best.get(start, 1e18):
            continue
        ypos, xpos, rlayer = start
        nbrs = []
        for delta_y, delta_x, cst in moves:
            norm_y, norm_x = ypos + delta_y, xpos + delta_x
            if 0 <= norm_y < grid_h and 0 <= norm_x < grid_w and free[rlayer][norm_y, norm_x]:
                if delta_y and delta_x and not (free[rlayer][ypos, norm_x] and free[rlayer][norm_y, xpos]):
                    continue
                nbrs.append(((norm_y, norm_x, rlayer), cst + float(pen[rlayer][norm_y, norm_x])))
        if vfree[ypos, xpos]:
            for rlayer3 in RLAYERS:
                if rlayer3 != rlayer:
                    nbrs.append(((ypos, xpos, rlayer3), VIA_COST * RES + float(vpen[ypos, xpos])))
        for nsegs, cst in nbrs:
            new_cost = gcost + cst
            if new_cost < best.get(nsegs, 1e18):
                best[nsegs] = new_cost
                prev[nsegs] = start
                heapq.heappush(heap, (new_cost + height(nsegs[0], nsegs[1]), new_cost, nsegs))
    if not found:
        return None, set()
    path = [found]
    while path[-1] in prev:
        path.append(prev[path[-1]])
    path.reverse()
    hit = set()         # filled in below, from the copper actually produced
    # split into same-layer runs (a via between runs), then string-pull each
    # run: keep a straight shot whenever every sample along it is a free cell
    runs, vias = [[path[0]]], []
    for pnt in path[1:]:
        if pnt[2] != runs[-1][-1][2]:
            vias.append(runs[-1][-1])
            runs.append([pnt])
        else:
            runs[-1].append(pnt)

    def clear(pnt, other):
        layer_name = pnt[2]
        num = max(2, int(max(abs(other[0] - pnt[0]), abs(other[1] - pnt[1])) * 2))
        for idx in range(num + 1):
            tval = idx / num
            row_ = int(round(pnt[0] + (other[0] - pnt[0]) * tval)); col = int(round(pnt[1] + (other[1] - pnt[1]) * tval))
            if not free[layer_name][row_, col] or pen[layer_name][row_, col] > 0:
                return False
        return True
    segs = []
    for run in runs:
        idx = 0
        pts = [run[0]]
        while idx < len(run) - 1:
            jdx = len(run) - 1
            while jdx > idx + 1 and not clear(run[idx], run[jdx]):
                jdx -= 1
            pts.append(run[jdx])
            idx = jdx
        segs += [[pts[kdx], pts[kdx + 1]] for kdx in range(len(pts) - 1)]
    pos = lambda sval: (round(x_start + sval[1] * RES, 4), round(y_start + sval[0] * RES, 4))
    if soft:
        # which other nets does this copper actually touch: sample every straightened
        # segment on its layer, and test every via against all layers (it crosses them all)
        pts = {rlayer: [] for rlayer in RLAYERS}
        for run in segs:
            (a_y, a_x), (b_y, b_x) = run[0][:2], run[-1][:2]
            num = max(2, int(max(abs(b_y - a_y), abs(b_x - a_x)) * 2))
            for idx in range(num + 1):
                tval = idx / num
                pts[run[0][2]].append((x_start + (a_x + (b_x - a_x) * tval) * RES,
                                       y_start + (a_y + (b_y - a_y) * tval) * RES))
        vx_ = numpy.array([x_start + via[1] * RES for via in vias]); vy_ = numpy.array([y_start + via[0] * RES for via in vias])
        for (rlayer, num, kind, geom) in soft:
            if pts.get(rlayer):
                pnt_x = numpy.array([other[0] for other in pts[rlayer]]); pnt_y = numpy.array([other[1] for other in pts[rlayer]])
                if (dist_field(kind, geom, pnt_x, pnt_y) < need_t).any():
                    hit.add(num)
                    continue
            if len(vx_) and (dist_field(kind, geom, vx_, vy_) < need_v).any():
                hit.add(num)
    out = []
    for run in segs:
        if len(run) >= 2 and run[0][:2] != run[-1][:2]:
            (a_x, a_y), (b_x, b_y) = pos(run[0]), pos(run[-1])
            out.append(['segment', ['start', a_x, a_y], ['end', b_x, b_y], ['width', width], ['layer', Q(run[0][2])]]
                       + ([['locked', 'yes']] if LOCK else []) + [['net', Q(net)], ['uuid', Q(str(uuid.uuid4()))]])
    for via in vias:
        via_x, via_y = pos(via)
        out.append(['via', ['at', via_x, via_y], ['size', VIA_D], ['drill', VIA_DRILL],
                    ['layers', Q('F.Cu'), Q('B.Cu')]]
                   + ([['locked', 'yes']] if LOCK else []) + [['net', Q(net)], ['uuid', Q(str(uuid.uuid4()))]])
    # tie the grid-snapped ends onto the exact item anchors
    ends = [((first[1], first[2], path[0][2]), path[0]), ((second[1], second[2], path[-1][2]), path[-1])]
    for (pnt_x, pnt_y, rlayer), start in ends:
        sx_, sy_ = pos(start)
        if (round(pnt_x, 4), round(pnt_y, 4)) != (sx_, sy_):
            out.append(['segment', ['start', round(pnt_x, 4), round(pnt_y, 4)], ['end', sx_, sy_], ['width', width],
                        ['layer', Q(rlayer)]] + ([['locked', 'yes']] if LOCK else [])
                       + [['net', Q(net)], ['uuid', Q(str(uuid.uuid4()))]])
    return out, hit


def remove_dangling():
    """Drop vias/track stubs DRC reports as dangling (router leftovers)."""
    fname = os.path.join(tempfile.gettempdir(), 'fujinet-bbc-rev0-finish2-%d.json' % os.getpid())
    removed = 0
    for _unused in range(5):
        subprocess.run(['kicad-cli', 'pcb', 'drc', '--refill-zones', '--format', 'json', '-o', fname, PCB], capture_output=True)
        ids = {item['uuid'] for val in json.load(open(fname)).get('violations', [])
               if val['type'] in ('via_dangling', 'track_dangling') for item in val['items']}
        if not ids:
            break
        board = parse(open(PCB).read())
        keep = [elem for elem in board if not (isinstance(elem, list) and elem and elem[0] in ('via', 'segment')
                                               and find(elem, 'uuid') and str(find(elem, 'uuid')[1]) in ids
                                               and not find(elem, 'locked'))]
        removed += len(board) - len(keep)
        open(PCB, 'w').write(dump(keep) + '\n')
    return removed


def fill():
    import pcbnew
    board = pcbnew.LoadBoard(PCB)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(PCB, board)


def force_route():
    global LOCK
    LOCK = True
    ripped = set()
    for _unused in range(20):
        todo = [(first, second) for first,
                second in drc_unconnected() if first[0] in FORCE and 'Zone' not in first[4] + second[4]]
        if not todo:
            break
        first, second = todo[0]
        board = parse(open(PCB).read())
        items, hit = route_one(board, first[0], first, second, ignore_tracks=True, margin=12)
        if items is None:
            print('finish_route: --force: no path for %s' % first[0])
            break
        board = [elem for elem in board if not (isinstance(elem, list) and elem and elem[0] in ('segment', 'via')
                                                and not find(elem, 'locked') and find(elem, 'net')
                                                and str(find(elem, 'net')[1]) in hit)]
        kval = max(idx for idx,
                   elem in enumerate(board) if isinstance(elem, list) and elem and elem[0] in ('segment', 'via',
                                                                                               'footprint'))
        board[kval + 1:kval + 1] = items
        open(PCB, 'w').write(dump(board) + '\n')
        ripped |= hit
        print('finish_route: --force routed %s (locked), ripped %s' % (first[0], ', '.join(sorted(hit)) or '-'))
    fill()
    return ripped


def pair_key(first, second):
    """A failed pair, remembered by net and end positions: an item's description carries a track's length, which
    changes as other links land, so keyed on descriptions the same failed rip-up ran again and again"""
    return (first[0], round(first[1], 1), round(first[2], 1), round(second[1], 1), round(second[2], 1))


def main():
    fill()                  # the finisher reads the small pours' filled copper
    if FORCE:
        force_route()
        return 0
    num = remove_dangling()
    if num:
        print('finish_route: removed %d dangling via/track items' % num)
    todo = drc_unconnected()
    if not todo:
        print('finish_route: nothing to do')
        if num:
            import pcbnew
            second = pcbnew.LoadBoard(PCB)
            pcbnew.ZONE_FILLER(second).Fill(second.Zones())
            pcbnew.SaveBoard(PCB, second)
        return 0
    def insert(board, items):
        kval = max(idx for idx,
                   elem in enumerate(board) if isinstance(elem, list) and elem and elem[0] in ('segment', 'via',
                                                                                               'footprint'))
        board[kval + 1:kval + 1] = items

    done, failed = 0, set()
    import time
    deadline = time.time() + float(os.environ.get('FINISH_BUDGET', '1800'))   # seconds: leave the rest for the next pass
    for _unused in range(int(os.environ.get('FINISH_ITERS', '60'))):
        if time.time() > deadline:
            print('finish_route: time budget spent (FINISH_BUDGET); the rest stays open')
            break
        todo = [(first, second) for first, second in drc_unconnected()
                if 'Zone' not in first[4] and 'Zone' not in second[4] and pair_key(first, second) not in failed
                and (ONLY is None or first[0] in ONLY)]
        if ONLY:   # priority order = the order given on the command line
            todo.sort(key=lambda pair: ONLY.index(pair[0][0]))
        if not todo:
            break
        first, second = todo[0]
        net = first[0]
        board = parse(open(PCB).read())
        items, _unused = route_one(board, net, first, second)
        if items is None:   # maybe it needs a long detour: widen the search (the whole board
            # in the final pass; a bounded window while pre-routing, where a far-apart pair
            # of a plane net is Freerouting's job, not a minutes-long A* over 4 M cells)
            items, _unused = route_one(board, net, first, second, margin=40)
        if items is not None and not items:
            # the grid sees the two ends joined already (through copper KiCad does not count as joining them):
            # an empty path changes nothing, and retrying it only spends the loop (13 of 60 on ZX, 2026-12-14)
            print('finish_route: %s looks joined to the router but not to KiCad; skipped' % net)
            failed.add(pair_key(first, second))
            continue
        if items is not None:
            insert(board, items)
            open(PCB, 'w').write(dump(board) + '\n')
            done += 1
            print('finish_route: routed %s (%d items)' % (net, len(items)))
            continue
        # transactional rip-up: keep it only if every ripped net comes back
        # (pre-routing with PRE_RIPUP=1 and no --lock: the only unlocked copper is the pre-routed nets' own, so they may
        # rip each other up; one at a time they all route, in a fixed order the first walled the later ones in)
        items, hit = (None, set()) if ONLY and not PRE_RIPUP else route_one(board, net, first, second,
                                                                            ignore_tracks=True)
        if items is None:
            print('finish_route: NO PATH for %s even with rip-up' % net)
            failed.add(pair_key(first, second))
            continue
        before = len(drc_unconnected())
        snapshot = open(PCB).read()
        board = [elem for elem in board if not (isinstance(elem, list) and elem and elem[0] in ('segment', 'via')
                                                and not find(elem, 'locked') and find(elem, 'net')
                                                and str(find(elem, 'net')[1]) in hit)]
        insert(board, items)
        open(PCB, 'w').write(dump(board) + '\n')
        good = True
        ripped = set(hit)           # every net ripped in this transaction (each at most once)
        for _unused in range(40):
            victims = [(xpos, ypos) for xpos, ypos in drc_unconnected() if xpos[0] in ripped]
            if not victims:
                break
            victim_a, victim_b = victims[0]
            board = parse(open(PCB).read())
            items, _unused = route_one(board, victim_a[0], victim_a, victim_b)
            if not items:           # None, or an empty path that would leave the victim open
                good = False
                break
            insert(board, items)
            open(PCB, 'w').write(dump(board) + '\n')
        hit = ripped
        after = len(drc_unconnected())
        if good and after < before:
            done += 1
            print('finish_route: routed %s by ripping up %s (%d -> %d open)' % (net, ', '.join(sorted(hit)), before, after))
        else:
            open(PCB, 'w').write(snapshot)
            failed.add(pair_key(first, second))
            print('finish_route: rip-up for %s did not pay off (%s); reverted' % (net, ', '.join(sorted(hit))))
    if ONLY is None:
        remove_dangling()
    import pcbnew
    second = pcbnew.LoadBoard(PCB)
    pcbnew.ZONE_FILLER(second).Fill(second.Zones())
    pcbnew.SaveBoard(PCB, second)
    left = len([1 for first, second in drc_unconnected() if ONLY is None or first[0] in ONLY])
    print('finish_route: %d routed, %d still unconnected%s' % (done, left, ' (of those nets)' if ONLY else ''))
    return 1 if left else 0


if __name__ == '__main__':
    sys.exit(main())
