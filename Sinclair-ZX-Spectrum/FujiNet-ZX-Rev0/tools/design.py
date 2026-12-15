"""FujiNet-ZX Rev0 (RP2354B + ESP32-S3, ZX Spectrum card) -- the single source of truth.

Every part, value, footprint, MPN, LCSC code and pin->net assignment lives here.  gen_sch.py,
gen_pcb.py and export.py import it; the KiCad files are generated output.  check_nets.py does NOT
import it: it reads the netlist and the firmware sources and checks one against the other.

The card plugs onto the rear expansion edge of every Sinclair / Amstrad Spectrum (16K, 48K, 48K+, 128K, +2,
+2A/+2B, +3/+3B).  That edge is the machine's own motherboard: two rows of gold fingers, 28 positions at 2.54 mm
with a key slot at position 5, on a STRAIGHT board edge that runs on past both ends of the fingers (the Issue 4B
recreation's outline: a 213 mm edge, the slot 2.54 x 6.99 mm).  So the card's J1 is a FEMALE right-angle socket
whose end walls are sawn off after assembly (an open-ended socket: Spectrum peripherals all do this), keyed at
position 5, mounted on the card's UNDERSIDE (its slot 4.62 mm below the board: the card sits above the edge, its
through-hole tails clear of the desk).  J2, the through-port, is gold fingers and a key slot on the card's rear
edge, the machine's bus straight through except A15, which comes from a gate that holds it high while the card's
window is in.  Then LVC buffers, the RP2354B and the ESP32-S3.

Firmware contract (fujinet-firmware dev tree ~/Workspace/fn-zx, pico/zxspectrum):
  firmware/include/zx_card.h  ZX_A0_PIN 0 (A0-A15 = GP0-15, one-way '245s), ZX_D0_PIN 16 (D0-D7 = GP16-23,
      '245 with 33R series), /MREQ 24, /IORQ 25, /RD 26, /WR 27, /M1 28 (Schmitt receivers), DRIVE 29 (data '245
      DIR; its OE* is DRIVE . /RD in hardware, so it listens unless driving and lets go at /RD's rise),
      ROMCS_EN 30 (holds /ROMCS and /ROM1 OE high), A15_DENY 31 (the through-port's A15 high), ROM2OE_EN 32
      (/ROM2 OE high, +2A/+3 only), CLK 33, /INT 34, /RESET sense 35, /RESET pull 36 and /NMI pull 37 (open
      drain, low only), EAR 38 (PIO), 74LVC165 load / clock / data 39-41, +5V sense 42, debug UART 44 / 45, LED 47
  firmware/src/main.c  the 165's bit order, first shifted out first: RIGHT, LEFT, DOWN, UP, FIRE, NMI button, DIP +3,
      DIP card-off, then the ninth (its SER input) DIP Kempston-off, all active low.
This board keeps that map exactly.  The S3 (SD 38-41, UART0 43/44, LED strip 48) is FujiNet-TRS80M1 Rev0's.
GPIO0-39 are 5 V tolerant on the QFN-80, but nothing here ever puts 5 V on the RP: every Spectrum line meets a
3.3 V LVC buffer (Ioff, 5 V-tolerant inputs) at the edge.

Edge (Sinclair wiki per-model pages, the +3 manual ch. 10, the 48K service manual, the 128K technical manual, MAME
src/devices/bus/spectrum/exp.h; tools/audit/edge_pinout.py checks it): position / upper (the component side) /
lower (the underside)
  1 A15 / A14, 2 A13 / A12, 3 D7 / +5V, 4 /ROM1OE (+2A/+3) / +9V (48K, 128K), [5 key slot], 6 D0 / GND, 7 D1 / GND,
  8 D2 / CLK, 9 D6 / A0, 10 D5 / A1, 11 D3 / A2, 12 D4 / A3, 13 /INT / IORQGE, 14 /NMI / GND,
  15 /HALT / VIDEO (48K) or /ROM2OE (+2A/+3), 16 /MREQ / /Y or /DRD, 17 /IORQ / V or /DWR, 18 /RD / U or /MTR,
  19 /WR / /BUSRQ, 20 -5V / /RESET, 21 /WAIT / A7, 22 +12V / A6, 23 12VAC (-12V on +3) / A5, 24 /M1 / A4,
  25 /RFSH / /ROMCS (NC on +2A/+3), 26 A8 / /BUSACK, 27 A10 / A9, 28 NC (48K, 128K) or RESET (+2A/+3) / A11.
Upper 28 on a +2A/+3 is RESET with no overbar in the +3 manual (the floppy controller's active-high reset), NOT
lower 20's /RESET: the card passes it through and never touches it (2026-12-14 audit: Rev0's first draft joined
them, which would hold a +2A/+3 in reset).  Lower 15-18 are VIDEO / Y / V / U on a 48K: the card never drives them
unless the firmware has identified a +2A/+3 (ROM2OE_EN).  Position 1 is at the card's WEST side with the Spectrum
to the south (the Sinclair wiki numbers the pins right to left looking into the machine's rear), the upper row on
the card's top side, at J1 and J2 alike, so every through line runs straight north.

Circuit provenance: the RP2354B core, its regulator corner (Raspberry Pi's minimal design, MIT, on the
QFN-80) and the rp-core drawing are FujiNet-StudioII / O2 Rev0's; the ESP32-S3 half, the USB-C and the
power chain are FujiNet-TRS80M1 Rev0's, as the C1P and ISA cards took them; the finger edge and the pipeline
that handles it are FujiNet-ISA Rev0's.
"""

LIB = 'FujiNet-ZX'
PROJECT = 'FujiNet-ZX-Rev0'
NO_CONNECT = None  # explicit no-connect

SHEETS = [  # (file stem, title, page) -- in signal-flow order, the Spectrum side first
    ('zx-bus', 'ZX bus: edge, buffers, glue, through-port', 2),
    ('rp-core', 'RP2354B: GPIO, core, RUN, SWD', 3),
    ('ports', 'Ports: EAR jack, Kempston, 74LVC165, buttons', 4),
    ('fujinet', 'FujiNet (ESP32-S3), microSD', 5),
    ('usb', 'USB-C + CP2102N', 6),
    ('power', 'Power: fuse, S3 buck, RP LDO', 7),
]
SHEET_ORDER = [sval[0] for sval in SHEETS]

# ---- RP2354B (QFN-80) GPIO -> package pin ---------------------------------
# Read from KiCad's MCU_RaspberryPi:RP2354B symbol (as FujiNet-StudioII Rev0); gen_sch.py re-checks
# every entry against the symbol's pin names before writing a sheet.
RP_GPIO_PIN = {0: 77, 1: 78, 2: 79, 3: 80, 4: 1, 5: 2, 6: 3, 7: 4, 8: 6, 9: 7, 10: 8, 11: 9,
               12: 11, 13: 12, 14: 13, 15: 14, 16: 16, 17: 17, 18: 18, 19: 19, 20: 20, 21: 21,
               22: 22, 23: 23, 24: 25, 25: 26, 26: 27, 27: 28, 28: 36, 29: 37, 30: 38, 31: 39,
               32: 40, 33: 42, 34: 43, 35: 44, 36: 45, 37: 46, 38: 47, 39: 48, 40: 49, 41: 52,
               42: 53, 43: 54, 44: 55, 45: 56, 46: 57, 47: 58}
RP_IOVDD_PINS = [5, 15, 24, 29, 41, 50, 60, 76]
RP_DVDD_PINS = [10, 32, 51]
RP_RAIL = '+3V3_RP'   # IOVDD x8, QSPI_IOVDD, USB_OTP_VDD, ADC_AVDD, VREG_VIN, the bus buffers
RP_IO_RAIL = RP_CORE_RAIL = RP_RAIL     # (FujiNet-StudioII Rev0's names for it, in the ported core)
S3_RAIL = '+3V3'      # the TLV62569 buck: ESP32-S3, CP2102N, microSD

