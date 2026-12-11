"""FujiNet-PCjr Rev0 (RP2354B + ESP32-S3-WROOM-1, an IBM PCjr sidecar) -- the single source of truth.

Every part, value, footprint, MPN, LCSC code and pin->net assignment lives here.  gen_sch.py,
gen_pcb.py and export.py import it; the KiCad files are generated output.  check_nets.py does NOT
import it: it reads the netlist and the firmware sources and checks one against the other.

The sidecar plugs into the PCjr's 60-pin I/O channel (the right-hand side connector) through an AMP
532771-2 receptacle, with an AMP 532773-2 shroud on its outer face for the next sidecar (pass-through, as the
PCjr adapter Rev0 and the jr-IDE).  The RP2354B serves the bus in software with the same firmware as FujiNet-ISA
Rev0 (fujinet-firmware's `fujiversal-isa` build, RP board isa_proto_260402): GP33 (CLK) is held low through 1k, so
the firmware reads a stopped clock as a PCjr and drives -CARD SLCTD from GP32 (open drain, the side-set's pindirs).

Firmware contract (pico/fujiversal @ the superproject's pin, boards/isa_proto_260402.pio, ISACard.cpp):
  GP0-19 A0-A19, GP20-27 D0-D7, GP28-31 /MEMR /MEMW /IOR /IOW, GP32 /CARD SLCTD (PCjr mode), GP33 CLK (here
  the 1k strap), GP34 ALE, GP35 RESET, GP37 the PC-mode select (unused here: a pad), GP39 LED, GP40 the
  diagnostic UART's TX, GP41-45 the jumpers (IO0 IO1 ROM0 ROM1 FD4).  A stock PCjr routes D0000-EFFFF to the
  cartridge slots only (PROM ZM56), so the ROM must sit at CC00h (the default) or C800h.
The S3 is the fujiversal-isa pin map + RUN / BOOTSEL on IO4 / IO5 and SD card detect on IO42.

Bus switches, as on FujiNet-ISA Rev0: the RP2350's FT pins take 5.5 V only while IOVDD is up, and the PCjr's bus
is at 5 V while the card's rails ramp; every line reaches the RP through an SN74CB3T3245 (OE* low, VCC = +3V3_RP).

Hooks for later firmware (both ship OPEN): GP36 through a spare channel and JP_RDY to READY; GP38 through a spare
channel to HOOK_IRQ and two solder jumpers to IRQ2 / IRQ7.

Expansion RAM (the memory sheet), independent of the RP: a 512K x 8 SRAM straight on the PCjr side of the channel at
20000h-9FFFFh (128K-640K), as BackBit's IBM-PCjr-512KB sidecar: a 74HCT151 looks A19..A17 up (inputs 1-4 high) and
drives the SRAM's CE*, -MEMR is its OE*, -MEMW its WE*; A0-A18 to its address pins (in the layout's order), so
80000h-9FFFFh takes the cells 00000h-1FFFFh would, which the '151 never selects.  The DIP switch's sixth position (RAM, ON = enabled) is the '151's E*.  Powered from the PCjr's +5V
ahead of the card's fuse (the 0.5 A PTC's 0.7 ohm would sag a 4.5 V-minimum SRAM in a WiFi burst), so it lives only
while the PCjr is on; no READY (zero wait states) and no -CARD SLCTD (README).

PCjr I/O channel (IBM PCjr Technical Reference p.2-22; jr-IDE and BackBit agree; tools/audit/edge_pinout.py):
  A1 D0, A2 +12V, A3 D3, A4 D5, A5 D6, A6 +5V, A7 A1, A8 A3, A9 A4, A10 GND, A11 A7, A12 A9, A13 A10, A14 DRQ0,
  A15 A13, A16 A14, A17 A16, A18 GND, A19 A18, A20 -IOR, A21 -IOW, A22 GND, A23 HLDA, A24 CLK, A25 RESET, A26 +5V,
  A27 -HRQ, A28 IRQ1, A29 IRQ2, A30 reserved;
  B1 D1, B2 D2, B3 D4, B4 GND, B5 D7, B6 A0, B7 A2, B8 GND, B9 A5, B10 A6, B11 A8, B12 -DACK0, B13 A11, B14 A12,
  B15 GND, B16 A15, B17 GND, B18 A17, B19 A19, B20 GND, B21 -MEMR, B22 -MEMW, B23 ALE, B24 GND, B25 IO/-M,
  B26 READY, B27 -CARD SLCTD, B28 GND, B29 IRQ7, B30 AUDIO IN.

Power: USB-C first (the PCjr gives all its sidecars ~400 mA), else the PCjr's +5V (A6, A26), each fused, through
the TPS2116 mux (priority mode, VIN1 = USB).

Circuit provenance: FujiNet-ISA Rev0 (itself FujiNet-C1P Rev0's core); the connector, its placement and the mux
priority are the PCjr adapter Rev0's (fujiversal-pcb-prototype).
"""

LIB = 'FujiNet-PCjr'
PROJECT = 'FujiNet-PCjr-Rev0'
NC = None  # explicit no-connect

SHEETS = [  # (file stem, title, page) -- in signal-flow order, the bus side first
    ('pcjr-bus', 'PCjr I/O channel: pass-through, bus switches, hooks', 2),
    ('memory', 'Expansion RAM: 512K at 20000h-9FFFFh', 3),
    ('rp-core', 'RP2354B: GPIO, core, RUN, SWD', 4),
    ('fujinet', 'FujiNet (ESP32-S3), microSD', 5),
    ('usb', 'USB-C + CP2102N', 6),
    ('power', 'Power: USB / PCjr mux, S3 buck, RP LDO', 7),
]
SHEET_ORDER = [s[0] for s in SHEETS]

# ---- RP2354B (QFN-80) GPIO -> package pin ---------------------------------
# Read from KiCad's MCU_RaspberryPi:RP2354B symbol; gen_sch.py re-checks every entry against the symbol.
RP_GPIO_PIN = {0: 77, 1: 78, 2: 79, 3: 80, 4: 1, 5: 2, 6: 3, 7: 4, 8: 6, 9: 7, 10: 8, 11: 9,
               12: 11, 13: 12, 14: 13, 15: 14, 16: 16, 17: 17, 18: 18, 19: 19, 20: 20, 21: 21,
               22: 22, 23: 23, 24: 25, 25: 26, 26: 27, 27: 28, 28: 36, 29: 37, 30: 38, 31: 39,
               32: 40, 33: 42, 34: 43, 35: 44, 36: 45, 37: 46, 38: 47, 39: 48, 40: 49, 41: 52,
               42: 53, 43: 54, 44: 55, 45: 56, 46: 57, 47: 58}
RP_IOVDD_PINS = [5, 15, 24, 29, 41, 50, 60, 76]
RP_DVDD_PINS = [10, 32, 51]
RP_RAIL = '+3V3_RP'   # IOVDD x8, QSPI_IOVDD, USB_OTP_VDD, ADC_AVDD, VREG_VIN, the bus switches' VCC
RP_IO_RAIL = RP_CORE_RAIL = RP_RAIL
S3_RAIL = '+3V3'      # the TLV62569 buck: ESP32-S3, CP2102N, microSD
EDGE_5V = 'PCJR_5V'   # the PCjr's +5V (A6, A26), before its fuse
RAM_RAIL = EDGE_5V      # the expansion RAM's supply: the PCjr's +5V ahead of the card's fuse

