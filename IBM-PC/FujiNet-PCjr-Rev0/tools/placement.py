"""Component placement for gen_pcb.py: key -> (x, y, rot), and the board frame the floorplan owns.

Board: the sidecar of tools/board_geom.py, x 50..190, y 40..106, seen from its outer face (F.Cu: every part and
the AMP shroud), the bottom edge toward the desk, the PCjr's front to the left (west).  y down, rotation CCW.  Parts
are named by their design.py key, so a reference change never moves a part.

  south         the PCjr I/O channel, pin 1 west, its A row 11.43 mm above the bottom edge (the adapter's / jr-IDE's)
  above it      the five bus switches in a row (A pins south, channel 0 west), in the RP's order: A0-A7, A8-A15,
                A16-A19 + the strobes, D0-D7, the controls (D0-D7's lines run west to the connector on B.Cu)
  centre        the RP2354B at rotation 90 (FujiNet-ISA Rev0's macro): A4-A19 on its south side over the
                address switches; its crystal east, its regulator corner and USB west
  north-east    the ESP32-S3-WROOM-1, its antenna flush with the top edge over a copper-free band
  east edge     USB-C and the microSD (mouths at the case wall, toward the PCjr's back), the USB bridge
  west edge     the status LED (lens toward the user), the DIP switch, the buttons along the top
  west, middle  the expansion RAM: the SRAM (pins north / south) and its 74HCT151 east of it, under the DIP switch
  east, middle  the power block: the fuses, the TPS2116 mux, the RP's LDO, the buck
"""
import math
import board_geom as HG

X0, Y0 = 50.0, 40.0
X1, Y1 = X0 + HG.BOARD_W, Y0 + HG.BOARD_H
XC, YC = (X0 + X1) / 2, (Y0 + Y1) / 2
YS = Y1                                          # (the ISA card's name: the routable area's south limit)
YT = Y1
TAB_X0 = TAB_X1 = None
HOLES = [(X0 + HG.HOLE_IN, Y0 + HG.HOLE_IN, HG.HOLE_D), (X1 - HG.HOLE_IN, Y0 + HG.HOLE_IN, HG.HOLE_D),
         (X0 + HG.HOLE_IN, Y1 - HG.HOLE_IN, HG.HOLE_D), (X1 - HG.HOLE_IN, Y1 - HG.HOLE_IN, HG.HOLE_D)]
EDGE = (round(X0 + HG.CONN_PIN1_X, 4), round(Y1 - HG.ROW_A_UP, 4), 0)   # the connector: pin A1
DY = 4.0                                         # the 70 mm board's extra height: everything from the RP's row
                                                 # down moves this far south, the top-edge row stays (the RP's
                                                 # north escapes get the room)
RP = (104.0, 64.0 + DY, 90)                      # RP2354B centre + rotation (gen_pcb turns the graft with it)
E = 16.0                                         # the east blocks' shift from the first (124 mm) floorplan
ES = 10.0                                        # the S3's (and the power block's, west of its foot): its footprint's
                                                 # keep-out (x +-24) ends 4 mm short of the north-east hole's circle
S3 = (148.0 + ES, Y0 + 12.75, 0)                 # ESP32-S3-WROOM-1 centre: its antenna end flush with the top edge
RPSMA_KEEP = None
TAB_KEEP = []


def rot_pt(x, y, a):
    """gen_pcb.rot_pt: KiCad's rotation (CCW on screen, y down)."""
    r = math.radians(a)
    return x * math.cos(r) + y * math.sin(r), -x * math.sin(r) + y * math.cos(r)


def pin_x(num):
    """Board x of connector pin num (A / B 1-30): 1 at the west end."""
    return round(EDGE[0] + (num - 1) * HG.PITCH, 4)


# In2 islands (absolute polygons; the base of In2 is +3V3, the S3's rail).
# +3V3_RP: the RP, its ring's corner vias, its caps, the graft corner, the bus switches and the LDO
RP_ISLAND = [(X0, 48.0), (122.0, 48.0), (122.0, 62.0 + DY), (135.4, 62.0 + DY), (135.4, 74.0 + DY), (125.4, 74.0 + DY), (125.4, 89.5 + DY),
             (X0, 89.5 + DY)]
