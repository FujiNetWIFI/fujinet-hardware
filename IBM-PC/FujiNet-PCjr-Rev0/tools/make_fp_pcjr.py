#!/usr/bin/env python3
"""Build the footprints FujiNet-PCjr Rev0 adds to the C1P's library, into FujiNet-PCjr.pretty:

  SW_DIP_SPSTx05_SMD_P2.54mm_HX      SHOU HAN 2.54-5P TPGT (LCSC C6331175), a 5-way SMD DIP switch
  LED_SK6812SIDE-A_4x1.6mm           OPSCO SK6812SIDE-A-RVS (LCSC C2890037), side-emitting RGB LED
  SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm   KiCad's open solder jumper, drawn here (the stock library
                                     is not installed on the build machine)
  SOT-583-8                          the TPS2116's package, the PCjr adapter Rev0's footprint (KiCad's layout)
The PCjr I/O channel's pass-through footprint (PCjr_IO_Channel_2x30_P2.54mm_PassThrough) is the PCjr adapter Rev0's
(fujiversal-pcb-prototype PCjr-adapter/tools/gen.py), copied as it is.

Pads of the EasyEDA-derived parts come from the parts' EasyEDA footprints (tools/audit/jlc/easyeda_cache/
<LCSC>.json, the JLCEDA library JLCPCB assembles by); tools/audit/jlc/measure_rotations.py measures the turn.
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexpr import parse, dump, find, findall, Q

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.dirname(HERE)
CACHE = os.path.join(HERE, 'audit', 'jlc', 'easyeda_cache')
LIB = os.path.join(PRJ, 'FujiNet-PCjr.pretty')
MIL10 = 0.254

def easyeda(lcsc):
    data = json.load(open(os.path.join(CACHE, lcsc + '.json')))['result']['packageDetail']['dataStr']
    ox, oy = float(data['head']['x']), float(data['head']['y'])
    pads = []
    for shp in data['shape']:
        fld = shp.split('~')
        if fld[0] == 'PAD':
            # fld[4] / fld[5] are the pad's own width / height; fld[11] turns it (90 / 270: the copper's width runs
            # along y).  Ignoring the turn drew the 5-way DIP's 2.0 x 1.1 mm lands across its legs (2026-12-07).
            w, h = float(fld[4]) * MIL10, float(fld[5]) * MIL10
            if round(float(fld[11] or 0)) % 180 == 90:
                w, h = h, w
            pads.append(dict(num=fld[8], shape=fld[1], x=round((float(fld[2]) - ox) * MIL10, 3),
                             y=round((float(fld[3]) - oy) * MIL10, 3), w=round(w, 3), h=round(h, 3)))
    return pads


def font(size=1.0):
    return ['effects', ['font', ['size', size, size], ['thickness', 0.15 * size]]]


def line(start, end, layer, width):
    return ['fp_line', ['start', *start], ['end', *end], ['stroke', ['width', width], ['type', 'solid']],
            ['layer', Q(layer)]]


def rect(start, end, layer, width):
    return ['fp_rect', ['start', *start], ['end', *end], ['stroke', ['width', width], ['type', 'solid']],
            ['fill', 'no'], ['layer', Q(layer)]]


def head(name, descr, ref_at, val_at, attr, ref_layer='F.SilkS'):
    return ['footprint', Q(name), ['version', 20241229], ['generator', Q('fujinet_gen')],
            ['generator_version', Q('1.0')], ['layer', Q('F.Cu')], ['descr', Q(descr)],
            ['property', Q('Reference'), Q('REF**'), ['at', *ref_at, 0], ['layer', Q(ref_layer)], font()],
            ['property', Q('Value'), Q(name), ['at', *val_at, 0], ['layer', Q('F.Fab')], font()],
            ['attr'] + attr]


def model(fname, off, rot):
    return ['model', Q('${KIPRJMOD}/3d/' + fname), ['offset', ['xyz', *off]], ['scale', ['xyz', 1, 1, 1]],
            ['rotate', ['xyz', *rot]]]


def dip5():
    name = 'SW_DIP_SPSTx05_SMD_P2.54mm_HX'
    pads = easyeda('C6331175')
    assert sorted(int(p['num']) for p in pads) == list(range(1, 11))
    fpr = head(name, 'SHOU HAN 2.54-5P TPGT (LCSC C6331175) 5-way SMD DIP switch, 2.54 mm; switch k joins pins k and '
               '11-k (pads from the EasyEDA footprint); ON toward pins 6-10 (the numbered side is pins 1-5: '
               'the datasheet and EasyEDA\'s silk)', (0, -7.6), (0, 7.6), ['smd'])
    fpr.append(rect((-3.1, -6.29), (3.1, 6.29), 'F.Fab', 0.1))
    fpr.append(rect((-3.22, -6.41), (3.22, 6.41), 'F.SilkS', 0.12))
    fpr.append(['fp_text', 'user', Q('ON'), ['at', 2.5, -7.2, 0], ['layer', Q('F.SilkS')], font(0.8)])
    fpr.append(['fp_text', 'user', Q('1'), ['at', -2.5, -7.2, 0], ['layer', Q('F.SilkS')], font(0.8)])
    fpr.append(rect((-5.8, -6.9), (5.8, 6.9), 'F.CrtYd', 0.05))      # the 2.0 mm lands reach x +-5.5
    for pad in sorted(pads, key=lambda p: int(p['num'])):
        fpr.append(['pad', Q(pad['num']), 'smd', 'rect', ['at', pad['x'], pad['y']], ['size', pad['w'], pad['h']],
                    ['layers', Q('F.Cu'), Q('F.Paste'), Q('F.Mask')]])
    # KiCad's SW_DIP_SPSTx05_Slide_6.7x14.26mm_W8.61mm_P2.54mm_LowProfile lies along x, centred: turned -90 onto the
    # columns (the C1P / TRS-80 cards' placement of the 2- and 3-way)
    fpr.append(model('SW_DIP_SPSTx05_Slide_6.7x14.26mm_W8.61mm_P2.54mm_LowProfile.step', (0, 0, 0), (0, 0, -90)))
    fpr.append(['embedded_fonts', 'no'])
    return name, fpr


def sk6812side():
    """The datasheet (front view: pins 1-4 left to right, the lens facing the viewer): with pin 1 at -x the lens
    faces +y (the footprint's south edge, the silk notch); place that edge on the board's edge."""
    name = 'LED_SK6812SIDE-A_4x1.6mm'
    pads = easyeda('C2890037')
    assert [p['num'] for p in sorted(pads, key=lambda p: p['x'])] == ['1', '2', '3', '4']
    fpr = head(name, 'OPSCO SK6812SIDE-A-RVS (LCSC C2890037) side-emitting RGB LED, 4.0 x 1.6 x 2.0 mm; 1 DIN, 2 VDD, '
               '3 DOUT, 4 GND; the lens faces +y (pads from the EasyEDA footprint)', (0, -1.8), (0, 2.6), ['smd'])
    fpr.append(rect((-2.0, -0.8), (2.0, 0.8), 'F.Fab', 0.1))
    fpr.append(line((-2.0, 1.36), (2.0, 1.36), 'F.SilkS', 0.12))      # the lens edge (EasyEDA's silk)
    fpr.append(['fp_text', 'user', Q('1'), ['at', -2.9, 0, 0], ['layer', Q('F.SilkS')], font(0.8)])
    fpr.append(rect((-2.4, -1.15), (2.4, 1.6), 'F.CrtYd', 0.05))
    for pad in pads:
        fpr.append(['pad', Q(pad['num']), 'smd', 'rect', ['at', pad['x'], 0], ['size', pad['w'], pad['h']],
                    ['layers', Q('F.Cu'), Q('F.Paste'), Q('F.Mask')]])
    fpr.append(model('LED_SK6812SIDE-A.step', (0, 0, 0), (0, 0, 0)))
    fpr.append(['embedded_fonts', 'no'])
    return name, fpr


def solder_jumper():
    name = 'SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm'
    fpr = head(name, 'Solder jumper, 2 pads 1.0 x 1.5 mm, 1.3 mm pitch, open (bridge with solder to close)',
               (0, -1.8), (0, 1.9), ['smd'])
    for num, x in (('1', -0.65), ('2', 0.65)):
        fpr.append(['pad', Q(num), 'smd', 'roundrect', ['at', x, 0], ['size', 1.0, 1.5], ['roundrect_rratio', 0.5],
                    ['layers', Q('F.Cu'), Q('F.Mask')]])
    fpr.append(rect((-1.4, -1.0), (1.4, 1.0), 'F.SilkS', 0.12))
    fpr.append(rect((-1.65, -1.25), (1.65, 1.25), 'F.CrtYd', 0.05))
    fpr.append(['embedded_fonts', 'no'])
    return name, fpr


def sot583():
    src = os.path.expanduser('~/Workspace/fpp-pcjr/PCjr-adapter/FujiNet-PCjr-Adapter.pretty/SOT-583-8.kicad_mod')
    if not os.path.exists(src):
        import glob
        src = glob.glob(os.path.expanduser('~/Workspace/fpp-pcjr/PCjr-adapter/*.pretty/SOT-583-8.kicad_mod'))[0]
    fpr = parse(open(src).read())
    for idx, elem in enumerate(fpr):
        if isinstance(elem, list) and elem and elem[0] == 'model':
            fpr[idx] = model('SOT-583-8.step', (0, 0, 0), (0, 0, 0))
    return 'SOT-583-8', fpr


if __name__ == '__main__':
    for name, fpr in (dip5(), sk6812side(), solder_jumper(), sot583()):
        open(os.path.join(LIB, name + '.kicad_mod'), 'w').write(dump(fpr) + '\n')
        print('wrote', name)
