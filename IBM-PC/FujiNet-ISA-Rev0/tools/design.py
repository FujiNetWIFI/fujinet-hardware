"""FujiNet-ISA Rev0 (RP2354B + ESP32-S3-WROOM-1U, 8-bit ISA card) -- the single source of truth.

Every part, value, footprint, MPN, LCSC code and pin->net assignment lives here.  gen_sch.py,
gen_pcb.py and export.py import it; the KiCad files are generated output.  check_nets.py does NOT
import it: it reads the netlist and the firmware sources and checks one against the other.

The card is an 8-bit ISA (PC / XT / AT) card for the PC ISA bring-up: the RP2354B serves the bus in
software (fujinet-firmware's `fujiversal-isa` build, RP board isa_proto_260402: the option ROM, the
two-register FujiBus port), the ESP32-S3 is the FujiNet.  The same firmware runs on FujiNet-PCjr Rev0.

Firmware contract (pico/fujiversal @ the superproject's pin, boards/isa_proto_260402.pio, ISACard.cpp):
  GP0-19 A0-A19 (consecutive), GP20-27 D0-D7 (consecutive, driven straight by PIO), GP28-31 /MEMR /MEMW
  /IOR /IOW, GP32 AEN (PC) or /CARD SLCTD (PCjr, open drain by pindirs), GP33 CLK (running = PC, static =
  PCjr), GP34 ALE, GP35 RESET DRV, GP37 the select side-set in PC mode (open drain), GP39 LED, GP40 the
  diagnostic UART's TX, GP41-45 the J3 jumpers to ground (IO0 IO1 ROM0 ROM1 FD4: internal pull-ups, a
  closed switch reads fitted).  Nothing drives IOCHRDY or an IRQ.
This board keeps that map exactly.  The S3 is the fujiversal-isa pin map (SD 38-41, UART0 43/44, LED 48;
the RP link is the S3's own USB, IO19 / IO20) + RUN / BOOTSEL on IO4 / IO5 and SD card detect on IO42 as
every on-cart S3 board (the pin map lacks RUN / BOOTSEL: README "Firmware changes").

Bus switches: the RP2350's fault-tolerant GPIOs take 5.5 V only while IOVDD is up (VPIN_FT: 3.63 V with
IOVDD = 0, RP2354B datasheet), and the ISA bus sits at 5 V while the card's own rails ramp.  Every bus line
therefore reaches the RP through an SN74CB3T3245 FET bus switch (OE* tied low, VCC = +3V3_RP): transparent
both ways (5 ohm, 0.25 ns), its output clamped to ~VCC, off while VCC = 0 (Ioff).  The firmware's direct
drive of D0-D7 and of the select line still works: no DIR or OE pin.

Hooks for later firmware (both ship OPEN): GP36 through a spare switch channel and JP_RDY to IOCHRDY;
GP38 through a spare channel to HOOK_IRQ and five solder jumpers to IRQ2 / 3 / 4 / 5 / 7.

ISA edge (IBM 5150 / 5160 Technical Reference I/O channel; tools/audit/edge_pinout.py checks it):
  A1 -I/O CH CK, A2-A9 D7-D0, A10 I/O CH RDY, A11 AEN, A12-A31 A19-A0;
  B1 GND, B2 RESET DRV, B3 +5V, B4 IRQ2, B5 -5V, B6 DRQ2, B7 -12V, B8 -CARD SLCTD (XT), B9 +12V, B10 GND,
  B11 -MEMW, B12 -MEMR, B13 -IOW, B14 -IOR, B15 -DACK3, B16 DRQ3, B17 -DACK1, B18 DRQ1, B19 -DACK0,
  B20 CLK, B21-B25 IRQ7-IRQ3, B26 -DACK2, B27 T/C, B28 ALE, B29 +5V, B30 OSC, B31 GND.
The component side carries the A row.

Circuit provenance: the RP2354B core, its regulator corner (Raspberry Pi's minimal design, MIT, on the
QFN-80), the ESP32-S3 half, the USB-C, the CP2102N and the regulators are FujiNet-C1P Rev0's; the power
mux is the PCjr adapter Rev0's (fujiversal-pcb-prototype).
"""

