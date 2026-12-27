#!/usr/bin/env python3
"""One-time: build FujiNet-S100.pretty/TF-SMD_TF-015.kicad_mod from the
EasyEDA footprint of LCSC C113206 (SOFNG TF-015), as fetched by
`easyeda2kicad --lcsc_id C113206 --footprint --3d`.

Changes vs. the EasyEDA export: the two plastic locating posts become NPTH,
the courtyard is enlarged to cover every pad, silk is kept, the 3D model
points at ${KIPRJMOD}/3d/TF-015.step, offset so its pegs sit in the NPTHs
(easyeda2kicad's own offset is not carried over).  Card inserts from +Y.
Usage: make_tf015_fp.py <easyeda .pretty dir>
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexpr import parse, dump, find, findall, Q

src = os.path.join(sys.argv[1], 'TF-SMD_TF-015.kicad_mod')
prj = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tree = parse(open(src).read())
TITLE_Y = lambda *args: ['effects', ['font', ['size', 1, 1], ['thickness', 0.15]]]
out = ['footprint', Q('TF-SMD_TF-015'), ['version', 20241229], ['generator', Q('fujinet_gen')],
       ['generator_version', Q('1.0')], ['layer', Q('F.Cu')],
       ['descr', Q('SOFNG TF-015 microSD push-push (LCSC C113206); card inserts from +Y')],
       ['property', Q('Reference'), Q('REF**'), ['at', 0, -7.4, 0], ['layer', Q('F.SilkS')], TITLE_Y()],
       ['property', Q('Value'), Q('TF-SMD_TF-015'), ['at', 0, 10.8, 0], ['layer', Q('F.Fab')], TITLE_Y()],
       ['attr', 'smd']]
for fp_line in findall(tree, 'fp_line'):
    if find(fp_line, 'layer')[1] != 'F.SilkS':
        continue
    sval, elem = find(fp_line, 'start'), find(fp_line, 'end')
    if sval[1:] == elem[1:]:
        continue
    out.append(['fp_line', ['start', float(sval[1]), float(sval[2])], ['end', float(elem[1]), float(elem[2])],
                ['stroke', ['width', 0.12], ['type', 'solid']], ['layer', Q('F.SilkS')]])
out.append(['fp_rect', ['start', -8.75, -6.4], ['end', 8.75, 9.8],
            ['stroke', ['width', 0.05], ['type', 'solid']], ['fill', 'no'], ['layer', Q('F.CrtYd')]])
out.append(['fp_rect', ['start', -7.3, -4.2], ['end', 7.5, 9.55],
            ['stroke', ['width', 0.1], ['type', 'solid']], ['fill', 'no'], ['layer', Q('F.Fab')]])
out.append(['fp_text', 'user', Q('card slot'), ['at', 0, 8.5, 0], ['layer', Q('F.Fab')], TITLE_Y()])
for pad in findall(tree, 'pad'):
    num, kind = str(pad[1]), pad[2]
    at_node, size = find(pad, 'at'), find(pad, 'size')
    xpos, ypos = float(at_node[1]), float(at_node[2])
    if kind == 'thru_hole':
        dval = float(find(pad, 'drill')[1])
        out.append(['pad', Q(''), 'np_thru_hole', 'circle', ['at', xpos, ypos], ['size', dval, dval], ['drill', dval],
                    ['layers', Q('*.Cu'), Q('*.Mask')]])
    else:
        out.append(['pad', Q(num), 'smd', 'rect', ['at', xpos, ypos], ['size', float(size[1]), float(size[2])],
                    ['layers', Q('F.Cu'), Q('F.Paste'), Q('F.Mask')]])
# the LCSC model's origin is the card center on the peg line, not this footprint's origin:
# its pegs (+/-4, 0) go onto the footprint's (-4.9, 5.5) / (3.1, 5.5) (3D offset: +y is up)
out.append(['model', Q('${KIPRJMOD}/3d/TF-015.step'), ['offset', ['xyz', -0.9, -5.5, 0]],
            ['scale', ['xyz', 1, 1, 1]], ['rotate', ['xyz', 0, 0, 0]]])
open(os.path.join(prj, 'FujiNet-S100.pretty', 'TF-SMD_TF-015.kicad_mod'), 'w').write(dump(out) + '\n')
print('ok')
