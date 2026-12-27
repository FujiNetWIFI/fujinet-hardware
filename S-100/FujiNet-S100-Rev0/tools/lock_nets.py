#!/usr/bin/env python3
"""Lock every track and via of the given nets (after an unlocked pre-route with PRE_RIPUP=1), so Freerouting keeps them.

Usage: python3 tools/lock_nets.py NET[,NET...] [board]"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexpr import parse, dump, find
import gen_pcb as gen_pcb

nets = set(sys.argv[1].split(','))
pcb = sys.argv[2] if len(sys.argv) > 2 else gen_pcb.PCB
tree = parse(open(pcb).read())
num = 0
for elem in tree:
    if isinstance(elem, list) and elem and elem[0] in ('segment', 'via', 'arc') and find(elem, 'net') \
            and str(find(elem, 'net')[1]) in nets and not find(elem, 'locked'):
        kval = next(idx for idx, xpos in enumerate(elem) if isinstance(xpos, list) and xpos and xpos[0] == 'net')
        elem.insert(kval, ['locked', 'yes'])
        num += 1
open(pcb, 'w').write(dump(tree) + '\n')
print('lock_nets: %d items locked on %d nets' % (num, len(nets)))
