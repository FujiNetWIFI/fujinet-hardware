"""Component placement for gen_pcb.py: key -> (x, y, rot), and the board frame the floorplan owns.

Board (tools/board_geom.py): an 84 x 100 mm rectangle seen from the top, positions written relative to its north-west
corner -- R(x, y): x east, y south -- and turned into KiCad's frame (y down) here.  Rotation CCW.  Parts are named by
their design.py key, so a reference change never moves a part.

  south band    J1 (the ribbon from the BBC) and J2 (the feed-through) along the south edge, both turned 180 so pin 1 is
                at their EAST end: west to east the address pins, the data pins, then the strobes (and the grounds on
                the north row) -- the order the RP2354B's pins take round its south-west corner, south side and
                south-east corner
  receivers     between J1 and the RP: U_AB (A0-A7) under the RP's south-west corner, U_DB (D0-D7) under its south
                side, the Schmitt receivers, the OE* gate, the NIRQ / NNMI drivers and the audio filter under its
                south-east corner; each '245 turned so its bus side faces J1 (south) and its RP side the RP (north)
  north-west    the RP2354B at rotation 90 (FujiNet-ZX / C1P / StudioII Rev0's macro, its regulator corner graft
                north-west): GP0-3 at its south-west corner, GP4-20 along the south side, GP21-24 at the east side's
                south end, the S3 link (GP36-39) on the north side; the buttons along the north edge
  north-east    the ESP32-S3-WROOM-1, its antenna on the north edge (Espressif's keep-out off the board), its link /
                RUN / BOOTSEL / USB pads facing the RP (west)
  east edge     the microSD under the S3, then USB-C with the CP2102N, then the power block (the aux header, the
                fuses, the TPS2116 mux, the S3's buck, the RP's LDO) down to the south-east corner
"""
import math
import board_geom as board_geom

BODY_W, BODY_N = 100.0, 100.0                                  # the north-west corner (KiCad frame)
BODY_E, BODY_S = BODY_W + board_geom.WIDTH, BODY_N + board_geom.HEIGHT
HOLES = [(round(BODY_W + xpos, 4), round(BODY_N + ypos, 4), board_geom.HOLE_D) for xpos, ypos in board_geom.HOLES_REL]


def to_kicad(xpos, ypos):
    """(x east, y south of the north-west corner) -> KiCad (x, y)."""
    return round(BODY_W + xpos, 4), round(BODY_N + ypos, 4)


def rot_pt(xpos, ypos, first):
    """gen_pcb.rot_pt: KiCad's rotation (CCW on screen, y down)."""
    rval = math.radians(first)
    return xpos * math.cos(rval) + ypos * math.sin(rval), -xpos * math.sin(rval) + ypos * math.cos(rval)


RP_PLACE = (28.0, 30.0, 90)          # RP2354B center (relative) + rotation; gen_pcb turns the graft with it
S3_PLACE = (72.0, 12.85, 0)          # ESP32-S3-WROOM-1 origin (relative), antenna north: its tip on the north edge


def _poly(pts):
    return [to_kicad(xpos, ypos) for xpos, ypos in pts]


# In2 islands (absolute polygons; the base of In2 is +3V3, the S3's rail).
# +3V3_RP: the RP with its caps and graft, the receivers, and a tongue east to the LDO; +5V: the power block (the mux's
# output, the buck's and the LDO's inputs).  The S3, the microSD and the USB bridge stay on +3V3.
ISLANDS = [
    ('+3V3_RP', _poly([(1.0, 8.0), (50.0, 8.0), (50.0, 54.0), (59.0, 54.0), (59.0, 68.0), (66.0, 68.0),
                       (66.0, 77.5), (60.0, 77.5), (60.0, 74.0), (1.0, 74.0)])),
    ('+5V', _poly([(60.0, 78.5), (68.0, 78.5), (68.0, 69.5), (83.0, 69.5), (83.0, 99.0), (60.0, 99.0)])),
]

