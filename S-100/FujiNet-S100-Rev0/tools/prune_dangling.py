#!/usr/bin/env python3
"""Tidy the routed board's dead ends, locked copper included, after the finisher: an RP escape via or a lane tap
whose net the routers joined elsewhere, and the track tail it leaves; a supply lane's second via (stubs drawn
before the gen_pcb fix ended at the first); one of two same-net vias closer than the hole-to-hole rule.  Every
change is kept only if KiCad still finds every net joined.

Usage: python3 tools/prune_dangling.py [board]"""
import json, math, os, subprocess, sys, tempfile, uuid
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexpr import parse, dump, find, Q
import gen_pcb as gen_pcb

PCB = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else gen_pcb.PCB
SUPPLY = ()   # (FujiNet-ZX Rev0's edge supply lanes: none here)
DRC_JSON = os.path.join(tempfile.gettempdir(), 'fujinet-s100-rev0-prune-%d.json' % os.getpid())


def drc():
    subprocess.run(['kicad-cli', 'pcb', 'drc', '--format', 'json', '-o', DRC_JSON, PCB], capture_output=True)
    return json.load(open(DRC_JSON))


def uid(elem):
    uuid_node = find(elem, 'uuid')
    return str(uuid_node[1]) if uuid_node else None


def main():
    dval = drc()
    base_open = len(dval.get('unconnected_items', []))
    tree = parse(open(PCB).read())
    vias = [elem for elem in tree if isinstance(elem, list) and elem and elem[0] == 'via']
    joined = removed = 0
    # 1. supply lanes: join a dangling second via to the first, 1.4 mm north, on the stub's layer
    for val in dval['violations']:
        if val['type'] != 'via_dangling':
            continue
        item = val['items'][0]
        if not any(num in item['description'] for num in SUPPLY):
            continue
        xpos, ypos = item['pos']['x'], item['pos']['y']
        net = item['description'].split('[')[1].split(']')[0]
        first = [via for via in vias if abs(float(find(via, 'at')[1]) - xpos) < 0.01 and abs(float(find(via, 'at')[2]) - (ypos - 1.4)) < 0.05]
        stub = [elem for elem in tree if isinstance(elem,
                                                    list) and elem and elem[0] == 'segment' and float(find(elem,
                                                                                                           'width')[1]) >= 0.99
                and any(abs(float(find(elem, kval)[1]) - xpos) < 0.01 and abs(float(find(elem, kval)[2]) - (ypos - 1.4)) < 0.05 for kval in ('start', 'end'))]
        if first and stub:
            netq = find(first[0], 'net')[1]
            tree.append(['segment', ['start', xpos, round(ypos - 1.4, 4)], ['end', xpos, ypos], ['width', 1.0],
                         ['layer', find(stub[0], 'layer')[1]], ['locked', 'yes'], ['net', netq], ['uuid', Q(str(uuid.uuid4()))]])
            joined += 1
    open(PCB, 'w').write(dump(tree) + '\n')
    # 2. dangling vias and the track tails they leave, until none
    for _unused in range(8):
        dval = drc()
        ids = {item['uuid'] for val in dval['violations'] if val['type'] in ('via_dangling', 'track_dangling') for item in val['items']}
        if not ids:
            break
        tree = parse(open(PCB).read())
        keep = [elem for elem in tree if not (isinstance(elem, list) and elem and elem[0] in ('via',
                                                                                              'segment') and uid(elem) in ids)]
        removed += len(tree) - len(keep)
        open(PCB, 'w').write(dump(keep) + '\n')
    # 3. same-net vias too close: drop one if every net stays joined
    dval = drc()
    for val in dval['violations']:
        if val['type'] != 'hole_to_hole' or len(val['items']) != 2:
            continue
        nets = [item['description'].split('[')[1].split(']')[0] if '[' in item['description'] else None for item in val['items']]
        if nets[0] != nets[1] or not nets[0]:
            continue
        snapshot = open(PCB).read()
        for item in val['items']:
            tree = parse(snapshot)
            tree2 = [elem for elem in tree if not (isinstance(elem,
                                                              list) and elem and elem[0] == 'via' and uid(elem) == item['uuid'])]
            open(PCB, 'w').write(dump(tree2) + '\n')
            if len(drc().get('unconnected_items', [])) <= base_open:
                removed += 1
                break
            open(PCB, 'w').write(snapshot)
    after = len(drc().get('unconnected_items', []))
    print('prune_dangling: %d supply vias joined, %d dead-end items removed; unconnected %d -> %d'
          % (joined, removed, base_open, after))
    return 0 if after <= base_open else 1


if __name__ == '__main__':
    sys.exit(main())