# ---- the edge (a card edge of fingers; J2 repeats it as a socket) -------------------------------------------
# pad -> (net, symbol pin name).  Pads are Sinclair's: B1-B28 the upper contacts (the card's component side, F.Cu),
# A1-A28 the lower (the underside, B.Cu); no pad 5.  NC = not connected on this card; a net on a single edge pad
# and its J2 pad is a through line the card never touches.
_edge_pair = lambda up_net, up_name, lo_net, lo_name: ((up_net, up_name), (lo_net, lo_name))
EDGE_ROWS = {
    1: _edge_pair('ZX_A15', 'A15', 'ZX_A14', 'A14'),
    2: _edge_pair('ZX_A13', 'A13', 'ZX_A12', 'A12'),
    3: _edge_pair('ZX_D7', 'D7', 'ZX_5V', '+5V'),
    4: _edge_pair('ZX_ROM1OE_N', '~{ROM1OE}', 'ZX_9V', '+9V'),
    6: _edge_pair('ZX_D0', 'D0', 'GND', 'GND'),
    7: _edge_pair('ZX_D1', 'D1', 'GND', 'GND'),
    8: _edge_pair('ZX_D2', 'D2', 'ZX_CLK', 'CLK'),
    9: _edge_pair('ZX_D6', 'D6', 'ZX_A0', 'A0'),
    10: _edge_pair('ZX_D5', 'D5', 'ZX_A1', 'A1'),
    11: _edge_pair('ZX_D3', 'D3', 'ZX_A2', 'A2'),
    12: _edge_pair('ZX_D4', 'D4', 'ZX_A3', 'A3'),
    13: _edge_pair('ZX_INT_N', '~{INT}', 'ZX_IORQGE', 'IORQGE'),
    14: _edge_pair('ZX_NMI_N', '~{NMI}', 'GND', 'GND'),
    15: _edge_pair('ZX_HALT_N', '~{HALT}', 'ZX_ROM2OE_N', 'VIDEO ~{ROM2OE}'),
    16: _edge_pair('ZX_MREQ_N', '~{MREQ}', 'ZX_L16', '~{Y} ~{DRD}'),
    17: _edge_pair('ZX_IORQ_N', '~{IORQ}', 'ZX_L17', 'V ~{DWR}'),
    18: _edge_pair('ZX_RD_N', '~{RD}', 'ZX_L18', 'U ~{MTR}'),
    19: _edge_pair('ZX_WR_N', '~{WR}', 'ZX_BUSRQ_N', '~{BUSRQ}'),
    20: _edge_pair('ZX_N5V', '-5V', 'ZX_RESET_N', '~{RESET}'),
    21: _edge_pair('ZX_WAIT_N', '~{WAIT}', 'ZX_A7', 'A7'),
    22: _edge_pair('ZX_P12V', '+12V', 'ZX_A6', 'A6'),
    23: _edge_pair('ZX_12VAC', '12VAC -12V', 'ZX_A5', 'A5'),
    24: _edge_pair('ZX_M1_N', '~{M1}', 'ZX_A4', 'A4'),
    25: _edge_pair('ZX_RFSH_N', '~{RFSH}', 'ZX_ROMCS_N', '~{ROMCS}'),
    26: _edge_pair('ZX_A8', 'A8', 'ZX_BUSACK_N', '~{BUSACK}'),
    27: _edge_pair('ZX_A10', 'A10', 'ZX_A9', 'A9'),
    28: _edge_pair('ZX_RESET_U28', 'RESET (+2A/+3)', 'ZX_A11', 'A11'),
}
POSITIONS = sorted(EDGE_ROWS)
assert POSITIONS == [num for num in range(1, 29) if num != 5]
EDGE = {}
for _pos, (_up, _lo) in EDGE_ROWS.items():
    EDGE['B%d' % _pos] = _up
    EDGE['A%d' % _pos] = _lo
assert len(EDGE) == 54
# the J2 through-port repeats the edge pad for pad, except A15: it comes from the gate (A15 OR A15_DENY)
TP_NET = {pnt: (num if num != 'ZX_A15' else 'ZX_A15_TP') for pnt, (num, _unused) in EDGE.items()}
# J1, the socket: WingTAT ER60BGFBK (30 positions; EasyEDA's pad numbers: position p = pad 2p-1 in the front tail
# row, the datasheet's lower contacts, and pad 2p in the back row, its upper contacts; pad 1 at +x on the top side).
# Mounted on the UNDERSIDE (gen_pcb flips it), so position p sits at Spectrum position p - 1 (pin 1 west) and its
# front row meets the Spectrum's upper fingers.  Positions 0 and 29 (pads 1, 2, 59, 60) are the spares the end-wall
# cut takes off; position 5 (pads 11, 12) is where the key goes.
J1_SPARE_PADS = ['1', '2', '59', '60']
J1_KEY_PADS = ['11', '12']
J1_PAD = {}                     # Sinclair pad name (B = upper, A = lower) -> J1 pad number
for _pos in POSITIONS:
    J1_PAD['B%d' % _pos] = str(2 * _pos + 1)
    J1_PAD['A%d' % _pos] = str(2 * _pos + 2)
J1_NAME = {val: kval for kval, val in J1_PAD.items()}
assert sorted(list(J1_PAD.values()) + J1_SPARE_PADS + J1_KEY_PADS, key=int) == [str(num) for num in range(1, 61)]
# net -> its edge pad, for ordering lines along the edge
EDGE_PAD = {}
for _pos2 in sorted(EDGE, key=lambda pnt: (int(pnt[1:]), pnt[0] != 'B')):
    line2 = EDGE[_pos2][0]
    if line2 and line2 != 'GND':
        EDGE_PAD.setdefault(line2, _pos2)
EDGE_PIN = EDGE_PAD
edge_order = lambda net: (int(EDGE_PAD[net][1:]), EDGE_PAD[net][0] != 'B')     # position, then B before A

# ---- the buffers: every line in, every driven line out, at the edge -----------------------------------------
# '245 channel k: A pin 2 + k, B pin 18 - k.
CH245 = [(2 + kdx, 18 - kdx) for kdx in range(8)]
_ADDR = lambda low, high: sorted(['ZX_A%d' % idx for idx in range(low, high)], key=edge_order)
ADDR_W = sorted(['ZX_A15', 'ZX_A14', 'ZX_A13', 'ZX_A12', 'ZX_A0', 'ZX_A1', 'ZX_A2', 'ZX_A3'], key=edge_order)
ADDR_E = sorted(['ZX_A%d' % idx2 for idx2 in range(4, 12)], key=edge_order)
DATA = sorted(['ZX_D%d' % idx2 for idx2 in range(8)], key=edge_order)
# 74LVC2G17 (DBV, SOT-23-6): (input pin, output pin) per Schmitt channel; VCC 5, GND 2.  (Rev0's first draft took
# 74LVC3G17s: C18213 has 45 at JLC against -265 pre-sale, not orderable, 2026-12-14.)
CH2G17 = [(1, 6), (3, 4)]
# the nine Schmitt channels: (edge-side net, RP-side net), two to a package, paired by edge position so each package
# sits beside its two lines' In2 lanes (MREQ / IORQ 16-17, RD / WR 18-19, CLK / INT 8 and 13, M1 / RESET 24 and 20);
# the fifth package's second channel is the spare (input to GND, output open)
STROBES = [('ZX_MREQ_N', 'RP_MREQ_N'), ('ZX_IORQ_N', 'RP_IORQ_N'), ('ZX_RD_N', 'RP_RD_N'),
           ('ZX_WR_N', 'RP_WR_N'), ('ZX_CLK', 'RP_CLK'), ('ZX_INT_N', 'RP_INT_N'),
           ('ZX_M1_N', 'RP_M1_N'), ('ZX_RESET_N', 'RP_RESET_N'), ('ZX_5V_SNS', 'RP_PWROK')]
STROBE_PKGS = [('U_ST%d' % (kdx + 1), STROBES[2 * kdx:2 * kdx + 2]) for kdx in range(5)]
# 74LVC2G07 (DCK): (input pin, open-drain output pin) per channel
CH2G07 = [(1, 6), (3, 4)]

rp_of = lambda num: 'RP_' + num[3:]          # ZX_A0 -> RP_A0 (the RP's side of a buffered line)
ds_of = lambda num: 'ZX_DS' + num[4:]        # ZX_D0 -> ZX_DS0 (the data line between its series R and the '245)

# GPIO map (zx_card.h): (RP-side net, GPIO)
RP_LINES = ([('RP_A%d' % idx2, idx2) for idx2 in range(16)] + [('RP_D%d' % idx2, 16 + idx2) for idx2 in range(8)] +
            [('RP_MREQ_N', 24), ('RP_IORQ_N', 25), ('RP_RD_N', 26), ('RP_WR_N', 27), ('RP_M1_N', 28),
             ('DRIVE', 29), ('ROMCS_EN', 30), ('A15_DENY', 31), ('ROM2OE_EN', 32), ('RP_CLK', 33),
             ('RP_INT_N', 34), ('RP_RESET_N', 35), ('RESET_PULL', 36), ('NMI_PULL', 37), ('EAR_OUT', 38),
             ('SR_LOAD', 39), ('SR_CLK', 40), ('SR_DATA', 41), ('RP_PWROK', 42)])
RP_GPIO_NET = {gitem: NO_CONNECT for gitem in RP_GPIO_PIN}
RP_GPIO_NET.update({gitem: num for num, gitem in RP_LINES})
RP_GPIO_NET.update({44: 'DBG_TX', 45: 'DBG_RX', 47: 'RP_LED'})
assert len(RP_GPIO_NET) == 48 and set(RP_GPIO_NET) == set(RP_GPIO_PIN)
GPIO_OF = {num: gitem for num, gitem in RP_LINES}
# the RP's GPIOs in five symbol units on the rp-core sheet: A0-A15, D0-D7 + DRIVE, the five strobes, the controls
# (ROMCS_EN, A15_DENY, ROM2OE_EN, CLK, /INT, /RESET sense / pull, /NMI pull, +5V sense), and the rest
RP_UNIT_GPIOS = {1: list(range(16)),
                 2: list(range(16, 24)) + [29],
                 3: [24, 25, 26, 27, 28],
                 4: [30, 31, 32, 33, 34, 35, 36, 37, 42]}
RP_UNIT_GPIOS[5] = [gitem for gitem in sorted(RP_GPIO_PIN) if not any(gitem in gpio for gpio in RP_UNIT_GPIOS.values())]
RP_CORE_UNIT = 6
# the hot signals sit in GPIO0-28, one sio_hw->gpio_in read (zx_card.h)
assert all(gitem < 29 for num, gitem in RP_LINES if num.startswith(('RP_A', 'RP_D', 'RP_MREQ', 'RP_IORQ', 'RP_RD', 'RP_WR', 'RP_M1')))

