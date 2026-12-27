#!/usr/bin/env python3
"""Build the footprints FujiNet-S100 Rev0 adds to its siblings' library, into FujiNet-S100.pretty:

  S100_CardEdge                      2 x 50 gold fingers at 0.125 inch, 1-50 on F.Cu, 51-100 on B.Cu behind them
  SW_DIP_SPSTx06 / x08_SMD_P2.54mm   SHOU HAN 2.54-6P / 8P TPGT: the family's lands (EasyEDA's 5- and 6-way footprints:
                                     1.1 x 2.2 mm at +-4.4 mm), switch k joins pins k and 2n+1-k
  TSSOP-14, D_SMB, Fuse_1812, C_1206  KiCad's stock land patterns, drawn here (the library is not installed)

Usage: python3 tools/make_fp_s100.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import board_geom as geom
from sexpr import dump, Q

LIB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'FujiNet-S100.pretty')


def font(size=1.0):
    return ['effects', ['font', ['size', size, size], ['thickness', round(0.15 * size, 3)]]]


def line(start, end, layer, width=0.12):
    return ['fp_line', ['start', *start], ['end', *end], ['stroke', ['width', width], ['type', 'solid']], ['layer', Q(layer)]]


def rect(start, end, layer, width=0.12):
    return ['fp_rect', ['start', *start], ['end', *end], ['stroke', ['width', width], ['type', 'solid']], ['fill', 'no'],
            ['layer', Q(layer)]]


def words(txt, xpos, ypos, layer, size, mirror=False):
    eff = font(size)
    if mirror:
        eff.append(['justify', 'mirror'])
    return ['fp_text', 'user', Q(txt), ['at', xpos, ypos, 0], ['layer', Q(layer)], eff]


def head(name, descr, ref_y, val_y, ref_layer='F.SilkS', attr=('smd',)):
    return ['footprint', Q(name), ['version', 20241229], ['generator', Q('fujinet_gen')], ['generator_version', Q('1.0')],
            ['layer', Q('F.Cu')], ['descr', Q(descr)],
            ['property', Q('Reference'), Q('REF**'), ['at', 0, ref_y, 0], ['layer', Q(ref_layer)], font()],
            ['property', Q('Value'), Q(name), ['at', 0, val_y, 0], ['layer', Q('F.Fab')], font()], ['attr', *attr]]


def pad(num, xpos, ypos, width, height, round_=0.25):
    return ['pad', Q(str(num)), 'smd', 'roundrect', ['at', xpos, ypos], ['size', width, height],
            ['layers', Q('F.Cu'), Q('F.Paste'), Q('F.Mask')], ['roundrect_rratio', round_]]


def model(fname, rot=0):
    return ['model', Q('${KIPRJMOD}/3d/' + fname), ['offset', ['xyz', 0, 0, 0]], ['scale', ['xyz', 1, 1, 1]],
            ['rotate', ['xyz', 0, 0, rot]]]


def edge():
    name = 'S100_CardEdge'
    fpr = head(name, 'S-100 (IEEE 696) card edge: 2 x 50 gold fingers, 3.175 mm pitch; pins 1-50 on the component side, west '
               'to east, 51-100 on the solder side behind them; origin on the tab\'s tip at the row\'s center; 45 degree bevel',
               -geom.FINGER_L - 2.4, -geom.FINGER_L - 4.0, 'F.Fab', ('smd', 'exclude_from_pos_files', 'exclude_from_bom', 'allow_soldermask_bridges'))
    y_c = -(geom.FINGER_SETBACK + geom.FINGER_L / 2)
    extra = geom.FINGER_WIDE - geom.FINGER_W
    for num in range(1, 2 * geom.FINGERS + 1):
        layer = 'F' if num <= geom.FINGERS else 'B'
        col = (num - 1) % geom.FINGERS + 1
        xpos, width = geom.finger_x(num), geom.FINGER_W
        if col in (1, geom.FINGERS):
            width, xpos = geom.FINGER_WIDE, xpos + (-extra / 2 if col == 1 else extra / 2)
        fpr.append(['pad', Q(str(num)), 'smd', 'rect', ['at', round(xpos, 4), y_c], ['size', width, geom.FINGER_L],
                    ['layers', Q(layer + '.Cu'), Q(layer + '.Mask')]])
    half = geom.TAB_W / 2
    # the mask opens over the whole finger field on both faces: no mask slivers between fingers, none in the connector
    for layer in ('F.Mask', 'B.Mask'):
        fpr.append(['fp_rect', ['start', -half, -geom.TAB_D], ['end', half, 0.2], ['stroke', ['width', 0], ['type', 'solid']],
                    ['fill', 'yes'], ['layer', Q(layer)]])
    fpr.append(rect((-half, -geom.FINGER_SETBACK - geom.FINGER_L), (half, 0), 'F.Fab', 0.1))
    fpr.append(rect((-half, -geom.FINGER_SETBACK - geom.FINGER_L - 0.3), (half, 0.25), 'F.CrtYd', 0.05))
    fpr.append(line((-half, -0.9), (half, -0.9), 'Dwgs.User', 0.1))
    fpr.append(words('45 deg bevel, both faces', 0, -1.6, 'Dwgs.User', 0.8))
    y_t = -geom.FINGER_SETBACK - geom.FINGER_L - 1.3
    for num in (1, 10, 20, 30, 40, 50):
        fpr.append(words(str(num), geom.finger_x(num), y_t, 'F.SilkS', 1.0))
        fpr.append(words(str(num + 50), geom.finger_x(num), y_t, 'B.SilkS', 1.0, True))
    return name, fpr


def dip(ways, step):
    name = 'SW_DIP_SPSTx0%d_SMD_P2.54mm' % ways
    half = 1.27 * ways
    fpr = head(name, 'SHOU HAN 2.54-%dP TPGT %d-way SMD DIP switch, 2.54 mm; switch k joins pins k and %d-k; ON toward the '
               'high-numbered pins (north), the numbered side is pins 1-%d' % (ways, ways, 2 * ways + 1, ways), -6.9, 7.0)
    for num in range(1, ways + 1):
        xpos = round((num - (ways + 1) / 2) * 2.54, 3)
        fpr.append(pad(num, xpos, 4.4, 1.1, 2.2, 0.1))
        fpr.append(pad(2 * ways + 1 - num, xpos, -4.4, 1.1, 2.2, 0.1))
        fpr.append(words(str(num), xpos, 6.5, 'F.SilkS', 0.9))
    fpr.append(rect((-half, -3.1), (half, 3.1), 'F.Fab', 0.1))
    fpr.append(rect((-half - 0.12, -3.22), (half + 0.12, 3.22), 'F.SilkS'))
    fpr.append(words('ON', -half - 1.5, -2.4, 'F.SilkS', 0.9))
    fpr.append(rect((-half - 0.38, -5.8), (half + 0.38, 5.8), 'F.CrtYd', 0.05))
    fpr.append(model(step))
    return name, fpr


def tssop14():
    name = 'TSSOP-14_4.4x5mm_P0.65mm'
    fpr = head(name, 'TSSOP, 14 pin, 4.4 x 5.0 mm, 0.65 mm pitch (KiCad Package_SO land pattern)', -3.45, 3.45)
    for kdx in range(7):
        fpr.append(pad(kdx + 1, -2.8625, round(-1.95 + 0.65 * kdx, 3), 1.475, 0.4))
        fpr.append(pad(14 - kdx, 2.8625, round(-1.95 + 0.65 * kdx, 3), 1.475, 0.4))
    fpr += [rect((-2.2, -2.5), (2.2, 2.5), 'F.Fab', 0.1), line((-2.2, -2.61), (2.2, -2.61), 'F.SilkS'),
            line((-2.2, 2.61), (2.2, 2.61), 'F.SilkS'), line((-3.6, -2.4), (-3.2, -2.6), 'F.SilkS', 0.25),
            rect((-3.85, -2.75), (3.85, 2.75), 'F.CrtYd', 0.05), model(name + '.step')]
    return name, fpr


def chip(name, descr, x_pad, width, height, body, crt, mark=False):
    fpr = head(name, descr, -crt[1] - 0.8, crt[1] + 0.8)
    fpr += [pad(1, -x_pad, 0, width, height, 0.15), pad(2, x_pad, 0, width, height, 0.15),
            rect((-body[0], -body[1]), body, 'F.Fab', 0.1), rect((-crt[0], -crt[1]), crt, 'F.CrtYd', 0.05)]
    silk = max(body[1], height / 2) + 0.14
    inner = x_pad if height / 2 + 0.3 < silk else x_pad - width / 2 - 0.2
    for sign in (-1, 1):
        fpr.append(line((-inner, sign * silk), (inner, sign * silk), 'F.SilkS'))
    if mark:
        fpr.append(line((-crt[0] + 0.05, -silk), (-crt[0] + 0.05, silk), 'F.SilkS'))
    fpr.append(model(name + '.step'))
    return name, fpr


def ejector_hole():
    name = 'EjectorHole_2.67mm_NPTH'
    fpr = head(name, 'IEEE 696 card ejector pin hole, 0.105 inch, unplated', -3.4, 3.4, 'F.Fab',
               ('exclude_from_pos_files', 'exclude_from_bom', 'allow_missing_courtyard'))
    fpr.append(['pad', Q(''), 'np_thru_hole', 'circle', ['at', 0, 0], ['size', geom.HOLE_D, geom.HOLE_D],
                ['drill', geom.HOLE_D], ['layers', Q('*.Cu'), Q('*.Mask')]])
    return name, fpr


if __name__ == '__main__':
    for name_, fpr_ in (ejector_hole(), edge(), dip(6, 'SW_DIP_SPSTx06_Slide_6.7x16.8mm_W8.61mm_P2.54mm_LowProfile.step'),
                        dip(8, 'SW_DIP_SPSTx08_Slide_6.7x21.88mm_W8.61mm_P2.54mm_LowProfile.step'), tssop14(),
                        chip('D_SMB', 'SMB (DO-214AA) diode, pad 1 the cathode (KiCad Diode_SMD land pattern)', 2.15, 2.5, 2.3,
                             (2.3, 2.0), (3.65, 2.25), True),
                        chip('Fuse_1812_4532Metric', 'Fuse 1812 (4532 metric), IPC-7351 nominal (KiCad Fuse land pattern)',
                             2.1375, 1.225, 3.35, (2.25, 1.6), (3.0, 1.95)),
                        chip('C_1206_3216Metric', 'Capacitor 1206 (3216 metric), IPC-7351 nominal (KiCad Capacitor_SMD land '
                             'pattern)', 1.475, 1.15, 1.8, (1.6, 0.8), (2.3, 1.15))):
        fpr_.append(['embedded_fonts', 'no'])
        open(os.path.join(LIB, name_ + '.kicad_mod'), 'w').write(dump(fpr_) + '\n')
        print('wrote', name_)
