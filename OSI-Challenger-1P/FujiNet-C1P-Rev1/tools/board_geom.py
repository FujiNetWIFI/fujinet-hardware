"""The board's mechanical numbers -- the single source for placement.py, gen_pcb.py and the audits.

The card is a 126 x 89 mm rectangle with rounded corners.  J1 is two rows of machine pins on its underside that
plug straight into the 600 board's own J1, the card lying over the 600.  J2, a DIP-40 socket on top, repeats J1
pin for pin: a 610 / 620 behind the card, or the 610's ribbon when the card hangs under the 600.

Frame: Rev0's KiCad coordinates are kept, so its routed copper carries over.  Installed, the card is turned 180
degrees: KiCad's south edge (USB-C, microSD) faces the C1P's rear, its north edge the keyboard, and
    600 x = MATE_X - card x,  600 y = MATE_Y - card y
in the coordinates of Jon's KiCad 600D (audit/mate_600.py checks it).

VERIFIED: tools/audit/j1_pinout.py checks the netlist on every J1 / J2 pin against the pinout read off the
SAMS 600 / 610 schematics, and this footprint's numbering against its EasyEDA original.
"""

VERIFIED = True

BOARD_W = 126.0
BOARD_H = 89.0
CORNER_R = 2.0
THICKNESS = 1.6

HOLE_D = 3.2               # M3 clearance, NPTH: the three free corners
HOLE_KEEP = 3.6            # no part within this radius of an M3 hole's centre
SCREW_D = 3.8              # 6-32 clearance, NPTH: the two holes over the 600's own (OSI's 610 hardware)
SCREW_KEEP = 4.0           # no part within this radius of a 6-32 hole's centre (nut, 1/4 in spacer, washer)
MATE_X, MATE_Y = 447.0037, 325.415      # card -> 600 (see above)
SCREWS_600 = [(300.24, 190.12), (349.13, 218.03)]      # the 600D's H7 and H9, 5 mm

SOCKET_H = 4.0             # a DIP-40 socket's height above the board
PITCH = 2.54
