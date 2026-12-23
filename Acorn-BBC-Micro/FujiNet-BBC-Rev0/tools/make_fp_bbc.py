#!/usr/bin/env python3
"""Build the footprints FujiNet-BBC Rev0 adds to the ZX / C1P / ISA cards' library, into FujiNet-BBC.pretty:

  IDC-Header_2x17_P2.54mm_Vertical_BH254V   XFCN BH254V-34P (LCSC C48687631), 2 x 17 shrouded (box) header, 2.54 mm,
                                            vertical: J1 (the ribbon from the BBC's 1MHz bus) and J2 (the
                                            feed-through).  Pin 1 at -x on the +y row, the key slot in the +y wall's
                                            middle (EasyEDA's silk); odd pins on the +y row, even on the -y row
  JST_XH_B2B-XH-A_1x02_P2.50mm_Vertical     JST B2B-XH-A(LF)(SN) (LCSC C158012): the aux +5V input (pin 1 at +x)
  SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm   KiCad's open solder jumper, as FujiNet-ISA Rev0's
  SOT-583-8                                 the TPS2116's package, FujiNet-ISA Rev0's footprint (KiCad's layout)
  PinHeader_2x10_P2.54mm_Vertical_SMD       the unfitted logic-analyser header, as FujiNet-ZX Rev0's
  ESP32-S3-WROOM-1                          FujiNet-C1P Rev0's (its plated thermal holes kept: no through-bus lanes
                                            run under the module on this board)

Pads of the EasyEDA-derived parts come from the parts' EasyEDA footprints (tools/audit/jlc/easyeda_cache/<LCSC>.json,
the JLCEDA library JLCPCB assembles by); tools/audit/jlc/measure_rotations.py measures the turn.
"""
import json, os, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexpr import dump, parse, Q

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(PRJ))
CACHE = os.path.join(HERE, 'audit', 'jlc', 'easyeda_cache')
LIB = os.path.join(PRJ, 'FujiNet-BBC.pretty')
MIL10 = 0.254
PITCH = 2.54
ISA_LIB = os.path.join(REPO, 'IBM-PC', 'FujiNet-ISA-Rev0', 'FujiNet-ISA.pretty')
C1P_LIB = os.path.join(REPO, 'OSI-Challenger-1P', 'FujiNet-C1P-Rev0', 'FujiNet-C1P.pretty')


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




def model(fname, offset=(0, 0, 0), rotate=(0, 0, 0)):
    return ['model', Q('${KIPRJMOD}/3d/' + fname), ['offset', ['xyz', *offset]], ['scale', ['xyz', 1, 1, 1]],
            ['rotate', ['xyz', *rotate]]]


def idc34():
    """The 1MHz bus header: the EasyEDA lands (pin 1 square), the body and its key slot from EasyEDA's silk."""
    name = 'IDC-Header_2x17_P2.54mm_Vertical_BH254V'
    pads, _unused, tracks = easyeda('C48687631')
    assert sorted(int(pad['num']) for pad in pads) == list(range(1, 35))
    by_num = {int(pad['num']): pad for pad in pads}
    for num in range(1, 35):            # odd pins on the +y row, even on -y, pin 1 at -x, 2.54 mm apart
        col = (num - 1) // 2
        assert abs(by_num[num]['x'] - (col - 8) * PITCH) < 0.01 and abs(by_num[num]['y'] - (1.27 if num % 2 else -1.27)) < 0.01, num
    fpr = head(name, 'XFCN BH254V-34P (LCSC C48687631) 2 x 17 shrouded box header, 2.54 mm, vertical, keyed: the BBC '
               '1MHz bus (pads from the EasyEDA footprint; pin 1 at -x on the +y row, the key slot in the +y wall)',
               (0, -5.6), (0, 5.8), ['through_hole'])
    for track in tracks:
        for first, second in zip(track, track[1:]):
            if first != second:
                fpr.append(line(first, second, 'F.SilkS', 0.12))
    fpr.append(rect((-25.42, -4.45), (25.42, 4.45), 'F.Fab', 0.1))
    fpr.append(['fp_text', 'user', Q('1'), ['at', -22.6, 1.27, 0], ['layer', Q('F.SilkS')], text_fx(0.8)])   # inside the box's end, beside pin 1
    fpr.append(rect((-25.75, -4.8), (25.75, 4.8), 'F.CrtYd', 0.05))
    for num in range(1, 35):
        pad = by_num[num]
        shape = 'rect' if pad['shape'] == 'RECT' else 'circle'
        fpr.append(['pad', Q(str(num)), 'thru_hole', shape, ['at', pad['x'], pad['y']], ['size', pad['w'], pad['h']],
                    ['drill', pad['drill']], ['layers', Q('*.Cu'), Q('*.Mask')], ['remove_unused_layers', 'no']])
    fpr.append(model('IDC-Header_2x17_P2.54mm_Vertical_BH254V.step'))
    fpr.append(['embedded_fonts', 'no'])
    return name, fpr


def xh2():
    name, fpr, _unused = from_easyeda(
        'JST_XH_B2B-XH-A_1x02_P2.50mm_Vertical', 'C158012',
        'JST B2B-XH-A(LF)(SN) (LCSC C158012) 2-pin XH header, 2.5 mm, vertical: the aux +5V input; pin 1 at +x '
        '(pads from the EasyEDA footprint)', ['through_hole'], (0, -4.4), (0, 3.4), None)
    fpr.insert(len(fpr) - 1, model('JST_XH_B2B-XH-A_1x02_P2.50mm_Vertical.step'))
    return name, fpr


def solder_jumper():
    name = 'SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm'
    fpr = head(name, 'Solder jumper, 2 pads 1.0 x 1.5 mm, 1.3 mm pitch, open (bridge with solder to close)',
               (0, -1.8), (0, 1.9), ['smd'])
    for num, xpos in (('1', -0.65), ('2', 0.65)):
        fpr.append(['pad', Q(num), 'smd', 'roundrect', ['at', xpos, 0], ['size', 1.0, 1.5], ['roundrect_rratio', 0.5],
                    ['layers', Q('F.Cu'), Q('F.Mask')]])
    fpr.append(rect((-1.4, -1.0), (1.4, 1.0), 'F.SilkS', 0.12))
    fpr.append(rect((-1.65, -1.25), (1.65, 1.25), 'F.CrtYd', 0.05))
    fpr.append(['embedded_fonts', 'no'])
    return name, fpr


def copied(src_lib, fname):
    """A footprint taken as it stands from a sibling board's library (and its 3D model)."""
    tree = parse(open(os.path.join(src_lib, fname + '.kicad_mod')).read())
    return fname, tree


if __name__ == '__main__':
    os.makedirs(LIB, exist_ok=True)
    for name, fpr in (idc34(), xh2(), solder_jumper(), header_smd(), copied(ISA_LIB, 'SOT-583-8'),
                      copied(C1P_LIB, 'ESP32-S3-WROOM-1')):
        open(os.path.join(LIB, name + '.kicad_mod'), 'w').write(dump(fpr) + '\n')
        print('wrote', name)
    for model_file in ('SOT-583-8.step',):
        shutil.copy(os.path.join(REPO, 'IBM-PC', 'FujiNet-ISA-Rev0', '3d', model_file), os.path.join(PRJ, '3d', model_file))
