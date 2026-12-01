"""The Emerson Arcadia 2001 cartridge edge and board outline -- the single source of the cart's
mechanical numbers.  make_edge_fp.py, gen_pcb.py, placement.py and the audits import it.

PROVISIONAL (2026-10-28).  What is sourced:
  * 30 contacts, two rows of 15 at 2.54 mm (0.100"): Emerson ADV-1 service manual (Service
    Publication #66-82) p.11, part E1 "Edge Connector 15 Pcs. x 2 (2.54 Pitch), gold plating".
  * Odd contacts on the cart's component side, which faces the TV (the console's rear); even
    contacts on the solder side, the label face, toward the player: Digitpress Arcadia 2001 FAQ v2.7
    (Ward Shrake), https://www.digitpress.com/faq/arc2001.htm.
  * Pin map (design.EDGE): the same FAQ, and Jay Tilton's "arcacart" page (1998, Deathskull archive,
    arcarc.xmission.com/Web Archives/Deathskull (May-2006)/games/tech/arcacart.html: "30-pin female
    0.1"-spaced double-sided card edge connector").  They agree on every signal pin.  Tilton names pin
    1 "A12" and pin 30 "/Enable"; Digitpress explains why: pin 1 is the 2650's A13 wired as the ROM's
    A12 (the 4K block select), pin 30 the 2650's A12 used as the ROM's /CE.  This board follows the
    CPU names, as the firmware does (GP13 = pin 1, GP12 = pin 30).  Pin 29: GND (Tilton) or NC
    (Digitpress) -- left unconnected here, which is safe either way.
  * The board is "four centimeters" wide where it plugs in: the Digitpress FAQ.
  * Both sources draw the odd row 1..29 left to right with the even row 2..30 under it (pin 2 behind
    pin 1); Digitpress labels the odd row's view "component side ... faces the TV".  Neither says
    whether the edge is up or down in the drawing, so PIN1_LEFT below is read from it, not proven.
What is NOT sourced yet (fozztexx measures a real cart; README "Questions for fozztexx"):
  * which end of the rows pin 1 / pin 2 is at (PIN1_LEFT) -- a mirrored edge puts the console's +5V
    on an address line;
  * finger width / length / start, board thickness, the outline, the holes, the shell, the
    insertion depth.
VERIFIED stays False until every one of those is entered from his numbers.  While it is False
export.py stamps the fab package DO NOT ORDER and tools/audit/check_fab.py fails.
"""

VERIFIED = False

# ---- contacts --------------------------------------------------------------------------------
N_PER_FACE = 15
PITCH = 2.54
# Seen from the parts side (F.Cu, the face toward the TV) with the edge at the bottom: is pin 1 at
# the left end of the odd row?  Pin 2 sits directly behind pin 1 on the label face.  UNVERIFIED.
PIN1_LEFT = True
LAND_W = 1.8               # finger width (common 0.100" card-edge practice; UNVERIFIED)
LAND_Y0 = 0.5              # finger starts this far from the insertion edge (room for the bevel)
LAND_Y1 = 8.0              # ... and ends here
NECK_W = 0.5               # each finger continues as a masked neck ...
NECK_Y1 = 10.5             # ... to here, above the finger field, where the routers pick it up
FIELD_TOP = 9.0            # finger field: no tracks / vias / pour on F.Cu or B.Cu below this
PLANE_Y = 10.0             # inner planes stop this far from the insertion edge
THICKNESS = 1.6

# ---- outline (PROVISIONAL: a compact body over a 40 mm tab) ------------------------------------
TAB_W = 40.0               # Digitpress FAQ: "four centimeters" where it plugs in
TAB_D = 12.0               # straight tab section above the insertion edge (UNVERIFIED)
SHOULDER_D = 20.0          # 45-degree shoulders reach the full body width here (UNVERIFIED)
CHAMF = 0.8                # tab corner chamfer
BOARD_W = 56.0             # body width (UNVERIFIED: shell cavity unknown)
CART_H = 80.0              # insertion edge to top edge (UNVERIFIED)
TOP_R = 2.0                # top corner radius
PARTS_Y = 20.5             # no part courtyard closer than this to the insertion edge (UNVERIFIED:
                           # shell bottom / slot depth unknown)
HOLES = []                 # shell posts / screws: none until measured


def finger_x(pin):
    """Finger centre x (footprint frame, + = right seen from the parts side) for edge pin 1..30."""
    col = (pin - 1) // 2                     # 0..14 along the row, from the pin-1 end
    x = (col - (N_PER_FACE - 1) / 2) * PITCH
    return round(x if PIN1_LEFT else -x, 3)


def finger_layer(pin):
    """Odd pins on the parts side (F.Cu, toward the TV), even pins on the label face (B.Cu)."""
    return 'F.Cu' if pin % 2 else 'B.Cu'
