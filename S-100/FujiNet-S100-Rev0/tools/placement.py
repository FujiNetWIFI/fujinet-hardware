"""Component placement for gen_pcb.py: key -> (x, y, rot), and the board frame the floorplan owns.

Board (tools/board_geom.py): a full-size S-100 card, 254 x 127 mm over its tab, seen from the component side with the fingers
south, pin 1 west.  Positions are written relative to the body's north-west corner -- x east, y south.  Rotation CCW.
Parts are named by their design.py key.

  the bus side runs up from the fingers: pull-downs, then the bus buffers in the order of their fingers (the open-drain
                drivers, the strobes, A0-A15, DO0-DO7, DI0-DI7, the status lines), then
  the glue      in the middle, x 62-150: the switches along the top, their pull-downs, the read-back registers, the
                comparators, the gates and flip-flops, down to the buffers
  the RP2354B   at x 162, y 52, rotation 90, its three '245s south of it (rp_fan.py: every bus line pad to pad on F.Cu), the
                DI driver under its south-east corner by the DI fingers
  the ESP32-S3  east of it, its U.FL toward the top edge; USB-C, the microSD, the buttons and the LEDs along the top edge,
                clear of both ejectors
  power         +8 V comes in at the west end (fingers 1 and 51): fuse, TVS and the 5 V buck there, the 5 V along the top
                to the mux by USB-C, the S3's buck and the RP's LDO
"""
import math
import board_geom as board_geom
import rp_fan as rp_fan

BODY_W, BODY_N = 20.0, 30.0                                    # the body's north-west corner (KiCad frame)
BODY_E, BODY_S = round(BODY_W + board_geom.WIDTH, 4), round(BODY_N + board_geom.HEIGHT, 4)
TIP = round(BODY_S + board_geom.TAB_D, 4)
HOLES = [(round(BODY_W + xpos, 4), round(BODY_N + ypos, 4), board_geom.HOLE_D) for xpos, ypos in board_geom.HOLES_REL]


def to_kicad(xpos, ypos):
    """(x east, y south of the north-west corner) -> KiCad (x, y)."""
    return round(BODY_W + xpos, 4), round(BODY_N + ypos, 4)


def rot_pt(xpos, ypos, first):
    """gen_pcb.rot_pt: KiCad's rotation (CCW on screen, y down)."""
    rval = math.radians(first)
    return xpos * math.cos(rval) + ypos * math.sin(rval), -xpos * math.sin(rval) + ypos * math.cos(rval)


RP_PLACE = (162.0, 52.0, 90)
S3_PLACE = (208.0, 50.0, 0)
DI_X = round(RP_PLACE[0] + rp_fan.DI_X[0] + 2.275, 4)          # U_DI: channel 7 (DI0) under DI0's lane
DI_Y = 100.0
finger = lambda num: round(board_geom.EDGE_X + board_geom.finger_x(num), 4)

# F.Cu pours of the supplies (net, polygon), over the GND pour; the RP's own copper is rp_fan's
_poly = lambda *pts: [to_kicad(xpos, ypos) for xpos, ypos in pts]
POURS = [
    ('BUS_8V', _poly((36.0, 113.5), (51.0, 113.5), (51.0, 119.0), (45.8, 119.0), (45.8, 126.6), (39.9, 126.6), (39.9, 119.0),
                     (36.0, 119.0))),
    ('BUS_8V_F', _poly((18.0, 97.5), (51.0, 97.5), (51.0, 109.5), (18.0, 109.5))),
    ('BUCK5', _poly((22.0, 74.0), (48.0, 74.0), (48.0, 84.0), (22.0, 84.0))),
    ('BUCK5', _poly((44.0, 10.6), (190.0, 10.6), (190.0, 14.4), (48.0, 14.4), (48.0, 78.0), (44.0, 78.0))),
    ('+5V', _poly((62.0, 16.5), (153.5, 16.5), (153.5, 36.0), (147.0, 36.0), (147.0, 92.0), (62.0, 92.0))),
]

