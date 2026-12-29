#!/usr/bin/env python3
"""Negotiated rip-up and reroute: closes what Freerouting and finish_route.py leave open.

One open link at a time (one of the six shortest, at random), at 0.2 or 0.15 mm: a free path if there is one, else the
cheapest path through other nets' unlocked copper, ripping only the pieces in the way.  A net that keeps getting ripped
gets dearer, so the nets settle.  Copper that breaks DRC goes and is routed again.  Works on the board in place;
BOARD.best holds the best board so far.

Usage: python3 tools/rip_up.py BOARD [--seed=N] [--minutes=N]      exit 0: nothing open
"""
import collections, os, random, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
opt = lambda name, default: int(next((arg.split('=')[1] for arg in sys.argv[1:] if arg.startswith('--%s=' % name)), default))
SEED, MINUTES = opt('seed', 1), opt('minutes', 30)
import finish_route as F
from sexpr import parse, dump, find
PCB = F.PCB
rng = random.Random(SEED)
price = collections.defaultdict(lambda: 1.0)
F.PEN = lambda net: price[net]


def set_width(neck):
    F.NECK, F.WIDTH['Default'], F.CLEAR['Default'] = neck, 0.15 if neck else 0.2, 0.12 if neck else 0.15


def links():
    return [(one, two) for one, two in F.drc_unconnected() if 'Zone' not in one[4] + two[4]]


def drc_fix():
    out = subprocess.run([sys.executable, os.path.join(HERE, 'drc_fix.py'), PCB], capture_output=True, text=True).stdout
    return int(out.split('removed ')[1].split()[0])


def main():
    best, start = None, time.time()
    for step in range(5000):
        if step % 40 == 39:
            F.remove_dangling()
        todo = links()
        if not todo and drc_fix():
            todo = links()
        if best is None or len(todo) < best:
            best = len(todo)
            open(PCB + '.best', 'w').write(open(PCB).read())
        print('rip_up: %4.0f s, step %d: %d open, best %d' % (time.time() - start, step, len(todo), best), flush=True)
        if not todo:
            return 0
        if time.time() - start > MINUTES * 60:
            return 1
        todo.sort(key=lambda ab: abs(ab[0][1] - ab[1][1]) + abs(ab[0][2] - ab[1][2]))
        one, two = rng.choice(todo[:6])
        board = parse(open(PCB).read())
        neck = rng.random() < 0.5
        set_width(neck)
        F.RIDS.clear()
        items, hit = F.route_one(board, one[0], one, two)[0], set()
        for again, margin in ((neck, rng.choice((8, 14))), (not neck, 14)):
            if items is None:
                set_width(again)
                F.RIDS.clear()
                items, hit = F.route_one(board, one[0], one, two, ignore_tracks=True, margin=margin)
        if items is None:
            price[one[0]] += 1
            continue
        for net in hit:
            price[net] *= 1.25
        board = [item for item in board if not (isinstance(item, list) and item and item[0] in ('segment', 'via')
                                                and not find(item, 'locked') and str(find(item, 'uuid')[1]) in F.RIDS)]
        last = max(num for num, item in enumerate(board) if isinstance(item, list) and item and item[0] in ('segment', 'via', 'footprint'))
        board[last + 1:last + 1] = items
        open(PCB, 'w').write(dump(board) + '\n')
    return 1


if __name__ == '__main__':
    sys.exit(main())
