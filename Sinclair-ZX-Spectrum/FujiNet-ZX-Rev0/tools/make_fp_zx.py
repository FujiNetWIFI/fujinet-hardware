#!/usr/bin/env python3
"""Build the footprints FujiNet-ZX Rev0 adds to the C1P / ISA cards' library, into FujiNet-ZX.pretty:

  ZX_Edge_28_North                    the through-port: the card's rear edge as the Spectrum's own, 2 x 27 gold fingers
                                      at 2.54 mm (28 positions, the key slot at position 5 has none); B row (upper
                                      contacts, the component side) on F.Cu, A row (lower) on B.Cu; position 1 at -x;
                                      origin on the rear (north) edge, the fingers running south into the board
  ZX_Socket_ER60BGFBK                 WingTAT ER60BGFBK (LCSC C5173348), 0.1 in right-angle edge socket, 30 positions:
                                      the EasyEDA lands (pad 1 at +x, odd pads the front tail row), the body, the
                                      board-edge line and the saw cuts; drawn for the top side, flipped onto the
                                      underside by gen_pcb (J1)
  DE9_Male_RA_CONNFLY_DS1037          CONNFLY DS1037-09MNAKT74-0CC (LCSC C75750), right-angle DE9 plug
  AudioJack3_PJ-307C                  BOOMELE PJ-307C (LCSC C16684), 3.5 mm jack, through-hole
  SW_DIP_SPSTx03_SMD_P2.54mm_HX       SHOU HAN 2.54-3P TPGT (LCSC C7421520), a 3-way SMD DIP switch
  TSSOP-16_4.4x5mm_P0.65mm            SN74LVC165APWR (LCSC C41558098)

Pads of the EasyEDA-derived parts come from the parts' EasyEDA footprints (tools/audit/jlc/easyeda_cache/<LCSC>.json,
the JLCEDA library JLCPCB assembles by); tools/audit/jlc/measure_rotations.py measures the turn.

The edge: fingers 1.6 mm wide at 2.54 mm, 6.5 mm long, their outer ends 0.5 mm in from the board edge for a 45 degree
bevel (as FujiNet-ISA Rev0's); mask open over each finger, no paste.  Origin: the finger row's center on the board
edge (the tip).  Position 1 (A1 / B1: A15 / A14) is at -x: the board's WEST side with the fingers south.  The
row letters are Sinclair's: A the lower (underside) contacts, B the upper (component side).
"""
import json, os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexpr import dump, Q

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.dirname(HERE)
CACHE = os.path.join(HERE, 'audit', 'jlc', 'easyeda_cache')
LIB = os.path.join(PRJ, 'FujiNet-ZX.pretty')
MIL10 = 0.254

# the edge's numbers (board_geom.py imports them)
PITCH = 2.54
POSITIONS = 28
KEY = 5                      # the key slot: no contact at position 5
FINGER_W = 1.6
FINGER_L = 6.5
FINGER_SETBACK = 0.5
# the ER60BGFBK socket, in its EasyEDA frame (the tail rows at y -2.54 / +2.54, +y toward the mouth), from the
# datasheet's section and the vendor's STEP (WingTAT via LCSC/EasyEDA, sliced 2026-12-14): the front (odd) row 15.4 mm
# behind the mouth, the step where the overhang begins 10.2 mm behind it, the card slot 9.0 mm deep and centered 4.62 mm
# from the board face, the rear section 0.87 mm off the board on its end feet
ER_ROW_FRONT = 2.54
ER_STEP = round(ER_ROW_FRONT + 5.2, 3)       # 7.74: the overhang's back face
ER_MOUTH = round(ER_ROW_FRONT + 15.4, 3)     # 17.94
ER_BACK = round(ER_ROW_FRONT + 0.55, 3)      # the rear section's back face (the front tails leave it)
ER_HALF = 41.25                              # the body's half length (C = 82.49 for 60 positions)
ER_SLOT_DEPTH = 9.0
ER_SLOT_Z = 4.62                             # slot center from the board face
ER_FRONT_H = 9.25                            # the mouth face's height (0 .. 9.25 from the board face)
ER_REAR_Z = (0.87, 8.38)                     # the rear section's bottom and top
EDGE_GAP = 0.4                               # the card's front edge this far behind the step
BOARD_EDGE = round(ER_STEP - EDGE_GAP, 3)    # 7.34, in the socket's frame
SAW_X = 35.56                                # the saw cuts: between Spectrum position 1 / 28 and the spares
KEY_X = round(36.83 - 5 * PITCH, 3)          # position 5 (socket position 6) in the top-side frame: 24.13


