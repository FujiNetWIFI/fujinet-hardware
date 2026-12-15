"""Component placement for gen_pcb.py: key -> (x, y, rot), and the board frame the floorplan owns.

Board (tools/board_geom.py): seen from the top with the Spectrum to the south, J1's center line at x XC, the south
edge at y YS; the body runs 66 mm west and 44 mm east of XC and 98 mm north, the finger tab 10 mm more.  Positions
below are written relative to J1's center and the south edge -- R(x, s): x east, s north -- and turned into KiCad's
frame (y down) here.  Rotation CCW.  Parts are named by their design.py key, so a reference change never moves a part.

  south edge    J1 on the underside (gen_pcb flips it), its rows 4.8 / 9.88 mm in
  south band    the three '245s in a row behind J1, Spectrum side (south) toward their J1 pads and lanes: U_AW
                (A15-12, A0-3) west, U_DB (D0-7) beside it, U_AE (A4-11) east; their RP sides face north into the
                corridor that runs west to the RP's south side
  west wing     the RP2354B at rotation 90 (FujiNet-C1P / StudioII Rev0's macro; its regulator corner graft north-
                west): A4-A15 / D0-D4 on its south side, A0-A3 at its south-west corner, D5-D7 and the strobes on its
                east side, CLK / INT / RESET at its north-east corner, the ports' lines north.  Below it the USB
                bridge and the power block (USB-C's VBUS, the buck for the S3, the RP's LDO); the west edge carries
                the microSD-free connectors behind the 48K's MIC / EAR plugs: USB-C, the EAR jack, the DE9
  band, middle  the Schmitt / ROM / A15 / reset gates in front of the RP's east side (each taps its line's In2 lane)
  east edge     the microSD (south, clear of the 48K's 9 V plug) and the ESP32-S3-WROOM-1, its antenna over the edge
  north         the buttons and the status LEDs in a row behind the tab, the DIP switch, the logic-analyser header
Nothing with a hole goes in the lane band (|x| <= HG.LANE_HALF): only the edge connectors have holes, all in the wings.
"""
import math
import board_geom as board_geom

X_CENTER, Y_SOUTH = 120.0, 150.0                               # J1's center line, the south edge
BODY_W, BODY_E = X_CENTER - board_geom.W_WEST, X_CENTER + board_geom.W_EAST             # west / east edges
Y_SHOULDER = Y_SOUTH - board_geom.DEPTH                                  # the tab's shoulder (the body's north edge)
Y_TIPS = Y_SHOULDER - board_geom.TAB_DEPTH                              # the finger tips
BODY_N, BODY_S = Y_SHOULDER, Y_SOUTH                                     # the body
TAB_X0, TAB_X1 = X_CENTER - board_geom.TAB_W / 2, X_CENTER + board_geom.TAB_W / 2
KEY_X = X_CENTER + board_geom.pos_x(5)
HOLES = [(round(X_CENTER + xpos, 4), round(Y_SOUTH - sval, 4), board_geom.HOLE_D) for xpos,
         sval in board_geom.HOLES_REL]


def to_kicad(xpos, sval):
    """(x east of J1's center, s north of the south edge) -> KiCad (x, y)."""
    return round(X_CENTER + xpos, 4), round(Y_SOUTH - sval, 4)


def rot_pt(xpos, ypos, first):
    """gen_pcb.rot_pt: KiCad's rotation (CCW on screen, y down)."""
    rval = math.radians(first)
    return xpos * math.cos(rval) + ypos * math.sin(rval), -xpos * math.sin(rval) + ypos * math.cos(rval)


RP_PLACE = (-45.5, 40.0, 90)        # RP2354B center (relative) + rotation; gen_pcb turns the graft with it
S3_PLACE = (31.25, 60.0, 270)       # ESP32-S3-WROOM-1 center (relative), antenna east: its tip on the east edge


# In3 islands (absolute polygons; the base of In3 is +3V3, the S3's rail).
# +3V3_RP: the south band (the buffers and gates) and the RP with its caps and graft; the SD's corner and the west
# strip stay +3V3 (the buck in the south-west feeds the S3 round it)
def _poly(pts):
    return [to_kicad(xpos, sval) for xpos, sval in pts]


