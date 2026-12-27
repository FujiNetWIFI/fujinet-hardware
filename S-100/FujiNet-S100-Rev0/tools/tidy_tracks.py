#!/usr/bin/env python3
"""Tidy router artifacts in FujiNet-S100-Rev0.kicad_pcb without changing
the routing topology:

  1. tiny segments (< 0.05 mm) collapse onto their pad/via end, neighbors re-joined
  2. fold-backs: a segment lying collinear on, and inside, another segment of
     the same net/layer (and no wider) is dropped
  3. collinear merge: two same-width segments meeting at a free point (no pad,
     no via, nothing else there) in a straight line become one
  4. acute corners (< 90 deg) at a free point: straightened A->B when that
     stays clear of other nets, otherwise chamfered 0.3 mm back on each leg

Each step is applied, zones are refilled and KiCad's DRC is run; a step that
adds any DRC error is reverted.  Usage: python3 tools/tidy_tracks.py
"""
import json, math, os, subprocess, sys, tempfile
import numpy as numpy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexpr import parse, dump, find
import gen_pcb as gen_pcb

PCB = gen_pcb.PCB
EPS = 1e-3


def drc_errors():
    fname = os.path.join(tempfile.gettempdir(), 'fujinet-s100-rev0-tidy-%d.json' % os.getpid())
    subprocess.run(['kicad-cli', 'pcb', 'drc', '--refill-zones', '--schematic-parity', '--format', 'json', '-o', fname, PCB],
                   capture_output=True)
    data = json.load(open(fname))
    errs = sum(1 for val in data.get('violations', []) if val['severity'] == 'error')
    return errs + len(data.get('unconnected_items', [])) + len(data.get('schematic_parity', []))


def refill():
    import pcbnew
    board = pcbnew.LoadBoard(PCB)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(PCB, board)


def pt(elem, kval):
    other = find(elem, kval)
    return (float(other[1]), float(other[2]))


def setpt(elem, kval, pnt):
    other = find(elem, kval)
    other[1], other[2] = round(pnt[0], 4), round(pnt[1], 4)


def seginfo(elem):
    return pt(elem, 'start'), pt(elem,
                                 'end'), str(find(elem, 'layer')[1]), str(find(elem, 'net')[1]), float(find(elem,
                                                                                                            'width')[1])


def same(first, second):
    return abs(first[0] - second[0]) < EPS and abs(first[1] - second[1]) < EPS


def anchors(board):
    """(net, point) test: is there a pad or via of this net at the point?"""
    pads, _unused = gen_pcb.board_pads(board)
    vias = [(pt(elem, 'at'), str(find(elem, 'net')[1])) for elem in board if isinstance(elem,
                                                                                        list) and elem and elem[0] == 'via']

    def at_anchor(net, pnt, layer):
        for (via_pos, via_net) in vias:
            if via_net == net and math.hypot(via_pos[0] - pnt[0], via_pos[1] - pnt[1]) < 0.35:
                return True
        for pad in pads:
            if pad.net == net and (pad.th or layer in pad.layers) and pad.dist(pnt[0], pnt[1]) < EPS:
                return True
        return False
    return at_anchor


def same_pad(board, net, layer_name, first, second):
    pads, _unused = gen_pcb.board_pads(board)
    return any(pad.net == net and (pad.th or layer_name in pad.layers) and pad.dist(*first) < EPS and pad.dist(*second) < EPS for pad in pads)


def segments(board):
    return [elem for elem in board if isinstance(elem, list) and elem and elem[0] == 'segment']


def ends_map(segs):
    found = {}
    for seg in segs:
        first, second, layer_name, num, width = seginfo(seg)
        for kval, pnt in (('start', first), ('end', second)):
            found.setdefault((num, layer_name, round(pnt[0], 3), round(pnt[1], 3)), []).append((seg, kval))
    return found