def positions():
    return [num for num in range(1, POSITIONS + 1) if num != KEY]


def finger_x(num):
    """x of position num about the row's center: 1 at -x."""
    return round((num - (POSITIONS + 1) / 2) * PITCH, 4)


def easyeda(lcsc):
    data = json.load(open(os.path.join(CACHE, lcsc + '.json')))['result']['packageDetail']['dataStr']
    off_x, off_y = float(data['head']['x']), float(data['head']['y'])
    pads, holes, tracks = [], [], []
    for shp in data['shape']:
        fobj = shp.split('~')
        if fobj[0] == 'PAD':
            width, height = float(fobj[4]) * MIL10, float(fobj[5]) * MIL10
            if round(float(fobj[11] or 0)) % 180 == 90:
                width, height = height, width
            pads.append(dict(num=fobj[8], shape=fobj[1], x=round((float(fobj[2]) - off_x) * MIL10, 3),
                             layer=fobj[6], y=round((float(fobj[3]) - off_y) * MIL10, 3), w=round(width, 3),
                             drill=round(2 * float(fobj[9] or 0) * MIL10, 3), h=round(height, 3)))
        elif fobj[0] == 'HOLE':
            holes.append(dict(x=round((float(fobj[1]) - off_x) * MIL10, 3), y=round((float(fobj[2]) - off_y) * MIL10,
                                                                                    3),
                              drill=round(2 * float(fobj[3]) * MIL10, 3)))
        elif fobj[0] == 'TRACK' and fobj[2] == '3':
            pts = [float(val) for val in fobj[4].split()]
            tracks.append([(round((pts[idx] - off_x) * MIL10, 3), round((pts[idx + 1] - off_y) * MIL10, 3))
                           for idx in range(0, len(pts) - 1, 2)])
    return pads, holes, tracks


def text_fx(size=1.0):
    return ['effects', ['font', ['size', size, size], ['thickness', 0.15 * size]]]


def line(first, second, layer, width):
    return ['fp_line', ['start', *first], ['end', *second], ['stroke', ['width', width], ['type', 'solid']],
            ['layer', Q(layer)]]


def rect(first, second, layer, width):
    return ['fp_rect', ['start', *first], ['end', *second], ['stroke', ['width', width], ['type', 'solid']],
            ['fill', 'no'],
            ['layer', Q(layer)]]


def head(name, descr, ref_at, val_at, attr, ref_layer='F.SilkS'):
    return ['footprint', Q(name), ['version', 20241229], ['generator', Q('fujinet_gen')],
            ['generator_version', Q('1.0')], ['layer', Q('F.Cu')], ['descr', Q(descr)],
            ['property', Q('Reference'), Q('REF**'), ['at', *ref_at, 0], ['layer', Q(ref_layer)], text_fx()],
            ['property', Q('Value'), Q(name), ['at', *val_at, 0], ['layer', Q('F.Fab')], text_fx()],
            ['attr'] + attr]


def bbox(pts):
    xvals, yvals = [pnt[0] for pnt in pts], [pnt[1] for pnt in pts]
    return min(xvals), min(yvals), max(xvals), max(yvals)


