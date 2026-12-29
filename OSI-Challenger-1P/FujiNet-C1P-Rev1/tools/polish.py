#!/usr/bin/env python3
"""After rip_up.py: takes one signal net at a time off the routed board and routes it again on its own, with vias priced
at 4 mm of track, 0.2 mm tracks first.  The new route stays only if it is shorter by that measure and DRC is still clean.

Usage: python3 tools/polish.py BOARD [--rounds=N]
"""
import json, math, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROUNDS = int(next((arg.split('=')[1] for arg in sys.argv if arg.startswith('--rounds=')), 2))
import finish_route as F
from sexpr import parse, dump, find
from tmpdir import tmp
PCB, VIA_MM = F.PCB, 4.0
SKIP = {'GND', '+5V', '+3V3', '+3V3_RP', '+1V1', 'PGND', 'DVDD', 'VBUS'}
F.VIA_COST = VIA_MM / F.RES


def is_net(item, net):
    return isinstance(item, list) and item and item[0] in ('segment', 'via') and str(find(item, 'net')[1]) == net


def cost(board, net):
    total, vias = 0.0, 0
    for item in board:
        if is_net(item, net):
            if item[0] == 'via':
                vias += 1
            else:
                one, two = find(item, 'start'), find(item, 'end')
                total += math.dist((float(one[1]), float(one[2])), (float(two[1]), float(two[2])))
    return total + VIA_MM * vias, total, vias


def drc():
    """(errors, open links)"""
    out = tmp('polish.json')
    subprocess.run(['kicad-cli', 'pcb', 'drc', '--refill-zones', '--severity-error', '--format', 'json', '-o', out, PCB], capture_output=True)
    got = json.load(open(out))
    return len(got['violations']), len(got['unconnected_items'])


def again(net, neck):
    """True when the net came back whole."""
    F.NECK, F.WIDTH['Default'], F.CLEAR['Default'] = neck, 0.15 if neck else 0.2, 0.12 if neck else 0.15
    for _ in range(12):
        todo = [pair for pair in F.drc_unconnected() if pair[0][0] == net]
        if not todo:
            return True
        one, two = min(todo, key=lambda ab: abs(ab[0][1] - ab[1][1]) + abs(ab[0][2] - ab[1][2]))
        board = parse(open(PCB).read())
        items = F.route_one(board, net, one, two)[0] or F.route_one(board, net, one, two, margin=30)[0]
        if items is None:
            return False
        last = max(num for num, item in enumerate(board) if isinstance(item, list) and item and item[0] in ('segment', 'via', 'footprint'))
        board[last + 1:last + 1] = items
        open(PCB, 'w').write(dump(board) + '\n')
    return False


def main():
    for turn in range(ROUNDS):
        board = parse(open(PCB).read())
        nets = {str(find(item, 'net')[1]) for item in board if isinstance(item, list) and item and item[0] in ('segment', 'via')
                and not find(item, 'locked')}
        nets = sorted((net for net in nets if net.rsplit('/', 1)[-1] not in SKIP), key=lambda net: -cost(board, net)[2])
        better = 0
        for net in nets:
            snapshot = open(PCB).read()
            board = parse(snapshot)
            old = cost(board, net)
            for neck in (False, True):
                open(PCB, 'w').write(dump([item for item in board if not (is_net(item, net) and not find(item, 'locked'))]) + '\n')
                if again(net, neck):
                    subprocess.run([sys.executable, os.path.join(HERE, 'clean_copper.py'), PCB], capture_output=True)
                    new = cost(parse(open(PCB).read()), net)
                    if new[0] < old[0] - 0.5 and drc() == (0, 0):
                        print('polish: %s %.0f mm, %d vias -> %.0f mm, %d vias' % ((net,) + old[1:] + new[1:]), flush=True)
                        better += 1
                        break
            else:
                open(PCB, 'w').write(snapshot)
        print('polish: round %d, %d of %d nets better' % (turn + 1, better, len(nets)), flush=True)
        if not better:
            break


if __name__ == '__main__':
    main()