# the 5 V trunk under its pour (net, width, points): gen_pcb.supply_trunk
TRUNK = [('BUCK5', 2.0, [(30.4, 82.55), (30.4, 80.5), (46.0, 80.5), (46.0, 12.5), (181.2, 12.5), (181.2, 20.33)]),
         ('BUCK5', 0.8, [(181.2, 20.33), (185.8, 20.33)]),
         ('BUCK5', 1.0, [(25.0, 78.55), (25.0, 80.5), (30.4, 80.5)]), ('BUCK5', 1.0, [(35.8, 78.55), (35.8, 80.5)])]

# where the B.Cu ground must stay whole (no router wire; a via may pass): under the RP2354B, its lanes and its '245s'
# near side, the DI lanes, the USB pair past the ESD array (the USB-C's own pads need their one crossover) and the ESP32-S3's supply, the two bucks
SOLID_GND = [_poly((151.0, 46.5), (166.4, 46.5), (166.4, 53.0), (179.0, 53.0), (179.0, 72.0), (172.0, 72.0), (172.0, 66.5), (149.5, 66.5),
                   (149.5, 56.0), (151.0, 56.0)),
             _poly((200.5, 13.0), (209.0, 13.0), (209.0, 24.5), (200.5, 24.5)),
             _poly((22.0, 74.0), (40.0, 74.0), (40.0, 98.0), (22.0, 98.0)),
             _poly((222.0, 47.5), (246.0, 47.5), (246.0, 57.5), (222.0, 57.5))]

MUX_MACRO = [('R_PR1H', -2.6, 0.5, 270), ('R_PR1L', -2.6, 3.5, 270), ('C_MUX1', -4.2, 1.1, 270),
             ('C_MUX2', 2.4, 1.1, 270)]


