#!/usr/bin/env python3
"""Plug the card into the 600 board: J1 on Jon's KiCad 600D (~/Workspace/OSI-600D-SuperBoard-II, a copy of OSI's
layout), turned 180 degrees as board_geom.py "Frame" says.

  1. each of J1's 40 holes lies on the same-numbered hole of the 600's J1, and carries the same signal
  2. J1 is on the underside, J2 on top
  3. the two 6-32 holes lie on the 600's own H7 and H9
  4. the card's outline clears the 600's keyboard, and no 600 part taller than the gap lies under it
     (heights are the 3D library's, not measured: README "Fit")
Usage: python3 tools/audit/mate_600.py [600D.kicad_pcb]      exit 1 on any failure
"""
import math, os, sys
import pcbnew
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import board_geom as EG
import design as D
import placement as PL
import gen_pcb as G

HOST = os.path.expanduser('~/Workspace/OSI-600D-SuperBoard-II/src/OSI 600D Superboard II Cherry Solder Mask.kicad_pcb')
SIGNAL = {'~{IRQ}': 'C1_IRQ_N', '~{NMI}': 'C1_NMI_N', 'GND': 'GND', 'AUTO_0575': None}   # pin 11: a stub on the 600
SOCKET, STRIP, RISER = 4.0, 4.83, 4.0        # mm: a DIP socket; PZ254's shoulder, body and taper (11.96 - 3.0 - 4.13)
GAP = SOCKET + RISER + STRIP                 # one riser socket
TALL = {'DIP': 7.7, 'C_': 10.6, 'R_': 9.6, 'D_': 9.6}
fails = 0


def check(good, message):
    global fails
    fails += not good
    print(('ok   ' if good else 'FAIL ') + message)


def main():
    mm = pcbnew.ToMM
    host = pcbnew.LoadBoard(sys.argv[1] if len(sys.argv) > 1 else HOST)
    card = pcbnew.LoadBoard(G.PCB)
    seat = lambda pos: (EG.MATE_X - mm(pos.x), EG.MATE_Y - mm(pos.y))
    plug, sock = card.FindFootprintByReference(D.KEY['J_C1']), card.FindFootprintByReference(D.KEY['J_C2'])
    ours = {pad.GetNumber(): pad for pad in plug.Pads()}
    theirs = {pad.GetNumber(): pad for pad in host.FindFootprintByReference('J1').Pads()}
    check(sorted(ours, key=int) == sorted(theirs, key=int) == [str(num) for num in range(1, 41)], '1. 40 pins on both')
    off = max(math.dist(seat(ours[num].GetPosition()), (mm(theirs[num].GetPosition().x), mm(theirs[num].GetPosition().y)))
              for num in ours)
    check(off < 0.01, '1. every J1 pin on the 600\'s same-numbered hole (worst %.4f mm)' % off)
    bad = []
    for num, pad in theirs.items():
        name = pad.GetNetname()
        want = SIGNAL[name] if name in SIGNAL else 'C1_' + name.replace('~{', '').replace('}', '')
        have = ours[num].GetNetname().rsplit('/', 1)[-1]
        if have != want and not (want is None and have.startswith('unconnected')):
            bad.append('%s: 600 %s, card %s' % (num, name, have))
    check(not bad, '1. every J1 pin carries the 600\'s signal%s' % (': ' + '; '.join(bad) if bad else ''))
    check(plug.IsFlipped() and not sock.IsFlipped(), '2. J1 on the underside, J2 on top')
    for ref, (hole_x, hole_y) in zip(('H7', 'H9'), EG.SCREWS_600):
        pos = host.FindFootprintByReference(ref).GetPosition()
        near = min(math.dist((EG.MATE_X - spot[0], EG.MATE_Y - spot[1]), (mm(pos.x), mm(pos.y)))
                   for spot in PL.HOLES if spot[2] == EG.SCREW_D)
        check(near < 0.01, '3. a %.1f mm hole over the 600\'s %s (%.3f mm off)' % (EG.SCREW_D, ref, near))
    west, east = EG.MATE_X - PL.X1, EG.MATE_X - PL.X0
    north, south = EG.MATE_Y - PL.Y1, EG.MATE_Y - PL.Y0
    print('     on the 600: x %.1f..%.1f, y %.1f..%.1f; gap %.1f mm with one riser socket' % (west, east, north, south, GAP))
    keys = min(mm(part.GetBoundingBox(False).GetY()) for part in host.GetFootprints() if part.GetReference().startswith('SW'))
    check(keys - south > 10, '4. %.1f mm from the front edge to the key switches' % (keys - south))
    high = []
    for part in host.GetFootprints():
        box = part.GetBoundingBox(False)
        if mm(box.GetX()) < east and mm(box.GetRight()) > west and mm(box.GetY()) < south and mm(box.GetBottom()) > north:
            name = part.GetFPID().GetUniStringLibItemName()
            tall = next((height for stem, height in TALL.items() if name.startswith(stem)), 0)
            if part.GetReference() != 'J1' and not name.startswith('MountingHole'):
                high.append((tall, part.GetReference()))
                if not tall:
                    check(False, '4. no height for %s (%s)' % (part.GetReference(), name))
    check(max(high)[0] < GAP - 1.5, '4. %d of the 600\'s parts under the card, the tallest %.1f mm (%s)'
          % (len(high), max(high)[0], ' '.join(ref for tall, ref in high if tall == max(high)[0])))
    print('%d failed' % fails)
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