# ---- the PCjr I/O channel -----------------------------------------------------------------------------
# pad -> net (NC = not connected on this card).  Pads are named A1-A30 / B1-B30 (footprint and symbol).
PCJR_A = ['D0', '+12V', 'D3', 'D5', 'D6', '+5V', 'A1', 'A3', 'A4', 'GND', 'A7', 'A9', 'A10', 'DRQ0', 'A13',
          'A14', 'A16', 'GND', 'A18', '-IOR', '-IOW', 'GND', 'HLDA', 'CLK', 'RESET', '+5V', '-HRQ',
          'IRQ1', 'IRQ2', 'RESERVED']
PCJR_B = ['D1', 'D2', 'D4', 'GND', 'D7', 'A0', 'A2', 'GND', 'A5', 'A6', 'A8', '-DACK0', 'A11', 'A12', 'GND',
          'A15', 'GND', 'A17', 'A19', 'GND', '-MEMR', '-MEMW', 'ALE', 'GND', 'IO/-M', 'READY',
          '-CARD SLCTD', 'GND', 'IRQ7', 'AUDIO IN']
SLOT_SIGNAL = {'%s%d' % (row, n + 1): sig for row, sigs in (('A', PCJR_A), ('B', PCJR_B)) for n, sig in enumerate(sigs)}
ISA_SIGNAL = SLOT_SIGNAL      # (the ISA card's name for the table; the tools share it)
assert len(SLOT_SIGNAL) == 60
_NET = {'GND': 'GND', '+5V': EDGE_5V, '-MEMR': 'JR_MEMR_N', '-MEMW': 'JR_MEMW_N', '-IOR': 'JR_IOR_N',
        '-IOW': 'JR_IOW_N', 'ALE': 'JR_ALE', 'RESET': 'JR_RESET', '-CARD SLCTD': 'JR_SLCTD_N', 'READY': 'JR_READY',
        'IRQ2': 'JR_IRQ2', 'IRQ7': 'JR_IRQ7'}
_NET.update({'D%d' % k: 'JR_D%d' % k for k in range(8)})
_NET.update({'A%d' % k: 'JR_A%d' % k for k in range(20)})
EDGE_NET = {pad: _NET[sig] for pad, sig in SLOT_SIGNAL.items() if sig in _NET}
EDGE = {p: (EDGE_NET.get(p, NC), SLOT_SIGNAL[p]) for p in SLOT_SIGNAL}
EDGE_PIN = {n: p for p, n in EDGE_NET.items() if n not in ('GND', EDGE_5V)}
IRQS = [2, 7]
IRQ_NET = 'JR_IRQ%d'
RDY_NET = 'JR_READY'


def edge_order(pad):
    """A pad's position along the connector, from pin 1 (the left end, seen from the card's outer face)."""
    return int(pad[1:])


# ---- the bus switches: five SN74CB3T3245, A = the slot side, B = the RP side -----------------------
# '3245 channel k (0-7): A pin 2 + k, B pin 18 - k; pin 1 NC, 10 GND, 19 OE*, 20 VCC.
CH3245 = [(2 + k, 18 - k) for k in range(8)]
rp_of = lambda n: 'RP_' + n[3:]               # JR_A0 -> RP_A0 (the RP's side of a switched line)
# (switch key, [(slot-side net, RP-side net)] in channel order: channel 0 is the switch's west end on the board,
# and the channels follow the RP's pins round its south-east corner (A0-A19, D0-D7, the strobes, -CARD SLCTD, then the
# north side's ALE, RESET, READY, IRQ), so no RP-side line crosses another on the way to its switch; the D lines
# cross the A lines on the slot side instead, on B.Cu under the switches.  The control switch's spare channel sits
# between READY and IRQ: the select line's test pad meets the switch there
SWITCHES = [
    ('U_SWL', [('JR_A%d' % i, 'RP_A%d' % i) for i in range(8)]),
    ('U_SWM', [('JR_A%d' % i, 'RP_A%d' % i) for i in range(8, 16)]),
    ('U_SWH', [('JR_A%d' % i, 'RP_A%d' % i) for i in range(16, 20)] +
              [('JR_D%d' % i, 'RP_D%d' % i) for i in range(4)]),
    ('U_SWD', [('JR_D%d' % i, 'RP_D%d' % i) for i in range(4, 8)] +
              [('JR_MEMR_N', 'RP_MEMR_N'), ('JR_MEMW_N', 'RP_MEMW_N'), ('JR_IOR_N', 'RP_IOR_N'),
               ('JR_IOW_N', 'RP_IOW_N')]),
    ('U_SWC', [('JR_SLCTD_N', 'RP_SLCTD'), ('JR_ALE', 'RP_ALE'), ('JR_RESET', 'RP_RESET'), ('HOOK_RDY', 'RP_RDY'),
               (NC, NC), ('HOOK_IRQ', 'RP_IRQ'), (NC, NC), (NC, NC)]),
]
SW_OF = {a: key for key, chans in SWITCHES for a, b in chans if a}
STROBES = ['RP_MEMR_N', 'RP_MEMW_N', 'RP_IOR_N', 'RP_IOW_N']

# GPIO map (isa_proto_260402.pio): (RP-side net, GPIO)
RP_LINES = ([('RP_A%d' % i, i) for i in range(20)] + [('RP_D%d' % i, 20 + i) for i in range(8)] +
            [('RP_MEMR_N', 28), ('RP_MEMW_N', 29), ('RP_IOR_N', 30), ('RP_IOW_N', 31), ('RP_SLCTD', 32),
             ('RP_CLK', 33), ('RP_ALE', 34), ('RP_RESET', 35), ('RP_RDY', 36), ('RP_SEL', 37), ('RP_IRQ', 38),
             ('RP_LED', 39), ('DBG_TX', 40), ('JMP_IO0', 41), ('JMP_IO1', 42), ('JMP_ROM0', 43),
             ('JMP_ROM1', 44), ('JMP_FD4', 45), ('RP_GP46', 46), ('RP_GP47', 47)])
RP_GPIO_NET = {g: NC for g in RP_GPIO_PIN}
RP_GPIO_NET.update({g: n for n, g in RP_LINES})
assert len(RP_GPIO_NET) == 48 and set(RP_GPIO_NET) == set(RP_GPIO_PIN)
GPIO_OF = {n: g for n, g in RP_LINES}
JUMPERS = ['JMP_IO0', 'JMP_IO1', 'JMP_ROM0', 'JMP_ROM1', 'JMP_FD4']
# the RP's GPIOs in six symbol units on rp-core, one per switch (in its channel order), then the rest
RP_UNIT_GPIOS = {u + 1: [GPIO_OF[b] for a, b in chans if b] for u, (key, chans) in enumerate(SWITCHES)}
RP_UNIT_GPIOS[6] = [g for g in sorted(RP_GPIO_PIN) if not any(g in v for v in RP_UNIT_GPIOS.values())]
RP_CORE_UNIT = 7
RP_REST_UNIT = 6