ISLANDS = [
    ('+3V3_RP', _poly([(-46.0, 0.6), (23.0, 0.6), (23.0, 47.0), (15.0, 47.0), (15.0, 60.0), (-24.0, 60.0),
                       (-24.0, 80.0), (-46.0, 80.0), (-46.0, 62.0), (-57.4, 62.0), (-57.4, 34.4), (-55.6, 34.4), (-55.6, 26.8), (-46.0, 26.8)])),
]

# The RP2354B macro (FujiNet-StudioII / O2 / C1P / ISA Rev0's), relative to the RP center for the RP at rotation 90,
# board frame (y down): rp_macro() turns it with the RP.
RP_MACRO = [
    # the north side carries the ports' and the strobes' lines: only DVDD 51 keeps a capacitor in line (0402, 0.3 mm
    # from the pin); the corner pins' (41, 60) sit at the corners, and IOVDD 50 / ADC_AVDD 59 (both on the +3V3_RP
    # ring inside the pins) take theirs beside them through the In3 plane
    # (C_IOV41 north-west, 0402, through the ring and plane: at the north-east corner it stood in the north-east
    # escape fan's way, rp_escape.py)
    ('C_IOV41', -2.6, -12.0, 90), ('C_IOV60', -5.3, -7.2, 90), ('C_DV51', 0.0, -6.6, 90),
    # C_IOV50 north of C_DV51, out of the north-east quadrant (it reaches pin 50 through the ring and the plane)
    ('C_IOV50', 0.0, -10.2, 90), ('C_ADC', -5.3, -10.2, 90),
    # this board: the north side carries 15 lines (CLK / INT / RESET / the pulls east, the ports' west) and the east
    # side 18 (D5-D7, the strobes, SWD, RUN, M1 and the ROM / A15 controls): only the crystal stays east, in line with
    # XIN / XOUT (pins 30 / 31) and its two caps beyond it, so nine lines pass south of it and eight north; the south
    # side's IOVDD / DVDD caps (5, 10, 15) and the east side's (24, 29, 32) go west and north-west (all on the rings)
    # (the RP 4 mm west of the lane band, 2026-12-15: its east pins drop vias in a free 5.7 mm field before the
    # band, where vias land only between the lanes; the supply caps sit in the corners, 0402, each within 14 mm of
    # its pin -- south-west for the south side's and the west side's, south-east / east for the east side's)
    # the south and west sides' supply caps in a row under the south escape fans (rp_escape.py)
    ('C_IOV5', -0.1, 11.6, 0), ('C_DV10', 1.6, 11.6, 0), ('C_IOV15', 3.3, 11.6, 0),
    ('C_IOV24', 9.6, 7.6, 90), ('C_IOV29', 12.0, 3.0, 90), ('C_DV32', -2.6, -10.2, 90),
    # the crystal (FujiNet-ISA Rev0's corner, routed there): R_XOUT (0402) in XOUT's own pin lane, XIN jogging into
    # IOVDD 29's free lane under it, so the lanes north of XOUT (SWD, RUN, M1, DRIVE, the enables) stay open;
    # XOUT_Y passes between the crystal's XIN and GND pads.  A 0603 R_XOUT standing across the lanes walled in
    # RD, WR, SWD and RUN (2026-12-14)
    # (the crystal 1.5 mm further east than the ISA's, C_XIN under its XIN pad: the east escape fans pass both)
    ('R_XOUT', 6.6, -0.2, 0), ('Y_RP', 11.7, -0.2, 0), ('C_XIN', 10.6, 3.2, 270), ('C_XOUT', 15.4, -1.05, 0),
    ('C_QSPI', -3.5, 11.6, 0), ('C_IOV76', -1.8, 11.6, 0),
    # the bulk in the island's south-west tongue; QSPI_SS's pull-up north-west and its BOOTSEL resistor north, on
    # the way to the button
    ('C_IOBULK', -8.30, 10.60, 0), ('R_SS', -7.10, -9.00, 90), ('R_BSEL', -7.70, -18.60, 90),
    # the SWD / RUN pads 4.4 mm further north: at -13.6 they walled the north-east quadrant, where 16 lines leave
    # the RP's north and east sides for the gates (CLK, INT, RESET, the pulls, M1, DRIVE, the enables)
    ('TP_RUN', 4.2, -18.0, 0), ('TP_SWDIO', 6.8, -18.0, 0), ('TP_SWCLK', 9.4, -18.0, 0), ('TP_GND', 12.0, -18.0, 0),
    ('R_RUN', 4.2, -20.9, 270),
    ('TP_DVDD', -9.5, -7.4, 0),
]


