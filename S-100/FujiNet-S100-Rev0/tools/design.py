"""FujiNet-S100 Rev0 (RP2354B + ESP32-S3, a card in an S-100 machine) -- the single source of truth.

Every part, value, footprint, MPN, LCSC code and pin->net assignment lives here.  gen_sch.py, gen_pcb.py and
export.py import it; the KiCad files are generated output.  check_nets.py does NOT import it: it reads the netlist and
the firmware contract (docs/s100_card.h, a copy of pico/s100's) and checks one against the other.

The card is what pico/s100 in fujinet-firmware describes: four blocks decoded from DIP switches (the pipe's 4 I/O
ports, the 2SIO's 4, the 88-DCDD disk controller at 08h-0Bh, a 256-byte boot page), every decoded cycle held with PRDY
until the RP2354B answers.  First machines: MITS Altair 8800 and IMSAI 8080 (8080 at 2 MHz).

The bus (IEEE 696-1983 table 2; MITS 8800b manual table 4-2; CompuPro; tools/audit/edge_pinout.py checks it): pins 1-50
on the component side, 51-100 on the solder side, 51 behind 1.  Pins that are ground in IEEE 696 and signals on an
Altair or IMSAI (20, 53, 70) each reach GND only through a solder jumper that ships open.

Logic families: 74AHCT541 and TTL-threshold inputs on the 5 V bus; 74HC688 comparators behind those buffers (their
CMOS inputs see AHCT outputs and the DIP switches, never the bus); 74LVC parts at 3.3 V (5 V-tolerant inputs, Ioff) on
the way to the RP, for the four strobes (Schmitt) and for the open-drain bus drivers; 74ACT541 (24 mA) onto DI.

Circuit provenance: the RP2354B core and its regulator corner, the ESP32-S3 half, USB-C and the 3.3 V supplies are
FujiNet-BBC Rev0's; the TPS2116 power mux and the DIP switches FujiNet-ISA Rev0's.
"""

LIB = 'FujiNet-S100'
PROJECT = 'FujiNet-S100-Rev0'
NO_CONNECT = None  # explicit no-connect