LIB = 'FujiNet-ISA'
PROJECT = 'FujiNet-ISA-Rev0'
NC = None  # explicit no-connect

SHEETS = [  # (file stem, title, page) -- in signal-flow order, the bus side first
    ('isa-bus', 'ISA bus: edge, bus switches, hooks', 2),
    ('rp-core', 'RP2354B: GPIO, core, RUN, SWD', 3),
    ('fujinet', 'FujiNet (ESP32-S3), microSD', 4),
    ('usb', 'USB-C + CP2102N', 5),
    ('power', 'Power: ISA / USB mux, S3 buck, RP LDO', 6),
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
EDGE_5V = 'ISA_5V'    # the slot's +5V (B3, B29), before its fuse

# ---- the ISA edge ------------------------------------------------------------------------------------
# pad -> net (NC = not connected on this card).  Pads are named A1-A31 / B1-B31 (footprint and symbol).
ISA_SIGNAL = {  # pad -> the slot's signal name (the Technical Reference's), all 62
    'A1': '-I/O CH CK', 'A10': 'I/O CH RDY', 'A11': 'AEN',
    'B1': 'GND', 'B2': 'RESET DRV', 'B3': '+5V', 'B4': 'IRQ2', 'B5': '-5V', 'B6': 'DRQ2', 'B7': '-12V',
    'B8': '-CARD SLCTD', 'B9': '+12V', 'B10': 'GND', 'B11': '-MEMW', 'B12': '-MEMR', 'B13': '-IOW',
    'B14': '-IOR', 'B15': '-DACK3', 'B16': 'DRQ3', 'B17': '-DACK1', 'B18': 'DRQ1', 'B19': '-DACK0',
    'B20': 'CLK', 'B21': 'IRQ7', 'B22': 'IRQ6', 'B23': 'IRQ5', 'B24': 'IRQ4', 'B25': 'IRQ3', 'B26': '-DACK2',
    'B27': 'T/C', 'B28': 'ALE', 'B29': '+5V', 'B30': 'OSC', 'B31': 'GND'}
ISA_SIGNAL.update({'A%d' % (2 + k): 'D%d' % (7 - k) for k in range(8)})
ISA_SIGNAL.update({'A%d' % (12 + k): 'A%d' % (19 - k) for k in range(20)})
assert len(ISA_SIGNAL) == 62

EDGE_NET = {'A10': 'ISA_IOCHRDY', 'A11': 'ISA_AEN', 'B1': 'GND', 'B2': 'ISA_RESET', 'B3': EDGE_5V,
            'B4': 'ISA_IRQ2', 'B10': 'GND', 'B11': 'ISA_MEMW_N', 'B12': 'ISA_MEMR_N', 'B13': 'ISA_IOW_N',
            'B14': 'ISA_IOR_N', 'B20': 'ISA_CLK', 'B21': 'ISA_IRQ7', 'B23': 'ISA_IRQ5', 'B24': 'ISA_IRQ4',
            'B25': 'ISA_IRQ3', 'B28': 'ISA_ALE', 'B29': EDGE_5V, 'B31': 'GND'}
EDGE_NET.update({'A%d' % (2 + k): 'ISA_D%d' % (7 - k) for k in range(8)})
EDGE_NET.update({'A%d' % (12 + k): 'ISA_A%d' % (19 - k) for k in range(20)})
EDGE = {p: (EDGE_NET.get(p, NC), ISA_SIGNAL[p]) for p in ISA_SIGNAL}
EDGE_PIN = {n: p for p, n in EDGE_NET.items() if n not in ('GND', EDGE_5V)}
IRQS = [2, 3, 4, 5, 7]      # the hook's jumpers (IRQ6 is the floppy controller's)


def edge_order(pad):
    """A pad's position along the edge, from the bracket (pin 1) forward."""
    return int(pad[1:])


# ---- the bus switches: five SN74CB3T3245, A = the slot side, B = the RP side -----------------------
# '3245 channel k (0-7): A pin 2 + k, B pin 18 - k; pin 1 NC, 10 GND, 19 OE*, 20 VCC.
CH3245 = [(2 + k, 18 - k) for k in range(8)]
rp_of = lambda n: 'RP_' + n[4:]              # ISA_A0 -> RP_A0 (the RP's side of a switched line)
# (switch key, [(slot-side net, RP-side net)] in channel order.  On the board each switch lies with its A pins
# (2-9, channel 0 first) left to right along its south side, facing the fingers, so channel order runs front to
# rear along the edge (finger 31 -> finger 1); the IRQ hook takes U_SWC's channel 0 (IRQ3-7 sit at the front),
# and U_SWL carries A0-A3, ALE and CLK in finger order.
SWITCHES = [
    ('U_SWD', [('ISA_D%d' % i, 'RP_D%d' % i) for i in range(8)]),
    ('U_SWC', [('HOOK_IRQ', 'RP_IRQ'), ('ISA_IOR_N', 'RP_IOR_N'), ('ISA_IOW_N', 'RP_IOW_N'),
               ('ISA_MEMR_N', 'RP_MEMR_N'), ('ISA_MEMW_N', 'RP_MEMW_N'), ('ISA_AEN', 'RP_AEN'),
               ('HOOK_RDY', 'RP_RDY'), ('ISA_RESET', 'RP_RESET')]),
    ('U_SWH', [('ISA_A%d' % i, 'RP_A%d' % i) for i in range(12, 20)]),
    ('U_SWM', [('ISA_A%d' % i, 'RP_A%d' % i) for i in range(4, 12)]),
    ('U_SWL', [('ISA_A%d' % i, 'RP_A%d' % i) for i in range(4)] +
              [('ISA_ALE', 'RP_ALE'), ('ISA_CLK', 'RP_CLK'), (NC, NC), (NC, NC)]),
]
SW_OF = {a: key for key, chans in SWITCHES for a, b in chans if a}
STROBES = ['RP_MEMR_N', 'RP_MEMW_N', 'RP_IOR_N', 'RP_IOW_N']

# GPIO map (isa_proto_260402.pio): (RP-side net, GPIO)
RP_LINES = ([('RP_A%d' % i, i) for i in range(20)] + [('RP_D%d' % i, 20 + i) for i in range(8)] +
            [('RP_MEMR_N', 28), ('RP_MEMW_N', 29), ('RP_IOR_N', 30), ('RP_IOW_N', 31), ('RP_AEN', 32),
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
# include/pinmap/fujiversal-isa.h (SD 38-41, UART0 43/44, LED 48; the RP link is the S3's own USB, IO19 /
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
EDGE_FP = 'ISA_8bit_CardEdge'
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
       'ESP32-S3-WROOM-1U-N16R8': 'Espressif', 'TF-015': 'SOFNG', 'SK6812SIDE-A-RVS': 'OPSCO Optoelectronics',
       '4D03WGJ0103T5E': 'UNI-ROYAL', '4D03WGJ0104T5E': 'UNI-ROYAL',
       'CP2102N-A02-GQFN28R': 'Silicon Labs', 'UMH3N': 'Jiangsu Changjing (JSCJ)',
       'USBLC6-2SC6': 'STMicroelectronics', 'BAT54C,215': 'Nexperia', 'SWPA4030S2R2MT': 'Sunlord',
       'SN74CB3T3245PWR': 'Texas Instruments', 'TPS2116DRLR': 'Texas Instruments',
       'SMD1206B110TFT': 'Brightking', '2.54-5P TPGT': 'SHOU HAN', 'SN74AHCT1G125DBVR': 'Texas Instruments',
       'U.FL-R-SMT-1(80)': 'Hirose', 'HJ-SMA858': 'HJ'}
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
rp = {30: 'XIN', 31: 'XOUT', 33: 'SWCLK', 34: 'SWDIO', 35: 'RUN',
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

sheet('isa-bus')
# -- the card edge: 62 gold fingers, A row on the component side
ISA_DS = 'https://www.minuszerodegrees.net/manuals/IBM/IBM_5160_Technical_Reference_Mar86.pdf'
add('J', '%s:ISA_8bit_Edge' % LIB, 'ISA 8-bit', FP(EDGE_FP), {p: n for p, (n, _) in EDGE.items()},
    desc='8-bit ISA (PC / XT I/O channel) card edge, 2 x 31 gold fingers at 2.54 mm, A row on the component side',
    bom=False, key='J_ISA', ds=ISA_DS)

# -- the five bus switches: A = the slot, B = the RP; OE* low (always on), VCC = +3V3_RP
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
# the strobes defined with the card out of a slot (on USB power): 100k up on the RP side
RN('4x100k', STROBES, RP_RAIL, desc='strobe pull-ups (card out of a slot)', key='RN_STB')

# -- the hooks, every jumper open as shipped: IOCHRDY (wait states) and one IRQ
JP('HOOK_RDY', 'ISA_IOCHRDY', 'RDY', 'IOCHRDY hook (GP36, open as shipped)', key='JP_RDY')
for irq in IRQS:
    JP('HOOK_IRQ', 'ISA_IRQ%d' % irq, 'IRQ%d' % irq, 'IRQ hook (GP38) to IRQ%d, open as shipped' % irq,
       key='JP_IRQ%d' % irq)

# -- the logic-analyser header (not fitted): the RP side of the strobes and the bus controls
LA_NETS = ['RP_MEMR_N', 'RP_MEMW_N', 'RP_IOR_N', 'RP_IOW_N', 'RP_AEN', 'RP_ALE', 'RP_CLK', 'RP_SEL',
           'RP_A0', 'RP_D0']
la_pins = {2 * idx + 1: net for idx, net in enumerate(LA_NETS)}
la_pins.update({2 * idx + 2: 'GND' for idx in range(10)})
add('J', '%s:LA_Probe_2x10' % LIB, 'LA probe', FP('PinHeader_2x10_P2.54mm_Vertical'), la_pins,
    desc='logic-analyser header (DNP): MEMR MEMW IOR IOW AEN ALE CLK SEL A0 D0 (RP side); even pins GND',
    bom=False, dnp=True, key='J_LA')

# =========================================================================
sheet('rp-core')
# -- the J3 jumpers as a 5-way DIP switch: ON = fitted (to GND); 10k pull-ups beside the RP's own
add('SW', 'Switch:SW_DIP_x05', 'IO0 IO1 ROM0 ROM1 FD4', FP('SW_DIP_SPSTx05_SMD_P2.54mm_HX'),
    {1: 'JMP_IO0', 2: 'JMP_IO1', 3: 'JMP_ROM0', 4: 'JMP_ROM1', 5: 'JMP_FD4',
     6: 'GND', 7: 'GND', 8: 'GND', 9: 'GND', 10: 'GND'},
    mpn='2.54-5P TPGT', lcsc='C6331175', desc='I/O base, ROM segment, FD4 (ON = fitted; all OFF = 2C0h, CC00h)',
    key='SW_DIP')
RN('4x10k', JUMPERS[:4], RP_RAIL, desc='DIP pull-ups', key='RN_DIP')
R('10k', RP_RAIL, 'JMP_FD4', desc='DIP pull-up (FD4)', key='R_DIP5')

# LED on GP39 (the Core2350B's LED in the firmware; lit if a PIO cannot be claimed); red, ~2 mA
R('680R', 'RP_LED', 'RP_LED_A', desc='LED series (~2 mA)', key='R_LED')
add('D', 'Device:LED', 'red', FP('LED_0603_1608Metric'), {1: 'GND', 2: 'RP_LED_A'},
    mpn='KT-0603R', lcsc='C2286', desc='RP LED (GP39)', key='D_LED')
TP('DBG_TX', 'DBG_TX', desc='test pad: GP40, diagnostic UART TX (3.3 V, 9600)', key='TP_DBGTX')
TP('RP_SEL', 'SEL', desc='test pad: GP37, the select side-set (PC mode, open drain): a scope trigger', key='TP_SEL')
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
# SWD (first flash: the RP's USB only reaches the S3) + a GND pad beside it, RUN and DVDD pads
TP('SWCLK', 'SWCLK', key='TP_SWCLK')
TP('SWDIO', 'SWDIO', key='TP_SWDIO')
TP('GND', 'GND', key='TP_GND')
TP('RUN', 'RUN', key='TP_RUN')
TP('DVDD', 'DVDD', desc='bring-up pad: RP core rail', key='TP_DVDD')

# =========================================================================
sheet('fujinet')
s3 = {}
for fn, pad in S3_PAD.items():
    for num in (pad if isinstance(pad, list) else [pad]):
        s3[num] = 'GND' if fn == 'GND' else '+3V3' if fn == '3V3' else S3_NET.get(fn, NC)
add('U', '%s:ESP32-S3-WROOM-1_Fn' % LIB, 'ESP32-S3-WROOM-1U-N16R8', FP('ESP32-S3-WROOM-1U'), s3,
    mpn='ESP32-S3-WROOM-1U-N16R8', lcsc='C3013946',
    desc='FujiNet core (fujiversal-isa); its U.FL antenna port: a jumper to J_UFL', key='U_S3')
C('22uF', '+3V3', desc='S3 bulk (WiFi TX bursts)', key='C_S3BULK')
C('100nF', '+3V3', desc='S3 decoupling', key='C_S3')
R('10k', '+3V3', 'S3_EN', desc='EN pull-up', key='R_EN')
C('1uF', 'S3_EN', desc='EN power-on delay', key='C_EN')
SW('S3_RST', 'S3_EN', 'ESP32-S3 EN', key='SW_S3EN')
SW('S3_BOOT', 'S3_IO0', 'ESP32-S3 BOOT (IO0)', key='SW_S3BOOT')
add('J', '%s:MicroSD_TF015' % LIB, 'microSD', FP('TF-SMD_TF-015'),
    {1: 'SD_DAT2', 2: 'SD_CS', 3: 'SD_MOSI', 4: '+3V3', 5: 'SD_SCK', 6: 'GND',
     7: 'SD_MISO', 8: 'SD_DAT1', 9: 'SD_CD', 10: 'GND', 11: 'GND', 12: 'GND', 13: 'GND'},
    mpn='TF-015', lcsc='C113206', desc='microSD push-push, SPI mode, mouth at the bracket', key='J_SD')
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
    desc='status LED, side-emitting through the bracket, on +5V', key='D_WS',
    ds='https://datasheet.lcsc.com/datasheet/pdf/eba079fa2435c5dc52dab7f5af623f88.pdf')
C('100nF', '+5V', desc='status LED decoupling', key='C_WS')

# =========================================================================
sheet('usb')
add('J', '%s:USB_C_USB2.0_16P_Fn' % LIB, 'USB-C', FP('USB_C_Receptacle_HRO_TYPE-C-31-M-12'),
    {'A1': 'GND', 'A4': 'VBUS', 'A5': 'CC1', 'A6': 'UBRG_DP', 'A7': 'UBRG_DM', 'A8': NC,
     'A9': 'VBUS', 'A12': 'GND', 'B1': 'GND', 'B4': 'VBUS', 'B5': 'CC2', 'B6': 'UBRG_DP',
     'B7': 'UBRG_DM', 'B8': NC, 'B9': 'VBUS', 'B12': 'GND', 'SH': 'GND'},
    mpn='TYPE-C-31-M-12', lcsc='C165948', desc='S3 programming / console; bench power with the card out of a slot',
    key='J_USB')
sheet('fujinet')                 # (declared here so the earlier connectors keep J1-J4)
# The antenna: the module's only RF port is its own U.FL, so a 50 mm U.FL-to-U.FL jumper (not assembled) joins it to
# J_UFL, which feeds the RP-SMA jack soldered at the rear edge over a short 50-ohm trace; the jack's barrel passes the
# bracket, the antenna screws on outside
add('J', 'Connector:Conn_Coaxial', 'U.FL', FP('U.FL_Hirose_U.FL-R-SMT-1'), {1: 'ANT_RF', 2: 'GND'},
    mpn='U.FL-R-SMT-1(80)', lcsc='C88374', desc='antenna feed: the jumper from the module\'s U.FL lands here',
    key='J_UFL')
add('J', 'Connector:Conn_Coaxial', 'RP-SMA', FP('RP-SMA_HJ-SMA858_Horizontal'), {1: 'ANT_RF', 2: 'GND'},
    mpn='HJ-SMA858', lcsc='C2874825', desc='antenna: right-angle RP-SMA jack (THT), its barrel through the bracket',
    key='J_ANT')
sheet('usb')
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
# The slot's +5V and USB's VBUS, each through a 1.1 A resettable fuse, into a TPS2116 power mux in
# priority mode: the slot (VIN1, PR1 = 33k / 10k: valid above ~4.3 V) wins; USB (VIN2) runs the card on
# the bench.  Reverse current blocked both ways: USB never back-feeds the PC, nor the PC the USB host.
add('F', 'Device:Polyfuse', '1.1A', FP('Fuse_1206_3216Metric'), {1: EDGE_5V, 2: 'ISA_5V_F'},
    mpn='SMD1206B110TFT', lcsc='C269119', desc='slot +5V resettable fuse, 1.1 A hold / 2.2 A trip', key='F_ISA')
add('F', 'Device:Polyfuse', '1.1A', FP('Fuse_1206_3216Metric'), {1: 'VBUS', 2: 'VBUS_F'},
    mpn='SMD1206B110TFT', lcsc='C269119', desc='VBUS resettable fuse, 1.1 A hold / 2.2 A trip', key='F_VBUS')
add('U', 'Power_Management:TPS2116DRL', 'TPS2116', FP('SOT-583-8'),
    {1: 'GND', 2: '+5V', 3: 'ISA_5V_F', 4: 'MUX_PR1', 5: 'ISA_5V_F', 6: 'VBUS_F', 7: '+5V', 8: NC},
    mpn='TPS2116DRLR', lcsc='C3235557', desc='power mux, priority mode: slot +5V (VIN1) over USB (VIN2)',
    key='U_MUX', ds='https://www.ti.com/lit/ds/symlink/tps2116.pdf')
R('33k', 'ISA_5V_F', 'MUX_PR1', desc='PR1 divider: VIN1 valid above 1.0 V x 43 / 10 = 4.3 V', key='R_PR1H')
R('10k', 'MUX_PR1', 'GND', desc='PR1 divider', key='R_PR1L')
C('1uF', 'ISA_5V_F', desc='mux VIN1 (datasheet: 1 uF)', key='C_MUX1')
C('1uF', 'VBUS_F', desc='mux VIN2 (datasheet: 1 uF)', key='C_MUX2')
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
# RP rail: a fast LDO (AP2112K: ~20 us start-up) off +5V, so the RP and the bus switches come up together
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

# PWR_FLAGs: nets whose drivers are passive pins (the edge, the connector, the fuses, the inductor)
PWR_FLAG_NETS = ['GND', EDGE_5V, 'ISA_5V_F', 'VBUS', 'VBUS_F', '+3V3', 'DVDD', 'VREG_AVDD']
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