# ESP32-S3-WROOM-1 / -1U module pad -> function (the two share pads; per the KiCad symbol)
S3_PAD = {'GND': [1, 40, 41], '3V3': 2, 'EN': 3, 'IO4': 4, 'IO5': 5, 'IO6': 6,
          'IO7': 7, 'IO15': 8, 'IO16': 9, 'IO17': 10, 'IO18': 11, 'IO8': 12,
          'IO19': 13, 'IO20': 14, 'IO3': 15, 'IO46': 16, 'IO9': 17, 'IO10': 18,
          'IO11': 19, 'IO12': 20, 'IO13': 21, 'IO14': 22, 'IO21': 23,
          'IO47': 24, 'IO48': 25, 'IO45': 26, 'IO0': 27, 'IO35': 28,
          'IO36': 29, 'IO37': 30, 'IO38': 31, 'IO39': 32, 'IO40': 33,
          'IO41': 34, 'IO42': 35, 'RXD0': 36, 'TXD0': 37, 'IO2': 38, 'IO1': 39}
# include/pinmap/fujiversal-isa.h, the same firmware as FujiNet-ISA Rev0 (SD 38-41, UART0 43/44, LED 48; the RP link is the S3's own USB, IO19 /
# IO20) + the fujiversal RUN / BOOTSEL forcing pins (IO4 / IO5) and SD card detect on IO42
S3_NET = {'EN': 'S3_EN', 'IO0': 'S3_IO0', 'IO4': 'RUN_CTL', 'IO5': 'BOOTSEL_CTL',
          'IO19': 'USB_DM', 'IO20': 'USB_DP', 'IO38': 'SD_MOSI', 'IO39': 'SD_SCK',
          'IO40': 'SD_MISO', 'IO41': 'SD_CS', 'IO42': 'SD_CD', 'IO48': 'LED_STRIP',
          'RXD0': 'S3_RXD', 'TXD0': 'S3_TXD'}

# ---- common parts: footprint, (MPN, LCSC) ----------------------------------
FP = lambda n: '%s:%s' % (LIB, n)
R0603 = FP('R_0603_1608Metric')
R0402 = FP('RPI_R0402')
C0603 = FP('C_0603_1608Metric')
C0805 = FP('C_0805_2012Metric')
EDGE_FP = 'PCjr_IO_Channel_2x30_P2.54mm_PassThrough'
RES = {'27R': ('0603WAF270JT5E', 'C25190'), '330R': ('0603WAF3300T5E', 'C23138'),
       '680R': ('0603WAF6800T5E', 'C23228'), '1k': ('0603WAF1001T5E', 'C21190'),
       '5.1k': ('0603WAF5101T5E', 'C23186'), '10k': ('0603WAF1002T5E', 'C25804'),
       '22k': ('0603WAF2202T5E', 'C31850'), '33k': ('0603WAF3302T5E', 'C4216'),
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
       '100nF/0402': (FP('RPI_C0402'), 'CL05B104KO5NNNC', 'C1525'),
       '4.7uF/0402': (FP('RPI_C0402'), 'CL05A475MP5NRNC', 'C23733'),
       '4.7uF/0402w': (FP('RPI_C0402_wide'), 'CL05A475MP5NRNC', 'C23733')}
RPACK = {'4x10k': ('4D03WGJ0103T5E', 'C29718'), '4x100k': ('4D03WGJ0104T5E', 'C1996')}

# MPN -> manufacturer (names from LCSC's / JLCPCB's pages)
MFR = {'RP2354B': 'Raspberry Pi', 'CC0603KRX7R9BB104': 'YAGEO', 'CL10A106KP8NNNC': 'Samsung Electro-Mechanics',
       'CL10A475KO8NNNC': 'Samsung Electro-Mechanics', 'CL10C150JB8NNNC': 'Samsung Electro-Mechanics',
       'CL10A105KB8NNNC': 'Samsung Electro-Mechanics', 'CL21A226MAQNNNE': 'Samsung Electro-Mechanics',
       'CL05B104KO5NNNC': 'Samsung Electro-Mechanics', 'CL05A475MP5NRNC': 'Samsung Electro-Mechanics',
       'AOTA-B201610S3R3-101-T': 'Abracon', 'ABM8-272-T3': 'Abracon', 'TS-1187A-B-A-B': 'XKB Connection',
       'KT-0603R': 'Hubei KENTO Elec', 'TYPE-C-31-M-12': 'Korean Hroparts Elec',
       'AP2112K-3.3TRG1': 'Diodes Incorporated', 'TLV62569DBVR': 'Texas Instruments',
       'ESP32-S3-WROOM-1-N16R8': 'Espressif', '532771-2': 'TE Connectivity', '532773-2': 'TE Connectivity', 'TF-015': 'SOFNG', 'SK6812SIDE-A-RVS': 'OPSCO Optoelectronics',
       '4D03WGJ0103T5E': 'UNI-ROYAL', '4D03WGJ0104T5E': 'UNI-ROYAL',
       'CP2102N-A02-GQFN28R': 'Silicon Labs', 'UMH3N': 'Jiangsu Changjing (JSCJ)',
       'USBLC6-2SC6': 'STMicroelectronics', 'BAT54C,215': 'Nexperia', 'SWPA4030S2R2MT': 'Sunlord',
       'SN74CB3T3245PWR': 'Texas Instruments', 'TPS2116DRLR': 'Texas Instruments',
       'SMD1206B110TFT': 'Brightking', 'SMD1206B050TF': 'Brightking', '2.54-6P TPGT': 'SHOU HAN', 'SN74AHCT1G125DBVR': 'Texas Instruments',
       'CY62148ELL-45ZSXI': 'Infineon (Cypress)', '74HCT151D,653': 'Nexperia'}
for _v in list(RES.values()) + list(RES0402.values()):
    MFR.setdefault(_v[0], 'UNI-ROYAL')

TI_3245 = 'https://www.ti.com/lit/ds/symlink/sn74cb3t3245.pdf'


class Part:
    def __init__(self, prefix, lib_id, value, footprint, pins, sheet,
                 mpn='', lcsc='', desc='', bom=True, dnp=False, key=None, ds=''):
        self.prefix, self.lib_id, self.value, self.footprint = prefix, lib_id, value, footprint
        self.pins = {str(k): v for k, v in pins.items()}  # pad number -> net (None = NC)
        self.sheet, self.mpn, self.lcsc, self.desc, self.bom, self.dnp = sheet, mpn, lcsc, desc, bom, dnp
        self.mfr = MFR.get(mpn, '')
        self.nc_pads = ()   # footprint pads the symbol has no pin for (NC on the part)
        self.ds = ds        # datasheet URL when the stock symbol's is another part's
        self.key = key      # stable name the layout scripts use (references follow declaration order)
        self.unit_sheets = {}   # unit -> sheet, for a part drawn on several sheets
        self.pin_unit = {}      # pad -> unit (only with unit_sheets)
        self.ref = None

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


