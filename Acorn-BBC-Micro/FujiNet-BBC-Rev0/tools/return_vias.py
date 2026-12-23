#!/usr/bin/env python3
"""GND vias for return current (kicad-happy EMC RP-001: a ground via within 1.0 mm of each signal via; ES-002:
two ground vias at the ESD array).  For every via of the nets below, try spots on rings 0.85-1.0 mm from it and take
the first that clears every other net's copper on every layer (pad / track / via HitTest at the via radius + 0.2 mm),
every other via's hole (0.25 mm hole-to-hole), every rule area and the board edge (0.3 mm).  The USB ESD array's GND
pin gets a second via 1.0-1.8 mm away, joined on F.Cu.  Zones are refilled; route_board.sh's DRC gate follows.

    python3 tools/return_vias.py [board.kicad_pcb]
"""
import math
import os
import sys

import pcbnew

NETS = ('/USB_DM', '/USB_DP', '/bbc-bus/BBC_E', '/RP_E_N')
VIA_D, VIA_HOLE = 0.6, 0.3
CLEAR = 0.2               # the largest netclass clearance (PWR)
HOLE_GAP = 0.25           # min_hole_to_hole
EDGE = 0.3                # min_copper_edge_clearance
RINGS = (0.85, 0.9, 0.95, 1.0)


def mm(val):
    return pcbnew.FromMM(val)


