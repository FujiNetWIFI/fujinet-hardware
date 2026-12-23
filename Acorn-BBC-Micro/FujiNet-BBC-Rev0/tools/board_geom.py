"""The card's mechanical numbers -- the single source for placement.py, gen_pcb.py and the audits.

An 84 x 100 mm rectangle on the desk at the end of the BBC's 1MHz bus ribbon, seen from the component side (top) with its two
headers along the SOUTH edge: J1 (the ribbon from the BBC) north of J2 (the feed-through), both 2 x 17 shrouded box
headers, vertical, pin 1 at the WEST end, their key slots facing north (the odd-pin row, toward the receivers).  The
ESP32-S3's antenna sits on the north edge at the north-east corner; the microSD and USB-C mouths and the aux power
header face east.  No case in Rev0: four M3 holes for stand-offs.
"""

PITCH = 2.54
THICKNESS = 1.6
WIDTH = 84.0               # west to east
HEIGHT = 100.0             # north to south
CORNER_R = 2.0

# J1 / J2: their pin rows' centers south of the north edge (y) and their center line (x), relative to the board's
# north-west corner; 14 mm apart so two 34-way IDC sockets with strain reliefs plug side by side (the box walls are
# 8.9 mm across: a 5.1 mm gap between them)
HDR_X = 33.0
J1_Y = 79.0
J2_Y = 93.0

HOLE_D = 3.2               # M3 clearance, NPTH: stand-offs
HOLE_KEEP = 3.4            # no part within this radius of a hole center (the screw head)
# (x, y) relative to the north-west corner: the north-west, south-west and south-east corners, and the east edge
# between the microSD and USB-C (the north-east corner is the S3's antenna)
HOLES_REL = [(3.5, 3.5), (3.5, HEIGHT - 3.5), (WIDTH - 3.5, HEIGHT - 3.5), (WIDTH - 3.5, 48.8)]

# J1 / J2 checked against the 1MHz bus (tools/audit/bus_pinout.py: Acorn AN003, the Master Service Manual's PL5 table,
# MAME 1mhzbus.h).  export.py and tools/audit/check_fab.py refuse to call the board orderable while this is False.
VERIFIED = True
