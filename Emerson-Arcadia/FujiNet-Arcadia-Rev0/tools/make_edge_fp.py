#!/usr/bin/env python3
"""Write FujiNet-Arcadia.pretty/Arcadia_Cart_Edge_30.kicad_mod.

Emerson Arcadia 2001 cartridge edge: 30 gold fingers, 15 per face, 2.54 mm pitch (geometry and its
sources: tools/edge_geom.py, PROVISIONAL until measured on a real cart).

Footprint frame = board frame at rotation 0: local y = 0 is the insertion edge, -y points into the
board, +x is to the right looking at the parts (F.Cu) side.

  F.Cu (parts side, toward the TV):  odd pins 1, 3, ... 29
  B.Cu (label face, toward the player): even pins 2, 4, ... 30, each directly behind the odd pin before it
  pin 1 at the left seen from F.Cu when edge_geom.PIN1_LEFT, else at the right

Each land continues as a neck under solder mask to y = -NECK_Y1, past the rule area gen_pcb.py
keeps over the finger field (no tracks, vias or pour between fingers), so the routers connect
above it.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexpr import dump, Q
import edge_geom as EG

NAME = 'Arcadia_Cart_Edge_30'
F = lambda: ['effects', ['font', ['size', 1, 1], ['thickness', 0.15]]]
HALF = (EG.N_PER_FACE - 1) / 2 * EG.PITCH + EG.LAND_W / 2 + 0.3     # courtyard half-width

fp = ['footprint', Q(NAME), ['version', 20241229], ['generator', Q('fujinet_gen')],
      ['generator_version', Q('1.0')], ['layer', Q('F.Cu')],
      ['descr', Q('Emerson Arcadia 2001 cartridge edge: 2x15 gold fingers, 0.100in pitch, %gx%gmm, %gmm from '
                  'the edge. F.Cu = odd pins (toward the TV), B.Cu = even pins (label face), pin 2 behind '
                  'pin 1. Order ENIG + gold fingers + 30deg bevel. PROVISIONAL geometry (tools/edge_geom.py).'
                  % (EG.LAND_W, EG.LAND_Y1 - EG.LAND_Y0, EG.LAND_Y0))],
      ['tags', Q('emerson arcadia 2001 cartridge edge connector gold finger')],
      ['property', Q('Reference'), Q('REF**'), ['at', 0, -(EG.NECK_Y1 + 2.0), 0], ['layer', Q('F.SilkS')],
       ['hide', 'yes'], F()],
      ['property', Q('Value'), Q(NAME), ['at', 0, -(EG.NECK_Y1 + 3.3), 0], ['layer', Q('F.Fab')], F()],
      ['attr', 'smd', 'exclude_from_pos_files', 'exclude_from_bom'],
      ['fp_line', ['start', -EG.TAB_W / 2, 0], ['end', EG.TAB_W / 2, 0], ['stroke', ['width', 0.12], ['type', 'solid']],
       ['layer', Q('F.Fab')]]]
for layer in ('F', 'B'):
    fp.append(['fp_rect', ['start', -HALF, 0.0], ['end', HALF, -(EG.NECK_Y1 + 0.3)],
               ['stroke', ['width', 0.05], ['type', 'solid']], ['fill', 'no'], ['layer', Q(layer + '.CrtYd')]])
for pin in range(1, 31):
    x = EG.finger_x(pin)
    layer = EG.finger_layer(pin)[0]
    n = Q(str(pin))
    fp.append(['pad', n, 'smd', 'rect', ['at', x, -(EG.LAND_Y0 + EG.LAND_Y1) / 2],
               ['size', EG.LAND_W, EG.LAND_Y1 - EG.LAND_Y0], ['layers', Q(layer + '.Cu'), Q(layer + '.Mask')],
               ['solder_mask_margin', 0.05]])
    ny0 = EG.LAND_Y1 - 0.3
    fp.append(['pad', n, 'smd', 'rect', ['at', x, -(ny0 + EG.NECK_Y1) / 2], ['size', EG.NECK_W, EG.NECK_Y1 - ny0],
               ['layers', Q(layer + '.Cu')]])
# pin-number markers at both ends of each row (B.Cu text mirrored, read from the label face)
ty = -(EG.NECK_Y1 + 0.9)
for pin in (1, 29):
    fp.append(['fp_text', 'user', Q(str(pin)), ['at', EG.finger_x(pin), ty, 0], ['layer', Q('F.SilkS')],
               ['effects', ['font', ['size', 0.8, 0.8], ['thickness', 0.12]]]])
for pin in (2, 30):
    fp.append(['fp_text', 'user', Q(str(pin)), ['at', EG.finger_x(pin), ty, 0], ['layer', Q('B.SilkS')],
               ['effects', ['font', ['size', 0.8, 0.8], ['thickness', 0.12]], ['justify', 'mirror']]])
fp.append(['embedded_fonts', 'no'])
prj = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
open(os.path.join(prj, 'FujiNet-Arcadia.pretty', NAME + '.kicad_mod'), 'w').write(dump(fp) + '\n')
print('ok')
