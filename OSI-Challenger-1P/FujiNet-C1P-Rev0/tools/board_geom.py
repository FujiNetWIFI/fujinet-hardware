"""The board's mechanical numbers -- the single source for placement.py, gen_pcb.py and the audits.

The card is a free-standing board (a printed case is a follow-up), not a cartridge: a 126 x 76 mm rectangle,
rounded corners, an M3 hole in each corner.  The Challenger 1P's J1 reaches it on the 610 board's own
40-wire ribbon (DIP plugs at both ends) into J1, a DIP-40 socket (BOOMELE IC-40P, tools/make_fp_c1p.py)
numbered as OSI numbers the 600 board's J1; J2 beside it repeats J1 pin for pin.

VERIFIED: tools/audit/j1_pinout.py checks the netlist on every J1 / J2 pin against the pinout read off the
SAMS 600 / 610 schematics, and this footprint's numbering against its EasyEDA original.
"""

VERIFIED = True

BOARD_W = 126.0
BOARD_H = 76.0
CORNER_R = 2.0
THICKNESS = 1.6

HOLE_D = 3.2               # M3 clearance, NPTH
HOLE_IN = 4.0              # hole centres this far in from both edges at each corner
HOLE_KEEP = 3.6            # no part within this radius of a hole centre (a case boss / screw head)

SOCKET_H = 8.5             # a DIP-40 socket's height above the board
PITCH = 2.54