def step_zero(board, only=None):
    """Collapse segments shorter than 0.05 mm onto one end: the end sitting in a
    pad/via if there is one, else the start.  Other same-net ends at the
    dropped point are moved onto the kept one.  only=uuid limits it to one."""
    at_anchor = anchors(board)
    num = 0
    for segment in list(segments(board)):
        if segment not in board or (only and str(find(segment, 'uuid')[1]) != only):
            continue
        first, second, layer_name, net, width = seginfo(segment)
        if math.hypot(second[0] - first[0], second[1] - first[1]) >= 0.05:
            continue
        key_a, key_b = at_anchor(net, first, layer_name), at_anchor(net, second, layer_name)
        if key_a and key_b and math.hypot(second[0] - first[0], second[1] - first[1]) > 0.01:
            if same_pad(board, net, layer_name, first, second):
                board.remove(segment)     # lies wholly inside one pad: pure redundancy
                num += 1
            continue            # else it joins two different anchors: leave it
        keep, drop = (second, first) if (key_b and not key_a) else (first, second)
        for fobj in segments(board):
            if fobj is segment:
                continue
            f_start, f_end, f_layer, fname, _unused = seginfo(fobj)
            if fname == net and f_layer == layer_name:
                if same(f_start, drop):
                    setpt(fobj, 'start', keep)
                if same(f_end, drop):
                    setpt(fobj, 'end', keep)
        board.remove(segment)
        num += 1
    return num


def on_segment(pnt, first, second, tol=EPS):
    delta_x, delta_y = second[0] - first[0], second[1] - first[1]
    len_sq = delta_x * delta_x + delta_y * delta_y
    if len_sq == 0:
        return same(pnt, first)
    tval = ((pnt[0] - first[0]) * delta_x + (pnt[1] - first[1]) * delta_y) / len_sq
    if tval < -EPS or tval > 1 + EPS:
        return False
    return math.hypot(pnt[0] - (first[0] + tval * delta_x), pnt[1] - (first[1] + tval * delta_y)) < tol


def step_foldback(board):
    num = 0
    segs = segments(board)
    dead = set()
    for seg in segs:
        if id(seg) in dead:
            continue
        first, second, layer_name, net, width = seginfo(seg)
        for fobj in segs:
            if fobj is seg or id(fobj) in dead:
                continue
            f_start, f_end, f_layer, fname, f_width = seginfo(fobj)
            if fname == net and f_layer == layer_name and f_width >= width and on_segment(first, f_start,
                                                                                          f_end) and on_segment(second,
                                                                                                                f_start,
                                                                                                                f_end):
                dead.add(id(seg))
                num += 1
                break
    board[:] = [elem for elem in board if id(elem) not in dead]
    return num


def free_corners(board):
    at_anchor = anchors(board)
    found = ends_map(segments(board))
    vias_pts = [pt(elem, 'at') for elem in board if isinstance(elem, list) and elem and elem[0] == 'via']
    for (net, layer_name, xpos, ypos), lst in found.items():
        if len(lst) != 2 or at_anchor(net, (xpos, ypos), layer_name):
            continue
        # a T-junction (another same-net track passing through) is not free either
        others = [segment for segment in segments(board) if segment is not lst[0][0] and segment is not lst[1][0]]
        if any(seginfo(other)[3] == net and seginfo(other)[2] == layer_name and on_segment((xpos, ypos),
                                                                                           *seginfo(other)[:2]) for other in others):
            continue
        yield (net, layer_name, (xpos, ypos)), lst


def step_merge(board):
    num = 0
    changed = True
    while changed:
        changed = False
        for (net, layer_name, pnt), [(elem, end_e), (fobj, end_f)] in free_corners(board):
            if abs(seginfo(elem)[4] - seginfo(fobj)[4]) > EPS:
                continue
            first = pt(elem, 'end' if end_e == 'start' else 'start')
            second = pt(fobj, 'end' if end_f == 'start' else 'start')
            cross = (pnt[0] - first[0]) * (second[1] - pnt[1]) - (pnt[1] - first[1]) * (second[0] - pnt[0])
            dot = (pnt[0] - first[0]) * (second[0] - pnt[0]) + (pnt[1] - first[1]) * (second[1] - pnt[1])
            if abs(cross) < 1e-4 and dot > 0:
                setpt(elem, end_e, second)
                board.remove(fobj)
                num += 1
                changed = True
                break
    return num


