#!/usr/bin/env python3
"""Write the stock-KiCad-style footprints no installed library provides here:
SOT-23-5 (AP2112K LDO) and the assembly fiducial.  Pad geometry follows the
KiCad Package_TO_SOT_SMD / Package_SO generators (IPC-7351 nominal).

Usage: python3 tools/make_fp_extra.py
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexpr import dump, Q

PRJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
font = lambda sval=1.0: ['effects', ['font', ['size', sval, sval], ['thickness', 0.15 if sval >= 1 else 0.1]]]


def line(first, second, layer, width):
    return ['fp_line', ['start', *first], ['end', *second], ['stroke', ['width', width], ['type', 'solid']],
            ['layer', Q(layer)]]


def rect(first, second, layer, width):
    return ['fp_rect', ['start', *first], ['end', *second], ['stroke', ['width', width], ['type', 'solid']],
            ['fill', 'no'],
            ['layer', Q(layer)]]


def footprint(name, descr, tags, pads, body, crt, silk, model):
    """pads: [(num, x, y, w, h)]; body/crt: (x0, y0, x1, y1); silk: list of lines."""
    bx0, by0, bx1, by1 = body
    footprint2 = ['footprint', Q(name), ['version', 20241229], ['generator', Q('fujinet_gen')],
                  ['generator_version', Q('1.0')], ['layer', Q('F.Cu')], ['descr', Q(descr)], ['tags', Q(tags)],
                  ['property', Q('Reference'), Q('REF**'), ['at', 0, by0 - 1.2, 0], ['layer', Q('F.SilkS')], font()],
                  ['property', Q('Value'), Q(name), ['at', 0, by1 + 1.2, 0], ['layer', Q('F.Fab')], font()],
                  ['property', Q('Footprint'), Q(''), ['at', 0, 0, 0], ['layer', Q('F.Fab')], ['hide', 'yes'], font()],
                  ['property', Q('Datasheet'), Q(''), ['at', 0, 0, 0], ['layer', Q('F.Fab')], ['hide', 'yes'], font()],
                  ['property', Q('Description'), Q(''), ['at', 0, 0, 0], ['layer', Q('F.Fab')], ['hide', 'yes'],
                   font()],
                  ['attr', 'smd'],
                  rect((bx0, by0), (bx1, by1), 'F.Fab', 0.1),
                  line((bx0, by0 + 1.0), (bx0 + 1.0, by0), 'F.Fab', 0.1),   # pin-1 chamfer
                  rect((crt[0], crt[1]), (crt[2], crt[3]), 'F.CrtYd', 0.05),
                  ['fp_text', 'user', Q('${REFERENCE}'), ['at', 0, 0, 0], ['layer', Q('F.Fab')], font(0.8)]]
    footprint2 += [line(first, second, 'F.SilkS', 0.12) for first, second in silk]
    for num, xpos, ypos, width, height in pads:
        footprint2.append(['pad', Q(str(num)), 'smd', 'roundrect', ['at', xpos, ypos], ['size', width, height],
                           ['layers', Q('F.Cu'), Q('F.Paste'), Q('F.Mask')], ['roundrect_rratio', 0.25]])
    footprint2.append(['model', Q('${KIPRJMOD}/3d/' + model), ['offset', ['xyz', 0, 0, 0]],
                       ['scale', ['xyz', 1, 1, 1]], ['rotate', ['xyz', 0, 0, 0]]])
    footprint2.append(['embedded_fonts', 'no'])
    return footprint2


def sot23_5():
    pads = [(1, -1.1, -0.95, 1.06, 0.65), (2, -1.1, 0, 1.06, 0.65), (3, -1.1, 0.95, 1.06, 0.65),
            (4, 1.1, 0.95, 1.06, 0.65), (5, 1.1, -0.95, 1.06, 0.65)]
    silk = [((-0.9, -1.56), (0.9, -1.56)), ((-0.9, 1.56), (0.9, 1.56)), ((-1.75, -1.56), (-0.9, -1.56))]
    return footprint('SOT-23-5', 'SOT-23-5, 5 pin, 0.95 mm pitch (KiCad Package_TO_SOT_SMD geometry)',
                     'SOT-23-5', pads, (-0.8, -1.45, 0.8, 1.45), (-1.9, -1.7, 1.9, 1.7), silk, 'SOT-23-5.step')


def soic8():
    yvals = (-1.905, -0.635, 0.635, 1.905)
    pads = [(idx + 1, -2.475, yval, 1.95, 0.6) for idx, yval in enumerate(yvals)] + \
           [(8 - idx, 2.475, yval, 1.95, 0.6) for idx, yval in enumerate(yvals)]
    silk = [((-1.95, -2.56), (1.95, -2.56)), ((-1.95, 2.56), (1.95, 2.56)), ((-3.45, -2.56), (-1.95, -2.56))]
    return footprint('SOIC-8_3.9x4.9mm_P1.27mm', 'SOIC, 8 Pin, 3.9 x 4.9 mm body, 1.27 mm pitch (KiCad Package_SO geometry)',
                     'SOIC SO', pads, (-1.95, -2.45, 1.95, 2.45), (-3.7, -2.7, 3.7, 2.7), silk,
                     'SOIC-8_3.9x4.9mm_P1.27mm.step')


def fiducial():
    """Fiducial_1mm_Mask2mm: 1 mm bare copper dot, 2 mm mask opening, no paste (KiCad Fiducial library geometry)."""
    name = 'Fiducial_1mm_Mask2mm'
    return ['footprint', Q(name), ['version', 20241229], ['generator', Q('fujinet_gen')],
            ['generator_version', Q('1.0')], ['layer', Q('F.Cu')],
            ['descr', Q('Circular Fiducial, 1mm bare copper, 2mm solder mask opening')], ['tags', Q('fiducial')],
            ['property', Q('Reference'), Q('REF**'), ['at', 0, -2.0, 0], ['layer', Q('F.SilkS')], ['hide', 'yes'],
             font()],
            ['property', Q('Value'), Q(name), ['at', 0, 2.0, 0], ['layer', Q('F.Fab')], ['hide', 'yes'], font()],
            ['property', Q('Footprint'), Q(''), ['at', 0, 0, 0], ['layer', Q('F.Fab')], ['hide', 'yes'], font()],
            ['property', Q('Datasheet'), Q(''), ['at', 0, 0, 0], ['layer', Q('F.Fab')], ['hide', 'yes'], font()],
            ['property', Q('Description'), Q(''), ['at', 0, 0, 0], ['layer', Q('F.Fab')], ['hide', 'yes'], font()],
            ['attr', 'smd', 'board_only', 'exclude_from_pos_files', 'exclude_from_bom'],
            ['fp_circle', ['center', 0, 0], ['end', 1.25, 0], ['stroke', ['width', 0.05], ['type', 'solid']],
             ['fill', 'no'], ['layer', Q('F.CrtYd')]],
            ['pad', Q('1'), 'smd', 'circle', ['at', 0, 0], ['size', 1.0, 1.0], ['layers', Q('F.Cu'), Q('F.Mask')],
             ['solder_mask_margin', 0.5], ['clearance', 0.5]],   # keep the pour out of the mask opening
            ['embedded_fonts', 'no']]


if __name__ == '__main__':
    lib = os.path.join(PRJ, 'FujiNet-S100.pretty')
    for footprint2 in (sot23_5(), fiducial()):
        open(os.path.join(lib, str(footprint2[1]) + '.kicad_mod'), 'w').write(dump(footprint2) + '\n')
        print('wrote', footprint2[1])
