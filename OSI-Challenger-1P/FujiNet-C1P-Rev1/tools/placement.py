"""Component placement for gen_pcb.py: key -> (x, y, rot), and the board frame the floorplan owns.
Board x 50..176, y 50.4..139.4 (tools/board_geom.py: 126 x 89 mm).  Top view
(F.Cu, every part), y down, rotation CCW.  Parts are named by their design.py key, so a reference change
never moves a part.  The sockets, the bus column, the RP2354B and the ESP32-S3 are where Rev0 had them; the USB-C
block, the buck and the microSD moved to the south edge, which faces the C1P's rear once the card is
plugged in (board_geom.py "Frame").

  west          J1 (machine pins, on the underside) and J2 (a socket on top) side by side, pin 1 at the north end (J1 west of J2); the
                signals are in J1's order: BD / Phi2 / R/W in the north half, the addresses in the south
  bus column    the buffers east of J2, in the sockets' order north to south: the data transceiver with
                its 75R and pull-up arrays, the NAND gate and the IRQ / NMI / DD driver, the Phi2 / R/W
                receiver, the A0-A7 receiver, the A8-A15 receiver
  centre        the RP2354B at rotation 0 -- its bus pins on its west and south sides, toward the buffers
                (FujiNet-StudioII / O2 Rev0's macro, turned with it: decoupling east, crystal south, the
                QSPI / BOOTSEL corner north, Raspberry Pi's regulator corner north-east)
  east edge     the ESP32-S3 at rotation 270, its antenna flush with the east edge over a strip that is
                copper-free on every layer (its footprint's keep-out, +-24 mm along the edge)
  south edge    USB-C, its ESD / CC / fuse and the CP2102N block (Rev0's north-edge block turned 180), the
                microSD (slot south) east of it, the S3's buck between the microSD and the S3, the
                (unfitted) logic-analyser header; the DIP switch and the RP's buttons north of them
"""
import math
import board_geom as HG

X0, Y0 = 50.0, 50.4
X1, Y1 = X0 + HG.BOARD_W, Y0 + HG.BOARD_H
XC, YC = (X0 + X1) / 2, (Y0 + Y1) / 2
HOLES = ([(172.0, 54.0, HG.HOLE_D), (54.0, 135.4, HG.HOLE_D), (172.3, 135.4, HG.HOLE_D)] +     # no corner hole by J1
         [(round(HG.MATE_X - x, 4), round(HG.MATE_Y - y, 4), HG.SCREW_D) for x, y in HG.SCREWS_600])
hole_keep = lambda dia: HG.SCREW_KEEP if dia == HG.SCREW_D else HG.HOLE_KEEP
J1 = (53.5, 53.87, 0)       # J1: pin 1 (north end of the west row); pins 1-20 down, 21-40 up the east row
J2 = (74.0, 55.14, 0)    # half a pitch lower than J1: J1's row-to-row lines pass J2's pads between them
RP = (130.0, 77.0, 0)                # RP2354B centre + rotation (gen_pcb turns the graft with it)
S3 = (X1 - 12.85, 80.0, 270)         # ESP32-S3 module centre: its antenna end flush with the east edge


def sock_pin(socket, n):
    """Board position of a DIP-40 socket's pin n (tools/make_fp_c1p.py: pins 1-20 down x 0, 21-40 up x 15.24)."""
    lx, ly = (0.0, 2.54 * (n - 1)) if n <= 20 else (15.24, 2.54 * (40 - n))
    dx, dy = rot_pt(lx, ly, socket[2])
    return socket[0] + dx, socket[1] + dy


def rot_pt(x, y, a):
    """gen_pcb.rot_pt: KiCad's rotation (CCW on screen, y down)."""
    r = math.radians(a)
    return x * math.cos(r) + y * math.sin(r), -x * math.sin(r) + y * math.cos(r)


