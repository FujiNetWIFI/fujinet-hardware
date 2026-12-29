#!/usr/bin/env python3
"""Copy Rev0's routed copper into the freshly placed Rev1 board.

Rev0's blocks moved rigidly (placement.py).  A net whose pads all moved the same way keeps its Rev0 tracks and
vias, moved with them and locked, unless they now run into something: another net's pad, a mounting hole, the new
outline.  Of a net that spans two blocks, or is blocked somewhere, every piece that still fits is copied unlocked
(the RP2354B's escapes locked) and the router closes the gaps.  Plane nets are left to gen_pcb.py's fan-out.

Usage (after gen_pcb.py, before route_board.sh):
    python3 tools/reuse_copper.py ../FujiNet-C1P-Rev0/FujiNet-C1P-Rev0.kicad_pcb [board.kicad_pcb]
"""
import os, sys
import pcbnew
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_pcb as G
import placement as PL

PCB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'FujiNet-C1P-Rev1.kicad_pcb')

PLANE_NETS = {'GND', '+5V', '+3V3', '+3V3_RP', '+1V1', 'PGND'}      # DVDD is copied: its far capacitor C22 hangs on tracks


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


def drop_clashing(board, generated, copies):
    """gen_pcb.py's fan-out planned round its own copper only: a via or stub of it that lands on copied
    copper of another net goes, with the stub or via it hangs on; the finisher reconnects that pad."""
    hit = [made for made in generated
           if any(made.GetNetname() != kept.GetNetname() and clashes(made, kept) for kept in copies)]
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


def turned_usb(point):
    return pcbnew.VECTOR2I(MM(265) - point.x, MM(179.4) - point.y)


def shifted(delta_x, delta_y):
    return lambda point: pcbnew.VECTOR2I(point.x + MM(delta_x), point.y + MM(delta_y))


# how Rev0's blocks moved (placement.py); a net is copied when ONE of these carries all its pads over
MM = pcbnew.FromMM
MOVES = [('in place', shifted(0, 0)), ('USB-C block', turned_usb), ('buck', shifted(3, 61)), ('LDO', shifted(0, 0.8)),
         ('A8-A15 buffer', shifted(0, -3)), ('microSD', shifted(0.8, 23.4))]


def blocked(copy, new, name):
    """Copied copper that lands on something of Rev1's: another net's pad, a hole's keep-out, the outline."""
    ends_ = ends(copy)
    half = (copy.GetWidth(pcbnew.F_Cu) if is_via(copy) else copy.GetWidth()) / 2
    low_x, high_x, low_y, high_y = MM(PL.X0), MM(PL.X1), MM(PL.Y0), MM(PL.Y1)
    for end in ends_:
        if min(end.x - low_x, high_x - end.x, end.y - low_y, high_y - end.y) < half + MM(0.3):
            return 'the outline'
    span = lambda point: seg_dist(point, ends_[0], ends_[-1])
    for hole_x, hole_y, dia in PL.HOLES:
        if span(pcbnew.VECTOR2I(MM(hole_x), MM(hole_y))) < half + MM(G.hole_cu(dia)):
            return 'a mounting hole'
    shape = copy.GetEffectiveShape()
    for pad in new:
        if pad.GetNetname() == name:
            continue
        sides = [layer for layer in (pcbnew.F_Cu, pcbnew.B_Cu) if pad.IsOnLayer(layer) and (is_via(copy) or copy.GetLayer() == layer)]
        for layer in sides:
            if pad.GetEffectiveShape(layer).Collide(shape, MM(0.119)):
                return '%s.%s' % (pad.GetParentFootprint().GetReference(), pad.GetNumber())
    return None


ESCAPE = 9.0         # mm either side of the RP2354B's centre: its escapes there are copied locked