# ESP32-S3-WROOM-1 module pad -> function (pads per the KiCad symbol)
S3_PAD = {'GND': [1, 40, 41], '3V3': 2, 'EN': 3, 'IO4': 4, 'IO5': 5, 'IO6': 6,
          'IO7': 7, 'IO15': 8, 'IO16': 9, 'IO17': 10, 'IO18': 11, 'IO8': 12,
          'IO19': 13, 'IO20': 14, 'IO3': 15, 'IO46': 16, 'IO9': 17, 'IO10': 18,
          'IO11': 19, 'IO12': 20, 'IO13': 21, 'IO14': 22, 'IO21': 23,
          'IO47': 24, 'IO48': 25, 'IO45': 26, 'IO0': 27, 'IO35': 28,
          'IO36': 29, 'IO37': 30, 'IO38': 31, 'IO39': 32, 'IO40': 33,
          'IO41': 34, 'IO42': 35, 'RXD0': 36, 'TXD0': 37, 'IO2': 38, 'IO1': 39}
# include/pinmap/fujiversal-zxspectrum.h (SD 38-41, UART0 43/44, LED strip 48; the RP link is the S3's own
# USB, IO19 / IO20) + the fujiversal RUN / BOOTSEL forcing pins (IO4 / IO5), which that pin map already has, and SD
# card detect on IO42, as every on-cart S3 board
S3_NET = {'EN': 'S3_EN', 'IO0': 'S3_IO0', 'IO4': 'RUN_CTL', 'IO5': 'BOOTSEL_CTL',
          'IO19': 'USB_DM', 'IO20': 'USB_DP', 'IO38': 'SD_MOSI', 'IO39': 'SD_SCK',
          'IO40': 'SD_MISO', 'IO41': 'SD_CS', 'IO42': 'SD_CD', 'IO48': 'LED_STRIP',
          'RXD0': 'S3_RXD', 'TXD0': 'S3_TXD'}

# ---- the 74LVC165: 8 parallel inputs, A-H, first shifted out is H (zx_shift_bit in main.c) --------------------
SR_INPUT = {'H': ('SR_RIGHT', 6), 'G': ('SR_LEFT', 5), 'F': ('SR_DOWN', 4), 'E': ('SR_UP', 3), 'D': ('SR_FIRE', 14),
            'C': ('SR_NMI', 13), 'B': ('SR_DIP_PLUS3', 12), 'A': ('SR_DIP_OFF', 11)}
SR_SER = ('SR_DIP_KEMP', 10)       # the ninth bit: the firmware reads eight (README "Open")
# Kempston on the DE9, Atari pinout: 1 up, 2 down, 3 left, 4 right, 6 fire, 7 +5V, 8 GND
JOY_PIN = {1: 'JOY_UP', 2: 'JOY_DOWN', 3: 'JOY_LEFT', 4: 'JOY_RIGHT', 6: 'JOY_FIRE'}
JOY_SR = {'JOY_UP': 'SR_UP', 'JOY_DOWN': 'SR_DOWN', 'JOY_LEFT': 'SR_LEFT', 'JOY_RIGHT': 'SR_RIGHT',
          'JOY_FIRE': 'SR_FIRE'}

# ---- common parts: footprint, (MPN, LCSC) ----------------------------------
FOOTPRINT = lambda num: '%s:%s' % (LIB, num)
R0603 = FOOTPRINT('R_0603_1608Metric')
R0402 = FOOTPRINT('RPI_R0402')
C0603 = FOOTPRINT('C_0603_1608Metric')
C0805 = FOOTPRINT('C_0805_2012Metric')
RES = {'27R': ('0603WAF270JT5E', 'C25190'), '330R': ('0603WAF3300T5E', 'C23138'),
       '680R': ('0603WAF6800T5E', 'C23228'), '1k': ('0603WAF1001T5E', 'C21190'),
       '4.7k': ('0603WAF4701T5E', 'C23162'), '5.1k': ('0603WAF5101T5E', 'C23186'),
       '10k': ('0603WAF1002T5E', 'C25804'), '22k': ('0603WAF2202T5E', 'C31850'),
       '47k': ('0603WAF4702T5E', 'C25819'), '100k': ('0603WAF1003T5E', 'C25803')}
RES0402 = {'27R': ('0402WGF270JTCE', 'C25100'), '33R': ('0402WGF330JTCE', 'C25105'),
           '1k': ('0402WGF1001TCE', 'C11702')}
CAP = {'15pF': (C0603, 'CL10C150JB8NNNC', 'C1644'),
       '100nF': (C0603, 'CC0603KRX7R9BB104', 'C14663'),
       '1uF': (C0603, 'CL10A105KB8NNNC', 'C15849'),
       '4.7uF': (C0603, 'CL10A475KO8NNNC', 'C19666'),
       '10uF': (C0603, 'CL10A106KP8NNNC', 'C19702'),
       '22uF': (C0805, 'CL21A226MAQNNNE', 'C45783'),
       # RP2350 core-regulator corner: Raspberry Pi's minimal-design 0402 parts
       '100nF/0402': (FOOTPRINT('RPI_C0402'), 'CL05B104KO5NNNC', 'C1525'),
       '4.7uF/0402': (FOOTPRINT('RPI_C0402'), 'CL05A475MP5NRNC', 'C23733'),
       '4.7uF/0402w': (FOOTPRINT('RPI_C0402_wide'), 'CL05A475MP5NRNC', 'C23733')}
RPACK = {'4x10k': ('4D03WGJ0103T5E', 'C29718'), '4x100k': ('4D03WGJ0104T5E', 'C1996'),
         '4x33R': ('4D03WGJ0330T5E', 'C25508')}

# MPN -> manufacturer (names from LCSC's / JLCPCB's pages)
MFR = {'RP2354B': 'Raspberry Pi', '4D03WGJ0330T5E': 'UNI-ROYAL', 'CC0603KRX7R9BB104': 'YAGEO', 'CL10A106KP8NNNC': 'Samsung Electro-Mechanics',
       'CL10A475KO8NNNC': 'Samsung Electro-Mechanics', 'CL10C150JB8NNNC': 'Samsung Electro-Mechanics',
       'CL10A105KB8NNNC': 'Samsung Electro-Mechanics', 'CL21A226MAQNNNE': 'Samsung Electro-Mechanics',
       'CL05B104KO5NNNC': 'Samsung Electro-Mechanics', 'CL05A475MP5NRNC': 'Samsung Electro-Mechanics',
       'AOTA-B201610S3R3-101-T': 'Abracon', 'ABM8-272-T3': 'Abracon', 'TS-1187A-B-A-B': 'XKB Connection',
       'KT-0603R': 'Hubei KENTO Elec', 'TYPE-C-31-M-12': 'Korean Hroparts Elec',
       'AP2112K-3.3TRG1': 'Diodes Incorporated', 'TLV62569DBVR': 'Texas Instruments',
       'ESP32-S3-WROOM-1-N16R8': 'Espressif', 'TF-015': 'SOFNG', 'WS2812B-2020-V6': 'Worldsemi',
       '4D03WGJ0103T5E': 'UNI-ROYAL', '4D03WGJ0104T5E': 'UNI-ROYAL', '4D03WGJ0750T5E': 'UNI-ROYAL',
       'CP2102N-A02-GQFN28R': 'Silicon Labs', 'UMH3N': 'Jiangsu Changjing (JSCJ)',
       'USBLC6-2SC6': 'STMicroelectronics', 'BAT54C,215': 'Nexperia', 'SWPA4030S2R2MT': 'Sunlord',
       'SN74LVC245APWR': 'Texas Instruments', 'SN74LVC3G17DCTR': 'Texas Instruments',
       'SN74LVC1G10DBVR': 'Texas Instruments', 'SN74LVC2G17DBVR': 'Texas Instruments',
       'SN74LVC3G07DCTR': 'Texas Instruments', 'SN74LVC1G11DBVR': 'Texas Instruments',
       'SMD1206B110TFT': 'Brightking', 'IC-40P': 'BOOMELE', '2.54-2P TPGT': 'SHOU HAN'}
for _part in list(RES.values()) + list(RES0402.values()):
    MFR.setdefault(_part[0], 'UNI-ROYAL')

# 1G10: ((inputs), output) per gate -- for sch_layout.gate()
MFR.update({'SN74LVC1G08DBVR': 'Texas Instruments', 'SN74LVC1G126DBVR': 'Texas Instruments',
            'SN74LVC1G32DBVR': 'Texas Instruments', 'SN74LVC2G07DCKR': 'Texas Instruments',
            'SN74LVC165APWR': 'Texas Instruments', 'SMD1206B020TF/24': 'Brightking', 'PJ-307C': 'BOOMELE',
            'DS1037-09MNAKT74-0CC': 'CONNFLY', '2.54-3P TPGT': 'SHOU HAN', 'ER60BGFBK': 'WingTAT',
            'SN74AHCT1G32DBVR': 'Texas Instruments'})

# gates drawn by sch_layout.gate(): ((input pins), output pin) per gate
GATE_PINS = {'74LVC1G08': [((1, 2), 4)], '74AHCT1G32': [((1, 2), 4)], '74LVC1G126': [((1, 2), 4)]}