def do_placement(place):
    def put(key, xpos, ypos, rot=0):
        place(key, *to_kicad(xpos, ypos), rot)
    rp_x, rp_y, rp_r = RP_PLACE

    place('J_S100', *to_kicad(board_geom.EDGE_X, board_geom.HEIGHT + board_geom.TAB_D), 0)
    # ---------------- the RP2354B, its fan, its '245s, the DI driver ----------------
    put('U_RP', rp_x, rp_y, rp_r)
    for key, (off_x, off_y, rot) in rp_fan.PARTS.items():
        put(key, rp_x + off_x, rp_y + off_y, rot)
    for key, off_x in (('U_RD', rp_fan.RD_X), ('U_RA', rp_fan.RA_X), ('U_RS', rp_fan.RS_X)):
        put(key, rp_x + off_x, rp_y + rp_fan.BUF_Y, 90)
    put('U_DI', DI_X, DI_Y, 270)
    put('C_DI', DI_X + 5.4, DI_Y + 2.6, 90)
    put('C_DIBULK', DI_X + 5.4, DI_Y - 2.4, 90)
    # ---------------- the fingers' row: 330k pull-downs ----------------
    for key, xpos in (('RN_P1', 131.0), ('RN_P2', 137.4), ('RN_P3', 146.0), ('RN_P4', 141.6), ('RN_P5', 153.0), ('RN_P6', 162.6),
                      ('RN_P7', 184.4), ('RN_P8', 124.0)):
        put(key, xpos, 115.0, 90)
    # ---------------- the bus buffers ----------------
    put('U_AL', 134.0, 102.0, 90)
    put('C_AL', 128.8, 98.4, 90)
    put('U_AH', 145.0, 102.0, 90)
    put('C_AH', 139.6, 98.4, 90)
    put('U_SB', 190.0, 100.0, 90)
    put('C_SB', 184.8, 96.4, 90)
    put('U_ST1', 114.6, 106.0, 90)              # RESET*, POC*
    put('C_ST1', 111.6, 106.0, 90)
    put('U_ST2', 122.4, 106.0, 90)              # pSYNC, pDBIN
    put('C_ST2', 125.4, 106.0, 90)
    put('U_RST', 114.6, 99.4, 90)
    put('C_RST', 111.6, 99.4, 90)
    put('R_RESPU', 118.4, 106.0, 90)
    put('R_POCPU', 118.4, 101.6, 90)
    put('U_OD', 102.0, 102.0, 90)
    put('C_OD', 95.4, 101.2, 270)
    put('R_INT', 95.8, 97.6, 0)
    put('JP_INT', 111.4, 117.4, 90)
    put('JP_G20', 101.8, 119.0, 90)
    put('JP_G70', 98.4, 119.0, 90)
    put('JP_G53', 54.6, 119.0, 90)
    # ---------------- the glue: switches, pull-downs, read-back, comparators ----------------
    put('SW_PIPE', 72.0, 24.0, 0)
    put('SW_SIO', 92.0, 24.0, 0)
    put('SW_PAGE', 115.0, 24.0, 0)
    put('SW_OPT', 140.4, 24.0, 0)
    put('RN_D1', 69.0, 35.0, 90)
    put('RN_D2', 76.0, 35.0, 90)
    put('RN_D3', 92.0, 35.0, 90)
    put('RN_D4', 110.0, 35.0, 90)
    put('RN_D5', 120.0, 35.0, 90)
    put('RN_D6', 137.2, 35.0, 90)
    put('R_FDCEN', 129.6, 35.0, 90)
    put('R_SIOEN', 132.0, 35.0, 90)
    put('R_CON0', 142.4, 35.0, 90)
    put('R_CON1', 145.0, 35.0, 90)
    put('U_SR1', 78.0, 47.0, 0)
    put('C_SR1', 84.4, 43.4, 90)
    put('U_SR2', 107.0, 47.0, 0)
    put('C_SR2', 113.4, 43.4, 90)
    put('U_SR3', 137.0, 47.0, 0)
    put('C_SR3', 143.4, 43.4, 90)
    put('U_CPIPE', 72.0, 63.0, 0)
    put('C_CPIPE', 77.4, 60.2, 90)
    put('U_CSIO', 91.0, 63.0, 0)
    put('C_CSIO', 96.4, 60.2, 90)
    put('U_CPAGE', 113.0, 63.0, 0)
    put('C_CPAGE', 118.4, 60.2, 90)
    put('U_CFDC', 133.0, 63.0, 0)
    put('C_CFDC', 138.4, 60.2, 90)
    # ---------------- the gates and flip-flops ----------------
    for key, xpos in (('U_FF2', 70.0), ('U_FF1', 84.0), ('U_N2', 98.0), ('U_N1', 112.0), ('U_AND', 126.0), ('U_OR', 140.0)):
        put(key, xpos, 80.0, 0)
        put('C_' + key[2:], xpos + 5.4, 77.2, 90)
    put('U_N3', 84.0, 98.0, 0)
    put('C_N3', 89.4, 95.2, 90)
    put('R_WCLR', 77.0, 88.6, 0)
    put('R_ROFF', 64.6, 88.6, 0)
    put('R_POJC', 70.6, 88.6, 0)
    put('R_BPH', 72.4, 99.0, 0)
    put('R_BPL', 72.4, 101.4, 0)
    put('C_BP', 76.4, 100.2, 90)
    put('C_GLBULK', 124.0, 91.0, 0)
    for idx, key in enumerate(('TP_WAITQ', 'TP_DECODE', 'TP_PAGE_N', 'TP_ARM')):
        put(key, 96.0 + 5.0 * idx, 91.4, 0)

    # ---------------- the top edge: buttons, LEDs, USB-C, microSD ----------------
    for idx, key in enumerate(('SW_RESET', 'SW_BOOTSEL', 'SW_S3EN', 'SW_S3BOOT', 'SW_BTNB')):
        put(key, 150.0 + 8.6 * idx, 5.4, 0)
    put('D_RST', 151.4, 40.6, 0)
    put('R_RUN', 184.4, 46.6, 0)
    put('R_RUNCTL', 184.4, 49.0, 0)
    put('R_BSELCTL', 184.4, 51.4, 0)
    put('R_BSEL', 150.6, 47.4, 0)
    put('R_SS', 150.6, 49.8, 0)
    put('TP_DVDD', 147.6, 49.0, 0)
    put('R_LED', 155.0, 33.6, 0)
    put('D_LED', 155.0, 31.2, 0)
    put('TP_DBGTX', 159.4, 33.0, 0)
    put('TP_DBGRX', 162.4, 33.0, 0)
    put('TP_RUN', 180.6, 41.4, 0)
    put('TP_SWDIO', 180.6, 44.4, 0)
    put('TP_SWCLK', 180.6, 47.4, 0)
    put('TP_GND', 180.6, 50.4, 0)
    # ---------------- the ESP32-S3 ----------------
    put('U_S3', *S3_PLACE)
    put('C_S3', 196.4, 41.6, 90)
    put('C_S3BULK', 193.8, 41.6, 90)
    put('R_EN', 196.4, 45.4, 90)
    put('C_EN', 193.8, 45.4, 90)
    put('R_BTNB', 184.4, 13.4, 90)
    put('D_WIFI', 192.6, 3.6, 270)
    put('R_LWIFI', 192.6, 7.4, 270)
    put('D_BUS', 195.6, 3.6, 270)
    put('R_LBUS', 195.6, 7.4, 270)
    put('D_WS', 230.0, 33.4, 0)
    put('C_WS', 233.0, 33.4, 90)
    put('R_WS', 230.0, 36.6, 0)
    put('U_LEDBUF', 230.0, 40.4, 0)
    put('C_LEDBUF', 233.4, 40.4, 90)
    put('J_SD', 219.4, 9.8, 180)
    put('RN_SD', 219.0, 24.6, 0)
    put('R_SDCD', 224.0, 24.6, 90)
    put('C_SD', 226.6, 24.6, 90)
    # HRO's layout puts the PCB edge 5.79 mm in front of the locating pegs: origin = edge + 3.2, turned 180 the mouth is north
    put('J_USB', 204.4, 3.2, 180)
    put('R_CC1', 199.8, 10.6, 90)
    put('R_CC2', 209.4, 10.6, 90)
    put('U_ESD', 204.4, 14.0, 0)
    put('C_VBUS', 209.8, 15.2, 90)
    put('C_VBUSHF', 207.8, 15.2, 90)
    put('U_UART', 205.0, 21.4, 180)
    put('C_UART', 210.2, 20.4, 90)
    put('C_UARTBULK', 212.4, 20.4, 90)
    put('R_CPRST', 199.8, 19.0, 90)
    put('R_VBSH', 199.8, 15.0, 90)
    put('R_VBSL', 197.6, 15.0, 90)
    put('U_AUTOPROG', 204.4, 28.6, 0)
    # ---------------- power: the 5 V buck at the west end, the mux and the 3.3 V supplies by the loads ----------------
    put('F_BUS', 42.8, 111.6, 90)
    put('TP_8V', 49.0, 116.0, 0)
    put('D_TVS', 34.0, 104.0, 0)
    put('C_5IN1', 27.4, 100.6, 90)
    put('C_5IN2', 23.6, 100.6, 90)
    put('C_5INHF', 30.4, 95.2, 0)
    put('U_BUCK5', 30.4, 91.4, 90)
    put('C_BST5', 35.4, 89.4, 0)
    put('L_BUCK5', 30.4, 84.8, 90)
    put('C_5OUT1', 25.0, 77.6, 90)
    put('C_5OUT2', 35.8, 77.6, 90)
    put('TP_BUCK5', 41.0, 80.4, 0)
    for key, off_x, off_y, rval in [('U_MUX', 0, 0, 0)] + MUX_MACRO:
        put(key, 190.0 + off_x, 20.0 + off_y, rval)
    put('F_VBUS', 195.0, 27.2, 180)
    put('TP_VBUS', 199.8, 26.4, 0)
    put('C_5VBULK', 187.0, 28.4, 0)
    put('TP_5V', 182.6, 26.0, 0)
    put('U_BUCK', 238.0, 52.0, 0)
    put('C_BIN', 244.4, 52.0, 90)
    put('C_BINHF', 242.2, 51.8, 90)
    put('L_BUCK', 231.6, 52.0, 180)
    put('R_FBH', 237.0, 56.2, 0)
    put('R_FBL', 240.6, 56.2, 0)
    put('C_BOUT1', 226.4, 51.0, 90)
    put('C_BOUT2', 223.6, 51.0, 90)
    put('TP_3V3S3', 226.0, 56.2, 0)
    put('U_LDO', 172.6, 33.4, 180)
    put('C_LDOIN', 176.6, 33.4, 90)
    put('C_LDOOUT', 169.0, 35.0, 90)
    put('TP_3V3', 166.0, 36.0, 0)

    import json, os
    for key, (xpos, ypos, rval) in json.loads(os.environ.get('PLACEMENT_OVERRIDES', '{}')).items():
        put(key, xpos, ypos, rval)


