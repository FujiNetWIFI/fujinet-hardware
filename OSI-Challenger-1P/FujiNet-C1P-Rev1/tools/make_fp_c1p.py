#!/usr/bin/env python3
"""Build this board's own footprints into FujiNet-C1P.pretty:

  DIP-40_W15.24mm_PinStrips_HCTL   J1: two HCTL PZ254-1-20-Z-C pin strips (LCSC C5156447) on the underside
  MountingHole_3.8mm_NPTH          a 6-32 clearance hole

  DIP-40_W15.24mm_Socket_BOOMELE   BOOMELE IC-40P (LCSC C2332), a 40-pin DIP socket, 15.24 mm rows
  SW_DIP_SPSTx02_SMD_P2.54mm_HX    SHOU HAN 2.54-2P TPGT (LCSC C6331180), a 2-way SMD DIP switch

The socket is the usual vertical DIP: pin 1 at the origin, pins 1-20 down the left row, 21-40 up the right,
pin 1 at the top (north).  Pads (1.6 mm round, 1.1 mm drill) and the 2 x 20 grid come from the part's EasyEDA
footprint (tools/audit/jlc/easyeda_cache/<LCSC>.json, the JLCEDA library JLCPCB assembles by, drawn lying
down: tools/audit/jlc/measure_rotations.py measures the turn).  The switch's pads are EasyEDA's.
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexpr import dump, Q

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.dirname(HERE)
CACHE = os.path.join(HERE, 'audit', 'jlc', 'easyeda_cache')
LIB = os.path.join(PRJ, 'FujiNet-C1P.pretty')
MIL10 = 0.254


def easyeda(lcsc):
    d = json.load(open(os.path.join(CACHE, lcsc + '.json')))['result']['packageDetail']['dataStr']
    x0, y0 = float(d['head']['x']), float(d['head']['y'])
    pads = []
    for sh in d['shape']:
        f = sh.split('~')
        if f[0] == 'PAD':
            pads.append(dict(num=f[8], shape=f[1], x=round((float(f[2]) - x0) * MIL10, 3),
                             y=round((float(f[3]) - y0) * MIL10, 3), w=round(float(f[4]) * MIL10, 3),
                             h=round(float(f[5]) * MIL10, 3), drill=round(2 * float(f[9]) * MIL10, 3) if f[9] else 0))
    return pads


def T(size=1.0):
    return ['effects', ['font', ['size', size, size], ['thickness', 0.15 * size]]]


def line(a, b, layer, w):
    return ['fp_line', ['start', *a], ['end', *b], ['stroke', ['width', w], ['type', 'solid']], ['layer', Q(layer)]]


def rect(a, b, layer, w):
    return ['fp_rect', ['start', *a], ['end', *b], ['stroke', ['width', w], ['type', 'solid']], ['fill', 'no'],
            ['layer', Q(layer)]]


def head(name, descr, ref_at, val_at, attr):
    return ['footprint', Q(name), ['version', 20241229], ['generator', Q('fujinet_gen')],
            ['generator_version', Q('1.0')], ['layer', Q('F.Cu')], ['descr', Q(descr)],
            ['property', Q('Reference'), Q('REF**'), ['at', *ref_at, 0], ['layer', Q('F.SilkS')], T()],
            ['property', Q('Value'), Q(name), ['at', *val_at, 0], ['layer', Q('F.Fab')], T()],
            ['attr'] + attr]


def model(f, off, rot):
    return ['model', Q('${KIPRJMOD}/3d/' + f), ['offset', ['xyz', *off]], ['scale', ['xyz', 1, 1, 1]],
            ['rotate', ['xyz', *rot]]]


def dip40():
    name = 'DIP-40_W15.24mm_Socket_BOOMELE'
    pads = easyeda('C2332')
    assert len(pads) == 40 and {p['num'] for p in pads} == {str(i) for i in range(1, 41)}
    fp = head(name, 'BOOMELE IC-40P (LCSC C2332) 40-pin DIP socket, 15.24 mm row spacing, 2.54 mm pitch; pin 1 at '
              'the origin (north end), pins 1-20 down the left row, 21-40 up the right',
              (7.62, -3.4), (7.62, 51.8), ['through_hole'])
    fp.append(rect((-1.2, -1.5), (16.44, 49.3), 'F.Fab', 0.1))
    s = 0.12
    # silk: the socket body outline, open at the notch (pin 1 end)
    for a, b in (((-1.6, -1.9), (5.6, -1.9)), ((9.6, -1.9), (16.84, -1.9)), ((-1.6, -1.9), (-1.6, 49.7)),
                 ((16.84, -1.9), (16.84, 49.7)), ((-1.6, 49.7), (16.84, 49.7))):
        fp.append(line(a, b, 'F.SilkS', s))
    fp.append(['fp_arc', ['start', 5.6, -1.9], ['mid', 7.62, -0.2], ['end', 9.6, -1.9],
               ['stroke', ['width', s], ['type', 'solid']], ['layer', Q('F.SilkS')]])
    fp.append(['fp_text', 'user', Q('1'), ['at', -2.9, 0, 0], ['layer', Q('F.SilkS')], T(0.8)])
    fp.append(rect((-2.2, -2.3), (17.44, 50.1), 'F.CrtYd', 0.05))
    for n in range(1, 41):
        x, y = (0.0, 2.54 * (n - 1)) if n <= 20 else (15.24, 2.54 * (40 - n))
        shape = 'rect' if n == 1 else 'circle'
        fp.append(['pad', Q(str(n)), 'thru_hole', shape, ['at', x, round(y, 3)], ['size', 1.6, 1.6],
                   ['drill', 1.1], ['layers', Q('*.Cu'), Q('*.Mask')], ['remove_unused_layers', 'no']])
    # KiCad's DIP-40_W15.24mm_Socket: pin 1 at its origin, pins down +y: same frame
    fp.append(model('DIP-40_W15.24mm_Socket.step', (0, 0, 0), (0, 0, 0)))
    fp.append(['embedded_fonts', 'no'])
    return name, fp


def pins40():
    """J1: two HCTL PZ254-1-20-Z-C strips on the underside, their 0.5 mm ends into the 600's J1.  Drawn as every
    footprint, seen from the part's own side, so pins 1-20 run UP from the origin: gen_pcb.flipped() puts it on
    B.Cu, where the holes land exactly on Rev0's socket holes."""
    name = 'DIP-40_W15.24mm_PinStrips_HCTL'
    fp = head(name, 'Two HCTL PZ254-1-20-Z-C 1x20 machine-pin strips (LCSC C5156447), 15.24 mm apart, for the underside: '
              'the card plugs into the DIP-40 J1 of an OSI 600 board', (7.62, 3.4), (7.62, -51.8), ['through_hole'])
    for x in (0.0, 15.24):
        fp.append(rect((x - 1.27, 1.67), (x + 1.27, -49.93), 'F.Fab', 0.1))
        fp.append(rect((x - 1.42, 1.82), (x + 1.42, -50.08), 'F.SilkS', 0.12))
    fp.append(['fp_text', 'user', Q('1'), ['at', -2.4, 0, 0], ['layer', Q('F.SilkS')], T(0.8)])
    fp.append(rect((-1.7, 2.1), (16.94, -50.36), 'F.CrtYd', 0.05))
    for n in range(1, 41):
        x, y = (0.0, -2.54 * (n - 1)) if n <= 20 else (15.24, -2.54 * (40 - n))
        fp.append(['pad', Q(str(n)), 'thru_hole', 'rect' if n == 1 else 'circle', ['at', x, round(y, 3)], ['size', 1.6, 1.6],
                   ['drill', 0.9], ['layers', Q('*.Cu'), Q('*.Mask')], ['remove_unused_layers', 'no']])
    fp.append(['embedded_fonts', 'no'])
    return name, fp


