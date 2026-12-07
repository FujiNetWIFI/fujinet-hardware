#!/usr/bin/env python3
"""The card's slot bracket, into bracket/: a sheet-metal STEP, a DXF of its face, and a printable STL.

The bracket is PicoGUS 2.0's sheet-metal bracket (polpo/picogus hw-chipdown/bracket, CERN-OHL-P v2: thousands built,
it fits real PCs) with its own cutouts filled and this card's cut: the board's holes and outline are PicoGUS 2.0's
too (tools/board_geom.py), so the bracket meets the card the same way.  Frame (the STEP's): X along the bracket (the
card's height, y_card = 36.433 - X here), Y across it (the plate's outer face at Y = 0, 0.787 mm steel inward to
-0.787, the card's rear edge 2.6 mm further in), Z across its width (the card's component face at Z = 19.21, its
parts toward Z = 0).

Cut, from tools/placement.py (each opening centred on its part's axis, h mm above the component face):
  USB-C (HRO TYPE-C-31-M-12, axis h 1.63)       a notch 12.8 mm wide from 3.65 mm below the axis to the plate's edge:
                                                the receptacle's mouth sits ~2.6 mm inside the plate's outer face, so
                                                the plug's overmold (12.35 x 6.5 max, the USB-C spec) goes into it
  microSD (TF-015, axis h 0.93)                 a 12.6 x 2.8 mm slot (push the card in with a fingernail or a pen)
  status LED (SK6812SIDE-A, lens centre h 1.0)  a 3.0 mm hole
  RP-SMA jack (J_ANT, HJ-SMA858: axis h 6.6)   a 6.6 mm hole round its 5.35 mm shank; its 3.1 mm of thread stands
                                                outside the plate for the antenna (no nut: the jack is soldered)

Usage: <a Python with CadQuery> tools/make_bracket.py [picogus-bracket.step]
       (pip install cadquery; the PicoGUS STEP defaults to ~/Workspace/picogus/hw-chipdown/bracket/)
"""
import math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import placement as PL      # noqa: E402
import board_geom as HG     # noqa: E402
import cadquery as cq       # noqa: E402

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser(
    '~/Workspace/picogus/hw-chipdown/bracket/picogus 2.0 sheet metal bracket.step')
OUT = os.path.join(PRJ, 'bracket')
T = 0.787                    # the steel
Z_COMP = 19.21               # the card's component face (Z); its parts toward Z = 0
Z_EDGE = 20.8                # the plate's long edge on the card's side (the mounting tabs bend there)
SMA_AXIS = 6.6               # the RP-SMA jack's axis above the component face (its EasyEDA / vendor model)
USB_DROP = 3.65              # the USB-C notch's floor below the receptacle's axis (the overmold's 3.25 + 0.4)
X_OF = lambda y_card: 36.433 - y_card            # PicoGUS's shoulder is 0.69 mm higher in its own board frame
# PicoGUS's own cutouts (its face loops, measured from the STEP): filled before ours are cut
PICOGUS_HOLES = [(-83.06, -68.06, 11.20, 18.90), (-44.21, -37.72, 8.95, 15.45), (-27.31, -20.82, 8.95, 15.45),
                 (-109.39, -104.64, 10.07, 14.82)]


def openings():
    """(name, X centre, Z centre, width along X, height along Z, round?, open_to_edge?) from the placement."""
    usb_y = PL.place_of('J_USB')[1]
    sd_y = PL.place_of('J_SD')[1]
    led_y = PL.place_of('D_WS')[1]
    sma_y = PL.place_of('J_ANT')[1]
    return [('usb-c', X_OF(usb_y), Z_COMP - 1.63, 12.8, None, False, True),
            ('microsd', X_OF(sd_y), Z_COMP - 0.93, 12.6, 2.8, False, False),
            ('led', X_OF(led_y), Z_COMP - 1.0, 3.0, 3.0, True, False),
            ('rp-sma', X_OF(sma_y), Z_COMP - SMA_AXIS, 6.6, 6.6, True, False)]


def build(thick=T):
    body = cq.importers.importStep(SRC)
    for x0, x1, z0, z1 in PICOGUS_HOLES:                       # fill PicoGUS's cutouts
        plug = cq.Workplane('XY').box(x1 - x0 + 0.02, T, z1 - z0 + 0.02).translate(((x0 + x1) / 2, -T / 2, (z0 + z1) / 2))
        body = body.union(plug)
    if thick > T:                                              # the printed bracket: thicker, outward (+Y)
        face = max(body.faces().vals(), key=lambda f: f.Area())
        slab = cq.Workplane(cq.Plane(origin=(0, 0, 0), xDir=(1, 0, 0), normal=(0, 1, 0))).add(face).toPending() \
            .extrude(thick - T)
        body = body.union(slab)
    for name, xc, zc, w, h, rnd, to_edge in openings():
        depth = 40.0
        if rnd:
            cut = cq.Workplane('XZ').center(xc, zc).circle(w / 2).extrude(depth, both=True)
        else:
            z_top = Z_EDGE + 2.0 if to_edge else zc + h / 2
            z_bot = zc - (USB_DROP if to_edge else h / 2)
            hgt = z_top - z_bot
            cut = cq.Workplane('XZ').center(xc, (z_top + z_bot) / 2).rect(w, hgt).extrude(depth, both=True)
            if not to_edge:
                cut = cut.edges('|Y').fillet(min(w, hgt) / 2 - 0.01)
        # only through the plate (Y around the plate), never into the tabs or the top flange
        clip = cq.Workplane('XY').box(200, thick + 0.2, 60).translate((-60, -T / 2 + (thick - T) / 2, 10))
        body = body.cut(cut.intersect(clip))
    return body


def main():
    os.makedirs(OUT, exist_ok=True)
    steel = build()
    cq.exporters.export(steel, os.path.join(OUT, 'FujiNet-ISA-Bracket.step'))
    face = max(steel.faces().vals(), key=lambda f: f.Area())     # the plate's face, its cutouts in it
    cq.exporters.export(cq.Workplane('XZ').add(face), os.path.join(OUT, 'FujiNet-ISA-Bracket-face.dxf'))
    printed = build(thick=1.6)
    cq.exporters.export(printed, os.path.join(OUT, 'FujiNet-ISA-Bracket-printed.stl'), tolerance=0.02, angularTolerance=0.1)
    for name, xc, zc, w, h, rnd, to_edge in openings():
        print('%-8s X %.2f Z %.2f  (card y %.2f, %.2f above the component face)' % (name, xc, zc, 36.433 - xc, Z_COMP - zc))
    print('wrote bracket/FujiNet-ISA-Bracket.step, -face.dxf, -printed.stl')


if __name__ == '__main__':
    main()
