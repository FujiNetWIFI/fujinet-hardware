#!/usr/bin/env python3
"""One-time: graft the RP2350 core-regulator corner from Raspberry Pi's "RP2350A minimal" reference
layout (RPI-RP2350A-MINIMAL_R4-S1, MIT license: tools/RPI-MINIMAL-LICENSE.txt,
https://datasheets.raspberrypi.com/rp2350/Minimal-KiCAD.zip) onto the RP2354B's QFN-80.

Raspberry Pi publishes the minimal design for the QFN-60 only.  The five regulator pins (VREG_AVDD,
PGND, LX, VREG_VIN, FB), USB_DM / DP, USB_OTP_VDD and QSPI_IOVDD sit in the same order at the same
0.4 mm pitch on both packages, starting at the same corner of the same side: QFN-60 pins 46-54 at
x 2.8 .. -0.4 on its north row (y -3.45), QFN-80 pins 61-69 at x 3.8 .. 0.6 on its north row (y
-4.95).  So the reference's parts and copper in front of those pins move by (+1.0, -1.5) and land on
the QFN-80 exactly as they sat on the QFN-60.  Only that corner is taken: the reference's
inductor, its two 4.7 uF (VREG_VIN, DVDD out), the VREG_AVDD RC, the USB 27R and the 100 nF on
USB_OTP_VDD / QSPI_IOVDD, with the small copper pours and traces between them and the pins.
Dropped: its QSPI flash lines (the RP2354B has its flash inside), the 0.8 mm USB lines toward its
connector, the copper on the corner pins of the next side (QFN-60 44 / 45: the QFN-80's corner is
0.5 mm further out), the under-package +3V3 / +1V1 rings, bar and B.Cu link (gen_pcb.rp_support
draws this board's, sized for the QFN-80).

Writes tools/rpi_core_graft.sexpr: parts (by this board's design.py key) and copper in the QFN-80's
rotation-0 frame, relative to its center; gen_pcb.graft_parts / graft_copper turn it with the RP.
The RPI_* footprints in FujiNet-ISA.pretty are the reference's (via Fujiversal-Atari2600 Rev1,
whose tools/rpi_graft.py wrote them from the same file).

Usage: rpi_graft.py <RPI-RP2350A-MINIMAL_R4-S1.kicad_pcb>
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexpr import parse, dump, find, findall, Q

HERE = os.path.dirname(os.path.abspath(__file__))
SHIFT_X, SHIFT_Y = 1.0, -1.5                        # QFN-60 pin 46 (2.8, -3.45) -> QFN-80 pin 61 (3.8, -4.95)
# reference designator -> (this board's key, footprint)
PARTS = {'L1': ('L_RP', 'RPI_L_AOTA-B201610S3R3'), 'C6': ('C_VREGIN', 'RPI_C0402_wide'),
         'C7': ('C_DVBULK', 'RPI_C0402_wide'), 'C9': ('C_AVDD', 'RPI_C0402'), 'R3': ('R_AVDD', 'RPI_R0402'),
         'R7': ('R_USBP', 'RPI_R0402'), 'R8': ('R_USBM', 'RPI_R0402'), 'C12': ('C_OTP', 'RPI_C0402')}
# the reference's net names -> this board's (design.py)
NETS = {'+1V1': 'DVDD', '/VREG_LX': 'RP_LX', '/VREG_AVDD': 'VREG_AVDD', '+3V3': '+3V3', 'GND': 'GND',
        'Net-(U1-USB_DP)': 'RP_USB_DP', 'Net-(U1-USB_DM)': 'RP_USB_DM', '/USB_D+': 'USB_DP', '/USB_D-': 'USB_DM'}
# the corner, in the reference's U1-relative frame: x -2.6 .. 4.7, y -9.0 .. -3.0 (the pads' outer half on)
BOX = (-2.6, -9.0, 4.7, -3.0)


def ref_of(footprint):
    return [str(pnt[2]) for pnt in findall(footprint, 'property') if pnt[1] == 'Reference'][0]


def main(fname):
    tree = parse(open(fname).read())
    netnames = {str(elem[1]): str(elem[2]) for elem in tree if isinstance(elem,
                                                                          list) and elem and elem[0] == 'net' and len(elem) > 2}
    name2 = lambda elem: (lambda num: netnames.get(str(num[1]), str(num[-1])) if num else None)(find(elem, 'net'))
    fps = {ref_of(elem): elem for elem in tree if isinstance(elem, list) and elem and elem[0] == 'footprint'}
    unit = fps['U1']
    origin_x, origin_y = (float(val) for val in find(unit, 'at')[1:3])
    assert len(find(unit, 'at')) < 4 or float(find(unit, 'at')[3]) == 0
    pads = {str(pad[1]): (float(find(pad, 'at')[1]), float(find(pad, 'at')[2]), name2(pad)) for pad in findall(unit,
                                                                                                               'pad')}
    # the pin row this graft relies on: 46-54 = AVDD PGND LX VIN FB DM DP OTP QSPI_IOVDD at 0.4 mm
    want = ['/VREG_AVDD', 'GND', '/VREG_LX', '+3V3', '+1V1', 'Net-(U1-USB_DM)', 'Net-(U1-USB_DP)', '+3V3', '+3V3']
    for idx, num in enumerate(range(46, 55)):
        xpos, ypos, net = pads[str(num)]
        assert abs(xpos - (2.8 - 0.4 * idx)) < 1e-3 and abs(ypos + 3.45) < 1e-3 and net == want[idx], (num, xpos, ypos,
                                                                                                       net)
    shift = lambda xpos, ypos: (round(xpos - origin_x + SHIFT_X, 4), round(ypos - origin_y + SHIFT_Y, 4))
    inb = lambda xpos, ypos: BOX[0] <= xpos - origin_x <= BOX[2] and BOX[1] <= ypos - origin_y <= BOX[3]
    out = ['rpi_core_graft', ['source', Q('RPI-RP2350A-MINIMAL_R4-S1 (Raspberry Pi Ltd, MIT), QFN-60 -> QFN-80 '
                                           'shift (%g, %g)' % (SHIFT_X, SHIFT_Y))]]
    for rval, (key, name) in PARTS.items():
        elem = fps[rval]
        at_node = find(elem, 'at')
        assert str(elem[1]).split(':')[-1] and rval in fps
        rot = float(at_node[3]) if len(at_node) > 3 else 0.0
        pin_no = {str(pad[1]): NETS[name2(pad)] for pad in findall(elem, 'pad')}
        out.append(['part', Q(key), Q(name), ['at', *shift(float(at_node[1]), float(at_node[2])), rot],
                    ['pads'] + [[Q(kval), Q(val)] for kval, val in sorted(pin_no.items())]])
    keep = 0
    for elem in tree:
        if not (isinstance(elem, list) and elem) or elem[0] not in ('segment', 'via', 'zone'):
            continue
        net = name2(elem)
        if net not in NETS:                       # QSPI, GPIO, ...
            continue
        if elem[0] == 'segment':
            seg_start, seg_end = find(elem, 'start'), find(elem, 'end')
            at_node, second = (float(seg_start[1]), float(seg_start[2])), (float(seg_end[1]), float(seg_end[2]))
            if not (inb(*at_node) or inb(*second)):
                continue
            if str(find(elem, 'layer')[1]) != 'F.Cu' or net in ('/USB_D+', '/USB_D-'):
                continue                          # the B.Cu 1V1 link and the 0.8 mm USB lines
            if min(abs(at_node[1] - origin_y), abs(second[1] - origin_y)) < 3.0 and max(abs(at_node[1] - origin_y),
                                                                                        abs(second[1] - origin_y)) <= 3.45 \
                    and not (abs(at_node[1] - origin_y) > 3.4 or abs(second[1] - origin_y) > 3.4):
                continue                          # wholly under the package: rp_support's rings instead
            if min(abs(at_node[1] - origin_y), abs(second[1] - origin_y)) < 3.3:
                continue                          # the inward stubs to the reference's bar / rings
            if max(at_node[0] - origin_x, second[0] - origin_x) > 3.35 and net == '+3V3':
                continue                          # QFN-60 pins 44 / 45 (the next side's corner)
            out.append(['segment', ['start', *shift(*at_node)], ['end', *shift(*second)],
                        ['width', float(find(elem, 'width')[1])],
                        ['layer', Q('F.Cu')], ['net', Q(NETS[net])]])
            keep += 1
        elif elem[0] == 'via':
            at_node = find(elem, 'at')
            xpos, ypos = float(at_node[1]), float(at_node[2])
            if not inb(xpos, ypos) or abs(ypos - origin_y) < 3.3:
                continue
            out.append(['via', ['at', *shift(xpos, ypos)], ['size', float(find(elem, 'size')[1])],
                        ['drill', float(find(elem, 'drill')[1])], ['net', Q(NETS[net])]])
            keep += 1
        else:
            pts = [(float(pnt[1]), float(pnt[2])) for pnt in find(find(elem, 'polygon'), 'pts')[1:]]
            if not all(BOX[0] <= xpos - origin_x <= BOX[2] and BOX[1] <= ypos - origin_y <= -2.6 for xpos, ypos in pts):
                continue                          # the under-package rings (the VIN pour starts 0.4 under the pad)
            connect_pads_node = find(elem, 'connect_pads')
            out.append(['zone', ['net', Q(NETS[net])], ['layer', Q(str(find(elem, 'layer')[1]))],
                        ['priority', int(find(elem, 'priority')[1])],
                        ['clearance', float(find(connect_pads_node, 'clearance')[1])],
                        ['min_thickness', float(find(elem, 'min_thickness')[1])],
                        ['pts'] + [['xy', *shift(xpos, ypos)] for xpos, ypos in pts]])
            keep += 1
    open(os.path.join(HERE, 'rpi_core_graft.sexpr'), 'w').write(dump(out) + '\n')
    print('graft: %d parts, %d copper items -> tools/rpi_core_graft.sexpr' % (len(PARTS), keep))


if __name__ == '__main__':
    main(sys.argv[1])
