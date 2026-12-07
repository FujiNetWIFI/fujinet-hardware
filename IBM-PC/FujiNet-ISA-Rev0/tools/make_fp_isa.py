#!/usr/bin/env python3
"""Build the footprints FujiNet-ISA Rev0 adds to the C1P's library, into FujiNet-ISA.pretty:

  ISA_8bit_CardEdge                  the 8-bit ISA card edge: 2 x 31 gold fingers at 2.54 mm, A row on F.Cu
  SW_DIP_SPSTx05_SMD_P2.54mm_HX      SHOU HAN 2.54-5P TPGT (LCSC C6331175), a 5-way SMD DIP switch
  LED_SK6812SIDE-A_4x1.6mm           OPSCO SK6812SIDE-A-RVS (LCSC C2890037), side-emitting RGB LED
  SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm   KiCad's open solder jumper, drawn here (the stock library
                                     is not installed on the build machine)
  ESP32-S3-WROOM-1U                  the WROOM-1's pads (the same land pattern, Espressif's datasheet), the
                                     1U's 18 x 19.2 mm body and no antenna keep-out: its antenna is a U.FL
  SOT-583-8                          the TPS2116's package, the PCjr adapter Rev0's footprint (KiCad's layout)

Pads of the EasyEDA-derived parts come from the parts' EasyEDA footprints (tools/audit/jlc/easyeda_cache/
<LCSC>.json, the JLCEDA library JLCPCB assembles by); tools/audit/jlc/measure_rotations.py measures the turn.

The card edge (IBM 5150 / 5160 Technical Reference, I/O channel; PicoGUS 2.0's proven card, CERN-OHL-P):
fingers 1.6 mm wide at 2.54 mm, 6.5 mm long, their outer ends 0.5 mm in from the board edge for the 45 degree
bevel; mask open over each finger, no paste.  Origin: the finger row's centre on the board edge (the tip).
Seen from the component side, finger 1 (A1 / B1) is at the right (+x): the bracket end.  The tab outline itself is
the board's (tools/board_geom.py), not the footprint's.
"""
import json, os, sys, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexpr import parse, dump, find, findall, Q

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.dirname(HERE)
CACHE = os.path.join(HERE, 'audit', 'jlc', 'easyeda_cache')
LIB = os.path.join(PRJ, 'FujiNet-ISA.pretty')
MIL10 = 0.254

# the card edge's numbers (board_geom.py imports them)
FINGER_PITCH = 2.54
FINGER_W = 1.6
FINGER_L = 6.5
FINGER_SETBACK = 0.5          # the finger's outer end, in from the board edge (bevel)
FINGERS = 31


def finger_x(num):
    """x of finger num (1-31) about the row's centre: 1 at +38.1 (the bracket end), 31 at -38.1."""
    return round((16 - num) * FINGER_PITCH, 4)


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
                             y=round((float(fld[3]) - oy) * MIL10, 3), w=round(w, 3), h=round(h, 3),
                             drill=round(float(fld[9] or 0) * 2 * MIL10, 3)))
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


