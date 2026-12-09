#!/usr/bin/env python3
"""Copy a routed board's copper into the freshly placed one, for every net the change left alone
(FujiNet-TRS80M1 / C1P Rev0's tool).

This copies the old board's tracks and vias, locked:
  * every net whose pads are unchanged (same references, pad numbers and positions);
  * every net that only gained pads, so the router adds just the new branch;
  * with SPLIT set, one old net's copper cut at a part's courtyard, each piece to the new net of the pad it
    still reaches (the C1P's 2026-12-03 data-buffer OE fix used it; None here).
Copied copper that would touch a new or moved pad of another net (a part placed over an old run) is left out,
and what remains of that net is pruned back to its pads; the router redraws it round the pad.
Plane nets (GND, +5V, +3V3, +3V3_RP and the core rails) are left to the plane fan-out gen_pcb.py makes.

Usage (after gen_pcb.py, before route_board.sh):
    git show <commit>:IBM-PC/FujiNet-PCjr-Rev0/FujiNet-PCjr-Rev0.kicad_pcb > old.kicad_pcb
    python3 tools/reuse_copper.py old.kicad_pcb [board.kicad_pcb]
"""
import os, sys
import pcbnew

PCB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'FujiNet-PCjr-Rev0.kicad_pcb')

PLANE_NETS = {'GND', '+5V', '+3V3', '+3V3_RP', '+1V1', 'DVDD', 'PGND'}
# (old net, the part whose courtyard keeps its F.Cu, {new net: a pad its piece must reach}), or None
SPLIT = None


def pads(board):
    out = {}
    for pad in board.GetPads():
        net = pad.GetNetname()
        if net:
            pos = pad.GetPosition()
            out.setdefault(net, set()).add((pad.GetParentFootprint().GetReference(), pad.GetNumber(), pos.x, pos.y))
    return out


def is_via(item):
    return item.GetClass() == 'PCB_VIA'


def ends(item):
    return [item.GetPosition()] if is_via(item) else [item.GetStart(), item.GetEnd()]


def split_pieces(old, tracks, net, keep_ref):
    """The old net's copper without its F.Cu outside keep_ref's courtyard, as connected pieces:
    [(list of items, set of (ref, pad) they touch)]."""
    box = old.FindFootprintByReference(keep_ref).GetCourtyard(pcbnew.F_CrtYd).BBox()
    items = []
    for item in tracks:
        if item.GetNetname() != net:
            continue
        if item.GetClass() == 'PCB_TRACK' and item.GetLayer() == pcbnew.F_Cu and not (
                box.Contains(item.GetStart()) and box.Contains(item.GetEnd())):
            continue
        items.append(item)
    pad_list = [pad for pad in old.GetPads() if pad.GetNetname() == net]
    # union-find over items joined end to item: on the same layer, or through a via
    parent = list(range(len(items)))

    def find(idx):
        while parent[idx] != idx:
            parent[idx] = parent[parent[idx]]
            idx = parent[idx]
        return idx
    for first in range(len(items)):
        for second in range(first + 1, len(items)):
            one, two = items[first], items[second]
            if not (is_via(one) or is_via(two) or one.GetLayer() == two.GetLayer()):
                continue
            if any(two.HitTest(end, 1000) for end in ends(one)) or any(one.HitTest(end, 1000) for end in ends(two)):
                parent[find(first)] = find(second)
    pieces = {}
    for idx in range(len(items)):
        pieces.setdefault(find(idx), [set(), set()])[0].add(idx)
    for members, reach in pieces.values():
        for idx in members:
            for pad in pad_list:
                if pad.IsOnLayer(items[idx].GetLayer()) or is_via(items[idx]):
                    if any(pad.HitTest(end) for end in ends(items[idx])):
                        reach.add((pad.GetParentFootprint().GetReference(), pad.GetNumber()))
    return [([items[idx] for idx in members], reach) for members, reach in pieces.values()]


def prune(items, pad_list):
    """Drop track ends that touch nothing (no pad, via or other track) until none are left: what is left
    of a cut run hangs off its pad or via."""
    items = list(items)
    while True:
        def attached(track, point):
            if any(pad.HitTest(point) and pad.IsOnLayer(track.GetLayer()) for pad in pad_list):
                return True
            for other in items:
                if other is track:
                    continue
                if is_via(other):
                    if other.HitTest(point, 1000):
                        return True
                elif other.GetLayer() == track.GetLayer() and other.HitTest(point, 1000):
                    return True
            return False
        drop = [track for track in items if not is_via(track) and
                not (attached(track, track.GetStart()) and attached(track, track.GetEnd()))]
        drop += [via for via in items if is_via(via) and
                 sum(1 for other in items if other is not via and not is_via(other) and
                     (via.HitTest(other.GetStart(), 1000) or via.HitTest(other.GetEnd(), 1000))) < 2 and
                 not any(pad.HitTest(via.GetPosition()) for pad in pad_list)]
        if not drop:
            return items
        items = [item for item in items if item not in drop]