class Part:
    def __init__(self, prefix, lib_id, value, footprint, pins, sheet,
                 mpn='', lcsc='', desc='', bom=True, dnp=False, key=None, datasheet='', side='top'):
        self.prefix, self.lib_id, self.value, self.footprint = prefix, lib_id, value, footprint
        self.pins = {str(kval): val for kval, val in pins.items()}  # pad number -> net (None = NC)
        self.sheet, self.mpn, self.lcsc, self.desc, self.bom, self.dnp = sheet, mpn, lcsc, desc, bom, dnp
        self.mfr = MFR.get(mpn, '')
        self.nc_pads = ()   # footprint pads the symbol has no pin for (NC on the part)
        self.ds = datasheet        # datasheet URL when the stock symbol's is another part's
        self.key = key      # stable name the layout scripts use (references follow declaration order)
        self.unit_sheets = {}   # unit -> sheet, for a part drawn on several sheets
        self.pin_unit = {}      # pad -> unit (only with unit_sheets)
        self.ref = None
        self.side = side        # 'bottom': gen_pcb flips it onto B.Cu (J1)

    def sheets(self):
        return sorted(set(self.unit_sheets.values()) | {self.sheet}, key=SHEET_ORDER.index)

    def pad_sheet(self, pad):
        """The sheet a pad's pin is drawn on."""
        if self.unit_sheets:
            return self.unit_sheets[self.pin_unit[str(pad)]]
        return self.sheet


PARTS = []
_sheet = None


def sheet(name):
    global _sheet
    _sheet = name


def add(*args, **kwargs):
    pnt = Part(*args, sheet=_sheet, **kwargs)
    PARTS.append(pnt)
    return pnt


def resistor(value, first, second, desc='', **kwargs):
    mpn, lcsc = RES[value]
    return add('R', 'Device:R', value, R0603, {1: first, 2: second}, mpn=mpn, lcsc=lcsc, desc=desc, **kwargs)


def resistor_0402(value, first, second, desc='', **kwargs):
    mpn, lcsc = RES0402[value]
    return add('R', 'Device:R', value, R0402, {1: first, 2: second}, mpn=mpn, lcsc=lcsc, desc=desc, **kwargs)


def capacitor(value, first, second='GND', desc='', **kwargs):
    footprint, mpn, lcsc = CAP[value]
    return add('C', 'Device:C', value.split('/')[0], footprint, {1: first, 2: second}, mpn=mpn, lcsc=lcsc, desc=desc,
               **kwargs)


def res_array(value, nets, common, desc='', **kwargs):
    """4-resistor array, one symbol unit per resistor (R_Pack04_Split: unit k = pins k and 9-k), each
    drawn on its line: nets[0..3] on pins 1-4, common on 5-8 (a None line leaves that resistor's
    pin 1-4 end open; its other end still sits on the common net)."""
    mpn, lcsc = RPACK[value]
    pins = {idx + 1: net for idx, net in enumerate(nets)}
    pins.update({8 - idx: common for idx in range(4)})
    return add('RN', 'Device:R_Pack04_Split', value, FOOTPRINT('R_Array_Convex_4x0603'), pins, mpn=mpn, lcsc=lcsc,
               desc=desc, **kwargs)


def series_array(value, pairs, desc='', **kwargs):
    """4 series resistors in one array: pairs[k] = (pin k+1 net, pin 8-k net)."""
    mpn, lcsc = RPACK[value]
    pins = {}
    for idx, (first, second) in enumerate(pairs):
        pins[idx + 1], pins[8 - idx] = first, second
    return add('RN', 'Device:R_Pack04_Split', value, FOOTPRINT('R_Array_Convex_4x0603'), pins, mpn=mpn, lcsc=lcsc,
               desc=desc, **kwargs)


def SW(value, net, desc, **kwargs):
    # XKB TS-1187A-B-A-B (JLCPCB basic C318884), as FujiNet-StudioII / 5200 / 7800 / SMS / O2 Rev0
    return add('SW', 'Switch:SW_Push', value, FOOTPRINT('SW_SPST_TS-1187A'), {1: net, 2: 'GND'},
               mpn='TS-1187A-B-A-B', lcsc='C318884', desc=desc, **kwargs)


def test_pad(net, label, desc='test pad', **kwargs):
    return add('TP', 'Connector:TestPoint', label, FOOTPRINT('TestPoint_Pad_D1.5mm'), {1: net},
               desc=desc, bom=False, **kwargs)


TI_245 = 'https://www.ti.com/lit/ds/symlink/sn74lvc245a.pdf'
TI_3G07 = 'https://www.ti.com/lit/ds/symlink/sn74lvc3g07.pdf'
TI_2G17 = 'https://www.ti.com/lit/ds/symlink/sn74lvc2g17.pdf'
TI_2G07 = 'https://www.ti.com/lit/ds/symlink/sn74lvc2g07.pdf'

# =========================================================================
sheet('rp-core')
# -- the RP2354B, all six units on rp-core.  Declared first: the routers find it as U1.  Every RP
# supply pin and every bus buffer on +3V3_RP.
rp_pins = {30: 'XIN', 31: 'XOUT', 33: 'SWCLK', 34: 'SWDIO', 35: 'RUN',
           59: RP_IO_RAIL,                                                        # ADC_AVDD
           61: 'VREG_AVDD', 62: 'GND', 63: 'RP_LX', 64: RP_CORE_RAIL, 65: 'DVDD',   # VREG: AVDD PGND LX VIN FB
           66: 'RP_USB_DM', 67: 'RP_USB_DP', 68: RP_IO_RAIL, 69: RP_IO_RAIL,        # USB, USB_OTP_VDD, QSPI_IOVDD
           70: NO_CONNECT, 71: NO_CONNECT, 72: NO_CONNECT, 73: NO_CONNECT, 74: NO_CONNECT,                                 # QSPI (flash in package)
           75: 'QSPI_SS', 81: 'GND'}
rp_pins.update({pnt: RP_IO_RAIL for pnt in RP_IOVDD_PINS})
rp_pins.update({pnt: 'DVDD' for pnt in RP_DVDD_PINS})
for gitem, pin in RP_GPIO_PIN.items():
    rp_pins[pin] = RP_GPIO_NET[gitem]
U_RP = add('U', '%s:RP2354B_Split' % LIB, 'RP2354B', FOOTPRINT('QFN-80-1EP_10x10mm_P0.4mm_EP3.4x3.4mm'), rp_pins,
           mpn='RP2354B', lcsc='C39843328', desc='RP2350B + 2MB flash in package; serves the Spectrum bus',
           key='U_RP', datasheet='https://datasheets.raspberrypi.com/rp2350/rp2350-datasheet.pdf')

# =========================================================================
sheet('zx-bus')
# -- J1: the socket onto the Spectrum's edge (WingTAT ER60BGFBK, right angle, on the underside; its end walls and
# spare positions sawn off and a key fitted at position 5 after assembly: README "Fitting J1").  J2: the through-port,
# gold fingers and a key slot on the rear edge, Sinclair's pad names; it repeats the edge pad for pad except A15 (the
# gate below) and upper 28 passes through on its own net.
ZX_DS = 'https://worldofspectrum.org/ZXSpectrum128k/service_manual/'
_j1 = {J1_PAD[pnt]: num for pnt, (num, _unused) in EDGE.items()}
_j1.update({pnt: NO_CONNECT for pnt in J1_SPARE_PADS + J1_KEY_PADS})
add('J', '%s:ZX_Socket_ER60' % LIB, 'ZX edge socket', FOOTPRINT('ZX_Socket_ER60BGFBK'), _j1,
    mpn='ER60BGFBK', lcsc='C5173348',
    desc='socket onto the ZX Spectrum\'s rear edge: 0.1 in right-angle edge socket, 30 positions, on the underside; '
    'end walls + positions 0 and 29 sawn off and a key fitted at position 5 after assembly',
    key='J_ZX', side='bottom', datasheet='https://datasheet.lcsc.com/datasheet/pdf/8938b5ff731313daaf9cf20a8acd91ae.pdf')
add('J', '%s:ZX_Edge' % LIB, 'ZX through-port', FOOTPRINT('ZX_Edge_28_North'), {pnt: TP_NET[pnt] for pnt in EDGE},
    desc='through-port: the card\'s rear edge, 2 x 27 gold fingers at 2.54 mm and a key slot at position 5, as the '
    'Spectrum\'s own edge; B row (upper) on F.Cu, A row (lower) on B.Cu; the machine\'s bus straight through, A15 '
    'from the gate', key='J_TP', bom=False, datasheet=ZX_DS)

# -- A0-A15: two 74LVC245A, A -> B (DIR high, OE low, always on), each input pulled down by 100k to GND: defined
# with the card out of the machine, and no back-feed into +3V3_RP when the machine is on and the card has no USB power
for key, lines, pd_keys, desc in (('U_AW', ADDR_W, ('RN_AW1', 'RN_AW2'), 'A15-A12, A3-A0 (positions 1-2, 9-12)'),
                                  ('U_AE', ADDR_E, ('RN_AE1', 'RN_AE2'), 'A4-A11 (positions 21-28)')):
    pins = {1: RP_RAIL, 10: 'GND', 19: 'GND', 20: RP_RAIL}
    for (first2, second), line2 in zip(CH245, lines):
        pins[first2], pins[second] = line2, rp_of(line2)
    add('U', '%s:74LVC245A_Fn' % LIB, '74LVC245A', FOOTPRINT('TSSOP-20_4.4x6.5mm_P0.65mm'), pins,
        mpn='SN74LVC245APWR', lcsc='C7848', desc='address receiver %s (A -> B, always on)' % desc, key=key, datasheet=TI_245)
    capacitor('100nF', RP_RAIL, desc='%s decoupling' % key, key='C_' + key[2:])
    for idx2, pol_kicad in enumerate(pd_keys):
        res_array('4x100k', lines[4 * idx2:4 * idx2 + 4], 'GND', desc='%s pull-downs (card out of the machine)' % key,
                  key=pol_kicad)