def isa_edge():
    name = 'ISA_8bit_CardEdge'
    fpr = head(name, '8-bit ISA (IBM PC / XT I/O channel) card edge: 2 x 31 gold fingers, 2.54 mm pitch, %.2f x %.2f mm, '
               'set back %.1f mm for a 45 degree bevel; A row (A1-A31) on F.Cu, the component side; B row on B.Cu; '
               'finger 1 at +x (the bracket end); origin on the board edge at the row\'s centre'
               % (FINGER_W, FINGER_L, FINGER_SETBACK),
               (0, -FINGER_L - 2.0), (0, -FINGER_L - 3.6), ['smd'], ref_layer='F.Fab')
    half = FINGER_PITCH * (FINGERS - 1) / 2
    yc = -(FINGER_SETBACK + FINGER_L / 2)
    for side, layer in (('A', 'F'), ('B', 'B')):
        for num in range(1, FINGERS + 1):
            fpr.append(['pad', Q('%s%d' % (side, num)), 'smd', 'rect', ['at', finger_x(num), yc],
                        ['size', FINGER_W, FINGER_L], ['layers', Q('%s.Cu' % layer), Q('%s.Mask' % layer)]])
    # fab: the finger field, the bevel line, pin-1 marks on both faces
    fpr.append(rect((-half - FINGER_PITCH, -FINGER_SETBACK - FINGER_L), (half + FINGER_PITCH, 0), 'F.Fab', 0.1))
    fpr.append(line((-half - FINGER_PITCH, -1.5), (half + FINGER_PITCH, -1.5), 'Dwgs.User', 0.1))
    fpr.append(['fp_text', 'user', Q('45 deg bevel'), ['at', 0, -1.0, 0], ['layer', Q('Dwgs.User')], font(0.6)])
    for layer, txt, mirror in (('F.SilkS', 'A1', False), ('B.SilkS', 'B1', True), ('F.SilkS', 'A31', False),
                               ('B.SilkS', 'B31', True)):
        x = finger_x(1 if txt.endswith('1') and len(txt) == 2 else FINGERS)
        eff = font(0.8)
        if mirror:
            eff.append(['justify', 'mirror'])
        fpr.append(['fp_text', 'user', Q(txt), ['at', x, -FINGER_SETBACK - FINGER_L - 1.0, 0], ['layer', Q(layer)], eff])
    fpr.append(rect((-half - FINGER_PITCH, -FINGER_SETBACK - FINGER_L - 0.25), (half + FINGER_PITCH, 0.25),
                    'F.CrtYd', 0.05))
    fpr.append(['embedded_fonts', 'no'])
    return name, fpr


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


def wroom1u():
    """The WROOM-1's footprint with the 1U's body: the same pads (datasheet Fig. 10-1 / 10-2), the body 18 x 19.2
    from the WROOM-1's bottom edge (y 12.75) up to y -6.45, no antenna keep-out; the U.FL near the top right."""
    src = parse(open(os.path.join(LIB, 'ESP32-S3-WROOM-1.kicad_mod')).read())
    name = 'ESP32-S3-WROOM-1U'
    out = ['footprint', Q(name)]
    top = -6.45
    for elem in src[2:]:
        if not isinstance(elem, list) or not elem:
            continue
        if elem[0] in ('zone', 'fp_line', 'fp_rect', 'fp_poly', 'fp_arc', 'fp_circle', 'model', 'uuid'):
            continue
        if elem[0] == 'fp_text' and str(elem[2]) not in ('${REFERENCE}', '%R'):
            continue
        elem = copy.deepcopy(elem)
        if elem[0] == 'descr':
            elem = ['descr', Q('ESP32-S3-WROOM-1U (U.FL antenna port), 18 x 19.2 x 3.2 mm, the WROOM-1 land pattern; '
                               'https://www.espressif.com/sites/default/files/documentation/'
                               'esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf')]
        if elem[0] == 'property' and elem[1] == 'Value':
            elem[2] = Q(name)
        out.append(elem)
    out.append(rect((-9.0, top), (9.0, 12.75), 'F.Fab', 0.1))
    for start, end in (((-9.12, top - 0.12), (9.12, top - 0.12)), ((-9.12, top - 0.12), (-9.12, -5.95)),
                       ((9.12, top - 0.12), (9.12, -5.95)), ((-9.12, 12.4), (-9.12, 12.87)),
                       ((9.12, 12.4), (9.12, 12.87)), ((-9.12, 12.87), (-7.7, 12.87)), ((7.7, 12.87), (9.12, 12.87))):
        out.append(line(start, end, 'F.SilkS', 0.12))
    out.append(['fp_circle', ['center', 6.0, -4.5], ['end', 7.0, -4.5], ['stroke', ['width', 0.1], ['type', 'solid']],
                ['fill', 'no'], ['layer', Q('F.Fab')]])
    out.append(['fp_text', 'user', Q('U.FL'), ['at', 6.0, -2.8, 0], ['layer', Q('F.Fab')], font(0.6)])
    out.append(rect((-9.75, top - 0.5), (9.75, 13.5), 'F.CrtYd', 0.05))
    out.append(model('ESP32-S3-WROOM-1U.step', (0, 0, 0), (0, 0, 0)))
    out.append(['embedded_fonts', 'no'])
    return name, out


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