# The RP2354B macro (FujiNet-ZX / StudioII / O2 / C1P / ISA Rev0's), relative to the RP center for the RP at rotation
# 90, board frame (y down): rp_macro() turns it with the RP.  The supply caps sit in the corners and on the north
# side (0402 where a pin's neighbours leave no room), the crystal east in line with XIN / XOUT (pins 30 / 31), the
# SWD / RUN pads north-east.
RP_MACRO = [
    ('C_IOV41', -2.6, -12.0, 90), ('C_IOV60', -5.3, -7.2, 90), ('C_DV51', 0.0, -6.6, 90),
    ('C_IOV50', 0.0, -10.2, 90), ('C_ADC', -5.3, -10.2, 90),
    ('C_IOV5', -0.1, 11.6, 0), ('C_DV10', 1.6, 11.6, 0), ('C_IOV15', 3.3, 11.6, 0),
    ('C_IOV24', 9.6, 7.6, 90), ('C_IOV29', 12.0, 3.0, 90), ('C_DV32', -2.6, -10.2, 90),
    ('R_XOUT', 6.6, -0.2, 0), ('Y_RP', 11.7, -0.2, 0), ('C_XIN', 10.6, 3.2, 270), ('C_XOUT', 15.4, -1.05, 0),
    ('C_QSPI', -3.5, 11.6, 0), ('C_IOV76', -1.8, 11.6, 0),
    ('C_IOBULK', -8.30, 10.60, 0), ('R_SS', -7.10, -9.00, 90), ('R_BSEL', -7.70, -18.60, 90),
    ('TP_RUN', 4.2, -18.0, 0), ('TP_SWDIO', 6.8, -18.0, 0), ('TP_SWCLK', 9.4, -18.0, 0), ('TP_GND', 12.0, -18.0, 0),
    ('R_RUN', 4.2, -20.9, 270),
    ('TP_DVDD', -9.5, -7.4, 0),
]

# The TPS2116 corner (FujiNet-ISA Rev0's), relative to U_MUX at rotation 0 (SOT-583: VIN1 3 and MODE 5 diagonal, joined
# under the package by gen_pcb.mux_copper)
MUX_MACRO = [('R_PR1H', -2.6, 0.5, 270), ('R_PR1L', -2.6, 3.5, 270), ('C_MUX1', -4.2, 1.1, 270),
             ('C_MUX2', 2.4, 1.1, 270)]


def rp_macro(place, rel_x, rel_y, rot=90):
    radius = rot - 90
    place('U_RP', rel_x, rel_y, rot)
    for key, delta_x, delta_y, rval in RP_MACRO:
        off_x, off_y = rot_pt(delta_x, delta_y, radius)
        place(key, rel_x + off_x, rel_y + off_y, (rval + radius) % 360)


def mux_macro(place, mux_x, mux_y):
    place('U_MUX', mux_x, mux_y, 0)
    for key, delta_x, delta_y, rval in MUX_MACRO:
        place(key, round(mux_x + delta_x, 4), round(mux_y + delta_y, 4), rval)