SHEETS = [  # (file stem, title, page) -- in signal-flow order, the S-100 side first
    ('s100-bus', 'S-100 bus and buffers', 2),
    ('decode', 'Switches and address decode', 3),
    ('glue', 'Block decode, wait state, boot flags', 4),
    ('rp-core', 'RP2354B: GPIO, core, RUN, SWD', 5),
    ('fujinet', 'FujiNet (ESP32-S3), microSD, LEDs, buttons', 6),
    ('usb', 'USB-C + CP2102N', 7),
    ('power', 'Power supplies', 8),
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
RP_RAIL = '+3V3_RP'   # IOVDD x8, QSPI_IOVDD, USB_OTP_VDD, ADC_AVDD, VREG_VIN, the LVC bus buffers
RP_IO_RAIL = RP_CORE_RAIL = RP_RAIL     # (FujiNet-StudioII Rev0's names for it, in the ported core)
S3_RAIL = '+3V3'      # the TLV62569 buck: ESP32-S3, CP2102N, microSD

LOGIC_RAIL = '+5V'    # the bus buffers, the glue, the DIP switches

# ---- the bus: finger -> net (None = not connected).  Names are IEEE 696's, an active-low line ending in _N -----------
ADDR = ['BUS_A%d' % idx for idx in range(16)]
DOUT = ['BUS_DO%d' % idx for idx in range(8)]      # from the CPU
DIN = ['BUS_DI%d' % idx for idx in range(8)]       # to the CPU
_ADDR_PIN = [79, 80, 81, 31, 30, 29, 82, 83, 84, 34, 37, 87, 33, 85, 86, 32]
_DO_PIN = [36, 35, 88, 89, 38, 39, 40, 90]
_DI_PIN = [95, 94, 41, 42, 91, 92, 93, 43]
BUS_PIN = {pin: (None, 'pin %d' % pin) for pin in range(1, 101)}
BUS_PIN.update({pin: (net, 'A%d' % idx) for idx, (pin, net) in enumerate(zip(_ADDR_PIN, ADDR))})
BUS_PIN.update({pin: (net, 'DO%d' % idx) for idx, (pin, net) in enumerate(zip(_DO_PIN, DOUT))})
BUS_PIN.update({pin: (net, 'DI%d' % idx) for idx, (pin, net) in enumerate(zip(_DI_PIN, DIN))})
BUS_PIN.update({1: ('BUS_8V', '+8V'), 51: ('BUS_8V', '+8V'), 50: ('GND', '0V'), 100: ('GND', '0V'),
                46: ('BUS_SINP', 'sINP'), 45: ('BUS_SOUT', 'sOUT'), 47: ('BUS_SMEMR', 'sMEMR'),
                96: ('BUS_SINTA', 'sINTA'), 28: ('BUS_PINTE', 'PINTE'), 76: ('BUS_PSYNC', 'pSYNC'),
                78: ('BUS_PDBIN', 'pDBIN'), 75: ('BUS_RESET_N', '~{RESET}'), 99: ('BUS_POC_N', '~{POC}'),
                72: ('BUS_PRDY', 'PRDY'), 67: ('BUS_PHANTOM_N', '~{PHANTOM}'), 73: ('BUS_INT_N', '~{INT}'),
                20: ('BUS_GND20', '0V/UNPROT'), 53: ('BUS_GND53', '0V/SSW DSB'), 70: ('BUS_GND70', '0V/PROT')})
BUS_NC_PINS = sorted(pin for pin, (net, _unused) in BUS_PIN.items() if net is None)
BUS_NET_PIN = {net: pin for pin, (net, _unused) in BUS_PIN.items() if net not in ('GND', 'BUS_8V', None)}
bus_order = lambda net: BUS_NET_PIN[net]

# ---- parts by channel -----------------------------------------------------------------------------------------
# '245 channel k: A pin 2 + k, B pin 18 - k;  '541 channel k: A pin 2 + k, Y pin 18 - k (the same pins)
CH245 = [(2 + kdx, 18 - kdx) for kdx in range(8)]
CH541 = CH245
# '688 pair k: (P pin, Q pin)
CH688 = [(2, 3), (4, 5), (6, 7), (8, 9), (11, 12), (13, 14), (15, 16), (17, 18)]
# 74LVC2G17 (DBV, SOT-23-6): (input pin, output pin) per Schmitt channel; VCC 5, GND 2
CH2G17 = [(1, 6), (3, 4)]
# the strobes, squared up at 3.3 V: (bus line, 3.3 V net)
STROBES = [('BUS_RESET_N', 'RESET_S'), ('BUS_POC_N', 'POC_S'), ('BUS_PSYNC', 'PSYNC'), ('BUS_PDBIN', 'DBIN')]
STROBE_PKGS = [('U_ST%d' % (kdx + 1), STROBES[2 * kdx:2 * kdx + 2]) for kdx in range(2)]
# 74LVC07A: (input pin, open-drain output pin) per buffer; GND 7, VCC 14
CH07 = [(1, 2), (3, 4), (5, 6), (9, 8), (11, 10), (13, 12)]
STATUS = ['BUS_SINP', 'BUS_SOUT', 'BUS_SMEMR', 'BUS_SINTA']
b_of = lambda net: 'B_' + net[4:]                  # BUS_A0 -> B_A0 (behind the '541)
rp_of = lambda net: 'RP_' + net.split('_', 1)[1]   # B_A0 / BUS_DO0 -> RP_A0 / RP_DO0 (the RP's side, 3.3 V)

# GPIO map (docs/s100_card.h): (RP-side net, GPIO)
RP_LINES = ([('RP_DO%d' % idx, idx) for idx in range(8)] + [('RP_A%d' % idx, 8 + idx) for idx in range(8)] +
            [('RP_SINP', 16), ('RP_SOUT', 17), ('RP_SMEMR', 18), ('RP_WAITQ', 19), ('RP_BLK0', 20), ('RP_BLK1', 21)] +
            [('RP_DI%d' % idx, 22 + idx) for idx in range(8)] +
            [('WAITCLR_N', 30), ('PSYNC', 31), ('RST_N', 32), ('RP_PINTE', 33), ('DIP_LD', 34), ('DIP_CK', 35),
             ('RP_DIPQ', 36), ('ROMOFF_N', 37), ('POJCLR_N', 38), ('INT_PULL_N', 39)])
RP_GPIO_NET = {gitem: NO_CONNECT for gitem in RP_GPIO_PIN}
RP_GPIO_NET.update({gitem: num for num, gitem in RP_LINES})
RP_GPIO_NET.update({44: 'DBG_TX', 45: 'DBG_RX', 47: 'RP_LED'})
assert len(RP_GPIO_NET) == 48 and set(RP_GPIO_NET) == set(RP_GPIO_PIN)
GPIO_OF = {num: gitem for num, gitem in RP_LINES}
# the RP's GPIOs in five symbol units on the rp-core sheet: DO0-7, A0-7, the glue's lines, DI0-7, debug + LED + spares
RP_UNIT_GPIOS = {1: list(range(8)), 2: list(range(8, 16)), 3: list(range(16, 22)) + list(range(30, 40)),
                 4: list(range(22, 30))}
RP_UNIT_GPIOS[5] = [gitem for gitem in sorted(RP_GPIO_PIN) if not any(gitem in gpio for gpio in RP_UNIT_GPIOS.values())]
RP_CORE_UNIT = 6

# ESP32-S3-WROOM-1 module pad -> function (pads per the KiCad symbol)
S3_PAD = {'GND': [1, 40, 41], '3V3': 2, 'EN': 3, 'IO4': 4, 'IO5': 5, 'IO6': 6,
          'IO7': 7, 'IO15': 8, 'IO16': 9, 'IO17': 10, 'IO18': 11, 'IO8': 12,
          'IO19': 13, 'IO20': 14, 'IO3': 15, 'IO46': 16, 'IO9': 17, 'IO10': 18,
          'IO11': 19, 'IO12': 20, 'IO13': 21, 'IO14': 22, 'IO21': 23,
          'IO47': 24, 'IO48': 25, 'IO45': 26, 'IO0': 27, 'IO35': 28,
          'IO36': 29, 'IO37': 30, 'IO38': 31, 'IO39': 32, 'IO40': 33,
          'IO41': 34, 'IO42': 35, 'RXD0': 36, 'TXD0': 37, 'IO2': 38, 'IO1': 39}
# The fujiversal-s100 pin map (SD 38-41, UART0 43/44, LED strip 48, the RP's USB on IO19 / IO20), plus the siblings' card
# detect on 42 and RUN / BOOTSEL forcing on IO4 / IO5 (the S3 reflashes the RP), button A = IO0 (BOOT), button B on IO14,
# and two GPIO LEDs (active low): WiFi on IO2, bus on IO1.  IO35-37 stay free (the N16R8's octal PSRAM).
S3_NET = {'EN': 'S3_EN', 'IO0': 'S3_IO0', 'IO4': 'RUN_CTL', 'IO5': 'BOOTSEL_CTL',
          'IO19': 'USB_DM', 'IO20': 'USB_DP', 'IO38': 'SD_MOSI', 'IO39': 'SD_SCK',
          'IO40': 'SD_MISO', 'IO41': 'SD_CS', 'IO42': 'SD_CD', 'IO48': 'LED_STRIP',
          'RXD0': 'S3_RXD', 'TXD0': 'S3_TXD', 'IO14': 'BTN_B', 'IO2': 'LED_WIFI', 'IO1': 'LED_BUS'}
assert not {'IO35', 'IO36', 'IO37'} & set(S3_NET)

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
       '33k': ('0603WAF3302T5E', 'C4216'), '47k': ('0603WAF4702T5E', 'C25819'),
       '100k': ('0603WAF1003T5E', 'C25803'), '330k': ('0603WAF3303T5E', 'C23137')}
RES0402 = {'27R': ('0402WGF270JTCE', 'C25100'), '33R': ('0402WGF330JTCE', 'C25105'),
           '1k': ('0402WGF1001TCE', 'C11702')}
CAP = {'10uF/50V': (FOOTPRINT('C_1206_3216Metric'), 'CL31A106KBHNNNE', 'C13585'),
       '15pF': (C0603, 'CL10C150JB8NNNC', 'C1644'),
       '56pF': (C0603, 'CL10C560JB8NNNC', 'C39148'),
       '10nF': (C0603, 'CL10B103KB8NNNC', 'C1589'),
       '100nF': (C0603, 'CC0603KRX7R9BB104', 'C14663'),
       '1uF': (C0603, 'CL10A105KB8NNNC', 'C15849'),
       '4.7uF': (C0603, 'CL10A475KO8NNNC', 'C19666'),
       '10uF': (C0603, 'CL10A106KP8NNNC', 'C19702'),
       '22uF': (C0805, 'CL21A226MAQNNNE', 'C45783'),
       # RP2350 core-regulator corner: Raspberry Pi's minimal-design 0402 parts
       '100nF/0402': (FOOTPRINT('RPI_C0402'), 'CL05B104KO5NNNC', 'C1525'),
       '4.7uF/0402': (FOOTPRINT('RPI_C0402'), 'CL05A475MP5NRNC', 'C23733'),
       '4.7uF/0402w': (FOOTPRINT('RPI_C0402_wide'), 'CL05A475MP5NRNC', 'C23733')}
