#!/usr/bin/env python3
"""Re-route a few nets of the routed board in place, when the finisher leaves them open: drop the GND stitching
vias (stitch_gnd.py puts them back), drop every unlocked track and via of the named nets (the stuck ones and the
neighbours walling them in), route just those nets with Freerouting against everything else (tools/fr_subset.py:
the rest is fixed copper), then the finisher, the tidy-up, the stitching, the fills and DRC as route_board.sh ends.

Usage: python3 tools/reroute_region.py NET[,NET...] [--passes N] [--no-route] [--locked-too] [--keepout x,y;...[|x,y;...]]
       (net names as the board has them, e.g. /RP_A10,/rp-core/RUN; --keepout: polygons (mm, '|' between them)
       Freerouting keeps these nets out of; the finisher does not see it, since a rule area binds every net's copper)
"""
import argparse, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from sexpr import parse, dump, find      # noqa: E402
import gen_pcb as G                      # noqa: E402


def run(*cmd):
    print('+', ' '.join(cmd), flush=True)
    return subprocess.run(cmd, cwd=os.path.dirname(HERE)).returncode


def restore_pours():
    """fr_subset.py exports with the outer GND pours stripped (route.strip_pours) and leaves them out: put them
    back as route.py does after its import."""
    import pcbnew
    import route as R
    R.strip_pours()                          # (none left, or the old ones: never two)
    board = pcbnew.LoadBoard(G.PCB)
    R.pour(board, pcbnew.F_Cu, 'GND', 'GND_top', R.reg_cut())
    R.pour(board, pcbnew.B_Cu, 'GND', 'GND_bottom')
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(G.PCB, board)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('nets')
    ap.add_argument('--passes', default='12')
    ap.add_argument('--no-route', action='store_true', help='skip Freerouting: drop the nets\' copper, then finish')
    ap.add_argument('--locked-too', action='store_true', help='drop the nets\' locked copper as well (an earlier '
                    'fr_subset run locks what it drew; signal nets only: gen_pcb locks plane fan-out)')
    ap.add_argument('--keepout', default='', help='x,y;x,y;...[|x,y;...] (mm): regions the re-routed nets stay out of')
    a = ap.parse_args()
    nets = a.nets.split(',')
    stitch = {str(G.uid('stitch', i)) for i in range(4000)}
    t = parse(open(G.PCB).read())
    dropped = {'stitch': 0, 'copper': 0}

    def keep(e):
        if not (isinstance(e, list) and e and e[0] in ('segment', 'via', 'arc')):
            return True
        u = find(e, 'uuid')
        if e[0] == 'via' and u and str(u[1]) in stitch:
            dropped['stitch'] += 1
            return False
        n = find(e, 'net')
        if n and str(n[1]) in nets and (a.locked_too or not find(e, 'locked')):
            dropped['copper'] += 1
            return False
        return True
    t = [e for e in t if keep(e)]
    open(G.PCB, 'w').write(dump(t) + '\n')
    print('reroute_region: dropped %d stitching vias, %d items on %d nets' % (dropped['stitch'], dropped['copper'],
                                                                             len(nets)))
    if not a.no_route:
        run('python3', 'tools/fr_subset.py', ','.join(nets), '--passes', a.passes,
            *(['--keepout', a.keepout] if a.keepout else []))
    restore_pours()
    run('python3', 'tools/drc_fix.py')
    run('python3', 'tools/finish_route.py')
    run('python3', 'tools/finish_route.py', '--neck')
    run('python3', 'tools/tidy_tracks.py')
    run('python3', 'tools/stitch_gnd.py')
    run('python3', 'tools/set_models.py')
    run('python3', 'tools/fix_silk.py')
    run('python3', 'tools/fill_zones.py')
    return run('kicad-cli', 'pcb', 'drc', '--schematic-parity', '--severity-error', '--exit-code-violations',
               os.path.basename(G.PCB), '-o', '/dev/null')


if __name__ == '__main__':
    sys.exit(main())
