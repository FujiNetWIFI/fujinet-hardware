#!/usr/bin/env python3
"""Freerouting on a few nets alone, before the full route: export the board's DSN, empty every other
net's pin list (their copper stays as obstacles, their connections are not asked for), route, import
the session and lock what it drew for those nets, so the full Freerouting run routes round them.

For the W25Q16's QSPI (placement.FR_FIRST): its corner west of the RP is crossed by B.Cu through-traffic
in the full run, which walls one of the six lines out; routed first, they take the corner and the rest
go round.  --keepout steers a subset away from a region for its own run only.

Usage: python3 tools/fr_subset.py NET[,NET...] [--passes N] [--keepout x,y;x,y;...]
"""
import argparse, os, re, subprocess, sys
import pcbnew
sys.path.insert(0, HERE := os.path.dirname(os.path.abspath(__file__)))
from sexpr import parse, dump, find
import route as route


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('nets')
    parser.add_argument('--passes', type=int, default=20)
    parser.add_argument('--keepout', default='', help='x,y;x,y;... (mm, board frame): a polygon the subset may not '
                        'cross on F.Cu or B.Cu, for this run only')
    parser.add_argument('--jar', default=os.path.expanduser('~/.local/share/freerouting/freerouting-2.4.1.jar'))
    first = parser.parse_args()
    want = first.nets.split(',')
    os.makedirs(route.EXP, exist_ok=True)
    dsn, ses = os.path.join(route.EXP, 'subset.dsn'), os.path.join(route.EXP, 'subset.ses')
    route.strip_pours()
    board = pcbnew.LoadBoard(route.PCB)
    assert pcbnew.ExportSpecctraDSN(board, dsn)
    txt = open(dsn).read()
    kept = []

    def keep_or_empty(found):
        name = found.group(1).strip('"')
        if name in want:
            kept.append(name)
            return found.group(0)
        return '(net %s\n      (pins)' % found.group(1)
    txt = re.sub(r'\(net ("[^"]+"|\S+)\s+\(pins[^)]*\)', keep_or_empty, txt)
    assert sorted(kept) == sorted(want), 'fr_subset: nets not found: %s' % sorted(set(want) - set(kept))
    if first.keepout:
        pts = [tuple(float(val) for val in pnt.split(',')) for pnt in first.keepout.split(';')]
        poly = '  '.join('%d %d' % (round(xpos * 1000), round(-ypos * 1000)) for xpos, ypos in pts + pts[:1])
        keepout = ''.join('    (keepout "subset" (polygon %s 0  %s))\n' % (layer_name, poly) for layer_name in ('F.Cu',
                                                                                                                'B.Cu'))
        kval = txt.index('    (keepout ')
        txt = txt[:kval] + keepout + txt[kval:]
    open(dsn, 'w').write(txt)
    route.rp_keepout(dsn)                  # the RP's rings: never a via there (route.py's)
    if hasattr(route, 'ant_keepout'):
        route.ant_keepout(dsn)             # the S3's antenna band
    if os.path.exists(ses):
        os.remove(ses)
    with open(os.path.join(route.EXP, 'freerouting-subset.log'), 'w') as log:
        subprocess.run(['java', '-jar', first.jar, '-de', dsn, '-do', ses, '-mp', str(first.passes),
                        '--gui.enabled=false'],
                       stdout=log, stderr=subprocess.STDOUT, timeout=3600, check=True)
    board = pcbnew.LoadBoard(route.PCB)
    assert pcbnew.ImportSpecctraSES(board, ses)
    pcbnew.SaveBoard(route.PCB, board)
    tree = parse(open(route.PCB).read())
    num = 0
    for elem in tree:
        if isinstance(elem, list) and elem and elem[0] in ('segment', 'via', 'arc') and find(elem, 'net') \
                and str(find(elem, 'net')[1]) in want and not find(elem, 'locked'):
            kval = next(idx for idx, xpos in enumerate(elem) if isinstance(xpos, list) and xpos and xpos[0] == 'net')
            elem.insert(kval, ['locked', 'yes'])
            num += 1
    open(route.PCB, 'w').write(dump(tree) + '\n')
    left = [xpos for xpos in R_unconnected() if xpos in want]
    print('fr_subset: %d items locked on %d nets; %s' % (num, len(want), ('open: ' + ', '.join(sorted(set(left))))
                                                           if left else 'all joined'))


def R_unconnected():
    import json, tempfile
    fname = os.path.join(tempfile.gettempdir(), 'fujinet-zx-rev0-subset-drc-%d.json' % os.getpid())
    subprocess.run(['kicad-cli', 'pcb', 'drc', '--format', 'json', '-o', fname, route.PCB], capture_output=True)
    out = []
    for val in json.load(open(fname)).get('unconnected_items', []):
        found = re.search(r'\[(.*?)\]', val['items'][0]['description'])
        if found:
            out.append(found.group(1))
    return out


if __name__ == '__main__':
    main()