# -- D0-D7: 74LVC245A, A = the RP, B = the bus through 33R (75R in the first draft: on a 48K the CPU's data bus meets
# the ULA's through R1-R8 = 470R, and in an odd-port read the card answers -- Kempston, its own ports -- the ULA side
# can sit high while the card drives a 0: 5 V x 95 / 565 = 0.84 V over the Z80's VIL 0.8 V; 33R gives 0.51 V;
# tools/audit/margins.py).  DIR = DRIVE (GP29; 1 = onto the bus), 4.7k pull-down
# (under RP2350-E9's 8.2k).  OE* = DB_OE_N = DRIVE . /RD (74LVC1G08, from the BUFFERED /RD): with DRIVE low the '245
# listens (bus -> RP) in every cycle, writes included; with DRIVE high it drives only while /RD is low and lets go
# at /RD's rise in hardware, whatever core1 is doing (tools/audit/bus_logic.py)
pins = {1: 'DRIVE', 10: 'GND', 19: 'DB_OE_N', 20: RP_RAIL}
# channels in reverse edge order: turned 270 (its B row south, facing the series arrays), the B row runs pin 11 (B8)
# west to pin 18 (B1) east, so B8 = D7 ... B1 = D4 puts the row in edge order over RS_D1 / RS_D2 and every line
# drops straight down.  In edge order on A1-A8 the row was the arrays' mirror: all eight crossed in a 2.8 mm gap
# where vias land only between the lanes, and three or four stayed open on every route (2026-12-14)
for (first2, second), line2 in zip(CH245, reversed(DATA)):
    pins[first2], pins[second] = rp_of(line2), ds_of(line2)
add('U', '%s:74LVC245A_Fn_BA' % LIB, '74LVC245A', FOOTPRINT('TSSOP-20_4.4x6.5mm_P0.65mm'), pins,
    mpn='SN74LVC245APWR', lcsc='C7848', desc='data transceiver D0-D7 (DIR = DRIVE, OE* = DRIVE . /RD)',
    key='U_DB', datasheet=TI_245)
capacitor('100nF', RP_RAIL, desc='U_DB decoupling', key='C_DB')
series_array('4x33R', [(num, ds_of(num)) for num in DATA[:4]], desc='data series (damping; holds the low under VIL against the 48K\'s 470R)', key='RS_D1')
series_array('4x33R', [(num, ds_of(num)) for num in DATA[4:]], desc='data series (damping; holds the low under VIL against the 48K\'s 470R)', key='RS_D2')
# the pull-downs on the edge side of the 33R (ZX_D, 100k against 33R: the '245's B inputs are held the same): on the
# lanes, through taps, where a branch off each line between the '245 and its 33R could not be drawn on one layer
res_array('4x100k', DATA[:4], 'GND', desc='data pull-downs (card out of the machine)', key='RN_D1')
res_array('4x100k', DATA[4:], 'GND', desc='data pull-downs (card out of the machine)', key='RN_D2')
resistor('4.7k', 'DRIVE', 'GND', desc='DRIVE pull-down: the data buffer listens through reset', key='R_DRIVE')
add('U', '74xGxx:74LVC1G08', '74LVC1G08', FOOTPRINT('SOT-23-5'),
    {1: 'DRIVE', 2: 'RP_RD_N', 3: 'GND', 4: 'DB_OE_N', 5: RP_RAIL},
    mpn='SN74LVC1G08DBVR', lcsc='C7666', desc='data transceiver OE* = DRIVE . /RD', key='U_DOE',
    datasheet='https://www.ti.com/lit/ds/symlink/sn74lvc1g08.pdf')
capacitor('100nF', RP_RAIL, desc='74LVC1G08 decoupling', key='C_DOE')

# -- /MREQ /IORQ /RD /WR /M1, CLK, /INT, /RESET and the +5V sense: nine Schmitt receivers (five 74LVC2G17), each
# input pulled down by 100k to GND.  The +5V sense is a divider (10k / 100k: 4.5 V at 5 V) into a Schmitt input
# (5 V-tolerant, Ioff): the RP never sees the machine's 5 V, and a powered machine cannot back-feed an unpowered card.
for key, chans in STROBE_PKGS:
    pins = {2: 'GND', 5: RP_RAIL}
    for (first2, ypos), (n_in, n_out) in zip(CH2G17, chans):
        pins[first2], pins[ypos] = n_in, n_out
    if len(chans) == 1:                         # the spare channel: input held low, output open
        pins[CH2G17[1][0]], pins[CH2G17[1][1]] = 'GND', NO_CONNECT
    add('U', '%s:74LVC2G17_Fn' % LIB, '74LVC2G17', FOOTPRINT('SOT-23-6'), pins,
        mpn='SN74LVC2G17DBVR', lcsc='C10429', desc='Schmitt receivers: ' + ', '.join(num[3:] for num, _unused in chans),
        key=key, datasheet=TI_2G17)
    capacitor('100nF', RP_RAIL, desc='%s decoupling' % key, key='C_' + key[2:])
res_array('4x100k', ['ZX_MREQ_N', 'ZX_IORQ_N', 'ZX_RD_N', 'ZX_WR_N'], 'GND', desc='strobe pull-downs (card out of the machine)',
          key='RN_ST1')
res_array('4x100k', ['ZX_CLK', 'ZX_INT_N', 'ZX_M1_N', 'ZX_RESET_N'], 'GND',
          desc='CLK / INT / M1 / RESET sense pull-downs',
          key='RN_ST2')
resistor('10k', 'ZX_5V', 'ZX_5V_SNS', desc='machine +5V sense divider (top; 4.5 V at the Schmitt input)', key='R_5VSH')
resistor('100k', 'ZX_5V_SNS', 'GND', desc='machine +5V sense divider (bottom)', key='R_5VSL')
capacitor('10uF', RP_RAIL, desc='bus-buffer bulk (+3V3_RP)', key='C_BUFBULK')

# -- the ROM disable: three 74LVC1G126 (OE active high, A tied to +3V3_RP) hold /ROMCS (lower 25), /ROM1 OE (upper 4)
# and /ROM2 OE (lower 15) HIGH while their enable is high, else Z.  ROMCS_EN drives the first two, ROM2OE_EN the
# third alone (lower 15 is VIDEO on a 48K: never driven unless the firmware has identified a +2A/+3).  4.7k pull-downs
# on the enables: Z through the RP's reset.
for key, pin_en, out, desc in (('U_ROMCS', 'ROMCS_EN', 'ZX_ROMCS_N', '/ROMCS (lower 25: 48K, 128K, +2)'),
                               ('U_ROM1', 'ROMCS_EN', 'ZX_ROM1OE_N', '/ROM1 OE (upper 4: +2A, +3)'),
                               ('U_ROM2', 'ROM2OE_EN', 'ZX_ROM2OE_N', '/ROM2 OE (lower 15: +2A, +3 only)')):
    add('U', '74xGxx:74LVC1G126', '74LVC1G126', FOOTPRINT('SOT-23-5'),
        {1: pin_en, 2: RP_RAIL, 3: 'GND', 4: out, 5: RP_RAIL},
        mpn='SN74LVC1G126DBVR', lcsc='C7834', desc='drives %s high, else Z' % desc, key=key,
        datasheet='https://www.ti.com/lit/ds/symlink/sn74lvc1g126.pdf')
    capacitor('100nF', RP_RAIL, desc='%s decoupling' % key, key='C_' + key[2:])
resistor('4.7k', 'ROMCS_EN', 'GND', desc='ROMCS_EN pull-down: Z through reset', key='R_ROMCSEN')
resistor('4.7k', 'ROM2OE_EN', 'GND', desc='ROM2OE_EN pull-down: Z through reset', key='R_ROM2EN')

# -- the through-port's A15: A15 OR A15_DENY, so a ROM device behind the card stays off while the card's window is in
# (SpectraNet's A15 daisy chain); the card's own A15 input is the edge's, ahead of the gate.  A 74AHCT1G32 on the
# MACHINE's +5V (user decision 2026-12-14): the through-port works whether or not the card has USB power (on
# +3V3_RP its output floated with the card unpowered).  TTL inputs (VIH 2.0 V) take the RP's 3.3 V DENY; ~1 uA.
add('U', '74xGxx:74AHCT1G32', '74AHCT1G32', FOOTPRINT('SOT-23-5'),
    {1: 'A15_DENY', 2: 'ZX_A15', 3: 'GND', 4: 'ZX_A15_TP', 5: 'ZX_5V'},
    mpn='SN74AHCT1G32DBVR', lcsc='C43450', desc='through-port A15 = A15 OR A15_DENY, on the Spectrum\'s +5V',
    key='U_A15', datasheet='https://www.ti.com/lit/ds/symlink/sn74ahct1g32.pdf')
capacitor('100nF', 'ZX_5V', desc='74AHCT1G32 decoupling (the Spectrum\'s +5V)', key='C_A15')
resistor('4.7k', 'A15_DENY', 'GND', desc='A15_DENY pull-down: the through-port A15 follows the machine through reset',
         key='R_DENY')

