#!/usr/bin/env python3
"""J1 / J2 against the Challenger 1P's J1: the gate tools/board_geom.VERIFIED rests on.

Source: the SAMS Challenger 1P service manual (osiweb.org/manuals/C1P_sams_jf_600dpi.pdf), the 600 board's
schematic (PDF page 15, the "P/J1 used with 610 board" column) and the 610 board's (PDF page 18), read by
eye from 300 dpi renders:
  /IRQ 1, /NMI 2, DD 3, BD0-BD3 4-7, GND 8 9 10 28 29 30 37-40, pin 11 NC, A2 12, A1 13, A0 14, A3-A15 15-27,
  Phi2 31, R/W 32, BD7 33, BD6 34, BD5 35, BD4 36.  No +5V and no RESET.
Also: the 8T28 (U6 / U7) direction pin is DD, with 220R to +5V and 390R to GND (the 600 board's own DD pull-up).

Checks: design.J1_PINS against this table; the netlist on every J1 and J2 pad (kicad-cli); J2 pin for pin
the same nets; the socket footprint's pads against the EasyEDA original (pairwise distances, so the turn
does not matter) and its pin 1 against a plain DIP numbering (pins 1-20 down one row, 21-40 up the other).
Usage: python3 tools/audit/j1_pinout.py      exit 1 on any failure
"""
import json, math, os, re, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
PRJ = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
sys.dont_write_bytecode = True
import design as D                       # noqa: E402
import board_geom                        # noqa: E402
from sexpr import parse, find, findall   # noqa: E402

TABLE = {1: 'IRQ', 2: 'NMI', 3: 'DD', 4: 'BD0', 5: 'BD1', 6: 'BD2', 7: 'BD3', 11: 'NC', 12: 'A2', 13: 'A1',
         14: 'A0', 31: 'PHI2', 32: 'RW', 33: 'BD7', 34: 'BD6', 35: 'BD5', 36: 'BD4'}
TABLE.update({p: 'GND' for p in (8, 9, 10, 28, 29, 30, 37, 38, 39, 40)})
TABLE.update({15 + k: 'A%d' % (3 + k) for k in range(13)})
fails = 0


def chk(desc, ok):
    global fails
    if not ok:
        fails += 1
        print('FAIL:', desc)


def net_of(sig):
    return {'GND': 'GND', 'NC': None, 'IRQ': 'C1_IRQ_N', 'NMI': 'C1_NMI_N'}.get(sig, 'C1_' + sig)


def main():
    chk('the table has 40 pins', sorted(TABLE) == list(range(1, 41)))
    for p, sig in TABLE.items():
        chk('design.J1_PINS[%d] = %s' % (p, sig), D.J1_PINS[p][0] == net_of(sig))
    from tmpdir import tmp
    fn = tmp('fujinet-c1p-j1pinout.xml')
    subprocess.run(['kicad-cli', 'sch', 'export', 'netlist', '--format', 'kicadxml', '-o', fn,
                    os.path.join(PRJ, D.PROJECT + '.kicad_sch')], check=True, capture_output=True)
    import xml.etree.ElementTree as ET
    node = {}
    for n in ET.parse(fn).iter('net'):
        name = n.get('name').rsplit('/', 1)[-1]
        for nd in n.iter('node'):
            node[(nd.get('ref'), nd.get('pin'))] = name
    for key in ('J_C1', 'J_C2'):
        ref = D.KEY[key]
        for p, sig in TABLE.items():
            got = node.get((ref, str(p)), 'unconnected')
            want = net_of(sig)
            chk('%s pin %d (%s): netlist %s' % (key, p, sig, got), got == want if want else got.startswith('unconnected'))
    # the footprint vs the EasyEDA original: pairwise pad distances
    cache = json.load(open(os.path.join(TOOLS, 'audit', 'jlc', 'easyeda_cache', 'C2332.json')))['result']['packageDetail']['dataStr']
    ee = {}
    for sh in cache['shape']:
        f = sh.split('~')
        if f[0] == 'PAD':
            ee[f[8]] = (float(f[2]) * 0.254, float(f[3]) * 0.254)
    fp = parse(open(os.path.join(PRJ, D.LIB + '.pretty', D.HDR_FP + '.kicad_mod')).read())
    ours = {str(p[1]): (float(find(p, 'at')[1]), float(find(p, 'at')[2])) for p in findall(fp, 'pad')}
    chk('footprint: 40 pads numbered 1-40', sorted(ours, key=int) == [str(i) for i in range(1, 41)])
    worst = max(abs(math.dist(ee[a], ee[b]) - math.dist(ours[a], ours[b])) for a in ee for b in ee)
    chk('footprint: every pad-to-pad distance equals the EasyEDA footprint\'s (worst %.3f mm)' % worst, worst < 0.02)
    chk('footprint: pin 1 at the origin, pin 20 below it, pin 40 beside it, pin 21 beside pin 20',
        ours['1'] == (0, 0) and abs(ours['20'][1] - 48.26) < 1e-3 and ours['40'] == (15.24, 0)
        and abs(ours['21'][1] - 48.26) < 1e-3)
    chk('footprint: 0.6 in between the rows', abs(ours['40'][0] - 15.24) < 1e-6)
    chk('J2 is that socket', D.BY_KEY['J_C2'].footprint.endswith(D.HDR_FP) and D.BY_KEY['J_C2'].lcsc == 'C2332')
    # J1, the pin strips: drawn from their own side, so the socket's pattern with y negated (on B.Cu it is the socket's)
    strip = parse(open(os.path.join(PRJ, D.LIB + '.pretty', D.PINS_FP + '.kicad_mod')).read())
    pins = {str(p[1]): (float(find(p, 'at')[1]), -float(find(p, 'at')[2])) for p in findall(strip, 'pad')}
    chk('J1: the pin strips are the socket\'s pattern, seen from below', D.BY_KEY['J_C1'].footprint.endswith(D.PINS_FP)
        and sorted(pins) == sorted(ours) and max(math.dist(pins[num], ours[num]) for num in ours) < 0.006)
    chk('board_geom.VERIFIED is set', board_geom.VERIFIED is True)
    print('%d failed' % fails)
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