def main():
    fname = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), '..', 'FujiNet-BBC-Rev0.kicad_pcb')
    board = pcbnew.LoadBoard(fname)
    gnd = board.FindNet('GND')
    copper = [layer for layer in board.GetEnabledLayers().CuStack()]
    pads = [pnt for footprint in board.GetFootprints() for pnt in footprint.Pads()]
    tracks = list(board.GetTracks())
    areas = [zone for zone in board.Zones() if zone.GetIsRuleArea()]
    edge = board.GetBoardEdgesBoundingBox()
    outline = pcbnew.SHAPE_POLY_SET()
    board.GetBoardPolygonOutlines(outline, False)
    added = []

    def free(cval):
        if not outline.Contains(cval):
            return False
        for idx in range(outline.OutlineCount()):
            outline2 = outline.COutline(idx)
            for kdx in range(outline2.SegmentCount()):
                sval = outline2.CSegment(kdx)
                if sval.Distance(cval) < mm(EDGE + VIA_D / 2):
                    return False
        for area in areas:
            if (area.GetDoNotAllowVias() or area.GetDoNotAllowTracks()) and area.Outline().Contains(cval):
                return False
        rval = mm(VIA_D / 2 + CLEAR)
        for pad in pads:
            if pad.GetNetCode() == gnd.GetNetCode() and pad.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH:
                continue
            if any(pad.IsOnLayer(layer) for layer in copper) and pad.HitTest(cval, rval):
                return False
            if pad.HasHole() and (pad.GetPosition() - cval).EuclideanNorm() < mm(VIA_HOLE / 2 + HOLE_GAP) + pad.GetDrillSize().x / 2:
                return False
        for tval in tracks + added:
            if tval.GetClass() == 'PCB_VIA':
                dval = (tval.GetPosition() - cval).EuclideanNorm()
                if dval < mm(VIA_HOLE + HOLE_GAP) or (tval.GetNetCode() == gnd.GetNetCode() and dval < mm(0.8)):
                    return False
                if tval.GetNetCode() != gnd.GetNetCode() and dval < mm(VIA_D + CLEAR):
                    return False
            elif tval.GetNetCode() != gnd.GetNetCode() and tval.HitTest(cval, rval):
                return False
        return True

    for net in NETS:
        num = board.FindNet(net)
        if num is None:
            print('no net', net)
            continue
        vias = [track for track in tracks if track.GetClass() == 'PCB_VIA' and track.GetNetCode() == num.GetNetCode()]
        for via in vias:
            pos = via.GetPosition()
            near = [tval for tval in tracks + added if tval.GetClass() == 'PCB_VIA' and tval.GetNetCode() == gnd.GetNetCode()
                    and (tval.GetPosition() - pos).EuclideanNorm() <= mm(1.0)]
            if near:
                continue
            spot = None
            for ring in RINGS:
                for kdx in range(48):
                    first = 2 * math.pi * kdx / 48
                    cval = pcbnew.VECTOR2I(pos.x + mm(ring * math.cos(first)), pos.y + mm(ring * math.sin(first)))
                    if free(cval):
                        spot = cval
                        break
                if spot:
                    break
            where = '(%.2f, %.2f)' % (pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y))
            if spot is None:
                print('%-16s via %s: no room within 1.0 mm' % (net, where))
                continue
            gitem = pcbnew.PCB_VIA(board)
            gitem.SetPosition(spot)
            gitem.SetWidth(mm(VIA_D))
            gitem.SetDrill(mm(VIA_HOLE))
            gitem.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
            gitem.SetNet(gnd)
            board.Add(gitem)
            added.append(gitem)
            print('%-16s via %s: GND via at (%.2f, %.2f)' % (net, where, pcbnew.ToMM(spot.x), pcbnew.ToMM(spot.y)))
    # the USB ESD array's GND pin: a second via beside the pin, joined to it on F.Cu (kicad-happy ES-002: two vias
    # halve the strike's path inductance)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import design as design
    esd = board.FindFootprintByReference(design.KEY['U_ESD'])
    for pad in [other for other in esd.Pads() if other.GetNetCode() == gnd.GetNetCode()]:
        pos = pad.GetPosition()
        have = [tval for tval in tracks + added if tval.GetClass() == 'PCB_VIA' and tval.GetNetCode() == gnd.GetNetCode()
                and (tval.GetPosition() - pos).EuclideanNorm() <= mm(2.0)]
        if len(have) >= 2:
            continue
        spot = None
        for ring in (1.0, 1.2, 1.4, 1.6, 1.8):
            for kdx in range(48):
                first = 2 * math.pi * kdx / 48
                cval = pcbnew.VECTOR2I(pos.x + mm(ring * math.cos(first)), pos.y + mm(ring * math.sin(first)))
                if not free(cval):
                    continue
                good = True                       # the F.Cu link pad -> via, 0.3 mm wide
                for idx in range(1, 20):
                    other = pcbnew.VECTOR2I(pos.x + (cval.x - pos.x) * idx // 20, pos.y + (cval.y - pos.y) * idx // 20)
                    for track in tracks:
                        if track.GetClass() != 'PCB_VIA' and track.GetLayer() == pcbnew.F_Cu and track.GetNetCode() != gnd.GetNetCode() \
                                and track.HitTest(other, mm(0.15 + CLEAR)):
                            good = False
                    for obj in esd.Pads():
                        if obj.GetNetCode() != gnd.GetNetCode() and obj.HitTest(other, mm(0.15 + CLEAR)):
                            good = False
                if good:
                    spot = cval
                    break
            if spot:
                break
        if spot is None:
            print('%s.%s: no room for a second GND via' % (esd.GetReference(), pad.GetNumber()))
            continue
        gitem = pcbnew.PCB_VIA(board)
        gitem.SetPosition(spot); gitem.SetWidth(mm(VIA_D)); gitem.SetDrill(mm(VIA_HOLE))
        gitem.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); gitem.SetNet(gnd)
        board.Add(gitem); added.append(gitem)
        track = pcbnew.PCB_TRACK(board)
        track.SetStart(pos); track.SetEnd(spot); track.SetWidth(mm(0.3)); track.SetLayer(pcbnew.F_Cu); track.SetNet(gnd)
        board.Add(track)
        print('%s.%s: second GND via at (%.2f, %.2f)' % (esd.GetReference(), pad.GetNumber(), pcbnew.ToMM(spot.x), pcbnew.ToMM(spot.y)))
    if added:
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        board.Save(fname)
    print('return_vias: %d GND vias added' % len(added))


if __name__ == '__main__':
    main()