RPACK = {'4x10k': ('4D03WGJ0103T5E', 'C29718'), '4x330k': ('4D03WGJ0334T5E', 'C157842'),
         '4x33R': ('4D03WGJ0330T5E', 'C25508')}

# MPN -> manufacturer (names from LCSC's / JLCPCB's pages)
MFR = {'RP2354B': 'Raspberry Pi', '4D03WGJ0330T5E': 'UNI-ROYAL', 'CC0603KRX7R9BB104': 'YAGEO',
       'CL10A106KP8NNNC': 'Samsung Electro-Mechanics', 'CL10A475KO8NNNC': 'Samsung Electro-Mechanics',
       'CL10C150JB8NNNC': 'Samsung Electro-Mechanics', 'CL10C560JB8NNNC': 'Samsung Electro-Mechanics',
       'CL10B103KB8NNNC': 'Samsung Electro-Mechanics',
       'CL10A105KB8NNNC': 'Samsung Electro-Mechanics', 'CL21A226MAQNNNE': 'Samsung Electro-Mechanics',
       'CL05B104KO5NNNC': 'Samsung Electro-Mechanics', 'CL05A475MP5NRNC': 'Samsung Electro-Mechanics',
       'AOTA-B201610S3R3-101-T': 'Abracon', 'ABM8-272-T3': 'Abracon', 'TS-1187A-B-A-B': 'XKB Connection',
       'KT-0603R': 'Hubei KENTO Elec', 'KT-0603YG': 'Hubei KENTO Elec', 'TYPE-C-31-M-12': 'Korean Hroparts Elec',
       'AP2112K-3.3TRG1': 'Diodes Incorporated', 'TLV62569DBVR': 'Texas Instruments',
       'ESP32-S3-WROOM-1-N16R8': 'Espressif', 'TF-015': 'SOFNG', 'WS2812B-2020-V6': 'Worldsemi',
       '4D03WGJ0103T5E': 'UNI-ROYAL', '4D03WGJ0334T5E': 'UNI-ROYAL',
       'CP2102N-A02-GQFN28R': 'Silicon Labs', 'UMH3N': 'Jiangsu Changjing (JSCJ)',
       'USBLC6-2SC6': 'STMicroelectronics', 'BAT54C,215': 'Nexperia', 'SWPA4030S2R2MT': 'Sunlord',
       'SN74LVC245APWR': 'Texas Instruments', 'SN74LVC2G17DBVR': 'Texas Instruments',
       'SN74LVC1G08DBVR': 'Texas Instruments',
       'SN74AHCT1G32DBVR': 'Texas Instruments',
       'TPS2116DRLR': 'Texas Instruments', 'SMD1206B110TFT': 'Brightking',
       'CL31A106KBHNNNE': 'Samsung Electro-Mechanics', 'ESP32-S3-WROOM-1U-N16R8': 'Espressif',
       'SN74AHCT541PWR': 'Texas Instruments', 'SN74HC688PWR': 'Texas Instruments', 'MC74ACT541DTR2G': 'onsemi',
       'SN74AHCT00DR': 'Texas Instruments', 'SN74AHCT08DR': 'Texas Instruments', 'SN74AHCT32DR': 'Texas Instruments',
       'SN74ACT74PWR': 'Texas Instruments', '74HCT165D,653': 'Nexperia', 'SN74LVC07ADR': 'Texas Instruments',
       'AP63205WU-7': 'Diodes Incorporated', 'SWPA6045S4R7MT': 'Sunlord', 'SMBJ24A': 'Littelfuse',
       'SMD1812P110TF/33': 'PTTC', '2.54-6P TPGT': 'SHOU HAN', '2.54-8P TPGT': 'SHOU HAN'}
for _part in list(RES.values()) + list(RES0402.values()):
    MFR.setdefault(_part[0], 'UNI-ROYAL')

# gates drawn by sch_layout.gate(): ((input pins), output pin) per gate
_QUAD = [((1, 2), 3), ((4, 5), 6), ((9, 10), 8), ((12, 13), 11)]
GATE_PINS = {'74LVC1G08': [((1, 2), 4)], '74AHCT1G32': [((1, 2), 4)], '74AHCT00': _QUAD, '74AHCT08': _QUAD,
             '74AHCT32': _QUAD}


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
        self.side = side        # 'bottom': gen_pcb flips it onto B.Cu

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


def jumper(first, second, label, desc, **kwargs):
    """A solder jumper that ships open (no part: two pads on the copper), as FujiNet-ISA Rev0's hooks."""
    return add('JP', 'Jumper:SolderJumper_2_Open', label, FOOTPRINT('SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm'),
               {1: first, 2: second}, desc=desc, bom=False, **kwargs)


# =========================================================================
sheet('rp-core')
# -- the RP2354B, all six units on rp-core.  Declared first: the routers find it as U1.  Every RP
# supply pin and every bus buffer on +3V3_RP.
rp_pins = {30: 'XIN', 31: 'XOUT', 33: 'SWCLK', 34: 'SWDIO', 35: 'RUN',
           59: RP_IO_RAIL,                                                        # ADC_AVDD
           61: 'VREG_AVDD', 62: 'GND', 63: 'RP_LX', 64: RP_CORE_RAIL, 65: 'DVDD',   # VREG: AVDD PGND LX VIN FB
           66: 'RP_USB_DM', 67: 'RP_USB_DP', 68: RP_IO_RAIL, 69: RP_IO_RAIL,        # USB, USB_OTP_VDD, QSPI_IOVDD
           70: NO_CONNECT, 71: NO_CONNECT, 72: NO_CONNECT, 73: NO_CONNECT, 74: NO_CONNECT,   # QSPI (flash in package)
           75: 'QSPI_SS', 81: 'GND'}
rp_pins.update({pnt: RP_IO_RAIL for pnt in RP_IOVDD_PINS})
rp_pins.update({pnt: 'DVDD' for pnt in RP_DVDD_PINS})
for gitem, pin in RP_GPIO_PIN.items():
    rp_pins[pin] = RP_GPIO_NET[gitem]
