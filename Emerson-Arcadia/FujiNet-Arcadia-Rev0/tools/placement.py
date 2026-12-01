"""Component placement for gen_pcb.py: key -> (x, y, rot).  Board x 72..128, y 50..130 (y = 50 top
edge, y = 130 insertion edge; tools/edge_geom.py, PROVISIONAL); parts only above the shell's bottom
(courtyards at y < 130 - edge_geom.PARTS_Y).  Top view (F.Cu = the face toward the TV), y down,
rotation CCW.  Parts are named by their design.py key, so a reference change never moves a part.

The Arcadia's fingers put +5V (pin 4), a GND (pin 2), A13 (pin 1) and the data fingers (D3..D1,
pins 3-17) at the LEFT end seen from the parts side, so this is Fujiversal-Atari2600 Rev1's floorplan
mirrored left to right:

  top-left      USB-C on the top edge (its CC / ESD / VBUS parts east of it); microSD on the left
                edge under it, slot west
  top-middle    CP2102N block (D+/D- toward the USB-C), WS2812 status LED + the RP LED
  top-right     ESP32-S3 module, antenna flush with the top edge over a band that is copper-free
                on every layer; its bulk / EN parts in a row under it
  left column   RESET, BOOTSEL, S3 EN, S3 BOOT buttons (+ the RESET steering)
  bottom-left   the TPS2116 mux by the +5V finger, the console-5V caps and VSENSE divider
  centre        RP2354A at rot 90: A0-A11 on its south side, left to right in the order of the
                B.Cu address fingers below; A12, A13, D0, D1, the clock, SWD and RUN on its east
                side; D2-D4 at its north-east corner, D5-D7 on its north side.  Raspberry Pi's
                regulator corner (gen_pcb graft) sits west of the RP, turned with it.
                The 14 address 330Rs in two staggered rows under it (A0 left .. A12 right, the
                fingers' order); the 8 data 330Rs in a column east of it.
  bottom-right  the 3.3 V buck (S3 side)
  band y 109.5..119.5 (the shell's bottom to the finger necks): parts-free, for the buses.
"""
import edge_geom as EG

XC = 100.0
Y_EDGE = 130.0                       # insertion edge
X0, X1 = XC - EG.BOARD_W / 2, XC + EG.BOARD_W / 2
Y0 = Y_EDGE - EG.CART_H              # top edge
RP = (106.0, 89.0, 90)               # RP2354A centre + rotation (gen_pcb turns the graft with it)
_DX, _DY = RP[0] - 103.5, RP[1] - 80.0   # from Fujiversal-Atari2600 Rev1's RP-relative placement

# In2 islands (absolute polygons; the base of In2 is +5V).
# +3V3_RP: the RP, its caps, the graft corner and the LDO.
RP_ISLAND = [(x + _DX, y + _DY) for x, y in
             [(90.6, 69.6), (114.0, 69.6), (114.0, 86.0), (101.6, 86.0), (101.6, 90.4), (90.6, 90.4)]]
# DVDD lobe, joined to gen_pcb's core island at the RP's south-west corner: under the DVDD cap column
DVDD_LOBE = [(x + _DX, y + _DY) for x, y in
             [(97.9, 81.9), (101.6, 81.9), (101.6, 83.1), (100.2, 83.1), (100.2, 89.2), (97.9, 89.2)]]
# +3V3 (the buck: S3, CP2102N, microSD): the top band, and a strip down the right edge to the buck
S3_ISLAND = [(X0, Y0), (X1, Y0), (X1, 109.0), (117.0, 109.0), (117.0, 79.6), (X0, 79.6)]
# CONS_5V: the bottom-left corner, from the +5V finger's neck via (gen_pcb.finger_vias) up under the
# mux, its console-side caps and the VSENSE divider (no router track for the console's 5 V)
CONS5V_ISLAND = [(X0, 92.4), (89.0, 92.4), (89.0, 120.0), (X0, 120.0)]   # top edge just under the mux's VOUT via