# -- /RESET and /NMI: open drain, low only (74LVC2G07, 5 V-tolerant outputs), onto the machine's own pull-ups.  The
# two RESET pads (lower 20; upper 28 on a +2A/+3) are one net on the card.  4.7k pull-downs on the inputs.
add('U', '%s:74LVC2G07_Fn' % LIB, '74LVC2G07', FOOTPRINT('SOT-363_SC-70-6'),
    {1: 'RESET_PULL', 2: 'GND', 3: 'NMI_PULL', 4: 'ZX_NMI_N', 5: RP_RAIL, 6: 'ZX_RESET_N'},
    mpn='SN74LVC2G07DCKR', lcsc='C7849', desc='/RESET and /NMI open-drain drivers (low only)', key='U_RS', datasheet=TI_2G07)
capacitor('100nF', RP_RAIL, desc='74LVC2G07 decoupling', key='C_RS')
resistor('4.7k', 'RESET_PULL', 'GND', desc='RESET_PULL pull-down: off through reset', key='R_RSTPD')
resistor('4.7k', 'NMI_PULL', 'GND', desc='NMI_PULL pull-down: off through reset', key='R_NMIPD')

# -- the logic-analyser header (not fitted): the buffered strobes and the bus controls, a ground beside each, for a
# 2x10 probe lead (README "Bring-up")
LA_NETS = ['RP_MREQ_N', 'RP_RD_N', 'DRIVE', 'DB_OE_N', 'ROMCS_EN', 'A15_DENY', 'RP_A0', 'RP_A15', 'RP_D0', 'RP_D7']
la_pins = {2 * idx + 1: net for idx, net in enumerate(LA_NETS)}
la_pins.update({2 * idx + 2: 'GND' for idx in range(10)})
add('J', '%s:LA_Probe_2x10' % LIB, 'LA probe', FOOTPRINT('PinHeader_2x10_P2.54mm_Vertical_SMD'), la_pins,
    desc='logic-analyser header (DNP): /MREQ, /RD, DRIVE, OE*, ROMCS_EN, A15_DENY, A0, A15, D0, D7 (RP side); even pins GND',
    bom=False, dnp=True, key='J_LA')

SW('ZXRST', 'ZX_RESET_N', 'Spectrum RESET: shorts /RESET (lower 20, upper 28) to GND', key='SW_ZXRST')

# =========================================================================
sheet('ports')
# -- EAR out: GP38 (PIO) -> 1k / 1k divider -> 1 uF -> the jack's tip.  About 1.5 V p-p into the Spectrum's EAR input
# (tools/audit/margins.py); the capacitor keeps the idle level off the machine's input.
resistor('1k', 'EAR_OUT', 'EAR_MID', desc='EAR divider (series)', key='R_EARS')
resistor('1k', 'EAR_MID', 'GND', desc='EAR divider (shunt): about 1.5 V p-p into 2k-10k', key='R_EARG')
capacitor('1uF', 'EAR_MID', 'EAR_TIP', desc='EAR DC block', key='C_EAR')
add('J', '%s:AudioJack3_PJ307C' % LIB, 'EAR', FOOTPRINT('AudioJack3_PJ-307C'),
    {1: 'GND', 2: NO_CONNECT, 3: 'EAR_TIP', 4: NO_CONNECT, 5: NO_CONNECT},
    mpn='PJ-307C', lcsc='C16684', desc='EAR out: 3.5 mm jack to the Spectrum\'s EAR socket (tip assumed on pad 3: README "Open")',
    key='J_EAR')

# -- Kempston joystick: DE9 plug, Atari pinout (1 up, 2 down, 3 left, 4 right, 6 fire, 7 +5V, 8 GND), the
# card's +5V through a 200 mA PTC; each line 1k to the 74LVC165 input (pulled up 10k to +3V3_RP, low = pressed)
add('J', '%s:DE9_Male' % LIB, 'Kempston', FOOTPRINT('DE9_Male_RA_CONNFLY_DS1037'),
    {1: 'JOY_UP', 2: 'JOY_DOWN', 3: 'JOY_LEFT', 4: 'JOY_RIGHT', 5: NO_CONNECT, 6: 'JOY_FIRE', 7: 'JOY_5V', 8: 'GND',
     9: NO_CONNECT,
     10: 'GND', 11: 'GND'},
    mpn='DS1037-09MNAKT74-0CC', lcsc='C75750', desc='Kempston joystick port: DE9 plug, Atari pinout, +5V on pin 7',
    key='J_JOY')
add('F', 'Device:Polyfuse', '0.2A', FOOTPRINT('Fuse_1206_3216Metric'), {1: '+5V', 2: 'JOY_5V'},
    mpn='SMD1206B020TF/24', lcsc='C269111', desc='joystick +5V resettable fuse, 0.2 A hold', key='F_JOY')
for pin, net in JOY_PIN.items():
    resistor('1k', net, JOY_SR[net], desc='joystick input series (ESD / misplug)', key='R_J' + net[4])
add('U', '%s:74LVC165_Fn' % LIB, '74LVC165A', FOOTPRINT('TSSOP-16_4.4x5mm_P0.65mm'),
    {1: 'SR_LOAD', 2: 'SR_CLK', 3: 'SR_UP', 4: 'SR_DOWN', 5: 'SR_LEFT', 6: 'SR_RIGHT', 7: NO_CONNECT, 8: 'GND',
     9: 'SR_DATA', 10: 'SR_DIP_KEMP', 11: 'SR_DIP_OFF', 12: 'SR_DIP_PLUS3', 13: 'SR_NMI', 14: 'SR_FIRE',
     15: 'GND', 16: RP_RAIL},
    mpn='SN74LVC165APWR', lcsc='C41558098', desc='joystick, NMI button and DIP switches into one shift register '
    '(GP39-41, polled every 1 ms)', key='U_SR', datasheet='https://www.ti.com/lit/ds/symlink/sn74lvc165a.pdf')
capacitor('100nF', RP_RAIL, desc='74LVC165 decoupling', key='C_SR')
res_array('4x10k', ['SR_RIGHT', 'SR_LEFT', 'SR_DOWN', 'SR_UP'], RP_RAIL, desc='joystick pull-ups (low = pressed)', key='RN_SR1')
res_array('4x10k', ['SR_FIRE', 'SR_NMI', 'SR_DIP_PLUS3', 'SR_DIP_OFF'], RP_RAIL,
          desc='fire / NMI button / DIP pull-ups',
          key='RN_SR2')
resistor('10k', RP_RAIL, 'SR_DIP_KEMP', desc='Kempston-off DIP pull-up', key='R_KEMPPU')
add('SW', '%s:SW_DIP_x03_Fn' % LIB, 'PLUS3 OFF KEMP', FOOTPRINT('SW_DIP_SPSTx03_SMD_P2.54mm_HX'),
    {1: 'SR_DIP_PLUS3', 2: 'SR_DIP_OFF', 3: 'SR_DIP_KEMP', 4: 'GND', 5: 'GND', 6: 'GND'},
    mpn='2.54-3P TPGT', lcsc='C7421520', desc='ON = closed to GND: force +3 / card off / Kempston off', key='SW_DIP')
SW('NMI', 'SR_NMI', 'NMI button (the 165 reads it; the card pulls /NMI)', key='SW_NMI')

# =========================================================================
sheet('rp-core')
# activity LED on GP47 (zx_card.h ZX_LED_PIN); red, so a 3.3 V pin lights it (~2 mA)
resistor('680R', 'RP_LED', 'RP_LED_A', desc='LED series (~2 mA)', key='R_LED')
add('D', 'Device:LED', 'red', FOOTPRINT('LED_0603_1608Metric'), {1: 'GND', 2: 'RP_LED_A'},
    mpn='KT-0603R', lcsc='C2286', desc='RP activity LED (GP47)', key='D_LED')
test_pad('DBG_TX', 'DBG_TX', desc='test pad: GP44, debug UART TX (3.3 V)', key='TP_DBGTX')
test_pad('DBG_RX', 'DBG_RX', desc='test pad: GP45, debug UART RX (3.3 V)', key='TP_DBGRX')
# 0402 where a pin's neighbors leave no room for an 0603 straight out of it (IOVDD 50 / DVDD 51,
# between GPIO39 and GPIO40: Raspberry Pi's 0402 land, the corner's own 100 nF part), and every cap that sits
# in the corners round the package within 14 mm of its pin (layout_checks 2) clear of the escapes
NARROW = (5, 10, 15, 24, 29, 32, 41, 50, 51, 76)
for pin in RP_IOVDD_PINS:      # one 100 nF per IOVDD pin; the key names the pin it sits on
    capacitor('100nF/0402' if pin in NARROW else '100nF', RP_IO_RAIL, desc='IOVDD decoupling (pin %d)' % pin,
              key='C_IOV%d' % pin)
capacitor('100nF/0402', RP_IO_RAIL, desc='QSPI_IOVDD decoupling', key='C_QSPI')
capacitor('100nF/0402', RP_IO_RAIL, desc='USB_OTP_VDD decoupling', key='C_OTP')
capacitor('100nF', RP_IO_RAIL, desc='ADC_AVDD decoupling', key='C_ADC')
capacitor('10uF', RP_IO_RAIL, desc='RP rail bulk (LDO output, at the RP)', key='C_IOBULK')
capacitor('4.7uF/0402w', RP_CORE_RAIL, desc='VREG_VIN input (C_IN, at the pins)', key='C_VREGIN')
for pin in RP_DVDD_PINS:
    capacitor('100nF/0402' if pin in NARROW else '100nF', 'DVDD', desc='DVDD decoupling (pin %d)' % pin,
              key='C_DV%d' % pin)
