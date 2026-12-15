"""The card's mechanical numbers -- the single source for placement.py, gen_pcb.py, the audits and the shell.

Seen from the component side (top), the Spectrum to the SOUTH: the socket J1 (on the underside) along the south edge
slides onto the machine's rear edge; the through-port J2 is a tab of gold fingers on the north edge.  Pin 1 of both is
at the WEST end.  Coordinates are relative to J1's center line (x) and the board's south edge (s, meters... mm, north).

  * J1, WingTAT ER60BGFBK on the underside: its front tail row 4.8 mm north of the south edge (the socket's step is
    0.4 mm south of the edge: its front 10.2 mm overhangs it), the back row 5.08 mm further north; position n at
    x: (n - 14.5) * 2.54 mm (pin 1 west)
  * the width: the 48K's EAR / MIC sockets sit 77.5 / 92 mm west of the edge's center and its 9 V jack 55.2 mm east
    (the Issue 4B recreation's board), so the board runs from 66 mm west (the shell's wall 2.5 mm beyond, a MIC plug's
    body 4 mm clear) to 44 mm east (the 9 V plug 3 mm clear of the shell); the east end covers J1's rear section
    (+-41.25 mm, which stays on the board: only the overhang's ends are sawn)
  * the north tab: the fingers at the same x as J1's positions, a key slot at position 5, 73 mm wide (a closed-end
    2 x 28 socket takes 73.66: a device behind with a stock socket fits too)
  * the through-bus: two lanes per position on In2, 1.27 mm apart, straight from J1 to the tab; nothing with a hole
    through In2 between x -35.6 and +35.6 (the lane band) but vias in the gaps between lanes
"""

PITCH = 2.54
THICKNESS = 1.6
W_WEST = 66.0              # board edge west of J1's center
W_EAST = 44.0              # board edge east of it
DEPTH = 98.0               # south edge to the tab's shoulder (the body)
TAB_W = 73.0               # the finger tab, centered on J1's center
TAB_DEPTH = 10.0           # shoulder to the finger tips (a socket behind bottoms on the tips, not the shoulder)
KEY_W = 1.8                # the key slot at position 5
KEY_DEPTH = 7.0
CORNER_R = 2.0

J1_ROW_FRONT = 4.8         # J1's front (odd, upper-contact) tail row, north of the south edge
J1_ROW_BACK = J1_ROW_FRONT + 5.08
LANE_HALF = 35.6           # the In2 lane band: |x| <= this from J1's center (the outermost lane +- its clearance)

HOLE_D = 3.2               # M3 clearance, NPTH: the shell's screws
HOLE_KEEP = 3.4            # no part within this radius of a hole center (the screw head)
# the shell's screws: (x, s) relative to J1's center / the south edge
# (the north-west one east of the DE9, the south-east one between J1 and the microSD)
HOLES_REL = [(-62.5, 4.0), (-46.0, DEPTH - 4.0), (40.5, DEPTH - 4.0), (41.0, 14.6)]


def pos_x(num):
    """x of Spectrum edge position n (1-28) relative to J1's center: 1 at the west."""
    return round((num - 14.5) * PITCH, 4)

# J1 / J2 checked against the Spectrum's edge (tools/audit/edge_pinout.py: MAME exp.h, the +3 manual ch. 10, the k1
# table, per model).  export.py and tools/audit/check_fab.py refuse to call the board orderable while this is False.
VERIFIED = True
