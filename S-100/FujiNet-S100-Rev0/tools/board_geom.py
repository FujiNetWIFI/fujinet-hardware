"""The card's mechanical numbers -- the single source for the footprints, placement.py, gen_pcb.py and the audits.

IEEE 696-1983 Fig 16, seen from the component side with the gold fingers down (south): a 10.000 inch wide body, the
100-finger tab 2.125 inch from the pin-50 (east) end and 6.350 inch wide, pin 1 at the west; an ejector hole in each top
corner; parts at most 0.5 inch tall; 0.062 inch stock.  The body is 5.000 inch high (Fig 16 allows 5.125, plus 0.5 inch for
connectors), the height of most Altair and IMSAI cards.  Checked against a
published KiCad S-100 card (datasheets/README.md): the same tab, the same finger centers.
"""

INCH = 25.4
THICKNESS = 1.6
WIDTH = 10.0 * INCH        # 254.0, west to east
HEIGHT = 5.0 * INCH        # 127.0, north to south, without the tab
CHAMFER = 0.25 * INCH      # the top corners, cut at 45 degrees
CORNER_R = 0.635           # the bottom and tab corners

TAB_D = 0.300 * INCH       # 7.62 (Fig 16: 0.300-0.325)
TAB_W = 6.350 * INCH       # 161.29 (Fig 16: 6.350-6.360)
TAB_E = WIDTH - 2.125 * INCH          # the tab's east side: 200.025
TAB_X = TAB_E - TAB_W                 # its west side: 38.735
EDGE_X = (TAB_X + TAB_E) / 2          # the finger row's center: 119.38

# the fingers: 0.125 inch pitch, 2 x 50; 1 / 50 / 51 / 100 (power, ground) widened outward
FINGERS = 50
FINGER_PITCH = 0.125 * INCH           # 3.175
FINGER_W = 2.0
FINGER_WIDE = 2.8
FINGER_L = 7.4
FINGER_SETBACK = 0.6                  # the finger's outer end, in from the tip (the bevel)

HOLE_D = 0.105 * INCH                 # 2.667 NPTH: the card ejectors' pins (Fig 16: 0.100-0.110)
HOLE_IN = 0.250 * INCH                # from both edges
HOLE_KEEP = 4.0                       # no part within this radius of a hole center
HOLES_REL = [(HOLE_IN, HOLE_IN), (WIDTH - HOLE_IN, HOLE_IN)]
EJECTOR_KEEP = 25.4                   # no edge connector or button this close to a top corner: the ejector levers
RAIL_KEEP = 0.125 * INCH              # no part within this of the west and east edges: the card guides
MAX_PART_H = 0.5 * INCH


def finger_x(num):
    """x of finger num's contact center (1-50; 51-100 behind them) about the row's center."""
    return round(((num - 1) % FINGERS + 1 - 25.5) * FINGER_PITCH, 4)


# The edge connector's pinout checked against its sources (tools/audit/edge_pinout.py).  export.py and
# tools/audit/check_fab.py refuse to call the board orderable without it.
VERIFIED = True
