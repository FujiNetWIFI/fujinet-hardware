#!/usr/bin/env python3
"""Move reference designators that KiCad's DRC reports on copper or on other
silkscreen or clipped by the board edge (silk_over_copper / silk_overlap /
silk_edge_clearance) to the nearest free spot beside
their footprint.  Board text, outlines and other fields are never moved; a
reference with no free spot anywhere near its part is hidden (it stays on the
Fab layer) and listed.  Saves through pcbnew, so the file keeps KiCad's own
formatting; only the moved fields change.

Usage: python3 tools/fix_silk.py [board]
"""
import json, os, re, subprocess, sys, tempfile
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else \
    os.path.join(os.path.dirname(HERE), 'FujiNet-S100-Rev0.kicad_pcb')
KINDS = ('silk_over_copper', 'silk_overlap', 'silk_edge_clearance')   # (a module's own outline at the edge is left alone)
FROM_MM = pcbnew.FromMM
CLR = FROM_MM(0.15)          # kept from pads, other silk and text
EDGE_CLR = FROM_MM(0.4)      # kept from the board outline
GAPS = [0.15, 0.4, 0.8, 1.2]       # mm between the part and the text
SLIDES = [0, -0.4, 0.4, -0.8, 0.8]  # mm along the side


def items(seq):
    return [seq[idx] for idx in range(len(seq))]   # SWIG iterators break on Python 3.14


def drc():
    fname = os.path.join(tempfile.gettempdir(), 'fujinet-s100-rev0-silk-%d.json' % os.getpid())
    subprocess.run(['kicad-cli', 'pcb', 'drc', '--format', 'json', '-o', fname, PCB], capture_output=True)
    return [val for val in json.load(open(fname)).get('violations', []) if val['type'] in KINDS]


def offenders(violations, board):
    """Reference fields to move: the ref on copper; of two colliding refs, the smaller part's."""
    def ref_of(desc):
        found = re.match(r'Reference field of (\S+)', desc)
        return found and found.group(1)
    area = lambda right: board.FindFootprintByReference(right).GetBoundingBox(False).GetArea()
    out = set()
    for violation in violations:
        refs = [right for right in (ref_of(idx['description']) for idx in violation['items']) if right]
        if len(refs) == 2:
            out.add(min(refs, key=area))
        elif refs:
            out.add(refs[0])
    return sorted(out)


def box(item):
    second = item.GetBoundingBox()
    return (second.GetLeft(), second.GetTop(), second.GetRight(), second.GetBottom())


def obstacles(board, skip):
    """Bounding boxes of front pads (with their mask margin), front silk and visible silk text,
    except the reference field `skip`."""
    obs = []
    for item in items(board.Footprints()):
        for pnt in items(item.Pads()):
            if pnt.IsOnLayer(pcbnew.F_Cu) or pnt.IsOnLayer(pcbnew.F_Mask) or pnt.GetDrillSize().x:
                found = max(pnt.GetSolderMaskExpansion(pcbnew.F_Mask), 0) if pnt.IsOnLayer(pcbnew.F_Mask) else 0
                left, top, right, second = box(pnt)
                obs.append((left - found, top - found, right + found, second + found))
        for gitem in items(item.GraphicalItems()):
            if gitem.GetLayer() == pcbnew.F_SilkS and not (hasattr(gitem, 'IsVisible') and not gitem.IsVisible()):
                obs.append(box(gitem))
        for fobj in items(item.GetFields()):
            if fobj.GetLayer() == pcbnew.F_SilkS and fobj.IsVisible() and fobj.m_Uuid.AsString() != skip:
                obs.append(box(fobj))
    for dval in items(board.Drawings()):
        if dval.GetLayer() == pcbnew.F_SilkS:
            obs.append(box(dval))
    return obs


def hits(second, obs):
    left, top, right, bottom = second
    return any(left - CLR < obj[2] and obj[0] < right + CLR and top - CLR < obj[3] and obj[1] < bottom + CLR for obj in obs)