def do_placement(place):
    def put(key, xpos, ypos, rot=0):
        place(key, *to_kicad(xpos, ypos), rot)

    # ---------------- the 1MHz bus headers ----------------
    put('J_BBC', board_geom.HDR_X, board_geom.J1_Y, 180)
    put('J_THRU', board_geom.HDR_X, board_geom.J2_Y, 180)

    # ---------------- the RP2354B and its macro ----------------
    rp_macro(lambda key, xpos, ypos, rot: put(key, xpos, ypos, rot), *RP_PLACE)

    # ---------------- the receivers, in rows between the RP (north) and J1 (its box from y 74.2) ----------------
    # J1's pins (turned 180, pin 1 east): A7..A0 at x 12.7-20.3, D7..D0 at x 22.8-33.0, AIN 35.5, RST 38.1, FD 40.6,
    # FC 43.2, NIRQ 45.7, NNMI 48.2, 1MHzE 50.8, R/W 53.3 (the strobes on the south row)
    # address: U_AB turned 90 (A side, the bus, south; B side, the RP, north); VCC (20) at its north-west corner
    put('U_AB', 16.5, 62.0, 90)
    put('C_AB', 11.6, 59.2, 90)
    put('RN_A1', 19.5, 70.6, 90)
    put('RN_A2', 13.5, 70.6, 90)
    # data: U_DB turned 270 (A side, the RP, north; B side, the bus, south): DIR (1) at its north-east corner, OE* (19)
    # and VCC (20) at its south-east end; the series arrays and pull-downs between it and J1
    put('U_DB', 28.4, 62.0, 270)
    put('C_DB', 33.8, 64.0, 90)
    put('RS_D1', 31.4, 68.4, 90)
    put('RS_D2', 25.6, 68.4, 90)
    put('RN_D1', 31.4, 72.2, 90)
    put('RN_D2', 25.6, 72.2, 90)
    put('R_DRIVE', 33.6, 57.4, 90)
    put('U_DOE', 36.8, 60.4, 0)
    put('C_DOE', 36.8, 57.0, 0)
    # the strobes and the hooks
    put('U_E', 51.0, 59.6, 0)
    put('C_E', 51.0, 56.4, 0)
    put('R_EDLY', 47.0, 56.0, 90)
    put('C_EDLY', 44.8, 56.0, 90)
    put('U_CT3', 42.4, 60.4, 0)
    put('C_CT3', 42.4, 57.0, 0)
    put('U_CT1', 51.6, 65.8, 0)
    put('C_CT1', 55.0, 65.8, 90)
    put('U_CT2', 39.6, 66.4, 0)
    put('C_CT2', 39.6, 63.0, 0)
    put('RN_CT', 52.0, 71.2, 90)
    put('R_RSTPD', 38.1, 71.6, 90)
    put('C_BUFBULK', 21.2, 57.2, 90)
    put('U_IRQ', 46.6, 66.0, 0)
    put('C_IRQ', 46.6, 63.2, 0)
    put('R_IRQPD', 43.4, 64.6, 0)
    put('R_NMIPD', 43.4, 66.8, 0)
    put('JP_IRQ', 45.7, 71.4, 90)
    put('JP_NMI', 48.24, 71.4, 90)
    # Analogue In (pin 16, x 35.5): the jumper over the pin, the filter north of it
    put('JP_AUD', 41.6, 47.6, 0)
    put('R_AUDB', 44.6, 50.4, 90)
    put('C_AUDB', 46.8, 50.4, 90)
    put('C_AUDF', 49.0, 50.4, 90)
    put('R_AUD', 51.2, 50.4, 90)

    # ---------------- the north edge: buttons; the RP's LED, debug pads, USB series, RUN / BOOTSEL controls ------
    put('SW_RESET', 12.0, 4.4, 0)
    put('SW_BOOTSEL', 20.0, 4.4, 0)
    put('SW_BTNB', 28.0, 4.4, 0)
    put('SW_S3EN', 36.0, 4.4, 0)
    put('SW_S3BOOT', 44.0, 4.4, 0)
    put('D_RST', 12.0, 9.6, 0)
    put('R_BTNB', 28.0, 9.4, 0)
    put('R_RUNCTL', 44.0, 13.6, 0)
    put('R_BSELCTL', 44.0, 15.6, 0)
    put('R_LED', 18.0, 13.6, 0)
    put('D_LED', 18.0, 15.6, 0)
    put('TP_DBGTX', 22.6, 14.0, 0)
    put('TP_DBGRX', 25.6, 14.0, 0)
    put('R_USBP', 14.4, 23.2, 0)
    put('R_USBM', 14.4, 25.0, 0)
    # the logic-analyser header (not fitted, SMD), on the west edge beside the RP
    put('J_LA', 7.6, 40.0, 0)

    # ---------------- the ESP32-S3-WROOM-1 ----------------
    put('U_S3', *S3_PLACE)
    put('C_S3', 60.4, 9.0, 90)
    put('C_S3BULK', 58.2, 9.0, 90)
    put('R_EN', 60.4, 12.6, 90)
    put('C_EN', 58.2, 12.6, 90)
    # NIO's GPIO LEDs (IO2 / IO1, the module's north-east pads: their lines run under it) and the WS2812 by IO48
    put('R_LWIFI', 52.6, 9.2, 0)
    put('D_WIFI', 52.6, 11.2, 0)
    put('R_LBUS', 52.6, 13.4, 0)
    put('D_BUS', 52.6, 15.4, 0)
    put('D_WS', 56.0, 31.0, 0)
    put('C_WS', 58.8, 31.0, 90)
    put('R_WS', 56.0, 27.8, 0)
    put('U_LEDBUF', 52.2, 28.2, 0)
    put('C_LEDBUF', 52.2, 31.6, 0)

    # ---------------- the east edge: microSD, USB-C + bridge, power ----------------
    put('J_SD', board_geom.WIDTH - 9.8, 36.0, 90)            # mouth on the east edge, under the S3
    put('RN_SD', 64.4, 32.0, 0)
    put('R_SDCD', 64.4, 36.0, 90)
    put('C_SD', 64.4, 39.0, 90)
    # HRO's recommended layout puts the PCB edge 5.79 mm in front of the locating pegs: origin = edge - 3.2 here,
    # turned 90 the mouth faces east (FujiNet-ZX Rev0's west-edge receptacle, mirrored)
    put('J_USB', board_geom.WIDTH - 3.2, 58.0, 90)
    put('R_CC1', 72.6, 53.0, 0)
    put('R_CC2', 72.6, 62.8, 0)
    put('U_ESD', 72.4, 58.0, 90)
    put('C_VBUS', 70.0, 65.2, 90)
    put('C_VBUSHF', 72.2, 65.2, 90)
    put('U_UART', 66.0, 58.0, 0)
    put('C_UART', 61.0, 55.8, 90)
    put('C_UARTBULK', 62.2, 52.4, 0)
    put('R_CPRST', 66.0, 53.2, 0)
    put('R_VBSH', 65.6, 63.4, 90)
    put('R_VBSL', 67.6, 63.4, 90)
    put('U_AUTOPROG', 62.4, 62.4, 0)
    # power: the aux header on the east edge, its fuse, the mux corner west of it; VBUS's fuse by USB-C
    put('J_AUX', board_geom.WIDTH - 4.4, 84.0, 270)
    put('F_AUX', 74.4, 84.0, 90)
    put('TP_AUX', 74.4, 89.4, 0)
    put('F_VBUS', 78.6, 68.4, 0)
    put('TP_VBUS', 81.2, 71.6, 0)
    mux_macro(put, 70.0, 79.0)
    put('C_5VBULK', 74.6, 76.0, 0)
    put('TP_5V', 78.0, 77.2, 0)
    # the S3's buck and the RP's LDO
    put('U_BUCK', 66.0, 88.0, 180)
    put('C_BIN', 61.8, 85.8, 0)
    put('C_BINHF', 61.8, 87.8, 0)
    put('L_BUCK', 66.0, 93.4, 0)
    put('R_FBH', 61.8, 90.4, 0)
    put('R_FBL', 61.8, 92.4, 0)
    put('C_BOUT1', 70.6, 93.4, 90)
    put('C_BOUT2', 72.8, 93.4, 90)
    put('TP_3V3S3', 76.0, 95.6, 0)
    put('U_LDO', 63.6, 72.2, 0)
    put('C_LDOIN', 67.0, 72.2, 90)
    put('C_LDOOUT', 63.6, 75.4, 0)
    put('TP_3V3', 63.6, 69.0, 0)

    # layout experiments: PLACEMENT_OVERRIDES='{"KEY": [x, y, rot], ...}' moves parts after the table above
    import json, os
    for key, (xpos, ypos, rval) in json.loads(os.environ.get('PLACEMENT_OVERRIDES', '{}')).items():
        place(key, xpos, ypos, rval)


def place_of(key):
    """(x, y, rot) of one part, from the table above."""
    got = {}
    do_placement(lambda kval, xpos, ypos, rval=0: got.__setitem__(kval, (xpos, ypos, rval)))
    return got[key]


# parts allowed past the body's outline (west, north, east, south, mm): the edge connectors' fronts
OVERHANG = {'J_USB': (0.2, 0.2, 1.2, 0.2), 'J_SD': (0.2, 0.2, 0.6, 0.2), 'U_S3': (0.2, 0.6, 0.2, 0.2),
            'J_AUX': (0.2, 0.2, 0.6, 0.2)}
JLC_ORDER = None
TITLE_XY = to_kicad(62.0, 98.4)
FIDUCIALS = [('FID1',) + to_kicad(2.4, 56.0), ('FID2',) + to_kicad(58.0, 46.0), ('FID3',) + to_kicad(3.0, 86.0)]