U_RP = add('U', '%s:RP2354B_Split' % LIB, 'RP2354B', FOOTPRINT('QFN-80-1EP_10x10mm_P0.4mm_EP3.4x3.4mm'), rp_pins,
           mpn='RP2354B', lcsc='C39843328', desc='RP2350B + 2MB flash in package; serves the four S-100 blocks',
           key='U_RP', datasheet='https://datasheets.raspberrypi.com/rp2350/rp2350-datasheet.pdf')

TI_URL = 'https://www.ti.com/lit/ds/symlink/%s.pdf'
TSSOP20, SOIC14 = FOOTPRINT('TSSOP-20_4.4x6.5mm_P0.65mm'), FOOTPRINT('SOIC-14_3.9x8.7mm_P1.27mm')
IEEE696 = 'http://www.s100computers.com/General%20Images/IEEE_696_1983.pdf'


def decoupling(key, rail):
    capacitor('100nF', rail, desc='%s decoupling' % key, key='C_' + key[2:])


def buffer541(key, chans, enables, desc, value='74AHCT541', mpn='SN74AHCT541PWR', lcsc='C50989'):
    """A '541 on +5V: chans[k] = (input net, output net) of channel k, None = spare (input to GND, output open)."""
    pins = {1: enables[0], 19: enables[1], 10: 'GND', 20: LOGIC_RAIL}
    for (a_pad, y_pad), pair in zip(CH541, chans + [None] * (8 - len(chans))):
        pins[a_pad], pins[y_pad] = pair or ('GND', NO_CONNECT)
    add('U', '%s:74AHCT541_Fn%s' % (LIB, '_YA' if key == 'U_DI' else ''), value, TSSOP20, pins, mpn=mpn, lcsc=lcsc, desc=desc, key=key,
        datasheet=TI_URL % 'sn74ahct541' if value == '74AHCT541' else 'https://www.onsemi.com/pdf/datasheet/mc74ac540-d.pdf')
    decoupling(key, LOGIC_RAIL)


def receiver245(key, pairs, desc):
    """A 74LVC245A on +3V3_RP, A -> B, always on: 5 V lines in, 3.3 V to the RP."""
    pins = {1: RP_RAIL, 10: 'GND', 19: 'GND', 20: RP_RAIL}
    for (a_pad, b_pad), pair in zip(CH245, pairs):
        pins[a_pad], pins[b_pad] = pair
    add('U', '%s:74LVC245A_Fn' % LIB, '74LVC245A', TSSOP20, pins, mpn='SN74LVC245APWR', lcsc='C7848', desc=desc, key=key,
        datasheet=TI_URL % 'sn74lvc245a')
    decoupling(key, RP_RAIL)


# =========================================================================
sheet('s100-bus')
add('J', '%s:S100_Edge' % LIB, 'S-100', FOOTPRINT('S100_CardEdge'), {pin: net for pin, (net, _unused) in BUS_PIN.items()},
    desc='S-100 card edge: 2 x 50 gold fingers, 0.125 inch; pins 1-50 component side, 51-100 solder side', bom=False,
    key='J_S100', datasheet=IEEE696)
# -- every line the card listens to is pulled down by 330k (13 uA at 4.4 V): defined on the bench, with no machine round
# it.  RESET* and POC* are pulled up instead, so a machine that leaves one open never holds the card in reset.
_pulled = ADDR + DOUT + STATUS + ['BUS_PSYNC', 'BUS_PDBIN', 'BUS_PINTE', NO_CONNECT]
for kdx in range(8):
    res_array('4x330k', _pulled[4 * kdx:4 * kdx + 4], 'GND', desc='bus pull-downs (the card on the bench)',
              key='RN_P%d' % (kdx + 1))
resistor('330k', RP_RAIL, 'BUS_RESET_N', desc='RESET* pull-up (line open: not in reset)', key='R_RESPU')
resistor('330k', RP_RAIL, 'BUS_POC_N', desc='POC* pull-up (line open: not in reset)', key='R_POCPU')
# -- address and status into 74AHCT541s (TTL thresholds, no clamp to VCC: the bus may be up with the card off)
buffer541('U_AL', [(net, b_of(net)) for net in ADDR[:8]], ('GND', 'GND'), 'address buffer A0-A7 (always on)')
buffer541('U_AH', [(net, b_of(net)) for net in ADDR[8:]], ('GND', 'GND'), 'address buffer A8-A15 (always on)')
buffer541('U_SB', [(net, b_of(net)) for net in STATUS], ('GND', 'GND'), 'status buffer sINP sOUT sMEMR sINTA')
# -- to the RP at 3.3 V: A0-A7 from behind the buffer, DO0-DO7 straight off the bus
receiver245('U_RA', [(b_of(net), rp_of(net)) for net in ADDR[:8]], 'A0-A7 to the RP, 3.3 V')
receiver245('U_RD', [(net, rp_of(net)) for net in DOUT], 'DO0-DO7 to the RP, 3.3 V')
# -- the strobes through Schmitt triggers: pSYNC clocks the ARM flip-flop, and S-100 lines ring
for key, chans in STROBE_PKGS:
    pins = {2: 'GND', 5: RP_RAIL}
    for (a_pad, y_pad), (n_in, n_out) in zip(CH2G17, chans):
        pins[a_pad], pins[y_pad] = n_in, n_out
    add('U', '%s:74LVC2G17_Fn' % LIB, '74LVC2G17', FOOTPRINT('SOT-23-6'), pins, mpn='SN74LVC2G17DBVR', lcsc='C10429',
        desc='Schmitt receivers: ' + ', '.join(net for net, _unused in chans), key=key, datasheet=TI_URL % 'sn74lvc2g17')
    decoupling(key, RP_RAIL)
# RST_N = RESET* . POC*: the card resets on either
add('U', '74xGxx:74LVC1G08', '74LVC1G08', FOOTPRINT('SOT-23-5'),
    {1: 'RESET_S', 2: 'POC_S', 3: 'GND', 4: 'RST_N', 5: RP_RAIL}, mpn='SN74LVC1G08DBVR', lcsc='C7666',
    desc='RST_N = RESET* . POC*', key='U_RST', datasheet=TI_URL % 'sn74lvc1g08')
