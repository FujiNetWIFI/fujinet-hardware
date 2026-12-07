"""Component placement for gen_pcb.py: key -> (x, y, rot), and the board frame the floorplan owns.

Board: the 8-bit ISA card of tools/board_geom.py, front edge x 50, rear (bracket) edge x 152.87, top y 40, the
tab's shoulder y 128.96 and the finger tips y 136.74 (the tab spans x 50 .. 131.28).  Top view (F.Cu, every
part), y down, rotation CCW.  Parts are named by their design.py key, so a reference change never moves a part.

  south         the five bus switches in a row above the fingers, each over the fingers it serves (A pins
                south, channel 0 at the front): A0-A3 / ALE / CLK, A4-A11, A12-A19, the controls, D0-D7
  centre        the RP2354B at rotation 90 (FujiNet-C1P / StudioII Rev0's macro, native turn): A4-A19 on its
                south side over the address switches, A0-A3 at its south-west corner, D0-D7 and the strobes on
                its east side toward the rear switches; its crystal east, its regulator corner and USB west
  north         the DIP switch (the J3 jumpers), the RP's LED and pads, the buttons along the top edge
  north-east    the ESP32-S3-WROOM-1U, its U.FL near the top right: a short pigtail to the bracket's RP-SMA
  rear edge     (bracket window, 12-76 mm above the shoulder, clear of the upper screw): the RP-SMA's keep-clear
                strip above the screw, then the status LED, USB-C and the microSD, mouths flush with the edge
  rear, south   the power block beside the tab: the slot / USB fuses, the TPS2116 mux, the RP's LDO, the buck
"""
import math
import board_geom as HG

X0, Y0 = 50.0, 40.0
X1 = round(X0 + HG.CARD_L, 4)                    # the rear (bracket) edge
YS = round(Y0 + HG.BODY_H, 4)                    # the tab's shoulder
YT = round(YS + HG.TAB_DEPTH, 4)                 # the finger tips
Y1 = YS                                          # the routable area's south limit off the tab
TAB_X0 = X0
TAB_X1 = round(X1 - HG.TAB_FROM_REAR, 4)
XC = (X0 + X1) / 2
HOLES = [(round(X1 - HG.HOLE_IN, 4), round(YS - up, 4), HG.HOLE_D) for up in HG.HOLE_UP]
EDGE = (round(TAB_X0 + HG.TAB_W / 2, 4), YT, 0)  # the card-edge footprint: the finger row's centre on the tip line
RP = (82.0, 92.0, 90)                            # RP2354B centre + rotation (gen_pcb turns the graft with it)
S3 = (116.0, 52.0, 0)                            # ESP32-S3-WROOM-1U origin (its pads' frame), U.FL top right
# the RP-SMA bulkhead's body behind the bracket: no part in this strip (it sits above the parts, its nut ~9 mm)
RPSMA_KEEP = (X1 - 16.0, YS - 76.0, X1, YS - 66.0)    # the antenna's strip at the bracket: J_ANT and J_UFL only
ANT_Y = (RPSMA_KEEP[1] + RPSMA_KEEP[3]) / 2              # the RP-SMA's axis, card y
# the bracket's mounting tab round each screw (component side): no part
TAB_KEEP = [(X1 - 9.0, y - 5.0, X1, y + 5.0) for x, y, d in HOLES]


def rot_pt(x, y, a):
    """gen_pcb.rot_pt: KiCad's rotation (CCW on screen, y down)."""
    r = math.radians(a)
    return x * math.cos(r) + y * math.sin(r), -x * math.sin(r) + y * math.cos(r)


def finger_x(num):
    """Board x of finger num (A / B 1-31): 1 at the bracket end."""
    return round(EDGE[0] + (16 - num) * HG.PITCH, 4)


# In2 islands (absolute polygons; the base of In2 is +3V3, the S3's rail).
# +3V3_RP: the RP, its ring's corner vias, its caps, the graft corner, the bus switches and the LDO
RP_ISLAND = [(X0, 80.0), (122.0, 80.0), (122.0, 106.0), (128.6, 106.0), (128.6, 117.0), (127.6, 117.0),
             (127.6, YS - 0.5), (X0, YS - 0.5)]