def screw_hole():
    """The M3 hole's footprint opened to 3.8 mm for OSI's 6-32 hardware, its courtyard to the nut's."""
    text = open(os.path.join(LIB, 'MountingHole_3.2mm_NPTH.kicad_mod')).read()
    text = text.replace('M3 shell screw clearance hole, NPTH 3.2mm', '6-32 clearance hole, NPTH 3.8mm')
    text = text.replace('MountingHole_3.2mm', 'MountingHole_3.8mm').replace('(size 3.2 3.2)', '(size 3.8 3.8)')
    return text.replace('(drill 3.2)', '(drill 3.8)').replace('(end 2.15 0)', '(end 4 0)').replace('at 0 -3 0', 'at 0 -4.8 0')


def dip():
    name = 'SW_DIP_SPSTx02_SMD_P2.54mm_HX'
    pads = easyeda('C6331180')
    assert sorted({p['num'] for p in pads}) == ['1', '2', '3', '4']
    pads = {p['num']: p for p in pads}.values()
    fp = head(name, 'SHOU HAN 2.54-2P TPGT (LCSC C6331180) 2-way SMD DIP switch, 2.54 mm; pins 1-4 and 2-3 switch '
              'pairs (pads from the EasyEDA footprint)', (0, -6.4), (0, 6.4), ['smd'])
    fp.append(rect((-2.54, -3.05), (2.54, 3.05), 'F.Fab', 0.1))
    fp.append(rect((-2.66, -3.17), (2.66, 3.17), 'F.SilkS', 0.12))
    fp.append(['fp_text', 'user', Q('ON'), ['at', -1.3, -2.0, 0], ['layer', Q('F.SilkS')], T(0.8)])
    fp.append(['fp_text', 'user', Q('1'), ['at', -1.27, 2.0, 0], ['layer', Q('F.SilkS')], T(0.8)])
    fp.append(rect((-3.0, -5.45), (3.0, 5.45), 'F.CrtYd', 0.05))
    for p in sorted(pads, key=lambda p: int(p['num'])):
        fp.append(['pad', Q(p['num']), 'smd', 'rect', ['at', p['x'], p['y']], ['size', p['w'], p['h']],
                   ['layers', Q('F.Cu'), Q('F.Paste'), Q('F.Mask')]])
    fp.append(model('SW_DIP_SPSTx02_Slide_6.7x6.64mm_W8.61mm_P2.54mm_LowProfile.step', (0, 0, 0), (0, 0, -90)))
    fp.append(['embedded_fonts', 'no'])
    return name, fp


if __name__ == '__main__':
    for name, fp in (dip40(), pins40(), dip()):
        open(os.path.join(LIB, name + '.kicad_mod'), 'w').write(dump(fp) + '\n')
        print('wrote', name)
    open(os.path.join(LIB, 'MountingHole_3.8mm_NPTH.kicad_mod'), 'w').write(screw_hole())
    print('wrote MountingHole_3.8mm_NPTH')