decoupling('U_RST', RP_RAIL)
# -- onto the bus.  DI0-DI7: a 74ACT541 (24 mA), on only while DI_OE1_N = !(DECODE . (sINP + sMEMR)) and DI_OE2_N =
# !(pDBIN . BUS_PWR) are both low, so never with the machine off.  PRDY, PHANTOM*, INT*: open drain, low only.
# (channel k carries DI(7 - k): the RP's pins run that way round to it on the board, no crossing)
buffer541('U_DI', [('RP_DI%d' % idx, DIN[idx]) for idx in range(7, -1, -1)], ('DI_OE1_N', 'DI_OE2_N'),
          'data driver DI0-DI7', value='74ACT541', mpn='MC74ACT541DTR2G', lcsc='C8112')
_od = [('WAIT_N', 'BUS_PRDY'), ('PHAN_N', 'BUS_PHANTOM_N'), ('INT_PULL_N', 'INT_HOOK')]
pins = {7: 'GND', 14: RP_RAIL}
for (a_pad, y_pad), pair in zip(CH07, _od + [None] * 3):
    pins[a_pad], pins[y_pad] = pair or ('GND', NO_CONNECT)
add('U', '%s:74LVC07A_Fn' % LIB, '74LVC07A', SOIC14, pins, mpn='SN74LVC07ADR', lcsc='C7659',
    desc='open-drain drivers: PRDY, PHANTOM*, INT*', key='U_OD', datasheet=TI_URL % 'sn74lvc07a')
decoupling('U_OD', RP_RAIL)
resistor('10k', RP_RAIL, 'INT_PULL_N', desc='INT* driver off through reset', key='R_INT')
jumper('INT_HOOK', 'BUS_INT_N', 'INT', 'INT* hook (GP39): open as shipped, the firmware does not use it', key='JP_INT')
for _pin in (20, 53, 70):
    jumper('BUS_GND%d' % _pin, 'GND', 'GND%d' % _pin, 'pin %d to GND: IEEE 696 machines only; a signal on an Altair or '
           'IMSAI, so open as shipped' % _pin, key='JP_G%d' % _pin)
capacitor('22uF', LOGIC_RAIL, desc='bus-driver bulk', key='C_DIBULK')

# =========================================================================
sheet('decode')
# -- the switches.  Every switch of the three address banks and the four options the RP reads: ON = +5 V = 1, 10k down.
DIP = {'SW_PIPE': ['PIPE_A%d' % idx for idx in range(2, 8)], 'SW_SIO': ['SIO_A%d' % idx for idx in range(2, 8)],
       'SW_PAGE': ['PAGE_A%d' % idx for idx in range(8, 16)]}
for key, desc, lcsc in (('SW_PIPE', 'pipe base A2-A7 (default A0h: A7 and A5 on)', 'C6331172'),
                        ('SW_SIO', '2SIO base A2-A7 (default 14h: A4 and A2 on)', 'C6331172'),
                        ('SW_PAGE', 'boot page A8-A15 (default FFh: all on)', 'C7529406')):
    _nets = DIP[key]
    _num = len(_nets)
    pins = {kdx + 1: net for kdx, net in enumerate(_nets)}
    pins.update({_num + kdx + 1: LOGIC_RAIL for kdx in range(_num)})
    add('SW', '%s:DIP_x0%d_Split' % (LIB, _num), key[3:], FOOTPRINT('SW_DIP_SPSTx0%d_SMD_P2.54mm' % _num), pins,
        mpn='2.54-%dP TPGT' % _num, lcsc=lcsc, desc=desc + '; ON = 1', key=key)
# the options: FDC and 2SIO enables work the comparators' G* inputs (ON = GND = decoded), the rest ON = 1
OPTIONS = ['FDC_EN_N', 'SIO_EN_N', 'BOOT_EN', 'PHAN_EN', 'POJ_EN', 'CON0', 'CON1', NO_CONNECT]
pins = {kdx + 1: net for kdx, net in enumerate(OPTIONS)}
pins.update({16 - kdx: (NO_CONNECT if net is None else 'GND' if net.endswith('_N') else LOGIC_RAIL)
             for kdx, net in enumerate(OPTIONS)})
add('SW', '%s:DIP_x08_Split' % LIB, 'OPTIONS', FOOTPRINT('SW_DIP_SPSTx08_SMD_P2.54mm'), pins, mpn='2.54-8P TPGT',
    lcsc='C7529406', desc='1 FDC, 2 2SIO, 3 boot page, 4 PHANTOM, 5 power-on jump, 6-7 console type, 8 spare', key='SW_OPT')
_down = DIP['SW_PIPE'] + DIP['SW_SIO'] + DIP['SW_PAGE']
for kdx in range(5):
    res_array('4x10k', _down[4 * kdx:4 * kdx + 4], 'GND', desc='switch pull-downs', key='RN_D%d' % (kdx + 1))
res_array('4x10k', ['BOOT_EN', 'PHAN_EN', 'POJ_EN', NO_CONNECT], 'GND', desc='switch pull-downs', key='RN_D6')
resistor('10k', 'CON0', 'GND', desc='switch pull-down', key='R_CON0')
resistor('10k', 'CON1', 'GND', desc='switch pull-down', key='R_CON1')
resistor('10k', LOGIC_RAIL, 'FDC_EN_N', desc='FDC off with the switch open', key='R_FDCEN')
resistor('10k', LOGIC_RAIL, 'SIO_EN_N', desc='2SIO off with the switch open', key='R_SIOEN')


# -- the comparators.  The two spare bits of each I/O comparator take IOQ = 1 and sINTA = 0, so the whole qualified decode
# is one part deep: P (pins 2 4 6 ...) the bus, Q (3 5 7 ...) the switches.
def comparator(key, p_nets, q_nets, enable, out, desc):
    pins = {1: enable, 10: 'GND', 20: LOGIC_RAIL, 19: out}
    for (p_pad, q_pad), p_net, q_net in zip(CH688, p_nets, q_nets):
        pins[p_pad], pins[q_pad] = p_net, q_net
    add('U', '%s:74HC688_Fn' % LIB, '74HC688', TSSOP20, pins, mpn='SN74HC688PWR', lcsc='C132045', desc=desc, key=key,
        datasheet=TI_URL % 'sn74hc688')
    decoupling(key, LOGIC_RAIL)


