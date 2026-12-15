#!/usr/bin/env python3
"""Bring the routed board's net names and footprint sheet links in step with the schematic without
touching any copper or position: for a redraw that moves parts between sheets or changes the path KiCad
gives a net (/c1p-bus/RP_A0 -> /RP_A0).  Every net keeps its design.py name (the last path element,
gen_pcb.canon), so only names change, never what connects to what.  The schematic is regenerated first
(tools/gen_sch.py); DRC with --schematic-parity then proves the two agree.

Usage: python3 tools/renet_board.py      (no change when the board already matches)
"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexpr import parse, dump, find, findall, Q
import design as design
import gen_sch
import gen_pcb as gen_pcb

if not os.path.exists(gen_pcb.PCB):
    raise SystemExit('renet_board: no board')
board = parse(open(gen_pcb.PCB).read())
pads = gen_pcb.schematic_netlist()                 # (ref, pad) -> the schematic's net name
gen_pcb.NETLIST.update(pads)
new_name = {}                                # the board's net name -> the schematic's


def rename(old):
    if old not in new_name:
        found = re.match(r'unconnected-\((\D+\d+)[A-Z]?-.*-Pad([^)]+)\)$', old)   # named by its pad, with
        new = pads.get(found.groups()) if found else gen_pcb.FULL.get(gen_pcb.canon(old))         # the unit letter of the day
        if new is None:
            raise SystemExit('renet_board: the schematic has no net for %s' % old)
        new_name[old] = new
    return new_name[old]


def walk(elem):
    if not isinstance(elem, list) or not elem:
        return
    if elem[0] == 'net' and len(elem) == 2 and not isinstance(elem[1], list):
        if str(elem[1]):
            elem[1] = Q(rename(str(elem[1])))
        return
    for xpos in elem[1:]:
        walk(xpos)


walk(board)
if len(set(new_name.values())) != len(new_name):
    raise SystemExit('renet_board: two board nets would merge')
# every pad now carries the schematic's net for it
bad = []
moved = 0
syms = gen_sch.load_symbols()
for footprint in findall(board, 'footprint'):
    ref = next(str(pnt[2]) for pnt in findall(footprint, 'property') if str(pnt[1]) == 'Reference')
    part = design.BY_REF.get(ref)
    if not part:
        continue                             # mounting holes, fiducials
    for pad in findall(footprint, 'pad'):
        net_node = find(pad, 'net')
        want = pads.get((ref, str(pad[1])))
        if (str(net_node[1]) if net_node else None) != want and not (net_node is None and want is None):
            bad.append('%s pad %s: %s, schematic %s' % (ref, pad[1], net_node[1] if net_node else None, want))
    stem, unit = gen_pcb.fp_sheet_unit(part, syms)
    link = {'path': '/%s/%s' % (gen_sch.uid('sheet', stem), gen_sch.uid(stem, part.ref, unit)),
            'sheetname': '/%s/' % stem, 'sheetfile': stem + '.kicad_sch'}
    for key, val in link.items():
        elem = find(footprint, key)
        if str(elem[1]) != val:
            elem[1] = Q(val)
            moved += key == 'path'
if bad:
    raise SystemExit('renet_board: pads off the schematic:\n  ' + '\n  '.join(bad[:20]))
changed = {obj: num for obj, num in new_name.items() if obj != num}
open(gen_pcb.PCB, 'w').write(dump(board) + '\n')
print('renet_board: %d nets renamed, %d footprints moved to another sheet' % (len(changed), moved))