# +5V (the mux's output, the buck's and the LDO's input): the power block
P5_ISLAND = [(135.8, 58.4 + DY), (147.8, 58.4 + DY), (147.8, 77.2 + DY), (135.8, 77.2 + DY)]
# PCJR_5V (the PCjr's +5V, ahead of the fuse): the expansion RAM's supply, under the west block and along the
# connector to pin A6, whose plated hole joins it on In2; over the +3V3_RP island (higher priority).  The notch
# north-east keeps clear of R_DIP5's via, the step south of the RAM of the A0-A7 switch's and C_SWL's VCC vias;
# the south edge stays 0.5 mm off the B row's pads
RAM5V_ISLAND = [(X0, 62.0), (80.3, 62.0), (80.3, 62.4 + DY), (86.4, 62.4 + DY), (86.4, 75.4 + DY), (76.6, 75.4 + DY),
                (76.6, 89.5 + DY), (89.3, 89.5 + DY), (89.3, 99.7), (X0, 99.7)]

# The RP2354B macro (FujiNet-StudioII / O2 / C1P / ISA Rev0's), relative to the RP centre, for the RP at rotation 90
RP_MACRO = [
    # the north side carries fifteen GPIOs (GP33-47): its band stays clear for their escape.  Only DVDD 51 keeps a
    # capacitor in line (0402, 0.3 mm from the pin); the corner pins' (41, 60) sit at the corners, and IOVDD 50 /
    # ADC_AVDD 59 (both on the +3V3_RP ring inside the pins) take theirs through the In2 plane: IOVDD 50's north of
    # DVDD 51's, in the wedge between the jumper lines (north-west) and DBG_TX / LED (north-east), out of the control
    # lines' corridor east; the RUN / GND pads 1 mm further north widen that corridor to 3 mm (no SWD pads)
    ('C_IOV41', 5.3, -7.2, 90), ('C_IOV60', -5.3, -7.2, 90), ('C_DV51', 0.0, -6.6, 90),
    ('C_IOV50', 0.0, -9.6, 90), ('C_ADC', -5.3, -10.2, 90),
    ('C_IOV24', 9.6, -4.6, 0), ('C_IOV29', 9.6, -6.2, 0), ('C_DV32', 9.6, -7.8, 0),
    # the crystal: R_XOUT (0402) in XOUT's own pin lane, XIN jogging into IOVDD 29's free lane under it, so the
    # lanes north of XOUT (SWD, RUN, the strobes) stay open; XOUT_Y passes between the crystal's XIN and GND pads
    ('R_XOUT', 6.6, -0.2, 0), ('Y_RP', 10.2, -0.2, 0), ('C_XIN', 9.1, 3.4, 270), ('C_XOUT', 13.9, -1.05, 0),
    ('C_QSPI', -11.6, 1.1, 0), ('R_SS', -11.6, 2.7, 0), ('R_BSEL', -11.6, 4.3, 180),
    ('C_IOV76', -11.6, -0.5, 0), ('C_IOBULK', -14.6, 1.9, 90),
    # the south side's three and the SWD / RUN pads off the north escape corridor (FujiNet-ISA Rev0)
    ('C_IOV5', -11.6, 5.9, 0), ('C_IOV15', -11.6, 7.5, 0), ('C_DV10', -7.4, -8.2, 90),
    ('TP_RUN', 8.6, -13.0, 0), ('TP_GND', 11.2, -13.0, 0),
    ('R_RUN', 6.2, -15.6, 0),
    ('TP_DVDD', -9.4, -9.4, 0),
]


# The TPS2116 corner, relative to U_MUX at rotation 0 (SOT-583: VIN1 3 and MODE 5 diagonal, joined under the
# package by gen_pcb.mux_copper(), with VIN1's lane west, PR1's below it, VIN2's east)
MUX_MACRO = [('R_PR1H', -2.6, 0.5, 270), ('R_PR1L', -2.6, 3.5, 270), ('C_MUX1', -4.2, 1.1, 270),
             ('C_MUX2', 2.4, 1.1, 270)]


def mux_macro(place, mx, my):
    place('U_MUX', mx, my, 0)
    for key, dx, dy, r in MUX_MACRO:
        place(key, round(mx + dx, 4), round(my + dy, 4), r)


def rp_macro(place, rx, ry, rot=90):
    rr = rot - 90
    place('U_RP', rx, ry, rot)
    for key, dx, dy, r in RP_MACRO:
        ox, oy = rot_pt(dx, dy, rr)
        place(key, rx + ox, ry + oy, (r + rr) % 360)