_low = ['B_A%d' % idx for idx in range(2, 8)] + ['IOQ', 'B_SINTA']
comparator('U_CPIPE', _low, DIP['SW_PIPE'] + [LOGIC_RAIL, 'GND'], 'GND', 'PIPE_N', 'pipe: A2-A7 = the switches')
comparator('U_CSIO', _low, DIP['SW_SIO'] + [LOGIC_RAIL, 'GND'], 'SIO_EN_N', 'SIO_N', '2SIO: A2-A7 = the switches')
comparator('U_CFDC', _low, ['GND', LOGIC_RAIL, 'GND', 'GND', 'GND', 'GND', LOGIC_RAIL, 'GND'], 'FDC_EN_N', 'FDC_N',
           'FDC: A2-A7 = 000010, ports 08h-0Bh')
comparator('U_CPAGE', ['B_A%d' % idx for idx in range(8, 16)], DIP['SW_PAGE'], 'ROMON_N', 'PGEQ_N',
           'boot page: A8-A15 = the switches, while ROM_ON')


# -- the switches read back: three 74HCT165s, first bit out first (s100_card.h): pipe A2-A7, page A8-A15, console 2,
# PHANTOM, POJ, then zeros.  H (D7) leaves first; the first part's Q7 is DIP_Q.
READBACK = DIP['SW_PIPE'] + DIP['SW_PAGE'] + ['CON0', 'CON1', 'PHAN_EN', 'POJ_EN'] + ['GND'] * 6
PIN165 = [6, 5, 4, 3, 14, 13, 12, 11]              # D7 (H) ... D0 (A)
_chain = ['DIP_Q', 'DIP_Q2', 'DIP_Q3', 'GND']
for kdx in range(3):
    pins = {1: 'DIP_LD', 2: 'DIP_CK', 15: 'GND', 7: NO_CONNECT, 8: 'GND', 16: LOGIC_RAIL, 9: _chain[kdx], 10: _chain[kdx + 1]}
    pins.update(dict(zip(PIN165, READBACK[8 * kdx:8 * kdx + 8])))
    add('U', '%s:74HCT165_Fn' % LIB, '74HCT165', FOOTPRINT('SOIC-16_3.9x9.9mm_P1.27mm'), pins, mpn='74HCT165D,653',
        lcsc='C456131', desc='switch read-back %d' % (kdx + 1), key='U_SR%d' % (kdx + 1),
        datasheet='https://assets.nexperia.com/documents/data-sheet/74HC_HCT165.pdf')
    decoupling('U_SR%d' % (kdx + 1), LOGIC_RAIL)
# =========================================================================
sheet('glue')
# -- the gates (tools/audit/bus_logic.py runs them against pico/s100's s100_glue.h)
def quad(key, value, mpn, lcsc, gates, desc):
    """Four 2-input gates: gates[k] = (input, input, output); None = spare, its inputs to GND."""
    pins = {7: 'GND', 14: LOGIC_RAIL}
    for (ins, out), nets_ in zip(_QUAD, gates):
        pins[ins[0]], pins[ins[1]], pins[out] = nets_ or ('GND', 'GND', NO_CONNECT)
    add('U', {'74AHCT00': '74xx:74HC00', '74AHCT08': '74xx:74LS08', '74AHCT32': '74xx:74LS32'}[value], value, SOIC14, pins,
        mpn=mpn, lcsc=lcsc, desc=desc, key=key, datasheet=TI_URL % ('sn' + value.lower()))
    decoupling(key, LOGIC_RAIL)


NAND = ('74AHCT00', 'SN74AHCT00DR', 'C155451')
quad('U_OR', '74AHCT32', 'SN74AHCT32DR', 'C7490',
     [('B_SINP', 'B_SOUT', 'IOQ'), ('B_SINP', 'B_SMEMR', 'RDQ'), ('PAGE_N', 'PHAN_DIS', 'PHAN_N'), None],
     'IOQ = sINP + sOUT; RDQ = sINP + sMEMR; PHANTOM* = PAGE* + off')
quad('U_AND', '74AHCT08', 'SN74AHCT08DR', 'C7480',
     [('B_SMEMR', 'INTA_N', 'MEMQ'), ('PAGE_N', 'FDC_N', 'PF_N'), ('PIPE_N', 'SIO_N', 'PS_N'),
      ('WAITCLR_N', 'RST_N', 'ARMCLR_N')], 'MEMQ = sMEMR . sINTA*; the block OR; ARM clear')
quad('U_N1', *NAND, [('B_SINTA', 'B_SINTA', 'INTA_N'), ('PGEQ_N', 'POJ_N', 'PGSEL'), ('PGSEL', 'MEMQ', 'PAGE_N'),
                     ('PF_N', 'PS_N', 'DECODE')], 'PAGE = MEMQ . (page match + POJ_ARMED); DECODE')
quad('U_N2', *NAND, [('PAGE_N', 'FDC_N', 'BLK1'), ('FDC_N', 'PIPE_N', 'NOTSIO'), ('PAGE_N', 'NOTSIO', 'BLK0'),
                     ('ARM', 'DECODE', 'WAIT_N')], 'block code: page 3, FDC 2, pipe 0, 2SIO 1; WAIT = ARM . DECODE')
quad('U_N3', *NAND, [('WAIT_N', 'WAIT_N', 'WAITQ'), ('DECODE', 'RDQ', 'DI_OE1_N'), ('DBIN', 'BUS_PWR', 'DI_OE2_N'),
                     ('PHAN_EN', 'PHAN_EN', 'PHAN_DIS')], 'WAITQ; the DI driver enables; PHANTOM switch')


# -- the flip-flops.  ARM: set by pSYNC's rise, cleared by /WAIT_CLR or reset.  ROM_ON and POJ_ARMED take their switches as
# reset ends (RST_N's rise clocks them), then the RP's pulses clear them.
def dual_ff(key, first, second, desc):
    """74ACT74: each = (D, clock, clear*, Q, Q*), preset* held high; None = spare."""
    pins = {7: 'GND', 14: LOGIC_RAIL}
    for (d_pad, ck_pad, clr_pad, pre_pad, q_pad, qn_pad), nets_ in zip(((2, 3, 1, 4, 5, 6), (12, 11, 13, 10, 9, 8)),
                                                                      (first, second)):
        nets_ = nets_ or ('GND', 'GND', LOGIC_RAIL, NO_CONNECT, NO_CONNECT)
        pins.update({d_pad: nets_[0], ck_pad: nets_[1], clr_pad: nets_[2], q_pad: nets_[3], qn_pad: nets_[4],
                     pre_pad: LOGIC_RAIL})
    add('U', '74xx:74HC74', '74ACT74', FOOTPRINT('TSSOP-14_4.4x5mm_P0.65mm'), pins, mpn='SN74ACT74PWR', lcsc='C2652834',
        desc=desc, key=key, datasheet=TI_URL % 'sn74act74')
    decoupling(key, LOGIC_RAIL)