def zx_edge_north():
    """The through-port: the Spectrum's edge again, on the card's rear (north) edge, fingers running south."""
    name = 'ZX_Edge_28_North'
    fpr = head(name, 'Through-port: the card\'s rear edge as the ZX Spectrum\'s own, 2 x 27 gold fingers, 2.54 mm pitch, '
               '%.1f x %.1f mm, set back %.1f mm for a 45 degree bevel; B row (upper contacts) on F.Cu, A row (lower) on '
               'B.Cu; position 1 (A15 / A14) at -x; no finger at position 5 (the board outline cuts the key slot '
               'there); origin on the rear edge at the row\'s center, the fingers running +y into the board'
               % (FINGER_W, FINGER_L, FINGER_SETBACK), (0, FINGER_L + 2.4), (0, FINGER_L + 4.0), ['smd'],
               ref_layer='F.Fab')
    ycen = FINGER_SETBACK + FINGER_L / 2
    for side, layer in (('B', 'F'), ('A', 'B')):
        for num in positions():
            fpr.append(['pad', Q('%s%d' % (side, num)), 'smd', 'rect', ['at', finger_x(num), ycen],
                        ['size', FINGER_W, FINGER_L], ['layers', Q('%s.Cu' % layer), Q('%s.Mask' % layer)]])
    x_start, x_end = finger_x(1) - PITCH, finger_x(POSITIONS) + PITCH
    fpr.append(rect((x_start, 0), (x_end, FINGER_SETBACK + FINGER_L), 'F.Fab', 0.1))
    fpr.append(line((x_start, 1.5), (x_end, 1.5), 'Dwgs.User', 0.1))
    fpr.append(['fp_text', 'user', Q('45 deg bevel'), ['at', 0, 1.0, 0], ['layer', Q('Dwgs.User')], text_fx(0.6)])
    for layer, txt, pos, mirror in (('F.SilkS', 'B1', 1, False), ('B.SilkS', 'A1', 1, True), ('F.SilkS', 'B28', 28, False),
                                    ('B.SilkS', 'A28', 28, True)):
        eff = text_fx(0.8)
        if mirror:
            eff.append(['justify', 'mirror'])
        fpr.append(['fp_text', 'user', Q(txt), ['at', finger_x(pos), FINGER_SETBACK + FINGER_L + 1.2, 0],
                    ['layer', Q(layer)], eff])
    fpr.append(rect((x_start, -0.25), (x_end, FINGER_SETBACK + FINGER_L + 0.25), 'F.CrtYd', 0.05))
    fpr.append(['embedded_fonts', 'no'])
    return name, fpr