def add(*args, **kw):
    part = Part(*args, sheet=_sheet, **kw)
    PARTS.append(part)
    return part


def R(value, net_a, net_b, desc='', **kw):
    mpn, lcsc = RES[value]
    return add('R', 'Device:R', value, R0603, {1: net_a, 2: net_b}, mpn=mpn, lcsc=lcsc, desc=desc, **kw)


def R4(value, net_a, net_b, desc='', **kw):
    mpn, lcsc = RES0402[value]
    return add('R', 'Device:R', value, R0402, {1: net_a, 2: net_b}, mpn=mpn, lcsc=lcsc, desc=desc, **kw)


def C(value, net_a, net_b='GND', desc='', **kw):
    fpn, mpn, lcsc = CAP[value]
    return add('C', 'Device:C', value.split('/')[0], fpn, {1: net_a, 2: net_b}, mpn=mpn, lcsc=lcsc, desc=desc, **kw)


def RN(value, nets, common, desc='', **kw):
    """4-resistor array, one symbol unit per resistor (R_Pack04_Split: unit k = pins k and 9-k), each
    drawn on its line: nets[0..3] on pins 1-4, common on 5-8 (a None line leaves that resistor's
    pin 1-4 end open; its other end still sits on the common net)."""
    mpn, lcsc = RPACK[value]
    pins = {idx + 1: net for idx, net in enumerate(nets)}
    pins.update({8 - idx: common for idx in range(4)})
    return add('RN', 'Device:R_Pack04_Split', value, FP('R_Array_Convex_4x0603'), pins, mpn=mpn, lcsc=lcsc,
               desc=desc, **kw)


def SW(value, net, desc, **kw):
    # XKB TS-1187A-B-A-B (JLCPCB basic C318884), as FujiNet-C1P / StudioII / 5200 / O2 Rev0
    return add('SW', 'Switch:SW_Push', value, FP('SW_SPST_TS-1187A'), {1: net, 2: 'GND'},
               mpn='TS-1187A-B-A-B', lcsc='C318884', desc=desc, **kw)


def TP(net, label, desc='test pad', **kw):
    return add('TP', 'Connector:TestPoint', label, FP('TestPoint_Pad_D1.5mm'), {1: net},
               desc=desc, bom=False, **kw)


def JP(net_a, net_b, label, desc, **kw):
    """A solder jumper that ships open (no part: two pads on the copper)."""
    return add('JP', 'Jumper:SolderJumper_2_Open', label, FP('SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm'),
               {1: net_a, 2: net_b}, desc=desc, bom=False, **kw)


# =========================================================================
sheet('rp-core')
# -- the RP2354B, all seven units on rp-core.  Declared first: the routers find it as U1.  Every RP
# supply pin and every bus switch on +3V3_RP.
rp = {30: 'XIN', 31: 'XOUT', 33: NC, 34: NC, 35: 'RUN',                     # SWD open: README "The RP's SWD"
      59: RP_IO_RAIL,                                                        # ADC_AVDD
      61: 'VREG_AVDD', 62: 'GND', 63: 'RP_LX', 64: RP_CORE_RAIL, 65: 'DVDD',   # VREG: AVDD PGND LX VIN FB
      66: 'RP_USB_DM', 67: 'RP_USB_DP', 68: RP_IO_RAIL, 69: RP_IO_RAIL,        # USB, USB_OTP_VDD, QSPI_IOVDD
      70: NC, 71: NC, 72: NC, 73: NC, 74: NC,                                 # QSPI (flash in package)
      75: 'QSPI_SS', 81: 'GND'}
rp.update({pin: RP_IO_RAIL for pin in RP_IOVDD_PINS})
rp.update({pin: 'DVDD' for pin in RP_DVDD_PINS})
for gpio, pin in RP_GPIO_PIN.items():
    rp[pin] = RP_GPIO_NET[gpio]
U_RP = add('U', '%s:RP2354B_Split' % LIB, 'RP2354B', FP('QFN-80-1EP_10x10mm_P0.4mm_EP3.4x3.4mm'), rp,
           mpn='RP2354B', lcsc='C39843328', desc='RP2350B + 2MB flash in package; serves the ISA bus',
           key='U_RP', ds='https://datasheets.raspberrypi.com/rp2350/rp2350-datasheet.pdf')

sheet('pcjr-bus')
# -- the PCjr I/O channel: AMP 532771-2 receptacle on B.Cu (toward the PCjr) pressed through the board into an AMP
# 532773-2 shroud on F.Cu (toward the next sidecar): one footprint, every pin passes through
PCJR_DS = 'https://www.minuszerodegrees.net/manuals/IBM/IBM_PCjr_Technical_Reference.pdf'
add('J', '%s:PCjr_IO_Channel' % LIB, 'PCjr I/O channel', FP(EDGE_FP), {p: n for p, (n, _) in EDGE.items()},
    mpn='532771-2', desc='PCjr I/O channel, 2 x 30 at 2.54 mm: AMP 532771-2 receptacle (B side, to the PCjr) + '
    'AMP 532773-2 shroud (F side, the next sidecar), pressed through; hand-fitted', bom=False, key='J_ISA',
    ds=PCJR_DS)
# JLCPCB fits the pair as consigned parts (bought from Connector People, shipped to JLCPCB's warehouse): one
# JLC BOM / CPL row per part, both on J1's pins, matched by MPN (no LCSC code). PCBWay leaves J1 to the customer.
CONSIGNED = [   # (suffix to J1's reference, MPN, side, what it is)
    ('A', '532771-2', 'Bottom', 'receptacle, toward the PCjr'),
    ('B', '532773-2', 'Top', 'pin shroud, toward the next sidecar'),
]

# -- the five bus switches: A = the PCjr, B = the RP; OE* low (always on), VCC = +3V3_RP
for key, chans in SWITCHES:
    pins = {1: NC, 10: 'GND', 19: 'GND', 20: RP_RAIL}
    for (pin_a, pin_b), (net_a, net_b) in zip(CH3245, chans):
        pins[pin_a], pins[pin_b] = net_a, net_b
    add('U', '%s:SN74CB3T3245' % LIB, 'SN74CB3T3245', FP('TSSOP-20_4.4x6.5mm_P0.65mm'), pins,
        mpn='SN74CB3T3245PWR', lcsc='C15298',
        desc='8-bit FET bus switch, 5 V-tolerant, output clamped to VCC, Ioff: %s' %
             ', '.join(net_b[3:] for net_a, net_b in chans if net_b), key=key, ds=TI_3245)
    C('100nF', RP_RAIL, desc='%s decoupling' % key, key='C_' + key[2:])
C('10uF', RP_RAIL, desc='bus-switch bulk (+3V3_RP)', key='C_SWBULK')
# the strobes defined with the sidecar off the PCjr (on USB power): 100k up on the RP side
RN('4x100k', STROBES, RP_RAIL, desc='strobe pull-ups (card out of a slot)', key='RN_STB')