def clear_line(board, net, layer_name, first, second, width):
    import finish_route as finish_route
    kval = max(2, int(math.hypot(second[0] - first[0], second[1] - first[1]) / 0.05))
    grid_x = numpy.array([first[0] + (second[0] - first[0]) * idx / kval for idx in range(kval + 1)])
    grid_y = numpy.array([first[1] + (second[1] - first[1]) * idx / kval for idx in range(kval + 1)])
    for (layer2, norm2, kind, gitem, npth, rid) in finish_route.copper(board):
        if layer2 != layer_name or norm2 == net:
            continue
        if (finish_route.dist_field(kind, gitem, grid_x, grid_y) < 0.15 + width / 2 + 0.01).any():
            return False
    return True


def step_acute(board):
    num = 0
    changed = True
    while changed:
        changed = False
        for (net, layer_name, pnt), [(elem, end_e), (fobj, end_f)] in free_corners(board):
            first = pt(elem, 'end' if end_e == 'start' else 'start')
            second = pt(fobj, 'end' if end_f == 'start' else 'start')
            vec1, vec2 = (first[0] - pnt[0], first[1] - pnt[1]), (second[0] - pnt[0], second[1] - pnt[1])
            norm1, norm2 = math.hypot(*vec1), math.hypot(*vec2)
            if norm1 < EPS or norm2 < EPS:
                continue
            ang = math.degrees(math.acos(max(-1, min(1, (vec1[0] * vec2[0] + vec1[1] * vec2[1]) / (norm1 * norm2)))))
            if ang >= 89.5:
                continue
            width = max(seginfo(elem)[4], seginfo(fobj)[4])
            if clear_line(board, net, layer_name, first, second, width):
                setpt(elem, end_e, second)
                board.remove(fobj)
            else:
                dval = min(0.3, norm1 / 2, norm2 / 2)
                pnt1 = (pnt[0] + vec1[0] / norm1 * dval, pnt[1] + vec1[1] / norm1 * dval)
                pnt2 = (pnt[0] + vec2[0] / norm2 * dval, pnt[1] + vec2[1] / norm2 * dval)
                setpt(elem, end_e, pnt1)
                setpt(fobj, end_f, pnt2)
                chamfer = [xpos if not (isinstance(xpos, list) and xpos and xpos[0] in ('start', 'end',
                                                                                        'uuid')) else xpos
                           for xpos in elem]
                import copy, uuid
                clone = copy.deepcopy(elem)
                setpt(clone, 'start', pnt1)
                setpt(clone, 'end', pnt2)
                find(clone, 'uuid')[1] = str(uuid.uuid4())
                board.insert(board.index(elem) + 1, clone)
            num += 1
            changed = True
            break
    return num


def short_ids():
    tree = parse(open(PCB).read())
    return [str(find(segment, 'uuid')[1]) for segment in segments(tree)
            if math.hypot(pt(segment, 'end')[0] - pt(segment, 'start')[0],
                          pt(segment, 'end')[1] - pt(segment, 'start')[1]) < 0.05]


def main():
    base = drc_errors()
    print('tidy_tracks: DRC errors before: %d' % base)
    kept = rev = 0
    groups = [short_ids()]
    while groups:               # a group at a time, halved when it breaks DRC: a DRC run per segment took half an hour
        group = groups.pop()
        before = open(PCB).read()
        board = parse(before)
        done = sum(1 for sid in group if step_zero(board, only=sid))
        if not done:
            continue
        open(PCB, 'w').write(dump(board) + '\n')
        refill()
        if drc_errors() <= base:
            kept += done
            continue
        open(PCB, 'w').write(before)
        if len(group) == 1:
            rev += 1
        else:
            half = len(group) // 2
            groups += [group[half:], group[:half]]
    print('tidy_tracks: %-16s %d collapsed, %d left (would break DRC)' % ('tiny segments', kept, rev))
    for name, step in (('fold-back', step_foldback),
                       ('collinear merge', step_merge), ('acute corners', step_acute)):
        before = open(PCB).read()
        board = parse(before)
        num = step(board)
        if not num:
            print('tidy_tracks: %-16s nothing to do' % name)
            continue
        open(PCB, 'w').write(dump(board) + '\n')
        refill()
        elem = drc_errors()
        if elem > base:
            open(PCB, 'w').write(before)
            print('tidy_tracks: %-16s %d edits REVERTED (DRC errors %d -> %d)' % (name, num, base, elem))
        else:
            print('tidy_tracks: %-16s %d edits' % (name, num))
            base = elem
    refill()
    print('tidy_tracks: DRC errors after: %d' % drc_errors())


if __name__ == '__main__':
    main()