dual_ff('U_FF1', (LOGIC_RAIL, 'PSYNC', 'ARMCLR_N', 'ARM', NO_CONNECT), None, 'ARM: a bus cycle has started')
dual_ff('U_FF2', ('BOOT_EN', 'RST_N', 'ROMOFF_N', NO_CONNECT, 'ROMON_N'),
        ('POJ_EN', 'RST_N', 'POJCLR_N', NO_CONNECT, 'POJ_N'), 'ROM_ON and POJ_ARMED')
# the RP's three pulses idle high: with the RP still starting, a decoded cycle waits instead of reading rubbish
for _net, _key in (('WAITCLR_N', 'R_WCLR'), ('ROMOFF_N', 'R_ROFF'), ('POJCLR_N', 'R_POJC')):
    resistor('10k', RP_RAIL, _net, desc='idle high while the RP starts', key=_key)
# BUS_PWR: +8 V present, 100k / 47k (2.2 V at 7 V, 3.5 V at 11 V: AHCT VIH 2.0 V), filtered; the DI driver stays off without it
resistor('100k', 'BUS_8V_F', 'BUS_PWR', desc='bus power sense', key='R_BPH')
resistor('47k', 'BUS_PWR', 'GND', desc='bus power sense', key='R_BPL')
capacitor('100nF', 'BUS_PWR', desc='bus power sense filter', key='C_BP')

# -- the glue's lines to the RP at 3.3 V
receiver245('U_RS', [('B_SINP', 'RP_SINP'), ('B_SOUT', 'RP_SOUT'), ('B_SMEMR', 'RP_SMEMR'), ('WAITQ', 'RP_WAITQ'),
                     ('BLK0', 'RP_BLK0'), ('BLK1', 'RP_BLK1'), ('BUS_PINTE', 'RP_PINTE'), ('DIP_Q', 'RP_DIPQ')],
            'status, WAITQ, the block code, PINTE and the switches to the RP, 3.3 V')
for _net in ('WAITQ', 'DECODE', 'PAGE_N', 'ARM'):
    test_pad(_net, _net, desc='bring-up pad: ' + _net, key='TP_' + _net)
capacitor('22uF', LOGIC_RAIL, desc='glue bulk', key='C_GLBULK')

# =========================================================================
sheet('rp-core')
# activity LED on GP47 (s100_card.h S100_PIN_LED); red, so a 3.3 V pin lights it (~2 mA)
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
# neither chip's reset drives the other's.  It does not reset the S-100 machine.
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
add('U', '%s:ESP32-S3-WROOM-1_Fn' % LIB, 'ESP32-S3-WROOM-1U-N16R8', FOOTPRINT('ESP32-S3-WROOM-1U'), s3_pins,
    mpn='ESP32-S3-WROOM-1U-N16R8', lcsc='C3013946', desc='FujiNet core (fujiversal-s100); its U.FL port takes the '
    'antenna lead to the rear panel',
    key='U_S3')
capacitor('22uF', '+3V3', desc='S3 bulk (WiFi TX bursts)', key='C_S3BULK')
capacitor('100nF', '+3V3', desc='S3 decoupling', key='C_S3')
resistor('10k', '+3V3', 'S3_EN', desc='EN pull-up', key='R_EN')
capacitor('1uF', 'S3_EN', desc='EN power-on delay', key='C_EN')
SW('S3_RST', 'S3_EN', 'ESP32-S3 EN', key='SW_S3EN')
SW('S3_BOOT', 'S3_IO0', 'ESP32-S3 BOOT (IO0); button A', key='SW_S3BOOT')
SW('BTN_B', 'BTN_B', 'button B (S3 IO14)', key='SW_BTNB')
resistor('10k', '+3V3', 'BTN_B', desc='button B pull-up', key='R_BTNB')
add('J', '%s:MicroSD_TF015' % LIB, 'microSD', FOOTPRINT('TF-SMD_TF-015'),
    {1: 'SD_DAT2', 2: 'SD_CS', 3: 'SD_MOSI', 4: '+3V3', 5: 'SD_SCK', 6: 'GND',
     7: 'SD_MISO', 8: 'SD_DAT1', 9: 'SD_CD', 10: 'GND', 11: 'GND', 12: 'GND', 13: 'GND'},
    mpn='TF-015', lcsc='C113206', desc='microSD push-push, SPI mode', key='J_SD')
res_array('4x10k', ['SD_CS', 'SD_MISO', 'SD_DAT1', 'SD_DAT2'], '+3V3', desc='SD pull-ups', key='RN_SD')
# TF-015 card-detect: open with no card, closed to the shell (GND) with a card in
resistor('10k', '+3V3', 'SD_CD', desc='card-detect pull-up (low = card present)', key='R_SDCD')
capacitor('10uF', '+3V3', desc='microSD supply', key='C_SD')
# the status LEDs: GPIO LEDs, active low (anode to +3V3 through 1k, cathode to the pin: ~1 mA)
resistor('1k', '+3V3', 'LED_WIFI_A', desc='WiFi LED series', key='R_LWIFI')
add('D', 'Device:LED', 'green', FOOTPRINT('LED_0603_1608Metric'), {1: 'LED_WIFI', 2: 'LED_WIFI_A'},
    mpn='KT-0603YG', lcsc='C2289', desc='WiFi LED (S3 IO2, active low)', key='D_WIFI')
resistor('1k', '+3V3', 'LED_BUS_A', desc='bus LED series', key='R_LBUS')
add('D', 'Device:LED', 'red', FOOTPRINT('LED_0603_1608Metric'), {1: 'LED_BUS', 2: 'LED_BUS_A'},
    mpn='KT-0603R', lcsc='C2286', desc='bus activity LED (S3 IO1, active low)', key='D_BUS')