# -- the hooks, every jumper open as shipped: READY (wait states) and one IRQ
JP('HOOK_RDY', RDY_NET, 'RDY', 'READY hook (GP36, open as shipped)', key='JP_RDY')
for irq in IRQS:
    JP('HOOK_IRQ', IRQ_NET % irq, 'IRQ%d' % irq, 'IRQ hook (GP38) to IRQ%d, open as shipped' % irq,
       key='JP_IRQ%d' % irq)

# -- no logic-analyser header on the sidecar: every bus line is on the pass-through shroud for the next sidecar,
# where a logic analyser clips on (FujiNet-ISA Rev0 carries one beside its RP)
LA_NETS = []

# =========================================================================
sheet('rp-core')
# -- the J3 jumpers as the first five positions of a 6-way DIP switch: ON = fitted (to GND); 10k pull-ups beside the
# RP's own.  The sixth (RAM) enables the expansion RAM: its pull-up is on the memory sheet, on the RAM's rail
add('SW', 'Switch:SW_DIP_x06', 'IO0 IO1 ROM0 ROM1 FD4 RAM', FP('SW_DIP_SPSTx06_SMD_P2.54mm_HX'),
    {1: 'JMP_IO0', 2: 'JMP_IO1', 3: 'JMP_ROM0', 4: 'JMP_ROM1', 5: 'JMP_FD4', 6: 'RAM_EN_N',
     7: 'GND', 8: 'GND', 9: 'GND', 10: 'GND', 11: 'GND', 12: 'GND'},
    mpn='2.54-6P TPGT', lcsc='C6331172',
    desc='I/O base, ROM segment, FD4, expansion RAM (ON = fitted; all OFF = 2C0h, CC00h, no RAM)', key='SW_DIP')
RN('4x10k', JUMPERS[:4], RP_RAIL, desc='DIP pull-ups', key='RN_DIP')
R('10k', RP_RAIL, 'JMP_FD4', desc='DIP pull-up (FD4)', key='R_DIP5')

# LED on GP39 (the Core2350B's LED in the firmware; lit if a PIO cannot be claimed); red, ~2 mA
R('680R', 'RP_LED', 'RP_LED_A', desc='LED series (~2 mA)', key='R_LED')
add('D', 'Device:LED', 'red', FP('LED_0603_1608Metric'), {1: 'GND', 2: 'RP_LED_A'},
    mpn='KT-0603R', lcsc='C2286', desc='RP LED (GP39)', key='D_LED')
TP('DBG_TX', 'DBG_TX', desc='test pad: GP40, diagnostic UART TX (3.3 V, 9600)', key='TP_DBGTX')
# GP33 (CLK on an ISA slot) held low: the firmware reads a stopped clock as a PCjr (ISACard::clockStopped())
R('1k', 'RP_CLK', 'GND', desc='GP33 held low: the firmware sees a stopped CLK = PCjr mode', key='R_CLK')
TP('RP_SEL', 'SEL', desc='test pad: GP37, the PC-mode select side-set (idle on a PCjr)', key='TP_SEL')
TP('RP_GP46', 'GP46', desc='test pad: GP46 (spare)', key='TP_GP46')
TP('RP_GP47', 'GP47', desc='test pad: GP47 (spare)', key='TP_GP47')
# 0402 where a pin's neighbours leave no room for an 0603 straight out of it (IOVDD 50 / DVDD 51)
NARROW = (50, 51)
for pin in RP_IOVDD_PINS:      # one 100 nF per IOVDD pin; the key names the pin it sits on
    C('100nF/0402' if pin in NARROW else '100nF', RP_IO_RAIL, desc='IOVDD decoupling (pin %d)' % pin,
      key='C_IOV%d' % pin)
C('100nF', RP_IO_RAIL, desc='QSPI_IOVDD decoupling', key='C_QSPI')
C('100nF/0402', RP_IO_RAIL, desc='USB_OTP_VDD decoupling', key='C_OTP')
C('100nF', RP_IO_RAIL, desc='ADC_AVDD decoupling', key='C_ADC')
C('10uF', RP_IO_RAIL, desc='RP rail bulk (LDO output, at the RP)', key='C_IOBULK')
C('4.7uF/0402w', RP_CORE_RAIL, desc='VREG_VIN input (C_IN, at the pins)', key='C_VREGIN')
for pin in RP_DVDD_PINS:
    C('100nF/0402' if pin in NARROW else '100nF', 'DVDD', desc='DVDD decoupling (pin %d)' % pin, key='C_DV%d' % pin)
C('4.7uF/0402w', 'DVDD', desc='core regulator output (C_OUT)', key='C_DVBULK')
R4('33R', RP_CORE_RAIL, 'VREG_AVDD', desc='VREG_AVDD filter', key='R_AVDD')
C('4.7uF/0402', 'VREG_AVDD', desc='VREG_AVDD filter', key='C_AVDD')
add('L', 'Device:L', '3.3uH', FP('RPI_L_AOTA-B201610S3R3'), {1: 'DVDD', 2: 'RP_LX'},
    mpn='AOTA-B201610S3R3-101-T', lcsc='C42411119', desc='RP2350 core SMPS inductor (polarity marked)', key='L_RP')
# 12 MHz crystal (minimal design: ABM8-272-T3, 15 pF loads, 1k in XOUT)
add('Y', 'Device:Crystal_GND24', '12MHz', FP('Crystal_SMD_3225-4Pin_3.2x2.5mm'),
    {1: 'XIN', 2: 'GND', 3: 'XOUT_Y', 4: 'GND'}, mpn='ABM8-272-T3', lcsc='C20625731', desc='RP2350 12 MHz crystal',
    key='Y_RP')
C('15pF', 'XIN', desc='crystal load', key='C_XIN')
C('15pF', 'XOUT_Y', desc='crystal load', key='C_XOUT')
R4('1k', 'XOUT', 'XOUT_Y', desc='crystal drive limit (0402: it sits in XOUT\'s 0.4 mm pin lane)', key='R_XOUT')
# RUN / BOOTSEL: the buttons, and the S3 (fnPicoUpdater::forceBootselViaPins(): its pins idle as
# inputs and are driven LOW to assert).  Both chips on 3.3 V rails: a 1k series resistor is the whole
# interface, as on FujiNet-C1P / ChannelF Rev0.
R('10k', RP_IO_RAIL, 'RUN', desc='RUN pull-up', key='R_RUN')
R('1k', 'RUN_CTL', 'RUN', desc='S3 IO4 -> RP RUN (drive low = reset)', key='R_RUNCTL')
R('10k', RP_IO_RAIL, 'QSPI_SS', desc='QSPI_SS pull-up', key='R_SS')
R('1k', 'QSPI_SS', 'BOOTSEL_BTN', desc='BOOTSEL button series', key='R_BSEL')
SW('BOOTSEL', 'BOOTSEL_BTN', 'RP2354B BOOTSEL (hold while pressing RESET)', key='SW_BOOTSEL')
R('1k', 'BOOTSEL_CTL', 'QSPI_SS', desc='S3 IO5 -> RP QSPI_SS (low through reset = BOOTSEL)', key='R_BSELCTL')
# RESET resets both MCUs (not the PC): the button pulls RP RUN and S3 EN low through a common-cathode pair
SW('RESET', 'RST_BTN', 'card RESET: RP RUN + S3 EN through the BAT54C', key='SW_RESET')
add('D', 'Diode:BAT54C', 'BAT54C', FP('SOT-23'), {1: 'RUN', 2: 'S3_EN', 3: 'RST_BTN'},
    mpn='BAT54C,215', lcsc='C37704', desc='RESET steering, common cathode', key='D_RST')
