"""The sidecar's mechanical numbers -- the single source for placement.py, gen_pcb.py, the audits and the case.

A rectangular board seen from its outer face (F.Cu, every part, the AMP shroud for the next sidecar), its bottom
edge toward the desk, the PCjr's front to the left.  The I/O channel connector sits where the PCjr adapter Rev0 and
the jr-IDE put it: the A row 11.43 mm and the B row 8.89 mm above the bottom edge, pin 1 at the left.  The board is
longer than the adapter's 101.6 mm so the electronics fit under the IBM sidecars' 76 mm height (case included); the
extra length runs toward the PCjr's back (east), where IBM's own sidecars run the PCjr's full depth.

VERIFIED: tools/audit/edge_pinout.py checks the connector's netlist against the PCjr Technical Reference's table
(and the adapter's and the jr-IDE's), and the footprint's rows against the adapter's.
"""

VERIFIED = True

PITCH = 2.54
BOARD_W = 140.0
BOARD_H = 70.0                # the case 75.2 mm tall, under the IBM sidecars' 76
CORNER_R = 2.0
THICKNESS = 1.6
ROW_A_UP = 11.43           # the connector's A row above the bottom edge (the adapter / jr-IDE)
ROW_B_UP = 8.89
CONN_PIN1_X = 25.17           # pin 1's x from the west edge (the row ends 41.17 mm short of the east edge)
CONN_BODY = (-11.43, -3.81, 29 * PITCH + 11.43, 6.35)   # the AMP body about pin A1 (x0, y0, x1, y1), y down

HOLE_D = 3.2               # M3 clearance, NPTH: the case
HOLE_IN = 4.0              # hole centres this far in from both edges at each corner
HOLE_KEEP = 3.6            # no part within this radius of a hole centre (a case boss / screw head)
CASE_MAX_H = 76.0          # the IBM sidecars' height: the case must not exceed it