# WS2812B-2020-V6 (Worldsemi, LCSC C52917434 data sheet): VDD 3.3-5.3 V, VIH 0.55 x VDD = 2.89 V at 5.25 V: the S3's
# guaranteed VOH (0.8 x 3.26 V = 2.61 V) is short of it, so its data goes through a 74AHCT1G32 on +5V (TTL VIH 2.0 V,
# VOH >= 3.8 V; B tied low) -- as FujiNet-ZX / ISA Rev0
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
    mpn='TYPE-C-31-M-12', lcsc='C165948', desc='bench power + S3 programming / console', key='J_USB')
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
# Two sources: the bus's +8 V (unregulated: 7 V to 11 V average, peaks to 25 V, IEEE 696 2.7.1) through a resettable fuse and
# a 24 V TVS into an AP63205 (3.8-32 V in, 5 V 2 A buck: no heat sink where a 7805 would burn 3 W), and USB-C's VBUS on
# the bench.  Both meet in a TPS2116 power mux in priority mode, as FujiNet-ISA Rev0: the bus (VIN1, PR1 = 33k / 10k:
# valid above ~4.3 V) wins; reverse current blocked both ways.
add('F', 'Device:Polyfuse', '1.1A 33V', FOOTPRINT('Fuse_1812_4532Metric'), {1: 'BUS_8V', 2: 'BUS_8V_F'},
    mpn='SMD1812P110TF/33', lcsc='C495358', desc='+8 V resettable fuse, 1.1 A hold / 1.95 A trip, 33 V', key='F_BUS')
add('D', 'Device:D_Zener', 'SMBJ24A', FOOTPRINT('D_SMB'), {1: 'BUS_8V_F', 2: 'GND'}, mpn='SMBJ24A', lcsc='C123819',
    desc='+8 V clamp (24 V stand-off; the buck takes 32 V)', key='D_TVS')
capacitor('10uF/50V', 'BUS_8V_F', desc='5 V buck input (datasheet C1)', key='C_5IN1')
capacitor('10uF/50V', 'BUS_8V_F', desc='5 V buck input', key='C_5IN2')
capacitor('100nF', 'BUS_8V_F', desc='5 V buck input HF (50 V)', key='C_5INHF')
add('U', 'Regulator_Switching:AP63205WU', 'AP63205WU', FOOTPRINT('TSOT-23-6'),
    {1: 'BUCK5', 2: 'BUS_8V_F', 3: 'BUS_8V_F', 4: 'GND', 5: 'SW5', 6: 'BST5'}, mpn='AP63205WU-7', lcsc='C2071056',
    desc='+8 V to 5 V, 2 A synchronous buck, 1.1 MHz', key='U_BUCK5',
    datasheet='https://www.diodes.com/assets/Datasheets/AP63200-AP63201-AP63203-AP63205.pdf')
capacitor('100nF', 'BST5', 'SW5', desc='5 V buck bootstrap', key='C_BST5')
add('L', 'Device:L', '4.7uH', FOOTPRINT('L_Sunlord_SWPA6045S'), {1: 'SW5', 2: 'BUCK5'}, mpn='SWPA6045S4R7MT',
    lcsc='C78804', desc='5 V buck inductor (datasheet: 4.7 uH)', key='L_BUCK5')
capacitor('22uF', 'BUCK5', desc='5 V buck output', key='C_5OUT1')
capacitor('22uF', 'BUCK5', desc='5 V buck output', key='C_5OUT2')
add('F', 'Device:Polyfuse', '1.1A', FOOTPRINT('Fuse_1206_3216Metric'), {1: 'VBUS', 2: 'VBUS_F'},
    mpn='SMD1206B110TFT', lcsc='C269119', desc='VBUS resettable fuse, 1.1 A hold / 2.2 A trip', key='F_VBUS')
add('U', 'Power_Management:TPS2116DRL', 'TPS2116', FOOTPRINT('SOT-583-8'),
    {1: 'GND', 2: '+5V', 3: 'BUCK5', 4: 'MUX_PR1', 5: 'BUCK5', 6: 'VBUS_F', 7: '+5V', 8: NO_CONNECT},
    mpn='TPS2116DRLR', lcsc='C3235557', desc='power mux, priority mode: the bus (VIN1) over USB (VIN2)',
    key='U_MUX', datasheet='https://www.ti.com/lit/ds/symlink/tps2116.pdf')
resistor('33k', 'BUCK5', 'MUX_PR1', desc='PR1 divider: VIN1 valid above 1.0 V x 43 / 10 = 4.3 V', key='R_PR1H')
resistor('10k', 'MUX_PR1', 'GND', desc='PR1 divider', key='R_PR1L')
capacitor('1uF', 'BUCK5', desc='mux VIN1 (datasheet: 1 uF)', key='C_MUX1')
capacitor('1uF', 'VBUS_F', desc='mux VIN2 (datasheet: 1 uF)', key='C_MUX2')
capacitor('22uF', '+5V', desc='+5V bulk (mux output; buck and LDO input)', key='C_5VBULK')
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
# RP rail: a fast LDO (AP2112K: ~20 us start-up) off +5V, so the RP and the LVC buffers come up
# together and first
add('U', 'Regulator_Linear:AP2112K-3.3', 'AP2112K-3.3', FOOTPRINT('SOT-23-5'),
    {1: '+5V', 2: 'GND', 3: '+5V', 4: NO_CONNECT, 5: RP_RAIL},
    mpn='AP2112K-3.3TRG1', lcsc='C51118', desc='RP2354B + bus buffers 3.3V LDO, 600mA, fast start',
    key='U_LDO')
capacitor('1uF', '+5V', desc='LDO input', key='C_LDOIN')
capacitor('1uF', RP_RAIL, desc='LDO output', key='C_LDOOUT')
test_pad('BUS_8V', 'BUS_8V', desc='bring-up pad: the bus +8 V', key='TP_8V')
test_pad('BUCK5', 'BUCK5', desc='bring-up pad: 5 V from the bus', key='TP_BUCK5')
test_pad('VBUS', 'VBUS', desc='bring-up pad: USB VBUS', key='TP_VBUS')
test_pad('+5V', '+5V', desc='bring-up pad: +5V (the mux output)', key='TP_5V')
test_pad(RP_RAIL, '+3V3_RP', desc='bring-up pad: +3V3_RP (RP LDO)', key='TP_3V3')
test_pad('+3V3', '+3V3', desc='bring-up pad: +3V3 (buck: S3 side)', key='TP_3V3S3')

# PWR_FLAGs: nets whose drivers are passive pins (the card edge, the USB-C, the fuses, the inductors)
PWR_FLAG_NETS = ['GND', 'VBUS', 'BUS_8V', 'BUS_8V_F', 'BUCK5', '+3V3', 'DVDD', 'VREG_AVDD']
# nets drawn as power symbols (global, never prefixed)
RAIL_NETS = ['GND', 'VBUS', 'BUS_8V', 'BUS_8V_F', '+5V', '+3V3', RP_RAIL, 'DVDD']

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