# RP <-> S3 native USB (RP = CDC device, S3 = host), on the board: 27R series at the RP
R4('27R', 'USB_DP', 'RP_USB_DP', desc='USB series', key='R_USBP')
R4('27R', 'USB_DM', 'RP_USB_DM', desc='USB series', key='R_USBM')
# no SWD pads on the PCjr (the S3 flashes the RP over USB: PICOBOOT, RUN_CTL / BOOTSEL_CTL); RUN, DVDD and a GND pad
TP('GND', 'GND', key='TP_GND')
TP('RUN', 'RUN', key='TP_RUN')
TP('DVDD', 'DVDD', desc='bring-up pad: RP core rail', key='TP_DVDD')

# =========================================================================
sheet('fujinet')
s3 = {}
for fn, pad in S3_PAD.items():
    for num in (pad if isinstance(pad, list) else [pad]):
        s3[num] = 'GND' if fn == 'GND' else '+3V3' if fn == '3V3' else S3_NET.get(fn, NC)
add('U', '%s:ESP32-S3-WROOM-1_Fn' % LIB, 'ESP32-S3-WROOM-1-N16R8', FP('ESP32-S3-WROOM-1'), s3,
    mpn='ESP32-S3-WROOM-1-N16R8', lcsc='C2913202', desc='FujiNet core (fujiversal-isa); PCB antenna at the top edge',
    key='U_S3')
C('22uF', '+3V3', desc='S3 bulk (WiFi TX bursts)', key='C_S3BULK')
C('100nF', '+3V3', desc='S3 decoupling', key='C_S3')
R('10k', '+3V3', 'S3_EN', desc='EN pull-up', key='R_EN')
C('1uF', 'S3_EN', desc='EN power-on delay', key='C_EN')
SW('S3_RST', 'S3_EN', 'ESP32-S3 EN', key='SW_S3EN')
SW('S3_BOOT', 'S3_IO0', 'ESP32-S3 BOOT (IO0)', key='SW_S3BOOT')
add('J', '%s:MicroSD_TF015' % LIB, 'microSD', FP('TF-SMD_TF-015'),
    {1: 'SD_DAT2', 2: 'SD_CS', 3: 'SD_MOSI', 4: '+3V3', 5: 'SD_SCK', 6: 'GND',
     7: 'SD_MISO', 8: 'SD_DAT1', 9: 'SD_CD', 10: 'GND', 11: 'GND', 12: 'GND', 13: 'GND'},
    mpn='TF-015', lcsc='C113206', desc='microSD push-push, SPI mode, mouth at the east edge', key='J_SD')
RN('4x10k', ['SD_CS', 'SD_MISO', 'SD_DAT1', 'SD_DAT2'], '+3V3', desc='SD pull-ups', key='RN_SD')
# TF-015 card-detect: open with no card, closed to the shell (GND) with a card in
R('10k', '+3V3', 'SD_CD', desc='card-detect pull-up (low = card present)', key='R_SDCD')
C('10uF', '+3V3', desc='microSD supply', key='C_SD')
# SK6812SIDE-A-RVS datasheet: VDD +3.7..+5.5 V, VIH 2.6 V at VDD 5 V -- over the S3's rated VOH (0.8 x VDD =
# 2.4 V at 3.0 V): a 74AHCT1G125 on +5V (VIH 2.0 V) lifts the data to 5 V (tools/audit/margins.py).  Side-emitting:
# it shines out through the bracket.
add('U', '74xGxx:74AHCT1G125', '74AHCT1G125', FP('SOT-23-5'),
    {1: 'GND', 2: 'LED_STRIP', 3: 'GND', 4: 'LED_5V', 5: '+5V'},
    mpn='SN74AHCT1G125DBVR', lcsc='C7484', desc='status LED data, 3.3 V -> 5 V (TTL-level input, VIH 2.0 V)',
    key='U_LEDBUF', ds='https://www.ti.com/lit/ds/symlink/sn74ahct1g125.pdf')
C('100nF', '+5V', desc='74AHCT1G125 decoupling', key='C_LEDBUF')
R('330R', 'LED_5V', 'WS_DIN', desc='status LED data series', key='R_WS')
add('D', '%s:SK6812SIDE' % LIB, 'SK6812SIDE-A-RVS', FP('LED_SK6812SIDE-A_4x1.6mm'),
    {1: 'WS_DIN', 2: '+5V', 3: NC, 4: 'GND'}, mpn='SK6812SIDE-A-RVS', lcsc='C2890037',
    desc='status LED, side-emitting through the case, on +5V', key='D_WS',
    ds='https://datasheet.lcsc.com/datasheet/pdf/eba079fa2435c5dc52dab7f5af623f88.pdf')
C('100nF', '+5V', desc='status LED decoupling', key='C_WS')

# =========================================================================
sheet('usb')
add('J', '%s:USB_C_USB2.0_16P_Fn' % LIB, 'USB-C', FP('USB_C_Receptacle_HRO_TYPE-C-31-M-12'),
    {'A1': 'GND', 'A4': 'VBUS', 'A5': 'CC1', 'A6': 'UBRG_DP', 'A7': 'UBRG_DM', 'A8': NC,
     'A9': 'VBUS', 'A12': 'GND', 'B1': 'GND', 'B4': 'VBUS', 'B5': 'CC2', 'B6': 'UBRG_DP',
     'B7': 'UBRG_DM', 'B8': NC, 'B9': 'VBUS', 'B12': 'GND', 'SH': 'GND'},
    mpn='TYPE-C-31-M-12', lcsc='C165948', desc='S3 programming / console; power (first choice over the PCjr\'s)',
    key='J_USB')
R('5.1k', 'CC1', 'GND', desc='UFP Rd', key='R_CC1')
R('5.1k', 'CC2', 'GND', desc='UFP Rd', key='R_CC2')
# USBLC6-2SC6: ~3.5 pF per line, VBUS clamp on pin 5; flow-through: I/O1 (pins 1 / 6) D-, I/O2 (3 / 4) D+
add('U', 'Power_Protection:USBLC6-2SC6', 'USBLC6-2SC6', FP('SOT-23-6'),
    {1: 'UBRG_DM', 2: 'GND', 3: 'UBRG_DP', 4: 'UBRG_DP', 5: 'VBUS', 6: 'UBRG_DM'},
    mpn='USBLC6-2SC6', lcsc='C7519', desc='USB ESD: D+, D-, VBUS', key='U_ESD')