def inside(second, board):
    outline = pcbnew.SHAPE_POLY_SET()
    board.GetBoardPolygonOutlines(outline, True)
    left, top, right, bottom = second
    pts = [(left, top), (right, top), (left, bottom), (right, bottom), ((left + right) // 2, top),
           ((left + right) // 2, bottom)]
    if not all(outline.Contains(pcbnew.VECTOR2I(int(xpos), int(ypos))) for xpos, ypos in pts):
        return False
    for item in items(board.Drawings()):          # clear of the outline itself (silk_edge_clearance)
        if item.GetLayer() == pcbnew.Edge_Cuts:
            e_left, e_top, e_right, e_bottom = box(item)
            if left - EDGE_CLR < e_right and e_left < right + EDGE_CLR and top - EDGE_CLR < e_bottom and e_top < bottom + EDGE_CLR:
                return False
    return True


def body(footprint):
    """Pads plus front silk/courtyard outline, without text."""
    boxes = [box(item2) for item2 in items(footprint.Pads()) + [item for item in items(footprint.GraphicalItems())
                                                 if item.GetLayer() in (pcbnew.F_SilkS, pcbnew.F_CrtYd)]]
    if not boxes:
        return box(footprint)
    return (min(xpos[0] for xpos in boxes), min(xpos[1] for xpos in boxes), max(xpos[2] for xpos in boxes),
            max(xpos[3] for xpos in boxes))


def dist(xpos, ypos, b_x):
    """Distance from a point to a box (0 inside)."""
    delta_x = max(b_x[0] - xpos, 0, xpos - b_x[2])
    delta_y = max(b_x[1] - ypos, 0, ypos - b_x[3])
    return (delta_x * delta_x + delta_y * delta_y) ** 0.5


def place(board, footprint, obs, bodies):
    """Nearest free spot beside the part whose label reads as this part's: the text
    center must be closer to its own part than to any other."""
    ref = footprint.Reference()
    left, top, right, second = own = body(footprint)
    others = [val for key, val in bodies.items() if key != footprint.GetReference()]
    ctr_x, ctr_y = (left + right) // 2, (top + second) // 2
    best = None
    for ang in (0, 90):
        ref.SetTextAngleDegrees(ang)
        ref.SetPosition(pcbnew.VECTOR2I(ctr_x, ctr_y))
        t_left, t_top, t_right, t_bottom = box(ref)
        width, height = t_right - t_left, t_bottom - t_top
        for gap in GAPS:
            GRID = FROM_MM(gap)
            for slide in SLIDES:
                scale = FROM_MM(slide)
                for xpos, ypos in ((ctr_x + scale, top - GRID - height // 2),
                                   (ctr_x + scale, second + GRID + height // 2),
                                   (left - GRID - width // 2, ctr_y + scale), (right + GRID + width // 2,
                                                                               ctr_y + scale)):
                    cand = (xpos - width // 2, ypos - height // 2, xpos + width // 2, ypos + height // 2)
                    if hits(cand, obs) or not inside(cand, board):
                        continue
                    if min(dist(xpos, ypos, other) for other in others) <= dist(xpos, ypos, own):
                        continue      # would read as a neighbor's label
                    # nearest wins; a turned label costs a little, so upright is preferred
                    cost = ((xpos - ctr_x) ** 2 + (ypos - ctr_y) ** 2) ** 0.5 + (FROM_MM(0.3) if ang else 0)
                    if best is None or cost < best[0]:
                        best = (cost, ang, xpos, ypos)
            if best:
                break      # nearest gap that fits; don't drift further out
    if best:
        _unused, ang, xpos, ypos = best
        ref.SetTextAngleDegrees(ang)
        ref.SetPosition(pcbnew.VECTOR2I(int(xpos), int(ypos)))
        return True
    return False


def main():
    moved, hidden = [], []
    for _unused in range(3):
        val = drc()
        if not val:
            break
        board = pcbnew.LoadBoard(PCB)
        bodies = {item.GetReference(): body(item) for item in items(board.Footprints())
                  if item.GetLayer() == pcbnew.F_Cu and item.GetReference() != 'J1'}
        for right in offenders(val, board):
            footprint = board.FindFootprintByReference(right)
            ref = footprint.Reference()
            old = (pcbnew.VECTOR2I(ref.GetPosition()), ref.GetTextAngleDegrees())
            if place(board, footprint, obstacles(board, ref.m_Uuid.AsString()), bodies):
                moved.append(right)
            else:
                ref.SetPosition(old[0]); ref.SetTextAngleDegrees(old[1])
                ref.SetVisible(False)
                hidden.append(right)
        board.Save(PCB)
    left = drc()
    print('fix_silk: moved %d refs (%s); hidden %d (%s); %d silk warnings left'
          % (len(set(moved)), ' '.join(sorted(set(moved))), len(hidden), ' '.join(hidden), len(left)))


if __name__ == '__main__':
    main()