def rp_macro(place, rel_x, rel_y, rot=90):
    radius = rot - 90
    place('U_RP', rel_x, rel_y, rot)
    for key, delta_x, delta_y, rval in RP_MACRO:
        off_x, off_y = rot_pt(delta_x, delta_y, radius)
        place(key, rel_x + off_x, rel_y + off_y, (rval + radius) % 360)


def do_placement(place):
    def put(key, xpos, sval, rot=0):
        place(key, *to_kicad(xpos, sval), rot)

    # ---------------- the edge ----------------
    put('J_ZX', 0.0, board_geom.J1_ROW_FRONT + 2.54, 0)      # flipped onto the underside by gen_pcb (side 'bottom')
    place('J_TP', X_CENTER, Y_TIPS, 0)

    # ---------------- the '245s behind J1 ----------------
    sb_y = 19.0
    put('U_AW', -26.0, sb_y, 90)                       # Spectrum side (pins 2-9) south, west to east in edge order
    put('U_DB', -12.0, sb_y + 2.0, 270)                # Spectrum side (pins 11-18) south, its series resistors below
    put('U_AE', 22.0, sb_y, 90)
    # bypass beside each '245 (the north side is the RP lines' way out)
    put('C_AW', -30.6, 23.6, 90)
    put('C_DB', -6.4, 20.0, 90)
    put('C_AE', 16.8, 23.0, 90)
    # the Spectrum side's pull-downs and series resistors, between the buffers and J1 (or beside them)
    put('RN_AW1', -31.0, 13.0, 90)          # clear of the through-port A15 lane's end via (x -34.9)
    put('RN_AW2', -4.2, 14.2, 90)
    put('RS_D1', -15.2, 14.4, 90)
    put('RS_D2', -9.0, 14.4, 90)
    # the data pull-downs on ZX_D, over their lanes north-east of the RP (taps join them; design.py)
    put('RN_D1', -21.5, 60.0, 90)
    put('RN_D2', -14.0, 60.0, 90)
    put('RN_AE1', 14.4, 18.4, 0)
    put('RN_AE2', 29.6, 14.4, 0)
    put('C_BUFBULK', 2.0, 18.6, 90)
    # the data '245's OE gate (DRIVE AND /RD) east of it
    put('U_DOE', -1.6, 22.0, 0)
    put('C_DOE', 2.0, 22.4, 90)
    put('R_DRIVE', -1.6, 25.4, 0)
    # the A15 gate west of the lane band: J1's B1 tail (A15) in, the through-port's A15 lane's end via out
    put('U_A15', -38.8, 19.5, 0)
    put('C_A15', -38.8, 22.6, 0)
    put('R_DENY', -38.8, 25.0, 0)
    # /ROM1OE (upper 4) has no tap (both its gaps are the +5V / +9V lanes'): its driver sits by J1's tail
    put('U_ROM1', -26.4, 13.3, 0)
    put('C_ROM1', -22.9, 13.3, 90)

    # ---------------- the gates, each beside its lines' lanes (gen_pcb.taps(): a via in the lane's gap) ----------------
    put('U_ST1', 5.0, 38.0, 0)          # MREQ 16 / IORQ 17
    put('U_ST2', 10.5, 38.0, 0)         # RD 18 / WR 19
    put('U_ST3', -10.0, 38.0, 0)        # CLK 8 / INT 13
    put('U_ST4', 19.0, 38.0, 0)         # M1 24 / RESET 20
    for kval, xpos in (('C_ST1', 5.0), ('C_ST2', 10.5), ('C_ST3', -10.0), ('C_ST4', 19.0)):
        put(kval, xpos, 41.2, 0)
    put('RN_ST1', 8.0, 52.0, 90)        # MREQ / IORQ / RD / WR pull-downs
    put('RN_ST2', 14.0, 52.0, 90)       # CLK / INT / M1 / RESET pull-downs
    # +5V sense beside the +5V lane (x -27.94)
    put('U_ST5', -22.0, 46.0, 0)
    put('C_ST5', -22.0, 49.0, 0)
    put('R_5VSH', -25.6, 46.0, 90)
    put('R_5VSL', -18.6, 46.0, 90)
    # the ROM-disable drivers, the reset / NMI pulls
    put('U_ROMCS', 26.0, 46.0, 0)       # ROMCS lower 25
    put('C_ROMCS', 26.0, 43.0, 0)
    put('U_ROM2', -1.5, 46.0, 0)        # ROM2OE lower 15
    put('C_ROM2', -1.5, 49.0, 0)
    put('R_ROMCSEN', 22.6, 46.0, 90)
    put('R_ROM2EN', -4.6, 46.0, 90)
    put('U_RS', 6.0, 46.0, 0)           # NMI upper 14 / RESET lower 20
    put('C_RS', 6.0, 49.0, 0)
    put('R_RSTPD', 9.0, 46.0, 90)
    put('R_NMIPD', 3.0, 46.0, 90)

    # ---------------- RP2354B ----------------
    rel_x, rel_y = to_kicad(RP_PLACE[0], RP_PLACE[1])
    rp_macro(place, rel_x, rel_y, RP_PLACE[2])
    # graft parts (L_RP C_VREGIN C_DVBULK C_AVDD R_AVDD R_USBP R_USBM C_OTP) are placed by
    # gen_pcb.graft_parts() from tools/rpi_core_graft.sexpr, relative to U_RP
    # west of the north side's escape column (x -45.3 .. -37.7)
    put('D_LED', -53.0, 53.4, 0)
    put('R_LED', -53.0, 55.6, 0)
    put('TP_DBGTX', -49.4, 55.6, 0)
    put('TP_DBGRX', -46.8, 55.6, 0)

    # ---------------- the south-west: USB bridge and power ----------------
    # HRO's recommended layout puts the PCB edge 5.79 mm in front of the locating pegs: origin = edge + 3.2 here,
    # turned 270 the mouth faces west (Studio II's reference, PR #61)
    put('J_USB', -board_geom.W_WEST + 3.2, 44.0, 270)
    put('R_CC1', -63.2, 36.4, 0)
    put('R_CC2', -59.6, 36.4, 0)
    put('U_ESD', -58.0, 33.0, 0)
    put('C_VBUS', -63.6, 32.6, 90)
    put('C_VBUSHF', -61.6, 32.6, 90)
    put('F_VBUS', -62.0, 28.4, 0)
    put('TP_VBUS', -64.0, 24.8, 0)
    put('U_UART', -55.0, 25.0, 0)
    put('C_UART', -57.7, 29.8, 180)            # within 6 mm of VDD (pin 6, the west side)
    put('C_UARTBULK', -50.6, 28.8, 90)
    put('R_CPRST', -55.0, 20.4, 0)
    put('R_VBSH', -59.6, 22.4, 90)
    put('R_VBSL', -59.6, 18.8, 90)
    put('U_AUTOPROG', -50.6, 20.6, 0)
    # the buck (+3V3 for the S3) and the RP's LDO
    put('C_5VBULK', -63.6, 19.6, 90)
    put('TP_5V', -63.8, 12.0, 0)
    # turned 180: SW (pin 3) faces the inductor's SW pad across 1.9 mm, FB (pin 5) faces the divider to the west
    put('U_BUCK', -57.5, 12.0, 180)
    put('C_BIN', -62.2, 15.8,
        180)             # both within 5 mm of VIN (pin 4, north-west since the turn), +5V pads east
    put('C_BINHF', -59.2, 15.0, 0)
    put('L_BUCK', -53.0, 12.0, 0)
    put('R_FBH', -61.0, 10.6, 0)
    put('R_FBL', -60.8, 9.0, 0)
    put('C_BOUT1', -49.6, 13.2, 90)
    put('C_BOUT2', -47.4, 13.2, 90)
    put('TP_3V3S3', -50.0, 7.6, 0)
    put('U_LDO', -43.4, 13.0, 0)
    put('C_LDOIN', -43.4, 9.8, 0)
    put('C_LDOOUT', -40.0, 13.0, 90)
    put('TP_3V3', -40.0, 9.4, 0)

    # ---------------- the west edge: the EAR jack and the DE9 ----------------
    put('J_EAR', -board_geom.W_WEST + 6.0, 56.5, 90)          # the barrel's nose 3 mm past the edge
    put('C_EAR', -50.0, 58.4, 90)
    put('R_EARS', -47.6, 58.4, 90)
    put('R_EARG', -45.4, 58.4, 90)
    put('J_JOY', -board_geom.W_WEST + 9.5, 79.5, 270)         # the flange on the edge, the D through the shell
    put('F_JOY', -44.6, 64.2, 0)
    for kval, seg_start in (('R_JU', 67.4), ('R_JD', 69.6), ('R_JL', 71.8), ('R_JR', 74.0), ('R_JF', 76.2)):
        put(kval, -44.6, seg_start, 0)
    put('U_SR', -34.0, 72.0, 0)
    put('C_SR', -34.0, 77.8, 0)
    put('RN_SR1', -39.6, 72.0, 0)
    put('RN_SR2', -27.6, 72.0, 0)
    put('R_KEMPPU', -27.6, 76.4, 0)

    # ---------------- the north row: buttons, DIP, status LED ----------------
    put('SW_NMI', -28.0, 88.0, 0)
    put('SW_ZXRST', -19.0, 88.0, 0)
    put('SW_DIP', -38.0, 85.0, 0)
    put('SW_RESET', -8.0, 88.0, 0)
    put('SW_BOOTSEL', 1.0, 88.0, 0)
    put('SW_S3EN', 10.0, 88.0, 0)
    put('SW_S3BOOT', 19.0, 88.0, 0)
    put('D_RST', -8.0, 82.6, 0)
    put('R_RUNCTL', 0.0, 82.6, 0)
    put('R_BSELCTL', 3.4, 82.6, 0)
    put('D_WS', 31.0, 88.4, 0)
    put('C_WS', 33.8, 88.4, 90)
    put('R_WS', 28.4, 85.2, 0)
    put('U_LEDBUF', 26.0, 81.8, 0)
    put('C_LEDBUF', 29.6, 81.8, 90)
    # the logic-analyser header (not fitted, SMD), in the open middle
    put('J_LA', -6.0, 64.0, 0)

    # ---------------- the ESP32-S3-WROOM-1, its supply, EN and the USB bridge's auto-program ----------------
    put('U_S3', S3_PLACE[0], S3_PLACE[1], S3_PLACE[2])
    # 3V3 (pin 2) and EN (pin 3) are at the north side's east end, beside the antenna
    put('C_S3', 34.4, 71.4, 0)
    put('C_S3BULK', 31.0, 71.6, 0)
    put('R_EN', 27.6, 71.4, 0)
    put('C_EN', 27.6, 73.6, 0)

    # ---------------- the east edge: the microSD, south of the S3 ----------------
    put('J_SD', board_geom.W_EAST - 9.8, 27.0,
        90)            # mouth on the east edge, south of the S3 footprint's keep-out
    # the pull-ups north of the socket, on its lines' way to the S3 (west of it they walled the pins in)
    put('RN_SD', 26.6, 38.6, 0)
    put('R_SDCD', 30.0, 38.6, 90)
    put('C_SD', 23.4, 38.6, 90)

    # layout experiments: PLACEMENT_OVERRIDES='{"KEY": [x, y, rot], ...}' moves parts after the table above
    import json, os
    for key, (xpos, ypos, rval) in json.loads(os.environ.get('PLACEMENT_OVERRIDES', '{}')).items():
        place(key, xpos, ypos, rval)


def place_of(key):
    """(x, y, rot) of one part, from the table above (the shell reads it)."""
    got = {}
    do_placement(lambda kval, xpos, ypos, rval=0: got.__setitem__(kval, (xpos, ypos, rval)))
    return got[key]


# parts allowed past the body's outline (west, north, east, south, mm): the edge connectors' fronts
OVERHANG = {'J_USB': (1.2, 0.2, 0.2, 0.2), 'J_EAR': (3.6, 0.2, 0.2, 0.2), 'J_JOY': (6.6, 0.2, 0.2, 0.2),
            'J_SD': (0.2, 0.2, 0.6, 0.2), 'U_S3': (0.2, 0.2, 0.6, 0.2)}
JLC_ORDER = None
TITLE_XY = to_kicad(-26.0, 94.0)
FIDUCIALS = [('FID1',) + to_kicad(-51.0, 92.5), ('FID2',) + to_kicad(36.0, 44.0), ('FID3',) + to_kicad(-44.0, 3.0)]