capacitor('4.7uF/0402w', 'DVDD', desc='core regulator output (C_OUT)', key='C_DVBULK')
resistor_0402('33R', RP_CORE_RAIL, 'VREG_AVDD', desc='VREG_AVDD filter', key='R_AVDD')
capacitor('4.7uF/0402', 'VREG_AVDD', desc='VREG_AVDD filter', key='C_AVDD')
add('L', 'Device:L', '3.3uH', FOOTPRINT('RPI_L_AOTA-B201610S3R3'), {1: 'DVDD', 2: 'RP_LX'},
    mpn='AOTA-B201610S3R3-101-T', lcsc='C42411119', desc='RP2350 core SMPS inductor (polarity marked)', key='L_RP')
# 12 MHz crystal (minimal design: ABM8-272-T3, 15 pF loads, 1k in XOUT)
add('Y', 'Device:Crystal_GND24', '12MHz', FOOTPRINT('Crystal_SMD_3225-4Pin_3.2x2.5mm'),
    {1: 'XIN', 2: 'GND', 3: 'XOUT_Y', 4: 'GND'}, mpn='ABM8-272-T3', lcsc='C20625731', desc='RP2350 12 MHz crystal',
    key='Y_RP')
capacitor('15pF', 'XIN', desc='crystal load', key='C_XIN')
capacitor('15pF', 'XOUT_Y', desc='crystal load', key='C_XOUT')
resistor_0402('1k', 'XOUT', 'XOUT_Y', desc='crystal drive limit (0402: it sits in XOUT\'s 0.4 mm pin lane)',
              key='R_XOUT')
# RUN / BOOTSEL: the buttons, and the S3 (fnPicoUpdater::forceBootselViaPins(): its pins idle as
# inputs and are driven LOW to assert).  Both chips on 3.3 V rails: a 1k series resistor is the
# whole interface, as on FujiNet-ChannelF Rev0.
resistor('10k', RP_IO_RAIL, 'RUN', desc='RUN pull-up', key='R_RUN')
resistor('1k', 'RUN_CTL', 'RUN', desc='S3 IO4 -> RP RUN (drive low = reset)', key='R_RUNCTL')
resistor('10k', RP_IO_RAIL, 'QSPI_SS', desc='QSPI_SS pull-up', key='R_SS')
resistor('1k', 'QSPI_SS', 'BOOTSEL_BTN', desc='BOOTSEL button series', key='R_BSEL')
SW('BOOTSEL', 'BOOTSEL_BTN', 'RP2354B BOOTSEL (hold while pressing RESET)', key='SW_BOOTSEL')
resistor('1k', 'BOOTSEL_CTL', 'QSPI_SS', desc='S3 IO5 -> RP QSPI_SS (low through reset = BOOTSEL)', key='R_BSELCTL')
# RESET resets both MCUs: the button pulls RP RUN and S3 EN low through a common-cathode pair, so
# neither chip's reset drives the other's.  It does not reset the Spectrum (the ZXRST button does).
SW('RESET', 'RST_BTN', 'card RESET: RP RUN + S3 EN through the BAT54C', key='SW_RESET')
add('D', 'Diode:BAT54C', 'BAT54C', FOOTPRINT('SOT-23'), {1: 'RUN', 2: 'S3_EN', 3: 'RST_BTN'},
    mpn='BAT54C,215', lcsc='C37704', desc='RESET steering, common cathode', key='D_RST')
# RP <-> S3 native USB (RP = CDC device, S3 = host), on the board: 27R series at the RP
resistor_0402('27R', 'USB_DP', 'RP_USB_DP', desc='USB series', key='R_USBP')
resistor_0402('27R', 'USB_DM', 'RP_USB_DM', desc='USB series', key='R_USBM')
# SWD (first flash: the RP's USB only reaches the S3) + a GND pad beside it, RUN and DVDD pads
test_pad('SWCLK', 'SWCLK', key='TP_SWCLK')
test_pad('SWDIO', 'SWDIO', key='TP_SWDIO')
test_pad('GND', 'GND', key='TP_GND')
test_pad('RUN', 'RUN', key='TP_RUN')
test_pad('DVDD', 'DVDD', desc='bring-up pad: RP core rail', key='TP_DVDD')

# =========================================================================
sheet('fujinet')
s3_pins = {}
for fname, pad in S3_PAD.items():
    for pnt in (pad if isinstance(pad, list) else [pad]):
        s3_pins[pnt] = 'GND' if fname == 'GND' else '+3V3' if fname == '3V3' else S3_NET.get(fname, NO_CONNECT)
add('U', '%s:ESP32-S3-WROOM-1_Fn' % LIB, 'ESP32-S3-WROOM-1-N16R8', FOOTPRINT('ESP32-S3-WROOM-1'), s3_pins,
    mpn='ESP32-S3-WROOM-1-N16R8', lcsc='C2913202', desc='FujiNet core (fujiversal-zxspectrum)', key='U_S3')
capacitor('22uF', '+3V3', desc='S3 bulk (WiFi TX bursts)', key='C_S3BULK')
capacitor('100nF', '+3V3', desc='S3 decoupling', key='C_S3')
resistor('10k', '+3V3', 'S3_EN', desc='EN pull-up', key='R_EN')
capacitor('1uF', 'S3_EN', desc='EN power-on delay', key='C_EN')
SW('S3_RST', 'S3_EN', 'ESP32-S3 EN', key='SW_S3EN')
SW('S3_BOOT', 'S3_IO0', 'ESP32-S3 BOOT (IO0)', key='SW_S3BOOT')
add('J', '%s:MicroSD_TF015' % LIB, 'microSD', FOOTPRINT('TF-SMD_TF-015'),
    {1: 'SD_DAT2', 2: 'SD_CS', 3: 'SD_MOSI', 4: '+3V3', 5: 'SD_SCK', 6: 'GND',
     7: 'SD_MISO', 8: 'SD_DAT1', 9: 'SD_CD', 10: 'GND', 11: 'GND', 12: 'GND', 13: 'GND'},
    mpn='TF-015', lcsc='C113206', desc='microSD push-push, SPI mode', key='J_SD')
res_array('4x10k', ['SD_CS', 'SD_MISO', 'SD_DAT1', 'SD_DAT2'], '+3V3', desc='SD pull-ups', key='RN_SD')
# TF-015 card-detect: open with no card, closed to the shell (GND) with a card in
resistor('10k', '+3V3', 'SD_CD', desc='card-detect pull-up (low = card present)', key='R_SDCD')
capacitor('10uF', '+3V3', desc='microSD supply', key='C_SD')
# WS2812B-2020-V6 datasheet: VDD +3.7..+5.3 V (NOT a 3.3 V part), VIH min 2.7 V:
# it runs on +5V and takes the S3's 3.3 V data directly
# WS2812B-2020-V6 (Worldsemi, LCSC C52917434 data sheet): VDD 3.3-5.3 V, VIH 0.55 x VDD = 2.89 V at 5.25 V: the S3's
# guaranteed VOH (0.8 x 3.26 V = 2.61 V) is short of it, so its data goes through a 74AHCT1G32 on +5V (TTL VIH 2.0 V,
# VOH >= 3.8 V; the A15 gate's part, B tied low) -- as FujiNet-ISA Rev0's SK6812 through its AHCT125
add('U', '74xGxx:74AHCT1G32', '74AHCT1G32', FOOTPRINT('SOT-23-5'),
    {1: 'LED_STRIP', 2: 'GND', 3: 'GND', 4: 'LED_DATA5', 5: '+5V'},
    mpn='SN74AHCT1G32DBVR', lcsc='C43450', desc='WS2812 data level shifter (3.3 V in, 5 V out; B tied low)',
    key='U_LEDBUF', datasheet='https://www.ti.com/lit/ds/symlink/sn74ahct1g32.pdf')
capacitor('100nF', '+5V', desc='LED level shifter decoupling', key='C_LEDBUF')
resistor('330R', 'LED_DATA5', 'WS_DIN', desc='WS2812 data series', key='R_WS')
add('D', 'LED:WS2812B-2020', 'WS2812B-2020-V6', FOOTPRINT('LED_WS2812B-2020_PLCC4_2.0x2.0mm'),
    {1: NO_CONNECT, 2: 'GND', 3: 'WS_DIN', 4: '+5V'}, mpn='WS2812B-2020-V6', lcsc='C52917434',
    desc='status LED on +5V (VDD 3.3-5.3 V, VIH 0.55 VDD: its data through the AHCT shifter)', key='D_WS')
capacitor('100nF', '+5V', desc='WS2812 decoupling', key='C_WS')

# =========================================================================
sheet('usb')
add('J', '%s:USB_C_USB2.0_16P_Fn' % LIB, 'USB-C', FOOTPRINT('USB_C_Receptacle_HRO_TYPE-C-31-M-12'),
    {'A1': 'GND', 'A4': 'VBUS', 'A5': 'CC1', 'A6': 'UBRG_DP', 'A7': 'UBRG_DM', 'A8': NO_CONNECT,
     'A9': 'VBUS', 'A12': 'GND', 'B1': 'GND', 'B4': 'VBUS', 'B5': 'CC2', 'B6': 'UBRG_DP',
     'B7': 'UBRG_DM', 'B8': NO_CONNECT, 'B9': 'VBUS', 'B12': 'GND', 'SH': 'GND'},
    mpn='TYPE-C-31-M-12', lcsc='C165948', desc='the card\'s only power + S3 programming / console', key='J_USB')
