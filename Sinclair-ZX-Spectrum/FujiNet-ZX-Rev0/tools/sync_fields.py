#!/usr/bin/env python3
"""Bring the routed board's footprint fields (Value, MPN, Manufacturer, LCSC, Datasheet, Description) in
step with design.py without touching any copper or position: for a sourcing change (an MPN or LCSC code)
after the board was routed.  The schematic is regenerated first (tools/gen_sch.py); DRC with
--schematic-parity then proves the two agree.

Usage: python3 tools/sync_fields.py [--redraw=KEY,KEY]   (--redraw: those parts' silk / fab / courtyard
       drawing from the library too, after a footprint's drawing changed; never their pads)
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexpr import parse, dump, find, findall, Q
import design as design
import gen_sch

syms = gen_sch.load_symbols()
PCB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), design.PROJECT + '.kicad_pcb')
tree = parse(open(PCB).read())
num = 0
for footprint in findall(tree, 'footprint'):
    ref = next(str(pnt[2]) for pnt in findall(footprint, 'property') if str(pnt[1]) == 'Reference')
    part = design.BY_REF.get(ref)
    if not part:
        continue
    datasheet = part.ds or next((str(prop[2]) for prop in findall(syms[part.lib_id],
                                                                  'property') if prop[1] == 'Datasheet'), '')
    want = {'Value': part.value, 'MPN': part.mpn, 'Manufacturer': part.mfr, 'LCSC': part.lcsc,
            'Datasheet': datasheet, 'Description': part.desc}
    for prop in findall(footprint, 'property'):
        kval = str(prop[1])
        if kval in want and want[kval] and str(prop[2]) != want[kval]:
            prop[2] = Q(want[kval])
            num += 1
# footprint graphics (silk / fab / courtyard, never pads) from the library, for footprints whose drawing
# changed after routing; and the board's gr_text items from gen_pcb
import gen_pcb as gen_pcb
REDRAW = next((first.split('=', 1)[1].split(',') for first in sys.argv[1:] if first.startswith('--redraw=')), [])
gitem = 0
for footprint in findall(tree, 'footprint'):
    ref = next(str(pnt[2]) for pnt in findall(footprint, 'property') if str(pnt[1]) == 'Reference')
    part = design.BY_REF.get(ref)
    if not part or part.key not in REDRAW:
        continue
    lib = gen_pcb.load_fp(part.footprint.split(':')[1])
    drawn = lambda elem: isinstance(elem, list) and elem and elem[0] in ('fp_line', 'fp_rect', 'fp_poly', 'fp_circle', 'fp_arc', 'fp_text')
    new = [elem for elem in lib if drawn(elem)]
    old = [elem for elem in footprint if drawn(elem)]
    strip = lambda elem: [xpos for xpos in elem if not (isinstance(xpos, list) and xpos and xpos[0] == 'uuid')]
    if [strip(elem) for elem in old] != [strip(elem) for elem in new]:
        footprint[:] = [elem for elem in footprint if not drawn(elem)]
        kval = next(idx for idx, elem in enumerate(footprint) if isinstance(elem, list) and elem and elem[0] == 'pad')
        footprint[kval:kval] = [list(elem) + [['uuid', gen_pcb.uid(ref, 'gfx', idx)]] for idx, elem in enumerate(new)]
        gitem += 1
gen_pcb.do_placement(gen_pcb.place)
tree = [elem for elem in tree if not (isinstance(elem, list) and elem and elem[0] == 'gr_text')]
kval = next(idx for idx, elem in enumerate(tree) if isinstance(elem, list) and elem and elem[0] == 'embedded_fonts')
tree[kval:kval] = gen_pcb.silk_texts()
open(PCB, 'w').write(dump(tree) + '\n')
print('sync_fields: %d footprint fields updated, %d footprints redrawn, board texts rewritten' % (num, gitem))