def rp_sma_jack():
    """HJ-SMA858 (LCSC C2874825), a right-angle RP-SMA jack, through-hole: a 7 x 7 mm body on four legs, its
    barrel along +y from the body's face at y 3.5 (a 5.35 mm shank, then 3.1 mm of 1/4-36 thread, tip at y 13.0),
    the axis 6.6 mm above the board (EasyEDA's footprint and 3D model).  Pads from the EasyEDA footprint; the four
    legs are pad 2 (the symbol's shield)."""
    name = 'RP-SMA_HJ-SMA858_Horizontal'
    pads = easyeda('C2874825')
    assert sorted(int(p['num']) for p in pads) == [1, 2, 3, 4, 5]
    fpr = head(name, 'HJ-SMA858 (LCSC C2874825) right-angle RP-SMA jack, THT: 7 x 7 mm body, 9.5 mm barrel toward +y '
               '(shank then 3.1 mm of thread), axis 6.6 mm up; pad 1 centre pin, pads 2 the legs', (0, -4.8), (0, 14.2),
               ['through_hole'])
    fpr.append(rect((-3.5, -3.5), (3.5, 3.5), 'F.Fab', 0.1))
    fpr.append(rect((-2.675, 3.5), (2.675, 13.0), 'F.Fab', 0.1))
    fpr.append(line((-1.2, -3.9), (1.2, -3.9), 'F.SilkS', 0.12))
    fpr.append(rect((-4.1, -4.1), (4.1, 13.3), 'F.CrtYd', 0.05))
    for pad in sorted(pads, key=lambda p: int(p['num'])):
        fpr.append(['pad', Q('1' if pad['num'] == '1' else '2'), 'thru_hole', 'circle', ['at', pad['x'], pad['y']],
                    ['size', pad['w'], pad['w']], ['drill', pad['drill']], ['layers', Q('*.Cu'), Q('*.Mask')]])
    fpr.append(model('RP-SMA_HJ-SMA858.step', (0, 0, 0), (0, 0, 0)))
    fpr.append(['embedded_fonts', 'no'])
    return name, fpr


def ufl():
    """Hirose U.FL-R-SMT-1 (LCSC C88374): the signal pad at +y, the two ground tabs at -y (pads from the EasyEDA
    footprint; the tabs are pad 2, the symbol's shield)."""
    name = 'U.FL_Hirose_U.FL-R-SMT-1'
    pads = easyeda('C88374')
    assert sorted(int(p['num']) for p in pads) == [1, 2, 3]
    fpr = head(name, 'Hirose U.FL-R-SMT-1 (LCSC C88374) U.FL socket: pad 1 the signal, pads 2 the ground tabs',
               (0, -2.8), (0, 2.6), ['smd'])
    fpr.append(rect((-1.3, -1.3), (1.3, 1.3), 'F.Fab', 0.1))
    fpr.append(rect((-2.25, -2.1), (2.25, 1.55), 'F.CrtYd', 0.05))
    for pad in sorted(pads, key=lambda p: int(p['num'])):
        fpr.append(['pad', Q('1' if pad['num'] == '1' else '2'), 'smd', 'rect', ['at', pad['x'], pad['y']],
                    ['size', pad['w'], pad['h']], ['layers', Q('F.Cu'), Q('F.Paste'), Q('F.Mask')]])
    fpr.append(model('U.FL_Hirose_U.FL-R-SMT-1.step', (0, 0, 0), (0, 0, 0)))
    fpr.append(['embedded_fonts', 'no'])
    return name, fpr


if __name__ == '__main__':
    for name, fpr in (isa_edge(), dip5(), sk6812side(), solder_jumper(), wroom1u(), sot583(), rp_sma_jack(), ufl()):
        open(os.path.join(LIB, name + '.kicad_mod'), 'w').write(dump(fpr) + '\n')
        print('wrote', name)