C('1uF', 'VBUS', desc='VBUS decoupling at the connector', key='C_VBUS')
C('100nF', 'VBUS', desc='VBUS HF decoupling at the connector', key='C_VBUSHF')
cp = {idx: NC for idx in range(1, 30)}
cp.update({3: 'GND', 4: 'UBRG_DP', 5: 'UBRG_DM', 6: '+3V3', 7: '+3V3', 8: 'VBUS_SNS',
           9: 'CP_RST', 23: 'GND', 24: 'UART_RTS', 25: 'S3_TXD', 26: 'S3_RXD',
           28: 'UART_DTR', 29: 'GND'})
add('U', 'Interface_USB:CP2102N-Axx-xQFN28', 'CP2102N-A02-GQFN28', FP('QFN-28-1EP_5x5mm_P0.5mm_EP3.35x3.35mm'),
    cp, mpn='CP2102N-A02-GQFN28R', lcsc='C964632', desc='USB-UART for S3 flashing/console (self-powered)',
    key='U_UART')
C('100nF', '+3V3', desc='CP2102N VDD', key='C_UART')
C('4.7uF', '+3V3', desc='CP2102N VDD bulk', key='C_UARTBULK')
# VBUS sense (datasheet: VBUS pin max VDD + 2.5 V on a self-powered design): 22k / 47k = 3.4 V
R('22k', 'VBUS', 'VBUS_SNS', desc='VBUS sense divider', key='R_VBSH')
R('47k', 'VBUS_SNS', 'GND', desc='VBUS sense divider', key='R_VBSL')
R('1k', '+3V3', 'CP_RST', desc='/RST pull-up (datasheet: 1k)', key='R_CPRST')
add('U', 'Transistor_BJT:UMH3N', 'UMH3N', FP('SOT-363_SC-70-6'),
    {1: 'UART_RTS', 2: 'UART_DTR', 6: 'S3_EN', 3: 'S3_IO0', 4: 'UART_DTR', 5: 'UART_RTS'},
    mpn='UMH3N', lcsc='C62892', desc='esptool auto-program (DevKitC-1 style)', key='U_AUTOPROG')

# =========================================================================
sheet('power')
# USB's VBUS and the PCjr's +5V, each through a resettable fuse, into a TPS2116 power mux in priority mode: USB
# (VIN1, PR1 = 33k / 10k: valid above ~4.3 V) wins, so the PCjr's ~400 mA sidecar budget carries the card only
# without USB; reverse current blocked both ways.
add('F', 'Device:Polyfuse', '1.1A', FP('Fuse_1206_3216Metric'), {1: 'VBUS', 2: 'VBUS_F'},
    mpn='SMD1206B110TFT', lcsc='C269119', desc='VBUS resettable fuse, 1.1 A hold / 2.2 A trip', key='F_VBUS')
add('F', 'Device:Polyfuse', '0.5A', FP('Fuse_1206_3216Metric'), {1: EDGE_5V, 2: 'PCJR_5V_F'},
    mpn='SMD1206B050TF', lcsc='C269115', desc='PCjr +5V resettable fuse, 0.5 A hold / 1.0 A trip', key='F_ISA')
add('U', 'Power_Management:TPS2116DRL', 'TPS2116', FP('SOT-583-8'),
    {1: 'GND', 2: '+5V', 3: 'VBUS_F', 4: 'MUX_PR1', 5: 'VBUS_F', 6: 'PCJR_5V_F', 7: '+5V', 8: NC},
    mpn='TPS2116DRLR', lcsc='C3235557', desc='power mux, priority mode: USB (VIN1) over the PCjr\'s +5V (VIN2)',
    key='U_MUX', ds='https://www.ti.com/lit/ds/symlink/tps2116.pdf')
R('33k', 'VBUS_F', 'MUX_PR1', desc='PR1 divider: VIN1 valid above 1.0 V x 43 / 10 = 4.3 V', key='R_PR1H')
R('10k', 'MUX_PR1', 'GND', desc='PR1 divider', key='R_PR1L')
C('1uF', 'VBUS_F', desc='mux VIN1 (datasheet: 1 uF)', key='C_MUX1')
C('1uF', 'PCJR_5V_F', desc='mux VIN2 (datasheet: 1 uF)', key='C_MUX2')
C('22uF', '+5V', desc='+5V bulk (mux output; buck and LDO input)', key='C_5VBULK')
# the S3 side's 3.3 V: TLV62569, 2 A synchronous buck; VOUT = 0.6 V x (1 + 100k / 22k) = 3.33 V
C('10uF', '+5V', desc='buck input (datasheet C1 >= 4.7 uF)', key='C_BIN')
C('100nF', '+5V', desc='buck input HF', key='C_BINHF')
add('U', 'Regulator_Switching:TLV62569DBV', 'TLV62569DBV', FP('SOT-23-5'),
    {1: '+5V', 2: 'GND', 3: 'BUCK_SW', 4: '+5V', 5: 'BUCK_FB'},
    mpn='TLV62569DBVR', lcsc='C141836', desc='3.3V 2A buck (S3, SD, CP2102N)', key='U_BUCK',
    ds='https://www.ti.com/lit/ds/symlink/tlv62569.pdf')
add('L', 'Device:L', '2.2uH', FP('L_Sunlord_SWPA4030S'), {1: 'BUCK_SW', 2: '+3V3'},
    mpn='SWPA4030S2R2MT', lcsc='C36409', desc='buck inductor (datasheet: 2.2 uH)', key='L_BUCK')
R('100k', '+3V3', 'BUCK_FB', desc='buck feedback (R1)', key='R_FBH')
R('22k', 'BUCK_FB', 'GND', desc='buck feedback (R2): 0.6 x (1 + 100/22) = 3.33 V', key='R_FBL')
C('22uF', '+3V3', desc='buck output', key='C_BOUT1')
C('22uF', '+3V3', desc='buck output', key='C_BOUT2')
add('U', 'Regulator_Linear:AP2112K-3.3', 'AP2112K-3.3', FP('SOT-23-5'),
    {1: '+5V', 2: 'GND', 3: '+5V', 4: NC, 5: RP_RAIL},
    mpn='AP2112K-3.3TRG1', lcsc='C51118', desc='RP2354B + bus switches 3.3V LDO, 600mA, fast start',
    key='U_LDO')
C('1uF', '+5V', desc='LDO input', key='C_LDOIN')
C('1uF', RP_RAIL, desc='LDO output', key='C_LDOOUT')
TP('VBUS', 'VBUS', desc='bring-up pad: USB VBUS', key='TP_VBUS')
TP('+5V', '+5V', desc='bring-up pad: +5V (the mux output)', key='TP_5V')
TP(RP_RAIL, '+3V3_RP', desc='bring-up pad: +3V3_RP (RP LDO)', key='TP_3V3')
TP('+3V3', '+3V3', desc='bring-up pad: +3V3 (buck: S3 side)', key='TP_3V3S3')