def clone(item, board):
    """A copy of a track or via for board, built from its geometry (BOARD_ITEM.Duplicate() came back
    uncastable here once the run had walked both boards)."""
    if is_via(item):
        copy = pcbnew.PCB_VIA(board)
        copy.SetViaType(item.GetViaType())
        copy.SetPosition(item.GetPosition())
        copy.SetWidth(pcbnew.F_Cu, item.GetWidth(pcbnew.F_Cu))     # KiCad 10: (layer, width); one padstack
        copy.SetDrill(item.GetDrillValue())
        copy.SetLayerPair(item.TopLayer(), item.BottomLayer())
    else:
        copy = pcbnew.PCB_TRACK(board)
        copy.SetStart(item.GetStart())
        copy.SetEnd(item.GetEnd())
        copy.SetWidth(item.GetWidth())
        copy.SetLayer(item.GetLayer())
    return copy


CLEAR = 0.15e6       # nm: what a generated item must keep from copied copper of another net


def seg_dist(point, start, end):
    """Distance from point to the segment start-end (nm)."""
    delta_x, delta_y = end.x - start.x, end.y - start.y
    length2 = delta_x * delta_x + delta_y * delta_y
    frac = 0 if length2 == 0 else max(0.0, min(1.0, ((point.x - start.x) * delta_x + (point.y - start.y) * delta_y) / length2))
    return ((start.x + frac * delta_x - point.x) ** 2 + (start.y + frac * delta_y - point.y) ** 2) ** 0.5


def clashes(made, kept):
    """A generated item too close to a copied item (different nets)."""
    if is_via(made) and is_via(kept):
        gap = ((made.GetPosition().x - kept.GetPosition().x) ** 2 + (made.GetPosition().y - kept.GetPosition().y) ** 2) ** 0.5
        return gap < (made.GetWidth(pcbnew.F_Cu) + kept.GetWidth(pcbnew.F_Cu)) / 2 + CLEAR
    if is_via(made) or is_via(kept):
        via, track = (made, kept) if is_via(made) else (kept, made)
        return (seg_dist(via.GetPosition(), track.GetStart(), track.GetEnd()) <
                via.GetWidth(pcbnew.F_Cu) / 2 + track.GetWidth() / 2 + CLEAR)
    if made.GetLayer() != kept.GetLayer():
        return False
    gap = min(seg_dist(made.GetStart(), kept.GetStart(), kept.GetEnd()),
              seg_dist(made.GetEnd(), kept.GetStart(), kept.GetEnd()),
              seg_dist(kept.GetStart(), made.GetStart(), made.GetEnd()),
              seg_dist(kept.GetEnd(), made.GetStart(), made.GetEnd()))
    return gap < (made.GetWidth() + kept.GetWidth()) / 2 + CLEAR


def geometry(item):
    """An item's net and place, to recognise the same via or track on two boards."""
    if is_via(item):
        return item.GetNetname(), 'via', item.GetPosition().x, item.GetPosition().y
    return (item.GetNetname(), item.GetLayer()) + tuple(sorted([(item.GetStart().x, item.GetStart().y),
                                                               (item.GetEnd().x, item.GetEnd().y)]))


def drop_clashing(board, generated, copies, old_items):
    """gen_pcb.py's fan-out planned round its own copper only: a via or stub of it that lands on copied
    copper of another net goes, with the stub or via it hangs on; the finisher reconnects that pad.  One the
    old board has in the same place stays: it already fitted there."""
    before = set(geometry(item) for item in old_items)
    hit = [made for made in generated if geometry(made) not in before and
           any(made.GetNetname() != kept.GetNetname() and clashes(made, kept) for kept in copies)]
    drop = set(id(made) for made in hit)
    for made in hit:                    # the item's partner: the via a stub ends on, the stubs on a via
        for other in generated:
            if other.GetNetname() == made.GetNetname() and id(other) not in drop and is_via(other) != is_via(made):
                via, track = (made, other) if is_via(made) else (other, made)
                if track.GetStart() == via.GetPosition() or track.GetEnd() == via.GetPosition():
                    drop.add(id(other))
    gone = [item for item in generated if id(item) in drop]
    for item in gone:
        board.Remove(item)
    where = lambda item: item.GetPosition() if is_via(item) else item.GetStart()
    return ['%s %s (%.2f, %.2f)' % (item.GetClass()[4:].lower(), item.GetNetname(), where(item).x / 1e6,
                                     where(item).y / 1e6) for item in gone]


CLASH_CLEAR = int(0.12e6)     # nm: the board's clearance rule


def fresh_pads(old_board, new_board):
    """The new board's pads that are not where they were on the old one (by reference, number and position)."""
    seen = set((pad.GetParentFootprint().GetReference(), pad.GetNumber(), pad.GetPosition().x, pad.GetPosition().y)
               for pad in old_board.GetPads())
    return [pad for pad in new_board.GetPads()
            if (pad.GetParentFootprint().GetReference(), pad.GetNumber(), pad.GetPosition().x,
                pad.GetPosition().y) not in seen]


