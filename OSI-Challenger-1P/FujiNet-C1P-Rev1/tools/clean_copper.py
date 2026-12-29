#!/usr/bin/env python3
"""Clean up after rip_up.py on the signal nets: one via where two of a net's stand on each other, track ends that only
overlap another track of the net joined to it on its centre line, loops cut and dead ends removed.

Usage: python3 tools/clean_copper.py [board] [--final]
--final: dead ends go even where they are locked (RP2354B escapes the finished routes no longer use).
"""
import collections, math, os, sys
import pcbnew
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import reuse_copper as RC

FINAL = '--final' in sys.argv
ARGS = [arg for arg in sys.argv[1:] if not arg.startswith('--')]
PCB = os.path.abspath(ARGS[0]) if ARGS else RC.PCB
COPPER = (pcbnew.F_Cu, pcbnew.B_Cu)
point = lambda vec: (vec.x, vec.y)
dist = lambda one, two: math.hypot(one[0] - two[0], one[1] - two[1])


def project(spot, one, two):
    dif_x, dif_y = two[0] - one[0], two[1] - one[1]
    len2 = dif_x * dif_x + dif_y * dif_y
    frac = 0 if not len2 else max(0, min(1, ((spot[0] - one[0]) * dif_x + (spot[1] - one[1]) * dif_y) / len2))
    return round(one[0] + frac * dif_x), round(one[1] + frac * dif_y)


def clean(vias, tracks, pads):
    """vias {xy: locked}, tracks [[xy, xy, layer, width, locked]], pads [(pad, layers)] of one net -> the same, tidied"""
    near = pcbnew.FromMM(0.65)
    fixed = {xy for seg in tracks if seg[4] for xy in seg[:2]} | {xy for xy in vias if vias[xy]}     # locked copper stays put
    spots = sorted(vias, key=lambda xy: xy not in fixed)
    moved = {}
    for num, spot in enumerate(spots):
        for keep in spots[:num]:
            if keep not in moved and dist(spot, keep) < near and spot not in fixed:
                moved[spot] = keep
                break
    for spot in moved:
        del vias[spot]
    for seg in tracks:
        seg[0], seg[1] = moved.get(seg[0], seg[0]), moved.get(seg[1], seg[1])
    in_pad = lambda xy, layer: next((num for num, (pad, layers) in enumerate(pads)
                                     if layer in layers and pad.HitTest(pcbnew.VECTOR2I(*xy))), None)
    for _ in range(400):                                            # join the ends that only overlap something
        ends = collections.Counter((xy, seg[2]) for seg in tracks for xy in seg[:2])
        change = False
        for seg in tracks:
            if seg[4]:
                continue
            for side in (0, 1):
                xy, layer = seg[side], seg[2]
                if xy in vias or ends[xy, layer] > 1 or in_pad(xy, layer) is not None:
                    continue
                via = next((spot for spot in vias if dist(spot, xy) < pcbnew.FromMM(0.3)), None)
                if via:
                    seg[side], change = via, True
                    break
                for other in tracks:
                    if other is seg or other[2] != layer or other[0] == other[1]:
                        continue
                    foot = project(xy, other[0], other[1])
                    if dist(foot, xy) > (other[3] + seg[3]) / 2 - 20000:
                        continue
                    for end in other[:2]:
                        if dist(foot, end) < 100000:
                            foot = end
                    if foot not in other[:2]:
                        tracks.append([foot, other[1], layer, other[3], other[4]])
                        other[1] = foot
                    seg[side], change = foot, True
                    break
                if change:
                    break
            if change:
                break
        if not change:
            break
    tracks[:] = [seg for seg in tracks if seg[0] != seg[1]]
    # a tree: locked copper first, then the shortest; nodes are track ends per layer, vias join the layers, pads what is in them
    root = {}

    def find(node):
        root.setdefault(node, node)
        while root[node] != node:
            root[node] = root[root[node]]
            node = root[node]
        return node
    node = lambda xy, layer: ('via', xy) if xy in vias else ('pad', in_pad(xy, layer)) if in_pad(xy, layer) is not None else (layer, xy)
    kept = []
    for seg in sorted(tracks, key=lambda one: (not one[4], dist(one[0], one[1]))):
        one, two = find(node(seg[0], seg[2])), find(node(seg[1], seg[2]))
        if one == two and not seg[4]:
            continue
        root[one] = two
        kept.append(seg)
    while True:                                                     # dead ends
        uses = collections.Counter(node(xy, seg[2]) for seg in kept for xy in seg[:2])
        dead = [seg for seg in kept if (FINAL or not seg[4]) and any(uses[node(xy, seg[2])] == 1 and node(xy, seg[2])[0] != 'pad' for xy in seg[:2])]
        if not dead:
            break
        kept = [seg for seg in kept if seg not in dead]
    used = {xy: {seg[2] for seg in kept if xy in seg[:2]} for xy in vias}
    for xy in list(vias):
        if (FINAL or not vias[xy]) and len(used[xy]) < 2 and in_pad(xy, COPPER[0]) is None and in_pad(xy, COPPER[1]) is None:
            del vias[xy]
    return kept


def main():
    board = pcbnew.LoadBoard(PCB)
    items, all_pads = collections.defaultdict(list), collections.defaultdict(list)
    for item in list(board.GetTracks()):
        items[item.GetNetname()].append(item)
    for pad in list(board.GetPads()):
        all_pads[pad.GetNetname()].append((pad, [layer for layer in COPPER if pad.IsOnLayer(layer)]))
    before = after = 0
    for net, copper in items.items():
        if not net or net.rsplit('/', 1)[-1] in RC.PLANE_NETS | {'DVDD', 'VBUS'} or all(item.IsLocked() for item in copper):
            continue
        vias = {point(item.GetPosition()): item.IsLocked() for item in copper if RC.is_via(item)}
        size = next(((item.GetWidth(pcbnew.F_Cu), item.GetDrillValue()) for item in copper if RC.is_via(item)), None)
        tracks = [[point(item.GetStart()), point(item.GetEnd()), item.GetLayer(), item.GetWidth(), item.IsLocked()]
                  for item in copper if not RC.is_via(item)]
        info = copper[0].GetNet()
        tracks = clean(vias, tracks, all_pads[net])
        before, after = before + len(copper), after + len(vias) + len(tracks)
        for item in copper:
            board.Delete(item)
        for xy, locked in vias.items():
            via = pcbnew.PCB_VIA(board)
            via.SetPosition(pcbnew.VECTOR2I(*xy))
            via.SetWidth(pcbnew.F_Cu, size[0])
            via.SetDrill(size[1])
            via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
            via.SetNet(info)
            via.SetLocked(locked)
            board.Add(via)
        for one, two, layer, width, locked in tracks:
            seg = pcbnew.PCB_TRACK(board)
            seg.SetStart(pcbnew.VECTOR2I(*one))
            seg.SetEnd(pcbnew.VECTOR2I(*two))
            seg.SetLayer(layer)
            seg.SetWidth(width)
            seg.SetNet(info)
            seg.SetLocked(locked)
            board.Add(seg)
    pcbnew.SaveBoard(PCB, board)
    print('clean_copper: %d items -> %d on the signal nets' % (before, after))


if __name__ == '__main__':
    main()