def zx_socket():
    """WingTAT ER60BGFBK: the EasyEDA lands, its body on F.Fab, the board-edge line, the saw cuts and the key."""
    name = 'ZX_Socket_ER60BGFBK'
    pads, _unused, _unused = easyeda('C5173348')
    assert len(pads) == 60 and sorted({pad['y'] for pad in pads}) == [-ER_ROW_FRONT, ER_ROW_FRONT]
    fpr = head(name, 'WingTAT ER60BGFBK (LCSC C5173348): 0.1 in right-angle edge socket, 30 positions, 1.0 mm drills '
               '(the EasyEDA lands: pad 1 at +x, odd pads the front tail row = the datasheet\'s lower contacts).  The '
               'front 10.2 mm overhangs the card edge (Dwgs.User line, %.2f behind the step); the card slot is %.1f deep, '
               'centered %.2f mm from the board face.  For the ZX card it sits on the UNDERSIDE (gen_pcb flips it) and '
               'is sawn at the SAW lines and keyed at KEY after assembly' % (EDGE_GAP, ER_SLOT_DEPTH, ER_SLOT_Z),
               (0, -5.0), (0, ER_MOUTH + 1.5), ['through_hole'], ref_layer='F.Fab')
    # the body: rear section on the board, front section over the edge
    fpr.append(rect((-ER_HALF, ER_BACK), (ER_HALF, ER_STEP), 'F.Fab', 0.1))
    fpr.append(rect((-ER_HALF, ER_STEP), (ER_HALF, ER_MOUTH), 'F.Fab', 0.1))
    fpr.append(line((-ER_HALF - 1.5, BOARD_EDGE), (ER_HALF + 1.5, BOARD_EDGE), 'Dwgs.User', 0.12))
    fpr.append(['fp_text', 'user', Q('CARD EDGE'), ['at', 0, BOARD_EDGE - 0.6, 0], ['layer', Q('Dwgs.User')],
                text_fx(0.6)])
    for start_x in (-1, 1):
        fpr.append(line((start_x * SAW_X, ER_STEP - 0.6), (start_x * SAW_X, ER_MOUTH + 0.6), 'Dwgs.User', 0.15))
        fpr.append(['fp_text', 'user', Q('SAW'), ['at', start_x * (SAW_X + 2.6), ER_MOUTH + 1.0, 0], ['layer', Q('Dwgs.User')],
                    text_fx(0.6)])
    fpr.append(rect((KEY_X - 0.9, ER_STEP), (KEY_X + 0.9, ER_MOUTH), 'Dwgs.User', 0.1))
    fpr.append(['fp_text', 'user', Q('KEY'), ['at', KEY_X, ER_MOUTH + 1.0, 0], ['layer', Q('Dwgs.User')], text_fx(0.6)])
    # silkscreen: the rear section's outline behind the tails (the flip takes it to B.SilkS), pin 1's corner
    fpr.append(rect((-ER_HALF - 0.12, -ER_ROW_FRONT - 1.3), (ER_HALF + 0.12, BOARD_EDGE - 0.15), 'F.SilkS', 0.12))
    fpr.append(['fp_circle', ['center', ER_HALF + 1.0, ER_ROW_FRONT], ['end', ER_HALF + 1.3, ER_ROW_FRONT],
                ['stroke', ['width', 0.15], ['type', 'solid']], ['fill', 'yes'], ['layer', Q('F.SilkS')]])
    fpr.append(rect((-ER_HALF - 0.5, -ER_ROW_FRONT - 1.6), (ER_HALF + 0.5, ER_MOUTH + 0.5), 'F.CrtYd', 0.05))
    for pad in sorted(pads, key=lambda pnt: int(pnt['num'])):
        assert pad['drill'] == 1.0 and pad['w'] == pad['h'] == 1.7, pad
        fpr.append(['pad', Q(pad['num']), 'thru_hole', 'rect' if pad['num'] == '1' else 'circle',
                    ['at', pad['x'], pad['y']],
                    ['size', 1.7, 1.7], ['drill', 1.0], ['layers', Q('*.Cu'), Q('*.Mask')], ['remove_unused_layers', 'no']])
    fpr.append(['embedded_fonts', 'no'])
    return name, fpr


def from_easyeda(name, lcsc, descr, attr, ref_off, val_off, pad_layers, tracks_ok=True, courtyard=None):
    pads, holes, tracks = easyeda(lcsc)
    fpr = head(name, descr, ref_off, val_off, attr)
    allp = [(pad['x'] - pad['w'] / 2, pad['y'] - pad['h'] / 2) for pad in pads] + \
           [(pad['x'] + pad['w'] / 2, pad['y'] + pad['h'] / 2) for pad in pads]
    for track in tracks if tracks_ok else []:
        for first, second in zip(track, track[1:]):
            fpr.append(line(first, second, 'F.SilkS', 0.12))
        allp += track
    x_start, y_start, x_end, y_end = courtyard or bbox(allp)
    fpr.append(rect((round(x_start - 0.3, 3), round(y_start - 0.3, 3)), (round(x_end + 0.3, 3), round(y_end + 0.3, 3)), 'F.CrtYd', 0.05))
    fpr.append(rect((round(x_start, 3), round(y_start, 3)), (round(x_end, 3), round(y_end, 3)), 'F.Fab', 0.1))
    for pad in sorted(pads, key=lambda pnt: (len(pnt['num']), pnt['num'])):
        if pad['drill']:
            shape = 'rect' if pad['shape'] == 'RECT' else 'oval' if pad['shape'] == 'OVAL' and pad['w'] != pad['h'] else 'circle'
            fpr.append(['pad', Q(pad['num']), 'thru_hole', shape, ['at', pad['x'], pad['y']],
                        ['size', pad['w'], pad['h']],
                        ['drill', pad['drill']], ['layers', Q('*.Cu'), Q('*.Mask')], ['remove_unused_layers', 'no']])
        else:
            shape = 'roundrect' if pad['shape'] == 'OVAL' else 'rect'
            ent = ['pad', Q(pad['num']), 'smd', shape, ['at', pad['x'], pad['y']], ['size', pad['w'], pad['h']]]
            if shape == 'roundrect':
                ent.append(['roundrect_rratio', 0.25])
            ent.append(['layers', Q('F.Cu'), Q('F.Paste'), Q('F.Mask')])
            fpr.append(ent)
    for hole in holes:
        fpr.append(['pad', Q(''), 'np_thru_hole', 'circle', ['at', hole['x'], hole['y']],
                    ['size', hole['drill'], hole['drill']],
                    ['drill', hole['drill']], ['layers', Q('*.Cu'), Q('*.Mask')]])
    fpr.append(['embedded_fonts', 'no'])
    return name, fpr, (x_start, y_start, x_end, y_end)