def on_new_pads(new_board, fresh, copy):
    """Drop, from each net's items to copy, those that touch a fresh pad of another net, then prune what is left
    of that net."""
    report = []
    for net, items in copy.items():
        hit = []
        for item in items:
            layers = [pcbnew.F_Cu, pcbnew.B_Cu] if is_via(item) else [item.GetLayer()]
            box = item.GetBoundingBox()
            box.Inflate(CLASH_CLEAR)
            for pad in fresh:
                if pad.GetNetname() == net or not pad.GetBoundingBox().Intersects(box):
                    continue
                if any(pad.IsOnLayer(layer) and item.GetEffectiveShape(layer).Collide(
                        pad.GetEffectiveShape(layer), CLASH_CLEAR) for layer in layers):
                    hit.append(item)
                    report.append('%s on %s %s' % (net.rsplit('/', 1)[-1], pad.GetParentFootprint().GetReference(),
                                                   pad.GetNumber()))
                    break
        if hit:
            left = [item for item in items if item not in hit]
            copy[net] = prune(left, [pad for pad in new_board.GetPads() if pad.GetNetname() == net])
    return sorted(set(report))


def main():
    old_path = sys.argv[1]
    new_path = sys.argv[2] if len(sys.argv) > 2 else PCB
    old, new = pcbnew.LoadBoard(old_path), pcbnew.LoadBoard(new_path)
    # one list of the old board's tracks, held for the whole run: proxies from a second GetTracks() walk
    # that are dropped take their items with them (a later Duplicate() then fails)
    old_tracks = list(old.GetTracks())
    new_tracks = list(new.GetTracks())      # gen_pcb.py's copper, walked once (see old_tracks)
    old_pads, new_pads = pads(old), pads(new)
    short = lambda net: net.rsplit('/', 1)[-1]
    keep = lambda net: short(net) not in PLANE_NETS and not net.startswith('unconnected')
    same = sorted(net for net in new_pads if keep(net) and net in old_pads and old_pads[net] == new_pads[net])
    grown = sorted(net for net in new_pads if keep(net) and net in old_pads and old_pads[net] < new_pads[net])
    net_info = new.GetNetInfo()
    copy = {net: [] for net in same + grown}
    for item in old_tracks:
        if item.GetNetname() in copy:
            copy[item.GetNetname()].append(item)
    # SPLIT's net, cut at its part's courtyard: each piece goes to the net of the pad it reaches
    old_net, keep_ref, wanted = SPLIT or ('', None, {})
    assert not SPLIT or old_net not in same + grown, old_net
    split_report = []
    for piece, reach in (split_pieces(old, old_tracks, old_net, keep_ref) if SPLIT else []):
        target = [net for net, pad in wanted.items() if pad in reach]
        if len(target) != 1:
            split_report.append('dropped %d items (reach %s)' % (len(piece), sorted(reach)))
            continue
        kept = prune(piece, [pad for pad in new.GetPads() if pad.GetNetname() == target[0]])
        copy.setdefault(target[0], []).extend(kept)
        split_report.append('%d items -> %s (reach %s)' % (len(kept), short(target[0]), sorted(reach)))
    fresh = fresh_pads(old, new)
    clashed = on_new_pads(new, fresh, copy)
    print('reuse_copper: copper on a new pad of another net, left out: %s' % ('; '.join(clashed) or 'none'))
    # what gen_pcb.py already drew on those nets (the USB macro's stubs, the regulator graft's VREG_AVDD)
    # gives way: the old board holds it too, as routing and tidying left it.  The plane fan-out of a fresh pad
    # (a stub from it and the via at the stub's far end) stays: the old board has none
    on_fresh = lambda item, point: any(pad.GetNetname() == item.GetNetname() and pad.HitTest(point) for pad in fresh)
    stubs = [item for item in new_tracks if item.GetNetname() in copy and not is_via(item)
             and (on_fresh(item, item.GetStart()) or on_fresh(item, item.GetEnd()))]
    ends = set((item.GetNetname(), point.x, point.y) for item in stubs for point in (item.GetStart(), item.GetEnd()))
    generated = []
    for item in new_tracks:
        if item.GetNetname() in copy and not (item in stubs or (is_via(item) and (
                item.GetNetname(), item.GetPosition().x, item.GetPosition().y) in ends)):
            new.Remove(item)
        else:
            generated.append(item)
    copies = []
    for net, items in copy.items():
        for item in items:
            made = clone(item, new)
            made.SetNet(net_info.GetNetItem(net))
            made.SetLocked(True)
            new.Add(made)
            copies.append(made)
    dropped = drop_clashing(new, generated, copies, old_tracks)
    pcbnew.SaveBoard(new_path, new)
    print('reuse_copper: generated items on copied copper, dropped: %s' % ('; '.join(dropped) or 'none'))
    left = sorted(short(net) for net in new_pads
                  if net not in same and short(net) not in PLANE_NETS and not net.startswith('unconnected'))
    print('reuse_copper: %d items of %d nets copied, locked (%d unchanged, grown: %s)%s'
          % (len(copies), len(copy), len(same), ', '.join(short(net) for net in grown),
             '; split %s: %s' % (short(old_net), '; '.join(split_report)) if SPLIT else ''))
    print('reuse_copper: %d nets left to route: %s' % (len(left), ', '.join(left)))


if __name__ == '__main__':
    main()