resistor('5.1k', 'CC1', 'GND', desc='UFP Rd', key='R_CC1')
resistor('5.1k', 'CC2', 'GND', desc='UFP Rd', key='R_CC2')
# USBLC6-2SC6: ~3.5 pF per line (an ESD5Z per line would add up to 80 pF), VBUS clamp on pin 5;
# flow-through: I/O1 (pins 1 / 6, joined inside) carries D-, I/O2 (3 / 4) D+
add('U', 'Power_Protection:USBLC6-2SC6', 'USBLC6-2SC6', FOOTPRINT('SOT-23-6'),
    {1: 'UBRG_DM', 2: 'GND', 3: 'UBRG_DP', 4: 'UBRG_DP', 5: 'VBUS', 6: 'UBRG_DM'},
    mpn='USBLC6-2SC6', lcsc='C7519', desc='USB ESD: D+, D-, VBUS', key='U_ESD')
capacitor('1uF', 'VBUS', desc='VBUS decoupling at the connector', key='C_VBUS')
capacitor('100nF', 'VBUS', desc='VBUS HF decoupling at the connector', key='C_VBUSHF')
uart_ref = {idx2: NO_CONNECT for idx2 in range(1, 30)}
uart_ref.update({3: 'GND', 4: 'UBRG_DP', 5: 'UBRG_DM', 6: '+3V3', 7: '+3V3', 8: 'VBUS_SNS',
                 9: 'CP_RST', 23: 'GND', 24: 'UART_RTS', 25: 'S3_TXD', 26: 'S3_RXD',
                 28: 'UART_DTR', 29: 'GND'})
add('U', 'Interface_USB:CP2102N-Axx-xQFN28', 'CP2102N-A02-GQFN28', FOOTPRINT('QFN-28-1EP_5x5mm_P0.5mm_EP3.35x3.35mm'),
    uart_ref, mpn='CP2102N-A02-GQFN28R', lcsc='C964632', desc='USB-UART for S3 flashing/console (self-powered)',
    key='U_UART')
capacitor('100nF', '+3V3', desc='CP2102N VDD', key='C_UART')
capacitor('4.7uF', '+3V3', desc='CP2102N VDD bulk', key='C_UARTBULK')
# VBUS sense (datasheet: VBUS pin max VDD + 2.5 V on a self-powered design): 22k / 47k = 3.4 V
resistor('22k', 'VBUS', 'VBUS_SNS', desc='VBUS sense divider', key='R_VBSH')
resistor('47k', 'VBUS_SNS', 'GND', desc='VBUS sense divider', key='R_VBSL')
# /RSTb: "In all cases, a 1 kOhm pull-up on the RSTb pin is recommended" (CP2102N datasheet)
resistor('1k', '+3V3', 'CP_RST', desc='/RST pull-up (datasheet: 1k)', key='R_CPRST')
add('U', 'Transistor_BJT:UMH3N', 'UMH3N', FOOTPRINT('SOT-363_SC-70-6'),
    {1: 'UART_RTS', 2: 'UART_DTR', 6: 'S3_EN', 3: 'S3_IO0', 4: 'UART_DTR', 5: 'UART_RTS'},
    mpn='UMH3N', lcsc='C62892', desc='esptool auto-program (DevKitC-1 style)', key='U_AUTOPROG')

# =========================================================================
sheet('power')
# The card runs from USB-C alone: the Spectrum's +5V only feeds a sense divider (the 5V sense, zx-bus).  VBUS -> a 1.1 A resettable fuse -> +5V.
add('F', 'Device:Polyfuse', '1.1A', FOOTPRINT('Fuse_1206_3216Metric'), {1: 'VBUS', 2: '+5V'},
    mpn='SMD1206B110TFT', lcsc='C269119', desc='VBUS resettable fuse, 1.1 A hold / 2.2 A trip', key='F_VBUS')
capacitor('22uF', '+5V', desc='+5V bulk (after the fuse; buck and LDO input)', key='C_5VBULK')
# the S3 side's 3.3 V: TLV62569, 2 A synchronous buck, 2.5-5.5 V in; VOUT = 0.6 V x (1 + 100k / 22k)
# = 3.33 V; datasheet Table 4's standard 2.2 uH / 10-22 uF output
capacitor('10uF', '+5V', desc='buck input (datasheet C1 >= 4.7 uF)', key='C_BIN')
capacitor('100nF', '+5V', desc='buck input HF', key='C_BINHF')
add('U', 'Regulator_Switching:TLV62569DBV', 'TLV62569DBV', FOOTPRINT('SOT-23-5'),
    {1: '+5V', 2: 'GND', 3: 'BUCK_SW', 4: '+5V', 5: 'BUCK_FB'},
    mpn='TLV62569DBVR', lcsc='C141836', desc='3.3V 2A buck (S3, SD, CP2102N)', key='U_BUCK',
    datasheet='https://www.ti.com/lit/ds/symlink/tlv62569.pdf')
add('L', 'Device:L', '2.2uH', FOOTPRINT('L_Sunlord_SWPA4030S'), {1: 'BUCK_SW', 2: '+3V3'},
    mpn='SWPA4030S2R2MT', lcsc='C36409', desc='buck inductor (datasheet: 2.2 uH)', key='L_BUCK')
resistor('100k', '+3V3', 'BUCK_FB', desc='buck feedback (R1)', key='R_FBH')
resistor('22k', 'BUCK_FB', 'GND', desc='buck feedback (R2): 0.6 x (1 + 100/22) = 3.33 V', key='R_FBL')
capacitor('22uF', '+3V3', desc='buck output', key='C_BOUT1')
capacitor('22uF', '+3V3', desc='buck output', key='C_BOUT2')
# RP rail: a fast LDO (AP2112K: ~20 us start-up) off +5V, so the RP and the bus buffers come up
# together and first
add('U', 'Regulator_Linear:AP2112K-3.3', 'AP2112K-3.3', FOOTPRINT('SOT-23-5'),
    {1: '+5V', 2: 'GND', 3: '+5V', 4: NO_CONNECT, 5: RP_RAIL},
    mpn='AP2112K-3.3TRG1', lcsc='C51118', desc='RP2354B + bus buffers 3.3V LDO, 600mA, fast start',
    key='U_LDO')
capacitor('1uF', '+5V', desc='LDO input', key='C_LDOIN')
capacitor('1uF', RP_RAIL, desc='LDO output', key='C_LDOOUT')
test_pad('VBUS', 'VBUS', desc='bring-up pad: USB VBUS', key='TP_VBUS')
test_pad('+5V', '+5V', desc='bring-up pad: +5V (after the fuse)', key='TP_5V')
test_pad(RP_RAIL, '+3V3_RP', desc='bring-up pad: +3V3_RP (RP LDO)', key='TP_3V3')
test_pad('+3V3', '+3V3', desc='bring-up pad: +3V3 (buck: S3 side)', key='TP_3V3S3')


# PWR_FLAGs: nets whose drivers are passive pins (VBUS the connector, +5V the fuse, +3V3 the inductor)
PWR_FLAG_NETS = ['GND', 'VBUS', '+5V', '+3V3', 'DVDD', 'VREG_AVDD', 'ZX_5V']
# nets drawn as power symbols (global, never prefixed); ZX_5V is the Spectrum's own +5V (edge lower 3): the sense
# divider and the through-port's A15 gate only
RAIL_NETS = ['GND', 'VBUS', '+5V', '+3V3', RP_RAIL, 'DVDD', 'ZX_5V']

# ---- reference assignment (stable: declaration order) ---------------------
_count = {}
for pnt in PARTS:
    _count[pnt.prefix] = _count.get(pnt.prefix, 0) + 1
    pnt.ref = '%s%d' % (pnt.prefix, _count[pnt.prefix])

BY_REF = {part.ref: part for part in PARTS}
KEY = {part.key: part.ref for part in PARTS if part.key}
BY_KEY = {part.key: part for part in PARTS if part.key}
assert len(KEY) == len([part for part in PARTS if part.key]), 'duplicate part key'
assert BY_KEY['U_RP'].ref == 'U1', 'the RP must be U1 (finish_route / stitch_gnd)'


def nets():
    out = {}
    for part in PARTS:
        for pad, val in part.pins.items():
            if val:
                out.setdefault(val, []).append((part.ref, pad))
    return out


def sheet_nets():
    """net -> the set of sheets it has pins on (a part drawn on several sheets counts each pin
    on the sheet of its unit)."""
    out = {}
    for part in PARTS:
        for pad, val in part.pins.items():
            if val:
                out.setdefault(val, set()).add(part.pad_sheet(pad))
    return out


if __name__ == '__main__':
    for pnt in PARTS:
        print(pnt.sheet, pnt.ref, pnt.key, pnt.value, pnt.footprint.split(':')[1], pnt.lcsc, 'DNP' if pnt.dnp else '')
    nsegs = nets()
    print(len(PARTS), 'parts', len(nsegs), 'nets')
    for line2, pad_pts in sorted(nsegs.items()):
        if len(pad_pts) < 2:
            print('SINGLE-PIN NET', line2, pad_pts)