def do_placement(place_at):
    # parts from the RP's row down sit DY lower than the 66 mm floorplan put them (the table keeps its numbers);
    # the RP macro moves with RP
    macro = {k for k, _, _, _ in RP_MACRO} | {'U_RP'}

    def place(key, x, y, rot=0):
        if key not in macro and key != 'J_ISA' and y >= 57.9:
            y = y + DY
        place_at(key, x, y, rot)

    # ---------------- the I/O channel ----------------
    place('J_ISA', *EDGE)

    # ---------------- the bus switches, A pins (south) toward the connector ----------------
    # in the order the RP's sides hand the lines out (A0-7 west / south-west, A8-15 south, A16-19 + the strobes
    # south-east, D0-7 east, the controls north-east), not the connector's: D0-D7 sit at the connector's west end,
    # and their eight lines cross to it on B.Cu under the other switches' F.Cu drops instead of under the RP
    ys = 82.6
    for key, x in (('U_SWL', 84.0), ('U_SWM', 97.6), ('U_SWH', 111.2), ('U_SWD', 124.8), ('U_SWC', 138.4)):
        place(key, x, ys, 90)
        place('C_' + key[2:], x - 4.4, ys - 5.6, 0)
    place('C_SWBULK', 114.4, 76.0, 90)
    place('RN_STB', 116.6, 70.4, 0)
    place('JP_RDY', 144.0, 82.0, 270)
    place('JP_IRQ2', 147.4, 82.0, 270)
    place('JP_IRQ7', 150.8, 82.0, 270)

    # ---------------- RP2354B ----------------
    rx, ry, rr = RP
    rp_macro(place, rx, ry, rr)
    # DVDD 32's capacitor: the east side's lanes leave its pin no way out (as FujiNet-ISA Rev0): beside the DVDD test
    # pad, on the regulator corner's DVDD node
    place('C_DV32', rx - 12.4, ry - 9.4, 180)
    # graft parts (L_RP C_VREGIN C_DVBULK C_AVDD R_AVDD R_USBP R_USBM C_OTP) are placed by
    # gen_pcb.graft_parts() from tools/rpi_core_graft.sexpr, relative to U_RP

    # ---------------- north-west: the DIP switch; the CLK strap, the LED and the pads north of the RP ----------
    place('SW_DIP', 73.9, 57.27, 270)             # EasyEDA's frame turned into a column: pins 1-5 where the 5-way's were
    place('RN_DIP', 82.0, 54.0, 90)
    place('R_DIP5', 82.0, 59.4, 90)
    place('R_CLK', 106.6, 51.0, 0)            # GP33 is the north side's east end: its strap north, past the band
    place('D_LED', 116.0, 46.0, 0)
    place('R_LED', 116.0, 48.0, 0)
    # GP37 (idle on a PCjr) runs with the control lines between READY and IRQ to the control switch's spare channel
    place('TP_SEL', 139.8, 77.4, 0)               # (DY: 81.4, between the mux corner and the switch's pins)
    place('TP_DBGTX', 123.0, 44.6, 0)
    # GP46 / GP47 leave at the north side's west end: their pads north-west of the RP
    place('TP_GP46', 88.0, 51.4, 0)
    place('TP_GP47', 88.0, 54.0, 0)

    # ---------------- buttons along the top edge; RUN / BOOTSEL from the S3 ----------------
    place('SW_RESET', 63.0, 45.0, 0)
    place('SW_BOOTSEL', 71.0, 45.0, 0)
    place('SW_S3EN', 128.6 + ES, 49.4, 0)          # below the WROOM-1's antenna keep-out (y < 46)
    place('SW_S3BOOT', 128.6 + ES, 55.6, 0)
    # the RESET steering and the S3's RUN control beside the RUN pads (RUN, S3 EN local): only RST_BTN runs west,
    # along the top edge, to the button
    place('D_RST', 117.6, 51.4, 0)
    place('R_RUNCTL', 114.0, 52.0, 90)
    place('R_BSELCTL', 94.0, 48.0, 90)

    # ---------------- the ESP32-S3-WROOM-1, its supply and EN ----------------
    place('U_S3', *S3)
    place('C_S3', 135.4 + ES, 48.6, 0)
    place('C_S3BULK', 135.4 + ES, 50.4, 0)
    place('R_EN', 135.6 + ES, 53.4, 90)
    place('C_EN', 133.6 + ES, 53.4, 90)

    # ---------------- the west edge: the status LED (lens toward the user) and its buffer ----------------
    # south of the RAM's fan-in, west of the connector's peg; +5V and the data line come along the bottom edge
    place('D_WS', X0 + 0.9, 93.0, 270)
    place('R_WS', 55.4, 93.0, 90)
    place('C_WS', 55.4, 89.2, 0)
    place('U_LEDBUF', 59.4, 93.6, 0)
    place('C_LEDBUF', 59.4, 97.0, 0)

    # ---------------- the east edge: USB-C, microSD ----------------
    place('J_USB', X1 - 3.2, 57.0, 90)
    place('U_ESD', 162.4 + E, 57.0, 270)           # D- north, D+ south on the bridge's side, as the CP2102N's pins
    place('R_CC1', 162.4 + E, 53.0, 0)
    place('R_CC2', 162.4 + E, 61.0, 0)
    place('C_VBUS', 160.0 + E, 52.6, 90)
    place('C_VBUSHF', 160.0 + E, 61.4, 90)
    place('F_VBUS', 162.6 + E, 66.8, 90)
    place('TP_VBUS', 165.8 + E, 64.4, 0)
    place('J_SD', X1 - 9.8, 79.6, 90)
    place('C_SD', 155.2 + E, 76.6, 90)
    place('RN_SD', 155.2 + E, 80.0, 90)
    place('R_SDCD', 155.2 + E, 84.4, 90)

    # ---------------- the USB bridge, under the S3 ----------------
    place('U_UART', 150.0 + E, 71.0, 180)
    place('C_UART', 145.6 + E, 71.0, 90)
    place('C_UARTBULK', 145.6 + E, 74.4, 90)
    place('R_CPRST', 150.0 + E, 75.6, 0)
    place('R_VBSH', 155.2 + E, 69.6, 90)          # clear of the CP2102N's +3V3 via (gen_pcb.uart_copper)
    place('R_VBSL', 155.2 + E, 73.0, 90)
    place('U_AUTOPROG', 142.4 + E, 68.4, 90)
    place('F_ISA', 142.6, 87.6, 0)

    # ---------------- the power block, between the RP's crystal and the S3 ----------------
    place('U_BUCK', 130.0 + ES, 62.0, 0)
    place('C_BIN', 127.2 + ES, 63.8, 90)
    place('C_BINHF', 127.2 + ES, 60.2, 90)
    place('L_BUCK', 134.6 + ES, 61.6, 0)
    place('R_FBH', 130.6 + ES, 65.4, 0)
    place('R_FBL', 130.6 + ES, 67.0, 0)
    place('C_BOUT1', 134.0 + ES, 65.6, 0)
    place('C_BOUT2', 134.0 + ES, 67.6, 0)
    place('TP_3V3S3', 136.8 + ES, 69.8, 0)
    mux_macro(place, 130.6 + ES, 71.4)
    place('C_5VBULK', 130.6 + ES, 75.0, 0)
    place('TP_5V', 137.0 + ES, 74.8, 0)
    place('U_LDO', 123.6 + ES, 68.0, 90)
    place('C_LDOIN', 123.6 + ES, 71.6, 0)
    place('C_LDOOUT', 123.6 + ES, 64.8, 0)
    place('TP_3V3', 120.4 + ES, 72.6, 0)

    # ---------------- west, middle: the expansion RAM, on the PCjr side (its lines tap the slot's copper) ----------
    place('U_RAM', 63.0, 68.5, 90)                # pins 1-16 south, 17-32 north
    place('C_RAM', 53.5, 60.3, 0)                 # by VCC (pin 32, the north row's west end)
    place('C_RAMBULK', 56.5, 60.3, 0)
    place('U_RAMDEC', 79.0, 70.0, 270)            # the selects (A17-A19) south-west, E* and Y* north toward the DIP / SRAM
    place('C_RAMDEC', 85.4, 71.2, 90)             # east of VCC (pin 16): the slot's A0/A1 lines run south of it
    place('R_RAMEN', 75.5, 63.6, 0)               # E*'s pull-up, between the DIP's RAM switch and the '151

    # layout experiments: PLACEMENT_OVERRIDES='{"KEY": [x, y, rot], ...}' moves parts after the table above
    import json, os
    for key, (x, y, r) in json.loads(os.environ.get('PLACEMENT_OVERRIDES', '{}')).items():
        place(key, x, y, r)


def place_of(key):
    """(x, y, rot) of one part, from the table above (the case reads it)."""
    got = {}
    do_placement(lambda k, x, y, r=0: got.__setitem__(k, (x, y, r)))
    return got[key]


# JLCPCB's order number: none (JLCPCB stopped printing order numbers in May 2026; no "JLCJLCJLCJLC" text).
JLC_ORDER = None
FIDUCIALS = [('FID1', 57.0, 57.0), ('FID2', 170.0 + E, 92.0 + DY), ('FID3', 53.0, 97.6 + DY)]   # FID1 west of the DIP