def pieces(net, old_tracks, old_at, new_at, new, all_pads, copies):
    """What still fits of a net that could not be copied whole, each piece moved with the part it is nearest to.
    Unlocked, for the router to complete, but for the RP2354B's escapes."""
    carried = []                        # (old pad position, how its part moved)
    for ref, num, at_x, at_y in old_at:
        for _, move in MOVES:
            to = move(pcbnew.VECTOR2I(at_x, at_y))
            if any(two[:2] == (ref, num) and abs(two[2] - to.x) < 2000 and abs(two[3] - to.y) < 2000 for two in new_at):
                carried.append((pcbnew.VECTOR2I(at_x, at_y), move))
                break
    centre = new.FindFootprintByReference('U1').GetPosition()
    out = []
    for item in old_tracks:
        if item.GetNetname() != net or not carried:
            continue
        span = ends(item)
        _, move = min(carried, key=lambda one: seg_dist(one[0], span[0], span[-1]))
        copy = clone(item, new)
        if is_via(copy):
            copy.SetPosition(move(item.GetPosition()))
        else:
            copy.SetStart(move(item.GetStart()))
            copy.SetEnd(move(item.GetEnd()))
        if blocked(copy, all_pads, net):
            continue
        layers = [layer for layer in (pcbnew.F_Cu, pcbnew.B_Cu) if is_via(copy) or copy.GetLayer() == layer]
        if any(other.GetNetname() != net and (is_via(other) or other.GetLayer() == layer)
               and copy.GetEffectiveShape(layer).Collide(other.GetEffectiveShape(layer), int(CLEAR) - 1000)
               for other in copies for layer in layers):
            continue
        copy.SetLocked(all(max(abs(end.x - centre.x), abs(end.y - centre.y)) < MM(ESCAPE) for end in ends(copy)))
        out.append(copy)
    return out


def main():
    old_path = sys.argv[1]
    new_path = sys.argv[2] if len(sys.argv) > 2 else PCB
    old, new = pcbnew.LoadBoard(old_path), pcbnew.LoadBoard(new_path)
    # one list of each board's tracks, held for the whole run: proxies from a second GetTracks() walk
    # that are dropped take their items with them
    old_tracks, new_tracks = list(old.GetTracks()), list(new.GetTracks())
    old_pads, new_pads = pads(old), pads(new)
    all_pads = list(new.GetPads())
    short = lambda net: net.rsplit('/', 1)[-1]
    keep = lambda net: short(net) not in PLANE_NETS and not net.startswith('unconnected')
    net_info = new.GetNetInfo()
    copies, taken, report, refused = [], set(), {}, []
    for net in sorted(name for name in new_pads if keep(name) and name in old_pads):
        for label, move in MOVES:
            moved = {(ref, num, move(pcbnew.VECTOR2I(at_x, at_y)).x, move(pcbnew.VECTOR2I(at_x, at_y)).y)
                     for ref, num, at_x, at_y in old_pads[net]}
            if not all(any(one[:2] == two[:2] and abs(one[2] - two[2]) < 2000 and abs(one[3] - two[3]) < 2000
                           for two in new_pads[net]) for one in moved) or len(moved) != len(new_pads[net]):
                continue
            made = []
            for item in old_tracks:
                if item.GetNetname() != net:
                    continue
                copy = clone(item, new)
                if is_via(copy):
                    copy.SetPosition(move(item.GetPosition()))
                else:
                    copy.SetStart(move(item.GetStart()))
                    copy.SetEnd(move(item.GetEnd()))
                made.append(copy)
            why = next(filter(None, (blocked(copy, all_pads, net) for copy in made)), None)
            if why is None:
                why = next(('copied %s' % other.GetNetname() for copy in made for other in copies
                            if clashes(copy, other)), None)
            if why:
                refused.append('%s (%s)' % (short(net), why))
                break
            for copy in made:
                copy.SetNet(net_info.GetNetItem(net))
                copy.SetLocked(True)
            copies += made
            taken.add(net)
            report[label] = report.get(label, 0) + 1
            break
    parts = []
    for net in sorted(name for name in new_pads if keep(name) and name in old_pads and name not in taken):
        made = pieces(net, old_tracks, old_pads[net], new_pads[net], new, all_pads, copies)
        for copy in made:
            copy.SetNet(net_info.GetNetItem(net))
        if made:
            parts.append(net)
            copies += made
    taken.update(parts)
    # what gen_pcb.py already drew on those nets gives way: the old board holds it too
    generated = []
    for item in new_tracks:
        if item.GetNetname() in taken:
            new.Remove(item)
        else:
            generated.append(item)
    for copy in copies:
        new.Add(copy)
    dropped = drop_clashing(new, generated, copies)
    pcbnew.SaveBoard(new_path, new)
    print('reuse_copper: generated items on copied copper, dropped: %s' % ('; '.join(dropped) or 'none'))
    print('reuse_copper: %d items copied; %d nets whole, locked (%s)'
          % (len(copies), len(taken) - len(parts), ', '.join('%s %d' % pair for pair in report.items())))
    print('reuse_copper: in pieces: %s' % ', '.join(short(net) for net in parts))
    print('reuse_copper: in the way of something, left to the router: %s' % ('; '.join(refused) or 'none'))
    left = sorted(short(net) for net in new_pads if keep(net) and (net not in taken or net in parts))
    print('reuse_copper: %d nets left to route: %s' % (len(left), ', '.join(left)))


if __name__ == '__main__':
    main()