def do_placement(place):
    # ---------------- edge ----------------
    place('J_EDGE', XC, Y_EDGE, 0)

    # ---------------- RP2354A (Fujiversal-Atari2600 Rev1's neighbourhood, moved) ----------------
    rx, ry, rr = RP
    place('U_RP', rx, ry, rr)
    d = lambda k, x, y, r: place(k, x + _DX, y + _DY, r)
    # graft parts (L_VREG C_VOUT C_VIN C_FILT R_FILT R_USBP R_USBM C_OTP) are placed by
    # gen_pcb.graft_parts() from tools/rpi_core_graft.sexpr, relative to U_RP
    for i, k in enumerate(('C_IOVDD45', 'C_ADC', 'C_IOVDD38', 'C_IOVDD30')):
        d(k, 96.9 + 1.8 * i, 72.6, 90)
    d('C_RPBULK', 91.6, 77.6, 90)
    # south-west: DVDD caps (pad 1 = DVDD east, on the DVDD lobe) and +3V3_RP caps; they reach pins
    # 23 / 39 / 20 through the In2 DVDD / +3V3_RP islands (a via at every pin, rp_ring).  At the pins
    # themselves (tried 2026-10-28) they walled in the east side's escapes: RUN, SWCLK and D3 stayed open.
    for i, k in enumerate(('C_DVDD6', 'C_DVDD39', 'C_DVDD23')):
        d(k, 98.0, 84.6 + 1.8 * i, 180)
    for i, k in enumerate(('C_IOVDD1', 'C_IOVDD11', 'C_IOVDD20')):
        d(k, 94.6, 84.6 + 1.8 * i, 180)
    d('R_SSPU', 91.6, 81.8, 90)
    d('R_XOUT', 109.6, 80.2, 0)
    d('Y_XTAL', 113.4, 80.8, 0)
    d('C_XIN', 113.4, 83.6, 180)
    d('C_XOUT', 114.6, 77.4, 90)
    d('R_RUNPU', 109.2, 76.0, 0)
    d('TP_SWDIO', 110.2, 73.4, 0)
    d('TP_SWCLK', 112.8, 73.4, 0)
    d('TP_GND', 115.4, 73.4, 0)
    d('U_LDO', 92.4, 72.0, 0)
    d('C_LDOIN', 92.4, 75.0, 180)
    d('C_LDOOUT', 95.4, 70.0, 90)
    # the reserved firmware pads (GP22 self-test, GP27 debug TX) above the RP's north caps
    place('TP_SELFTEST', 101.6, 78.4, 0)
    place('TP_DBGTX', 104.2, 78.4, 0)

    # ---------------- the 22 series 330Rs ----------------
    # address: two staggered rows under the RP, A0 left .. A12 right (the fingers' order), pad 1
    # (the edge side) south; A13 continues the upper row (its pin, GP13, is on the RP's east side)
    for i in range(14):
        place('R_A%d' % i, 97.4 + 1.27 * i, 104.6 if i % 2 == 0 else 101.2, 90)
    # data: a column east of the RP, D0 at the bottom (GP14, nearest the bottom of the east side)
    # .. D7 at the top; pad 2 (the RP side) west
    for i in range(8):
        place('R_D%d' % i, 121.8, 97.0 - 2.0 * i, 180)

    # ---------------- top-right: ESP32-S3 ----------------
    place('U_S3', 118.0, 62.85, 0)            # antenna (local y < -6.75) flush with the top edge
    place('C_S3', 106.4, 57.4, 0)            # its 100 nF at the 3V3 pin (2), above EN's escape (IO4 / IO5 stay clear)
    place('C_S3BULK', 110.6, 78.4, 0)         # the 22 uF under the module, on the +3V3 island
    place('R_EN', 117.0, 78.4, 0)
    place('C_EN', 120.2, 78.4, 0)

    # ---------------- top-left: USB-C, its ESD and Rd ----------------
    # HRO's recommended layout puts the PCB edge 5.79 mm in front of the locating pegs: origin =
    # top edge + 3.2 at rot 180, the face 0.46 mm past the edge (Studio II's reference, PR #61)
    place('J_USB', 79.0, Y0 + 3.2, 180)
    place('R_CC1', 86.4, 52.2, 90)
    place('R_CC2', 88.2, 52.2, 90)
    place('U_ESD', 87.4, 56.6, 90)
    place('C_VBUS', 90.6, 57.4, 90)
    place('C_VBUSHF', 90.6, 61.0, 90)

    # ---------------- top-middle: CP2102N, LEDs ----------------
    # (the S3 footprint's antenna keep-out covers x > 94 above y 56.1: nothing there)
    place('U_UART', 96.0, 61.0, 90)           # D+/D- (pins 4/5) toward the USB-C
    place('C_UART', 92.0, 65.6, 0)
    place('C_UARTBULK', 92.0, 67.4, 0)
    place('R_CPRST', 102.0, 63.8, 90)
    place('R_VBSH', 91.4, 53.2, 90)
    place('R_VBSL', 93.2, 53.2, 90)
    place('U_AUTOPROG', 102.0, 60.0, 90)
    place('D_WS', 98.0, 71.0, 0)
    place('R_WS', 98.0, 73.6, 0)
    place('C_WS', 101.0, 71.0, 90)
    place('D_LED', 104.0, 71.0, 0)
    place('R_LED', 104.0, 73.4, 0)

    # ---------------- left edge: microSD ----------------
    place('J_SD', X0 + 9.8, 69.5, 270)        # slot west, face 0.5 mm inside the edge (TF-015 drawing)
    place('RN_SD', 90.0, 72.8, 0)
    place('R_SDCD', 90.2, 76.6, 0)
    place('C_SD', 93.4, 76.6, 0)

    # ---------------- left column: buttons ----------------
    for i, k in enumerate(('SW_RESET', 'SW_BOOTSEL', 'SW_S3EN', 'SW_S3BOOT')):
        place(k, X0 + 4.0, 83.0 + 6.4 * i, 0)
    place('D_RST', 84.6, 82.4, 0)
    place('R_RUNCTL', 84.6, 85.6, 90)
    place('R_SSBTN', 81.8, 87.6, 0)
    place('R_SSCTL', 81.8, 89.4, 0)

    # ---------------- bottom-left: power mux by the +5V finger ----------------
    # the TPS2116 at rot 270: its north row PR1 / VIN1 / VOUT / GND faces the VBUS side and VOUT's +5V
    # via (gen_pcb.mux_link, just above the CONS_5V island); its south row MODE / VIN2 / VOUT / ST
    # sits on the island, VIN2's via straight down into it
    place('U_MUX', 86.4, 93.6, 270)
    place('C_MUXV1', 84.0, 92.4, 90)
    place('R_PRH', 81.6, 92.0, 0)
    place('R_PRL', 81.6, 93.8, 0)
    place('C_5VBULK', 89.0, 91.0, 0)
    place('TP_5V', 91.4, 93.2, 0)
    place('TP_VBUS', 91.6, 88.2, 0)
    place('C_CONS', 86.0, 97.4, 0)
    place('C_CONSHF', 86.0, 99.2, 0)
    place('TP_CONS5V', 86.2, 102.4, 0)
    place('R_VSH', 82.6, 97.4, 0)
    place('R_VSL', 82.6, 99.2, 0)
    place('C_VS', 82.6, 101.0, 0)

    # ---------------- bottom-right: the S3 side's 3.3 V buck ----------------
    place('U_BUCK', 119.6, 103.2, 0)
    place('C_BST', 119.6, 100.4, 0)
    place('L_BUCK', 124.4, 103.4, 0)
    place('C_BIN', 116.2, 103.0, 90)
    place('C_BINHF', 116.6, 106.6, 0)
    place('C_BOUT1', 124.4, 107.4, 0)
    place('C_BOUT2', 120.6, 107.4, 0)
    place('TP_3V3S3', 126.4, 99.4, 0)
    place('TP_3V3', 99.6, 76.0, 0)


JLC_ORDER = ((86.0, 115.6), 1.0)          # centre, text height (mm): JLCPCB's order number, clear of parts
FIDUCIALS = [('FID1', 74.6, 108.2), ('FID2', 126.2, 80.2), ('FID3', 91.0, 79.4)]