def de9():
    name, fpr, bbox = from_easyeda(
        'DE9_Male_RA_CONNFLY_DS1037', 'C75750',
        'CONNFLY DS1037-09MNAKT74-0CC (LCSC C75750), right-angle DE9 plug, through-hole (pads from the EasyEDA '
        'footprint: pins 1-5 on the y -1.42 row, 6-9 on y +1.42, the shell tabs 10 / 11 at x +-12.5)',
        ['through_hole'], (0, -4.0), (0, 8.0), None)
    return name, fpr


def jack():
    name, fpr, bbox = from_easyeda(
        'AudioJack3_PJ-307C', 'C16684',
        'BOOMELE PJ-307C (LCSC C16684) 3.5 mm stereo jack, through-hole: pads from the EasyEDA footprint',
        ['through_hole'], (0, -6.0), (0, 6.0), None)
    return name, fpr


def dip3():
    name = 'SW_DIP_SPSTx03_SMD_P2.54mm_HX'
    pads, _unused, _unused = easyeda('C7421520')
    assert sorted(int(pad['num']) for pad in pads) == [1, 2, 3, 4, 5, 6]
    fpr = head(name, 'SHOU HAN 2.54-3P TPGT (LCSC C7421520) 3-way SMD DIP switch, 2.54 mm; switch k joins pins k and '
               '7-k (pads from the EasyEDA footprint)', (0, -6.4), (0, 6.4), ['smd'])
    fpr.append(rect((-4.0, -3.05), (4.0, 3.05), 'F.Fab', 0.1))
    fpr.append(rect((-4.12, -3.17), (4.12, 3.17), 'F.SilkS', 0.12))
    fpr.append(['fp_text', 'user', Q('ON'), ['at', 2.8, -2.0, 0], ['layer', Q('F.SilkS')], text_fx(0.8)])
    fpr.append(['fp_text', 'user', Q('1'), ['at', -2.54, 2.0, 0], ['layer', Q('F.SilkS')], text_fx(0.8)])
    fpr.append(rect((-4.5, -5.45), (4.5, 5.45), 'F.CrtYd', 0.05))
    for pad in sorted(pads, key=lambda pnt: int(pnt['num'])):
        fpr.append(['pad', Q(pad['num']), 'smd', 'rect', ['at', pad['x'], pad['y']], ['size', pad['w'], pad['h']],
                    ['layers', Q('F.Cu'), Q('F.Paste'), Q('F.Mask')]])
    fpr.append(['embedded_fonts', 'no'])
    return name, fpr