# In2 islands (absolute polygons; the base of In2 is +5V).
# +3V3_RP: the RP, its ring's corner vias, its caps, the graft corner, the LDO, and every bus buffer
# (north-west notch: +5V to the LDO's input)
RP_ISLAND = [(118.0, Y0), (144.0, Y0), (144.0, 112.0), (92.0, 112.0), (92.0, 55.6), (118.0, 55.6)]
# +3V3 (the buck: S3, CP2102N, microSD): the S3's column, with an arm west to the CP2102N (the fuse south of it on +5V)
S3_ISLAND = [(144.5, Y0), (X1, Y0), (X1, Y1), (144.5, Y1), (144.5, 122.4), (131.6, 122.4), (131.6, 128.6),
             (117.0, 128.6), (117.0, 112.5), (144.5, 112.5)]

# The RP2354B macro (FujiNet-StudioII / O2 Rev0's), relative to the RP centre, for the RP at rotation 90;
# rp_macro() turns it with the RP.  At rotation 0 (this board): west 1-20 N->S (GP4-7, IOVDD 5, GP8-11,
# DVDD 10, GP12-15, IOVDD 15, GP16-20: all bus), south 21-40 W->E (GP21-23, IOVDD 24, GP24-27, IOVDD 29,
# XIN, XOUT, DVDD 32, SWCLK, SWDIO, RUN, GP28-32), east 41-60 S->N (IOVDD 41, GP33-35 DIPs, GP36-39,
# GP40, IOVDD 50, DVDD 51, GP41-43, GP44 / 45 debug UART, GP46, GP47 LED, ADC_AVDD, IOVDD 60), north
# 61-80 E->W (the regulator 61-65, USB 66 / 67, OTP 68, QSPI_IOVDD 69, QSPI 70-74, QSPI_SS 75,
# IOVDD 76, GP0-3).  Every supply pin stubs inward to the +3V3_RP / DVDD rings under the package
# (gen_pcb.rp_support).
RP_MACRO = [
    ('C_IOV60', -5.0, -7.4, 90), ('C_ADC', -3.3, -7.4, 90), ('C_DV51', -0.6, -7.0, 90), ('C_IOV50', 0.4, -7.0, 90),
    ('C_IOV41', 3.8, -7.4, 90),
    ('C_DV10', -1.6, -10.0, 90), ('C_IOV5', 2.2, -10.4, 90), ('C_IOV15', 4.0, -10.4, 90),
    ('C_IOV24', 9.6, -4.6, 0), ('C_IOV29', 9.6, -6.2, 0), ('C_DV32', 9.6, -7.8, 0),
    ('Y_RP', 13.5, -1.0, 0), ('C_XIN', 13.5, 1.6, 0), ('C_XOUT', 17.2, -1.85, 0), ('R_XOUT', 8.0, -1.8, 90),
    ('C_QSPI', -11.6, 1.1, 0), ('R_SS', -11.6, 2.7, 0), ('R_BSEL', -11.6, 4.3, 180),
    ('C_IOV76', -11.6, -0.5, 0), ('C_IOBULK', -14.6, 1.9, 90),
    ('TP_RUN', 4.2, -13.6, 0), ('TP_SWDIO', 6.8, -13.6, 0), ('TP_SWCLK', 9.4, -13.6, 0), ('TP_GND', 12.0, -13.6, 0),
    ('R_RUN', 4.2, -16.5, 270),
    ('TP_DVDD', -9.4, -9.4, 0),
]


def rp_macro(place, rx, ry, rot=90):
    rr = rot - 90
    place('U_RP', rx, ry, rot)
    for key, dx, dy, r in RP_MACRO:
        ox, oy = rot_pt(dx, dy, rr)
        place(key, rx + ox, ry + oy, (r + rr) % 360)


