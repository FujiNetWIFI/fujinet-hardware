"""The card's mechanical numbers -- the single source for placement.py, gen_pcb.py, the audits and the bracket.

An 8-bit ISA card (IBM PC / XT / AT), seen from the component side with the fingers down and the bracket at the
right (+x).  The numbers are PicoGUS 2.0's (hw-chipdown, CERN-OHL-P; thousands built, its sheet-metal bracket
fits real machines), checked against the ISA rules they encode:
  * the finger tab is 81.28 mm (3.2 in) wide and starts 21.59 mm (0.85 in) from the rear (bracket) edge, so
    finger A1 / B1 sits 24.13 mm (0.95 in) from it; the tab is 7.78 mm deep, its corners chamfered 45 deg;
  * the whole card stays under the XT's 4.2 in (106.68 mm) from the finger tips: this one is 96.74 mm;
  * the bracket's two screws: 3.73 mm in from the rear edge, 4.26 mm and 60.78 mm above the tab's shoulder.
The card is as short as the tab allows (102.87 mm): the tab ends flush with the front edge, as on PicoGUS.

VERIFIED: tools/audit/edge_pinout.py checks the edge's netlist against the ISA pinout from three sources and the
footprint's finger order (A1 at the bracket end, A row on the component side).
"""

VERIFIED = True

PITCH = 2.54
CARD_L = 102.87            # front edge to rear (bracket) edge
TAB_W = 81.28              # the finger tab
TAB_FROM_REAR = 21.59      # rear edge to the tab's rear end
TAB_DEPTH = 7.78           # shoulder (the card body's bottom edge) to the finger tips
TAB_CHAMFER = 1.43         # the tab's 45 deg corner chamfers (PicoGUS)
BODY_H = 88.96             # shoulder to the top edge
CARD_H = BODY_H + TAB_DEPTH
assert CARD_H < 106.68     # the IBM XT's card height limit (4.2 in, from the finger tips)
CORNER_R = 1.0             # the card's top corners
THICKNESS = 1.6

HOLE_D = 3.2               # M3 / #4-40 clearance, NPTH: the bracket's screws
HOLE_IN = 3.73             # in from the rear edge
HOLE_UP = (4.26, 60.78)    # above the shoulder
HOLE_KEEP = 3.6            # no part within this radius of a hole centre (the screw head, the bracket's PEM nut)

# the bracket's window on the card's rear edge, above the shoulder: where USB-C, microSD, the status LED and
# the RP-SMA bulkhead go (PicoGUS 2.0's jacks and USB sit at 17-69 mm)
REAR_WINDOW = (12.0, 56.0)
