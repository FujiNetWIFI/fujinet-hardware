#!/usr/bin/env python3
"""Remove the router's copper that KiCad's DRC reports with an error (edge
clearance, annular ring, clearance, shorts): unlocked tracks and vias only,
so the finisher can redo those connections cleanly.

Usage: python3 tools/drc_fix.py [board]
"""
import json, os, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexpr import parse, dump, find
import gen_pcb as gen_pcb

PCB = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else gen_pcb.PCB
KINDS = ('copper_edge_clearance', 'annular_width', 'clearance', 'shorting_items', 'hole_clearance', 'track_dangling', 'via_dangling')


def main():
    fname = os.path.join(tempfile.gettempdir(), 'fujinet-s100-rev0-drcfix-%d.json' % os.getpid())
    subprocess.run(['kicad-cli', 'pcb', 'drc', '--refill-zones', '--format', 'json', '-o', fname, PCB], capture_output=True)
    data = json.load(open(fname))
    ids = {item['uuid'] for val in data.get('violations', []) if val['type'] in KINDS and val['severity'] == 'error'
           for item in val['items']}
    board = parse(open(PCB).read())
    keep, num = [], 0
    for elem in board:
        if isinstance(elem, list) and elem and elem[0] in ('segment', 'via') and find(elem, 'uuid') \
                and str(find(elem, 'uuid')[1]) in ids and not find(elem, 'locked'):
            num += 1
            continue
        keep.append(elem)
    open(PCB, 'w').write(dump(keep) + '\n')
    print('drc_fix: removed %d router items involved in DRC errors' % num)


if __name__ == '__main__':
    main()