def do_placement(place):
    # ---------------- the sockets ----------------
    place('J_C1', *J1)
    place('J_C2', *J2)

    # ---------------- RP2354B ----------------
    rx, ry, rr = RP
    rp_macro(place, rx, ry, rr)
    # the core rail's pad north of the macro's spot: its B.Cu link (gen_pcb.tp_dvdd_link) then clears
    # the regulator corner's GND vias
    place('TP_DVDD', 139.4, 66.9, 0)
    # SWD / RUN pads in a row south of the crystal (the macro's spot east of it walls SWCLK in between the
    # DIP lines and the debug UART: the 2026-11-24 placement variants)
    place('TP_RUN', 136.2, 93.6, 0)
    place('TP_SWDIO', 138.8, 93.6, 0)
    place('TP_SWCLK', 141.4, 93.6, 0)
    place('TP_GND', 144, 93.6, 0)
    # graft parts (L_RP C_VREGIN C_DVBULK C_AVDD R_AVDD R_USBP R_USBM C_OTP) are placed by
    # gen_pcb.graft_parts() from tools/rpi_core_graft.sexpr, relative to U_RP

    # ---------------- the bus column: arrays at x 94-97, buffers at x 103, small parts at 111-115 ----------------
    # the data transceiver, north (BD0-BD3 pins 4-7, BD4-BD7 pins 33-36), turned round: B (the bus) west
    place('U_DB', 104.0, 62.0, 180)
    place('RS_D1', 94.0, 64.0, 180)
    place('RS_D2', 94.0, 60.0, 180)
    place('RN_D1', 97.4, 64.0, 180)
    place('RN_D2', 97.4, 60.0, 180)
    place('C_DB', 101.6, 67.0, 0)
    place('U_OE', 111.0, 59.0, 0)
    place('C_OE', 111.0, 56.0, 0)
    # the data transceiver's OE* gate (2026-12-03 fix, design review Part 4): east of the NAND, its inputs
    # facing it (BUF_OE_N, DRIVE); placed into hw #74's routed board in the clear GND pour there
    place('U_DOE', 116.6, 61.6, 0)
    place('C_DOE', 116.6, 58.8, 180)
    place('R_DRIVE', 111.0, 64.0, 90)
    place('U_OD', 111.4, 71.0, 0)
    place('C_OD', 111.4, 67.8, 0)
    place('R_IRQPU', 115.0, 70.0, 90)
    place('R_NMIPU', 115.0, 73.0, 90)
    # Phi2 / R/W receiver
    place('U_ST', 104.0, 77.0, 0)
    place('RN_ST', 97.4, 77.0, 0)
    place('C_ST', 104.0, 80.6, 90)
    # A0-A7 receiver; A side west, pin 2 north
    place('U_AL', 104.0, 90.0, 0)
    place('RN_AL1', 97.4, 88.0, 0)
    place('RN_AL2', 97.4, 92.0, 0)
    place('C_AL', 104.0, 85.0, 0)
    # A8-A15 receiver, south
    # (3 mm north of Rev0's spot: clear of the 6-32 hole south-west of it)
    place('U_AH', 104.0, 99.0, 0)
    place('RN_AH1', 97.4, 97.0, 0)
    place('RN_AH2', 97.4, 101.0, 0)
    place('C_AH', 109.6, 98.0, 0)
    place('C_BUFBULK', 109.6, 94.0, 90)

    # the logic-analyser header (not fitted), along the south edge
    place('J_LA', 91.0, 121.4, 90)

    # ---------------- RP side: DIP switches, the LED, debug-UART pads ----------------
    place('SW_DIP', 138, 104.6, 0)
    place('RN_DIP', 138, 96.6, 90)
    place('D_LED', 145.6, 72.6, 0)
    place('R_LED', 145.6, 74.4, 0)
    place('TP_DBGTX', 148.2, 76.4, 0)
    place('TP_DBGRX', 148.2, 79.0, 0)

    # ---------------- RP buttons, RUN / BOOTSEL from the S3, the LDO ----------------
    place('SW_RESET', 119.4, 104.6, 0)
    place('SW_BOOTSEL', 127.6, 104.6, 0)
    place('D_RST', 122.4, 97.4, 0)
    place('R_RUNCTL', 146.6, 86.2, 90)
    place('R_BSELCTL', 122.6, 60.4, 90)
    place('U_LDO', 116.6, 53.2, 0)
    place('C_LDOIN', 113.4, 53.2, 90)
    place('C_LDOOUT', 119.8, 53.2, 90)
    place('TP_3V3', 116.6, 56.4, 0)

    # ---------------- east: ESP32-S3 ----------------
    place('U_S3', *S3)                            # antenna (local y < -6.75) flush with the east edge
    place('C_S3', 168.4, 67.6, 90)
    place('C_S3BULK', 166.4, 67.6, 90)
    place('R_EN', 162, 67.6, 90)
    place('C_EN', 160.2, 67.6, 90)
    place('SW_S3EN', 153, 62.6, 0)
    place('SW_S3BOOT', 161.2, 62.6, 0)
    place('D_WS', 167.2, 59.4, 0)
    place('R_WS', 167.2, 61.6, 0)
    place('C_WS', 167.2, 57.4, 0)

    # ---------------- south-east: microSD under the S3 ----------------
    place('J_SD', 159.8, Y1 - 9.8, 0)             # slot south, face 0.5 mm inside the edge (TF-015 drawing)
    place('RN_SD', 147.2, 102.0, 90)
    place('R_SDCD', 145.8, 107.6, 90)
    place('C_SD', 147.2, 97.6, 90)

    # ---------------- south edge: USB-C, its ESD and Rd, the fuse, the CP2102N (Rev0's block turned 180) ----------------
    # HRO's recommended layout puts the PCB edge 5.79 mm in front of the locating pegs: origin =
    # edge - 3.2 at rot 0, the face 0.46 mm past the edge (Studio II's reference, PR #61)
    place('J_USB', 133, Y1 - 3.2, 0)
    place('R_CC1', 139.4, 131.8, 270)
    place('R_CC2', 126.6, 131.8, 270)
    place('U_ESD', 133, 128, 180)
    place('C_VBUS', 137.6, 128, 270)
    place('C_VBUSHF', 139.4, 128, 270)
    place('F_VBUS', 135.6, 124.4, 180)
    place('TP_VBUS', 140, 124.4, 180)
    place('U_UART', 125.4, 124.4, 180)
    place('C_UART', 129.6, 124.4, 270)
    place('C_UARTBULK', 129.6, 121, 270)
    place('R_CPRST', 121.4, 120, 270)
    place('R_VBSH', 123.4, 131.8, 270)
    place('R_VBSL', 121.6, 131.8, 270)
    place('U_AUTOPROG', 119.4, 124.4, 270)

    # ---------------- south-east, between the S3 and the microSD: the S3's buck, +5V bulk (Rev0's block moved) ----------------
    place('C_5VBULK', 153.6, 106, 90)
    place('TP_5V', 150.6, 106, 0)
    place('U_BUCK', 158, 108.4, 0)
    place('C_BIN', 155.2, 111.4, 90)
    place('C_BINHF', 157, 112, 90)
    place('L_BUCK', 163.2, 108.4, 0)
    place('R_FBH', 160, 112.6, 90)
    place('R_FBL', 161.8, 112.6, 90)
    place('C_BOUT1', 167.6, 107, 90)
    place('C_BOUT2', 169.6, 107, 90)
    place('TP_3V3S3', 167, 111.6, 0)


    # layout experiments: PLACEMENT_OVERRIDES='{"KEY": [x, y, rot], ...}' moves parts after the table above
    import json, os
    for key, (x, y, r) in json.loads(os.environ.get('PLACEMENT_OVERRIDES', '{}')).items():
        place(key, x, y, r)


# JLCPCB's order number: none.  JLCPCB stopped printing order numbers in May 2026 and asks for no "JLCJLCJLCJLC"
# placeholder in the silkscreen (jlcpcb.com/help/article/how-to-mark-on-pcb); it would be printed as text.
# hw #74 had it at ((157.0, 93.2), 1.0, 'B'), on B.Silk between the S3 and the microSD.
JLC_ORDER = None
FIDUCIALS = [('FID1', 60.0, 112.0), ('FID2', 154.0, 56.4), ('FID3', 113.0, 135.0)]
