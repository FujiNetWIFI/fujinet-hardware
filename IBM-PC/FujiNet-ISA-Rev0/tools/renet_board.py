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
import design as D
import gen_sch
import gen_pcb as G

if not os.path.exists(G.PCB):
    raise SystemExit('renet_board: no board')
board = parse(open(G.PCB).read())
pads = G.schematic_netlist()                 # (ref, pad) -> the schematic's net name
G.NETLIST.update(pads)
new_name = {}                                # the board's net name -> the schematic's


def rename(old):
    if old not in new_name:
        m = re.match(r'unconnected-\((\D+\d+)[A-Z]?-.*-Pad([^)]+)\)$', old)   # named by its pad, with
        new = pads.get(m.groups()) if m else G.FULL.get(G.canon(old))         # the unit letter of the day
        if new is None:
            raise SystemExit('renet_board: the schematic has no net for %s' % old)
        new_name[old] = new
    return new_name[old]


def walk(e):
    if not isinstance(e, list) or not e:
        return
    if e[0] == 'net' and len(e) == 2 and not isinstance(e[1], list):
        if str(e[1]):
            e[1] = Q(rename(str(e[1])))
        return
    for x in e[1:]:
        walk(x)


walk(board)
if len(set(new_name.values())) != len(new_name):
    raise SystemExit('renet_board: two board nets would merge')
# every pad now carries the schematic's net for it
bad = []
moved = 0
syms = gen_sch.load_symbols()
for fp in findall(board, 'footprint'):
    ref = next(str(p[2]) for p in findall(fp, 'property') if str(p[1]) == 'Reference')
    part = D.BY_REF.get(ref)
    if not part:
        continue                             # mounting holes, fiducials
    for pad in findall(fp, 'pad'):
        n = find(pad, 'net')
        want = pads.get((ref, str(pad[1])))
        if (str(n[1]) if n else None) != want and not (n is None and want is None):
            bad.append('%s pad %s: %s, schematic %s' % (ref, pad[1], n[1] if n else None, want))
    stem, u = G.fp_sheet_unit(part, syms)
    link = {'path': '/%s/%s' % (gen_sch.uid('sheet', stem), gen_sch.uid(stem, part.ref, u)),
            'sheetname': '/%s/' % stem, 'sheetfile': stem + '.kicad_sch'}
    for k, v in link.items():
        e = find(fp, k)
        if str(e[1]) != v:
            e[1] = Q(v)
            moved += k == 'path'
if bad:
    raise SystemExit('renet_board: pads off the schematic:\n  ' + '\n  '.join(bad[:20]))
changed = {o: n for o, n in new_name.items() if o != n}
open(G.PCB, 'w').write(dump(board) + '\n')
print('renet_board: %d nets renamed, %d footprints moved to another sheet' % (len(changed), moved))