# +5V (the mux's output, the buck's and the LDO's input): the power block
P5_ISLAND = [(129.0, 111.0), (X1, 111.0), (X1, YS - 0.5), (128.0, YS - 0.5), (128.0, 117.4), (129.0, 117.4)]

# The RP2354B macro (FujiNet-StudioII / O2 / C1P Rev0's), relative to the RP centre, for the RP at rotation 90
# (this board's): rp_macro() turns it with the RP.
RP_MACRO = [
    # the north side carries fifteen GPIOs (GP33-47): its band stays clear for their escape.  Only DVDD 51 keeps a
    # capacitor in line (0402, 0.3 mm from the pin); the corner pins' (41, 60) sit at the corners, and IOVDD 50 /
    # ADC_AVDD 59 (both on the +3V3_RP ring inside the pins) take theirs beside them through the In2 plane
    ('C_IOV41', 5.3, -7.2, 90), ('C_IOV60', -5.3, -7.2, 90), ('C_DV51', 0.0, -6.6, 90),
    ('C_IOV50', 5.3, -10.2, 90), ('C_ADC', -5.3, -10.2, 90),
    # (this board: the south side's three capacitors moved off the north escape corridor, see do_placement)
    ('C_DV10', -1.6, -10.0, 90), ('C_IOV5', 2.2, -10.4, 90), ('C_IOV15', 4.0, -10.4, 90),
    ('C_IOV24', 9.6, -4.6, 0), ('C_IOV29', 9.6, -6.2, 0), ('C_DV32', 9.6, -7.8, 0),
    # the crystal: R_XOUT (0402) in XOUT's own pin lane, XIN jogging into IOVDD 29's free lane under it, so the
    # lanes north of XOUT (SWD, RUN, the strobes) stay open; XOUT_Y passes between the crystal's XIN and GND pads
    ('R_XOUT', 6.6, -0.2, 0), ('Y_RP', 10.2, -0.2, 0), ('C_XIN', 9.1, 3.4, 270), ('C_XOUT', 13.9, -1.05, 0),
    ('C_QSPI', -11.6, 1.1, 0), ('R_SS', -11.6, 2.7, 0), ('R_BSEL', -11.6, 4.3, 180),
    ('C_IOV76', -11.6, -0.5, 0), ('C_IOBULK', -14.6, 1.9, 90),
    ('TP_RUN', 4.2, -13.6, 0), ('TP_SWDIO', 6.8, -13.6, 0), ('TP_SWCLK', 9.4, -13.6, 0), ('TP_GND', 12.0, -13.6, 0),
    ('R_RUN', 4.2, -16.5, 270),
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


def do_placement(place):
    # ---------------- the card edge ----------------
    place('J_ISA', *EDGE)

    # ---------------- the bus switches, A pins (south) toward the fingers ----------------
    ys = 116.4
    for key, x in (('U_SWL', 58.5), ('U_SWM', 71.6), ('U_SWH', 91.9), ('U_SWC', 104.4), ('U_SWD', 117.3)):
        place(key, x, ys, 90)
        place('C_' + key[2:], x - 4.4, ys - 5.6, 0)
    place('C_SWBULK', 81.6, 112.0, 90)
    place('RN_STB', 104.4, 108.4, 0)
    # the hooks, in a row over the switches (out of the fingers' fan-in): IRQ3-7 between the address switches,
    # over their fingers; IRQ2 and IOCHRDY over the rear switches
    for n, x in ((3, 77.0), (4, 80.6), (5, 84.2), (7, 87.8)):
        place('JP_IRQ%d' % n, x, 107.2, 0)
    place('JP_RDY', 110.0, 107.2, 0)
    place('JP_IRQ2', 121.6, 107.2, 0)
    # (overrides of the row above: IRQ3-7 in the gap between the address switches, IOCHRDY's jumper upright between
    # its finger and its switch, both out of the RP's fan-out)
    for n, (x, y) in ((3, (77.4, 113.6)), (4, (81.0, 113.6)), (5, (77.4, 117.2)), (7, (81.0, 117.2))):
        place('JP_IRQ%d' % n, x, y, 0)
    place('JP_RDY', 108.4, 123.4, 270)
    place('C_SWBULK', 84.6, 110.2, 90)
    place('RN_STB', 100.4, 98.0, 0)

    # ---------------- RP2354B ----------------
    rx, ry, rr = RP
    rp_macro(place, rx, ry, rr)
    # graft parts (L_RP C_VREGIN C_DVBULK C_AVDD R_AVDD R_USBP R_USBM C_OTP) are placed by
    # gen_pcb.graft_parts() from tools/rpi_core_graft.sexpr, relative to U_RP
    # this board's north side carries fifteen GPIOs (GP33-47): keep their corridor clear -- the south side's three
    # capacitors (on the +3V3_RP island / the DVDD ring) and the SWD / RUN pads go east and west of it
    place('C_IOV5', rx - 11.6, ry + 5.9, 0)
    place('C_IOV15', rx - 11.6, ry + 7.5, 0)
    place('C_DV10', rx - 7.4, ry - 8.2, 90)
    place('TP_RUN', rx + 8.6, ry - 12.0, 0)
    place('TP_SWDIO', rx + 11.2, ry - 12.0, 0)
    place('TP_SWCLK', rx + 13.8, ry - 12.0, 0)
    place('TP_GND', rx + 16.4, ry - 12.0, 0)
    place('R_RUN', rx + 6.2, ry - 14.6, 0)
    # DVDD 32's capacitor: the east side's lanes north of the crystal leave its pin no way out, so it sits by the
    # DVDD test pad, west of the DIP lines, and the finisher joins it to TP_DVDD's pad (the regulator corner's node)
    place('C_DV32', 69.4, 83.0, 180)

    # ---------------- north of the RP: the DIP switch, the LED and the pads ----------------
    place('SW_DIP', 66.0, 72.0, 0)
    place('RN_DIP', 74.0, 70.0, 90)
    place('R_DIP5', 74.0, 75.4, 90)
    place('D_LED', 95.0, 70.4, 0)
    place('R_LED', 95.0, 72.4, 0)
    place('TP_SEL', 99.4, 73.6, 0)
    place('TP_DBGTX', 102.0, 73.6, 0)
    # GP46 / GP47 leave at the north side's west end: their pads north-west of the RP, beside the DIP lines
    place('TP_GP46', 73.6, 78.6, 0)
    place('TP_GP47', 76.2, 78.6, 0)
    # the logic-analyser header (not fitted), down the front edge
    place('J_LA', 102.6, 85.0, 90)

    # ---------------- buttons along the top edge; RUN / BOOTSEL from the S3 ----------------
    place('SW_RESET', 78.0, 46.0, 0)
    place('SW_BOOTSEL', 86.0, 46.0, 0)
    place('SW_S3EN', 97.0, 46.0, 0)
    place('D_RST', 82.0, 52.0, 0)
    place('R_RUNCTL', 88.0, 56.0, 90)
    place('R_BSELCTL', 90.0, 56.0, 90)

    # ---------------- the ESP32-S3-WROOM-1U, its supply and EN ----------------
    place('U_S3', *S3)
    place('C_S3', 104.2, 52.0, 90)
    place('C_S3BULK', 102.2, 52.0, 90)
    place('R_EN', 104.2, 56.4, 90)
    place('C_EN', 102.2, 56.4, 90)
    place('SW_S3BOOT', 97.0, 54.0, 0)

    # ---------------- the rear edge: LED, USB-C, microSD (mouths at the bracket) ----------------
    # the antenna: the right-angle RP-SMA's body face 0.8 mm inside the edge (its front legs' pads clear of it), its
    # barrel through the bracket; the U.FL that takes the jumper from the module 5 mm behind its centre pin
    place('J_ANT', X1 - 4.3, ANT_Y, 90)
    place('J_UFL', X1 - 10.1, ANT_Y, 90)
    place('D_WS', X1 - 0.9, 76.0, 90)
    place('R_WS', 146.4, 76.0, 90)
    place('C_WS', 144.6, 76.0, 90)
    place('U_LEDBUF', 140.6, 76.4, 0)
    place('C_LEDBUF', 140.6, 73.2, 0)
    # HRO's recommended layout puts the PCB edge 5.79 mm in front of the locating pegs: origin = edge - 3.2,
    # the face 0.46 mm past the edge (Studio II's reference, PR #61); turned 90 the mouth faces the bracket
    place('J_USB', X1 - 3.2, 86.0, 90)
    place('U_ESD', 141.6, 86.0, 90)
    place('R_CC1', 141.6, 82.4, 0)
    place('R_CC2', 141.6, 89.6, 0)
    place('C_VBUS', 138.6, 83.0, 90)
    place('C_VBUSHF', 138.6, 89.0, 90)
    place('F_VBUS', 134.4, 91.6, 0)
    place('TP_VBUS', 130.2, 91.6, 0)
    place('J_SD', X1 - 9.8, 102.0, 90)            # face 0.5 mm inside the edge (TF-015 drawing), turned to the bracket
    place('RN_SD', 133.4, 101.0, 90)
    place('R_SDCD', 135.2, 104.6, 90)
    place('C_SD', 133.4, 97.2, 90)

    # ---------------- the USB bridge between the S3 and USB-C ----------------
    place('U_UART', 132.4, 80.0, 180)
    place('C_UART', 128.2, 80.0, 90)
    place('C_UARTBULK', 128.2, 83.4, 90)
    place('R_CPRST', 128.8, 76.4, 0)
    place('R_VBSH', 135.6, 86.6, 90)
    place('R_VBSL', 133.8, 86.6, 90)
    place('U_AUTOPROG', 128.0, 72.0, 90)

    # ---------------- the power block, beside the tab at the rear ----------------
    place('U_LDO', 126.2, 114.6, 90)
    place('C_LDOIN', 128.8, 113.0, 90)
    place('C_LDOOUT', 124.0, 111.2, 0)
    place('TP_3V3', 124.6, 107.6, 0)
    mux_macro(place, 132.6, 121.4)
    place('F_ISA', 132.6 - 7.6, 121.65, 0)    # in VIN1's lane: pad 2 meets the lane, pad 1 over the B3 finger's stub
    place('C_5VBULK', 136.8, 126.0, 0)
    place('TP_5V', 140.6, 125.8, 0)
    place('U_BUCK', 136.0, 114.6, 0)
    place('C_BIN', 132.9, 116.6, 90)
    place('C_BINHF', 132.8, 112.8, 90)
    place('L_BUCK', 140.8, 115.4, 0)
    place('R_FBH', 136.4, 119.2, 90)
    place('R_FBL', 138.2, 119.2, 90)
    place('C_BOUT1', 141.6, 120.4, 0)
    place('C_BOUT2', 140.8, 111.8, 0)
    place('TP_3V3S3', 131.0, 108.4, 0)

    # layout experiments: PLACEMENT_OVERRIDES='{"KEY": [x, y, rot], ...}' moves parts after the table above
    import json, os
    for key, (x, y, r) in json.loads(os.environ.get('PLACEMENT_OVERRIDES', '{}')).items():
        place(key, x, y, r)


def place_of(key):
    """(x, y, rot) of one part, from the table above (the bracket and the case read it)."""
    got = {}
    do_placement(lambda k, x, y, r=0: got.__setitem__(k, (x, y, r)))
    return got[key]


# JLCPCB's order number: none (JLCPCB stopped printing order numbers in May 2026; no "JLCJLCJLCJLC" text).
JLC_ORDER = None
FIDUCIALS = [('FID1', 54.0, 44.0), ('FID2', 128.0, 44.0), ('FID3', 54.0, 124.0)]