def place_of(key):
    """(x, y, rot) of one part, from the table above."""
    got = {}
    do_placement(lambda kval, xpos, ypos, rval=0: got.__setitem__(kval, (xpos, ypos, rval)))
    return got[key]


# parts allowed past the body's outline (west, north, east, south, mm)
OVERHANG = {'J_USB': (0.2, 1.4, 0.2, 0.2), 'J_SD': (0.2, 0.8, 0.2, 0.2), 'J_S100': (0.2, 0.2, 0.2, 9.0)}
JLC_ORDER = None
TITLE_XY = to_kicad(30.0, 30.0)
FIDUCIALS = [('FID1',) + to_kicad(14.0, 14.0), ('FID2',) + to_kicad(240.0, 14.0), ('FID3',) + to_kicad(14.0, 120.0)]
# the board's legend (text, x, y, size): what each switch does, ON = 1
_caption = lambda text, xpos, ypos, size=1.0: (text, xpos, ypos, size)
LEGEND = []
for _key, _title, _names in (('SW_PIPE', 'PIPE PORT', 'A2 A3 A4 A5 A6 A7'), ('SW_SIO', '2SIO PORT', 'A2 A3 A4 A5 A6 A7'),
                             ('SW_PAGE', 'BOOT PAGE', 'A8 A9 10 11 12 13 14 15'), ('SW_OPT', 'OPTIONS', 'FDC SIO ROM PHA POJ C0 C1 -')):
    _xpos, _ypos, _rot = place_of(_key)
    _xpos, _ypos = _xpos - BODY_W, _ypos - BODY_N
    _names = _names.split()
    LEGEND.append(_caption(_title + '  ON = 1', _xpos, _ypos - 8.6))
    for _num, _name in enumerate(_names):
        LEGEND.append(_caption(_name, _xpos + 2.54 * (_num - (len(_names) - 1) / 2), _ypos + 8.0, 0.8))
for _key, _title in (('SW_RESET', 'RESET'), ('SW_BOOTSEL', 'BOOTSEL'), ('SW_S3EN', 'S3 RST'), ('SW_S3BOOT', 'A / BOOT'), ('SW_BTNB', 'B')):
    _xpos, _ypos, _rot = place_of(_key)
    LEGEND.append(_caption(_title, _xpos - BODY_W, _ypos - BODY_N + 4.2, 0.9))
for _key, _title in (('JP_INT', 'INT'), ('JP_G20', 'G20'), ('JP_G70', 'G70'), ('JP_G53', 'G53')):
    _xpos, _ypos, _rot = place_of(_key)
    LEGEND.append(_caption(_title, _xpos - BODY_W, _ypos - BODY_N + 2.6, 0.8))
for _key, _title in (('D_WIFI', 'WIFI'), ('D_BUS', 'BUS'), ('D_WS', 'STATUS'), ('D_LED', 'RP')):
    _xpos, _ypos, _rot = place_of(_key)
    LEGEND.append(_caption(_title, _xpos - BODY_W, _ypos - BODY_N - 2.4, 0.8))
