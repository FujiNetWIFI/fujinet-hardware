#!/usr/bin/env python3
"""The Arcadia edge against its sources: the footprint (FujiNet-Arcadia.pretty/Arcadia_Cart_Edge_30)
and design.EDGE (the netlist) against two independent copies of the published pinout, plus what
is still unproven.

Sources (copied here by hand, not imported, so a slip in design.py or edge_geom.py shows):
  DIGITPRESS  Digitpress Arcadia 2001 FAQ v2.7 (Ward Shrake), www.digitpress.com/faq/arc2001.htm:
              "Component side of the plug-in cartridge's PC board ... (This side faces the TV.)" =
              the odd row 1..29; "Solder side ... front label side. (This side faces the player.)"
              = the even row 2..30.  CPU names; pin 1 is the 2650's A13, pin 30 its A12 (the ROM's
              /CE): "Pin 1 and pin 30 of the diagram above cannot be taken at face value."
  TILTON      Jay Tilton, "arcacart" (1998), Deathskull archive at arcarc.xmission.com: a 30-pin
              0.1" double-sided card edge, 1..30; ROM names (pin 1 "A12" = the ROM's A12 = the
              CPU's A13, pin 30 "/Enable" = the CPU's A12), pin 29 GND.
Checks:
  1. both sources agree with design.EDGE on every signal pin (names translated ROM -> CPU for
     Tilton's 1 and 30; pin 29 GND/NC: unconnected on the board is safe either way)
  2. the footprint: 30 pads, the odd pins on F.Cu (the parts face, toward the TV), the even pins on
     B.Cu, pin 2n directly behind pin 2n-1, 2.54 mm pitch, the order along the row edge_geom says
  3. power and ground: +5V (pin 4) and the three GND pins (2, 25, 27) are where both sources put them
Reported, not checked: which END of the rows pin 1 is at (edge_geom.PIN1_LEFT).  Neither source
says whether its drawing has the edge up or down; it stays UNVERIFIED until a real cart is
measured (README, "Questions for fozztexx"), and tools/audit/check_fab.py fails until then.

Usage: python3 tools/audit/edge_orientation.py          exit 1 on any failure
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(PRJ, 'tools'))
import design as D
import edge_geom as EG
from sexpr import parse, find, findall

DIGITPRESS = {1: 'A13', 3: 'D3', 5: 'D4', 7: 'D5', 9: 'D6', 11: 'D7', 13: 'D0', 15: 'D2', 17: 'D1',
              19: 'NC', 21: 'NC', 23: 'NC', 25: 'GND', 27: 'GND', 29: 'NC',
              2: 'GND', 4: '+5V', 6: 'A0', 8: 'A1', 10: 'A2', 12: 'A3', 14: 'A4', 16: 'A5', 18: 'A6',
              20: 'A7', 22: 'A8', 24: 'A9', 26: 'A10', 28: 'A11', 30: 'A12'}
TILTON = {1: 'A12', 2: 'GND', 3: 'D3', 4: '+5V', 5: 'D4', 6: 'A0', 7: 'D5', 8: 'A1', 9: 'D6', 10: 'A2',
          11: 'D7', 12: 'A3', 13: 'D0', 14: 'A4', 15: 'D2', 16: 'A5', 17: 'D1', 18: 'A6', 19: '-', 20: 'A7',
          21: '-', 22: 'A8', 23: '-', 24: 'A9', 25: 'GND', 26: 'A10', 27: 'GND', 28: 'A11', 29: 'GND',
          30: '/Enable'}
TILTON_TO_CPU = {'A12': 'A13', '/Enable': 'A12', '-': 'NC'}     # his ROM names -> the CPU's (Digitpress)

fails = []


def check(ok, msg):
    print(('ok    ' if ok else 'FAIL  ') + msg)
    if not ok:
        fails.append(msg)


def board_name(net):
    """design.EDGE net -> the source's signal name."""
    if net is None:
        return 'NC'
    if net == 'CONS_5V':
        return '+5V'
    return net[1:] if net[:2] in ('CA', 'CD') else net


def main():
    # 1. the sources against design.EDGE
    bad_d = [p for p in range(1, 31) if DIGITPRESS[p] != board_name(D.EDGE[p][0])]
    check(not bad_d, '1. Digitpress FAQ v2.7 = design.EDGE on all 30 pins%s' % (' -- differ: %s' % bad_d if bad_d else ''))
    bad_t = []
    for p in range(1, 31):
        t = TILTON_TO_CPU.get(TILTON[p], TILTON[p])
        b = board_name(D.EDGE[p][0])
        if p == 29:
            ok = b == 'NC' and t in ('GND', 'NC')
        else:
            ok = t == b
        if not ok:
            bad_t.append(p)
    check(not bad_t, '1. Tilton (ROM names translated: pin 1 = CPU A13, pin 30 = CPU A12) = design.EDGE%s'
          % (' -- differ: %s' % bad_t if bad_t else ''))
    check(DIGITPRESS[29] == 'NC' and TILTON[29] == 'GND' and D.EDGE[29][0] is None,
          '1. pin 29: Digitpress NC, Tilton GND -> unconnected here (safe either way)')
    # 2. the footprint
    fp = parse(open(os.path.join(PRJ, D.LIB + '.pretty', 'Arcadia_Cart_Edge_30.kicad_mod')).read())
    lands = {}
    for pd in findall(fp, 'pad'):
        sz = find(pd, 'size')
        if abs(float(sz[1]) - EG.LAND_W) > 1e-6:
            continue                                    # the neck
        a = find(pd, 'at')
        layer = str(find(pd, 'layers')[1])
        lands[int(str(pd[1]))] = (float(a[1]), float(a[2]), layer)
    check(sorted(lands) == list(range(1, 31)), '2. footprint: one land per pin 1..30 (%d)' % len(lands))
    odd_f = all(lands[p][2] == 'F.Cu' for p in range(1, 31, 2))
    even_b = all(lands[p][2] == 'B.Cu' for p in range(2, 31, 2))
    check(odd_f and even_b, '2. odd pins on F.Cu (parts face, toward the TV), even pins on B.Cu (label face)')
    behind = all(abs(lands[p][0] - lands[p - 1][0]) < 1e-6 for p in range(2, 31, 2))
    check(behind, '2. pin 2n directly behind pin 2n-1')
    xs = [lands[p][0] for p in range(1, 31, 2)]
    steps = {round(b - a, 3) for a, b in zip(xs, xs[1:])}
    want = {EG.PITCH if EG.PIN1_LEFT else -EG.PITCH}
    check(steps == want, '2. 2.54 mm pitch along each row, pin 1 at the %s seen from F.Cu (edge_geom.PIN1_LEFT)'
          % ('LEFT' if EG.PIN1_LEFT else 'RIGHT'))
    # 3. power and ground
    check(D.EDGE[4][0] == 'CONS_5V' and all(D.EDGE[p][0] == 'GND' for p in (2, 25, 27)),
          '3. +5V on pin 4 (label face, 2nd from the pin-1 end), GND on 2 / 25 / 27')
    end = 'left' if EG.PIN1_LEFT else 'right'
    print('UNVERIFIED  the pin-1 END: pin 1 (A13) and pin 2 (GND) at the %s end seen from the parts face, '
          'pin 4 (+5V) next to pin 2.  Both sources draw pin 1 at the left of the odd row, but neither says '
          'whether the edge is up or down in the drawing.  Mirrored, the console\'s +5V meets pin 28 (A11).'
          % end)
    print('edge_geom.VERIFIED = %s' % EG.VERIFIED)
    print('%d failures' % len(fails))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