def header_smd():
    """The logic-analyser header (not fitted), SMD so it puts no hole through the In2 through-bus: KiCad's
    PinHeader_2x10_P2.54mm_Vertical_SMD geometry, odd pins at -x."""
    name = 'PinHeader_2x10_P2.54mm_Vertical_SMD'
    fpr = head(name, '2 x 10 pin header, 2.54 mm, SMD (KiCad PinHeader_2x10_P2.54mm_Vertical_SMD geometry: 3.15 x 1.0 '
               'mm pads at +-2.525 mm); the unfitted logic-analyser header', (0, -14.0), (0, 14.0), ['smd'])
    for kdx in range(10):
        ypos = round((kdx - 4.5) * PITCH, 3)
        for num, xpos in ((2 * kdx + 1, -2.525), (2 * kdx + 2, 2.525)):
            fpr.append(['pad', Q(str(num)), 'smd', 'rect', ['at', xpos, ypos], ['size', 3.15, 1.0],
                        ['layers', Q('F.Cu'), Q('F.Paste'), Q('F.Mask')]])
    fpr.append(rect((-2.54, -12.7), (2.54, 12.7), 'F.Fab', 0.1))
    fpr.append(rect((-4.3, -13.2), (4.3, 13.2), 'F.CrtYd', 0.05))
    fpr.append(line((-4.0, -12.4), (-2.5, -12.4), 'F.SilkS', 0.12))    # pin 1, above its pad (at x -4.0 it crossed it)
    fpr.append(['embedded_fonts', 'no'])
    return name, fpr


def tssop16():
    name = 'TSSOP-16_4.4x5mm_P0.65mm'
    pads, _unused, _unused = easyeda('C41558098')
    assert sorted(int(pad['num']) for pad in pads) == list(range(1, 17))
    fpr = head(name, 'TSSOP-16, 4.4 x 5.0 mm body, 0.65 mm pitch (pads from the EasyEDA footprint of '
               'SN74LVC165APWR, LCSC C41558098)', (0, -4.6), (0, 4.6), ['smd'])
    # EasyEDA's lands put the pin rows at y +-2.87, so the 5.0 mm body runs along x: the silk goes on the short ends
    # (x +-2.6, between the rows); drawn along y +-2.6 it crossed all 16 pads (DRC silk_over_copper, 2026-12-15)
    fpr.append(rect((-2.5, -2.2), (2.5, 2.2), 'F.Fab', 0.1))
    fpr.append(line((-2.6, -1.6), (-2.6, 1.6), 'F.SilkS', 0.12))
    fpr.append(line((2.6, -1.6), (2.6, 1.6), 'F.SilkS', 0.12))
    fpr.append(['fp_circle', ['center', -3.0, 3.6], ['end', -2.85, 3.6], ['stroke', ['width', 0.15], ['type', 'solid']],
                ['fill', 'no'], ['layer', Q('F.SilkS')]])
    fpr.append(rect((-3.5, -4.0), (3.5, 4.0), 'F.CrtYd', 0.05))
    for pad in sorted(pads, key=lambda pnt: int(pnt['num'])):
        fpr.append(['pad', Q(pad['num']), 'smd', 'roundrect', ['at', pad['x'], pad['y']], ['size', pad['w'], pad['h']],
                    ['roundrect_rratio', 0.25], ['layers', Q('F.Cu'), Q('F.Paste'), Q('F.Mask')]])
    fpr.append(['embedded_fonts', 'no'])
    return name, fpr


def wroom_no_thermal_holes():
    """ESP32-S3-WROOM-1 without the footprint's 19 plated thermal holes in the exposed pad: a hole through In2 under
    the module would cut the through-bus lanes.  gen_pcb.s3_ep_vias() puts filled vias in the pad instead, in the gaps
    between the lanes (JLCPCB fills and caps vias in pads on 6-layer boards)."""
    from sexpr import parse
    fname = os.path.join(LIB, 'ESP32-S3-WROOM-1.kicad_mod')
    tree = parse(open(fname).read())
    count = len(tree)
    tree[:] = [elem for elem in tree if not (isinstance(elem,
                                                        list) and elem and elem[0] == 'pad' and str(elem[2]) == 'thru_hole')]
    open(fname, 'w').write(dump(tree) + '\n')
    return count - len(tree)


if __name__ == '__main__':
    os.makedirs(LIB, exist_ok=True)
    print('ESP32-S3-WROOM-1: %d plated thermal holes removed' % wroom_no_thermal_holes())
    for name, fpr in (zx_edge_north(), zx_socket(), de9(), jack(), dip3(), tssop16(), header_smd()):
        open(os.path.join(LIB, name + '.kicad_mod'), 'w').write(dump(fpr) + '\n')
        print('wrote', name)