# =========================================================================
sheet('memory')
# -- 512K at 20000h-9FFFFh.  CY62148E pins (datasheet Figure 1, 32-pin TSOP II; the JEDEC 512K x 8 pinout, A17 / A18
# named the other way round from the AS6C4008's).  An SRAM's address and data lines are interchangeable, so the chip's
# own names need not match the bus's: SRAM_ADDR / SRAM_DATA say which bus line each chip pin takes.
SRAM_PIN = {1: 'A17', 2: 'A16', 3: 'A14', 4: 'A12', 5: 'A7', 6: 'A6', 7: 'A5', 8: 'A4', 9: 'A3', 10: 'A2', 11: 'A1',
            12: 'A0', 13: 'IO0', 14: 'IO1', 15: 'IO2', 16: 'VSS', 17: 'IO3', 18: 'IO4', 19: 'IO5', 20: 'IO6',
            21: 'IO7', 22: 'CE', 23: 'A10', 24: 'OE', 25: 'A11', 26: 'A9', 27: 'A8', 28: 'A13', 29: 'WE', 30: 'A18',
            31: 'A15', 32: 'VCC'}
# chip A<k> <- JR_A<SRAM_ADDR[k]>, IO<k> <-> JR_D<SRAM_DATA[k]>: the order the taps reach the chip from the connector
# (west along its south side, north up the channel west of pin 1).  On F.Cu A0-A16 arrive west to east from the
# connector's east end and fan into the south row and, through its gaps, the north row's address pins, then D2 up
# the channel's east edge and D0 / D1 from the data lines' bend east of it; on B.Cu -MEMW, -MEMR, A18, A19, A17,
# D7-D3 run under the chip to vias at WE*, OE*, pins 11 / 12 (on to the '151's selects) and IO7-IO3
SRAM_ADDR = {0: 17, 1: 18, 2: 0, 3: 2, 4: 3, 5: 5, 6: 7, 7: 9, 8: 8, 9: 6, 10: 1, 11: 4, 12: 11, 13: 10, 14: 12,
             15: 15, 16: 14, 17: 16, 18: 13}
SRAM_DATA = {0: 2, 1: 0, 2: 1, 3: 3, 4: 4, 5: 5, 6: 6, 7: 7}
assert sorted(SRAM_ADDR.values()) == list(range(19)) and sorted(SRAM_DATA.values()) == list(range(8))
_sram_net = {'VSS': 'GND', 'VCC': RAM_RAIL, 'CE': 'RAM_CE_N', 'OE': 'JR_MEMR_N', 'WE': 'JR_MEMW_N'}
_sram_net.update({'A%d' % k: 'JR_A%d' % v for k, v in SRAM_ADDR.items()})
_sram_net.update({'IO%d' % k: 'JR_D%d' % v for k, v in SRAM_DATA.items()})
add('U', '%s:CY62148E' % LIB, 'CY62148ELL-45ZSXI', FP('TSOP-II-32_21.0x10.2mm_P1.27mm'),
    {pin: _sram_net[name] for pin, name in SRAM_PIN.items()}, mpn='CY62148ELL-45ZSXI', lcsc='C2947424',
    desc='512K x 8 SRAM, 4.5-5.5 V, 45 ns: the expansion RAM (20000h-9FFFFh)', key='U_RAM',
    ds='https://www.infineon.com/dgdl/Infineon-CY62148E_MoBL_4-Mbit_(512K_x_8)_Static_RAM-DataSheet-v14_00-EN.pdf')
# -- the decoder: a 74HCT151 as a lookup table on A19..A17 (S2..S0): I1-I4 (20000h-9FFFFh) high, I0 (the PCjr's own
# 128K) and I5-I7 (A0000h up) low; Y* is the SRAM's CE*.  E* = the DIP's RAM position: OFF (pulled up) holds Y* high
DEC_IN = {0: 'GND', 1: RAM_RAIL, 2: RAM_RAIL, 3: RAM_RAIL, 4: RAM_RAIL, 5: 'GND', 6: 'GND', 7: 'GND'}
_i151 = {0: 4, 1: 3, 2: 2, 3: 1, 4: 15, 5: 14, 6: 13, 7: 12}            # input -> pin (Nexperia 74HCT151 Table 2)
dec = {_i151[k]: net for k, net in DEC_IN.items()}
dec.update({5: NC, 6: 'RAM_CE_N', 7: 'RAM_EN_N', 8: 'GND', 9: 'JR_A19', 10: 'JR_A18', 11: 'JR_A17', 16: RAM_RAIL})
add('U', '74xx:74LS151', '74HCT151', FP('SOIC-16_3.9x9.9mm_P1.27mm'), dec, mpn='74HCT151D,653', lcsc='C547364',
    desc='expansion RAM decoder: A19..A17 -> CE* (20000h-9FFFFh), E* = the DIP\'s RAM switch', key='U_RAMDEC',
    ds='https://assets.nexperia.com/documents/data-sheet/74HC_HCT151.pdf')
R('10k', RAM_RAIL, 'RAM_EN_N', desc='RAM switch pull-up: OFF = the RAM disabled', key='R_RAMEN')
C('100nF', RAM_RAIL, desc='SRAM decoupling', key='C_RAM')
C('100nF', RAM_RAIL, desc='74HCT151 decoupling', key='C_RAMDEC')
C('4.7uF', RAM_RAIL, desc='expansion RAM bulk (PCJR_5V)', key='C_RAMBULK')

# PWR_FLAGs: nets whose drivers are passive pins (the edge, the connector, the fuses, the inductor)
PWR_FLAG_NETS = ['GND', EDGE_5V, 'PCJR_5V_F', 'VBUS', 'VBUS_F', '+3V3', 'DVDD', 'VREG_AVDD']
# nets drawn as power symbols (global, never prefixed)
RAIL_NETS = ['GND', EDGE_5V, 'VBUS', '+5V', '+3V3', RP_RAIL, 'DVDD']

# ---- reference assignment (stable: declaration order) ---------------------
_count = {}
for _p in PARTS:
    _count[_p.prefix] = _count.get(_p.prefix, 0) + 1
    _p.ref = '%s%d' % (_p.prefix, _count[_p.prefix])

BY_REF = {part.ref: part for part in PARTS}
KEY = {part.key: part.ref for part in PARTS if part.key}
BY_KEY = {part.key: part for part in PARTS if part.key}
assert len(KEY) == len([part for part in PARTS if part.key]), 'duplicate part key'
assert BY_KEY['U_RP'].ref == 'U1', 'the RP must be U1 (finish_route / stitch_gnd)'


def nets():
    out = {}
    for part in PARTS:
        for pad, net in part.pins.items():
            if net:
                out.setdefault(net, []).append((part.ref, pad))
    return out


def sheet_nets():
    """net -> the set of sheets it has pins on (a part drawn on several sheets counts each pin
    on the sheet of its unit)."""
    out = {}
    for part in PARTS:
        for pad, net in part.pins.items():
            if net:
                out.setdefault(net, set()).add(part.pad_sheet(pad))
    return out


if __name__ == '__main__':
    for part in PARTS:
        print(part.sheet, part.ref, part.key, part.value, part.footprint.split(':')[1], part.lcsc,
              'DNP' if part.dnp else '')
    all_nets = nets()
    print(len(PARTS), 'parts', len(all_nets), 'nets')
    for net, pads in sorted(all_nets.items()):
        if len(pads) < 2:
            print('SINGLE-PIN NET', net, pads)
