"""FujiNet-BBC Rev0 (RP2354B + ESP32-S3, a card on the BBC Micro's 1MHz bus) -- the single source of truth.

Every part, value, footprint, MPN, LCSC code and pin->net assignment lives here.  gen_sch.py,
gen_pcb.py and export.py import it; the KiCad files are generated output.  check_nets.py does NOT
import it: it reads the netlist and the firmware contract (docs/bbc_card.h) and checks one against the other.

The card sits on the desk at the end of a 34-way ribbon from the 1MHz bus of a BBC Model B, B+ or Master 128 (an
Electron reaches it through an add-on that provides the same bus, such as the AP5; the Master Compact has no 1MHz bus).
J1 takes that ribbon; J2, wired pin for pin, carries the bus on to the next device (Acorn AN003 asks every 1MHz bus
peripheral for one).  Every bus line meets a 3.3 V LVC part at J1 (5 V-tolerant inputs, Ioff), then the RP2354B, which
serves FRED (&FC00-&FCFF) and JIM (&FD00-&FDFF) from a PIO core, and the ESP32-S3.  The RP reaches the S3 two ways:
its native USB (the classic fujiversal link: RP = CDC device, S3 = host) and its UART1 with RTS / CTS (the link
fujinet-nio's FUJIBUS_LINK_UART profile takes).  The bus carries no power: the card runs from USB-C or a lead from
the BBC's auxiliary power output, through a TPS2116 power mux (the BBC's lead first), neither feeding the other.

The bus (Acorn Application Note 003 "1MHz Bus", Issue 1, 1992, BBC B / B+ / Master 128; the Master Service Manual's
PL5 table and Acorn AN238 agree; MAME src/devices/bus/bbc/1mhzbus/1mhzbus.h too; tools/audit/bus_pinout.py checks it):
  odd pins 1-17 and pin 26 0V, 2 R/W, 4 1MHzE, 6 NNMI, 8 NIRQ, 10 NPGFC, 12 NPGFD, 14 NRST, 16 Analogue In,
  18-25 D0-D7, 27-34 A0-A7.  No power: "No power may be drawn from the BBC Microcomputer" (AN003).
  A0-A7 come through the BBC's 74LS244 (IC71, always on), D0-D7 through its 74LS245 (IC72, on only while NPGFC or
  NPGFD is low, its direction R/W); NIRQ and NNMI are open collector with 3k3 pull-ups; NRST is an output only;
  Analogue In is the audio amplifier's input, 9k, 3 V RMS for full volume.  No more than one LS-TTL load per line:
  the card's pull-downs are 330k (15 uA at 5 V, under an LS input's 20 uA high-level load).

Timing (AN003 Fig. 1, ns): address and R/W set-up before 1MHzE rises 300 min, hold 30; NPGFC / NPGFD set-up 250,
hold 30; write data valid within 150 of the rise, held 50 after the fall; read data wanted 200 before the fall, held
30 after it.  NPGFC / NPGFD are a raw address decode and glitch; a CPU access that starts while 1MHzE is high is
addressed twice (AN003 section 5).  So the firmware takes an access only when its select was low at 1MHzE's rise.
The card drives D0-D7 only while 1MHzE is high and lets go 36-88 ns after it falls, in hardware (the data '245's OE*
from DRIVE and a delayed copy of 1MHzE): the read hold met, and with the BBC off there is no 1MHzE, so the card cannot
drive an unpowered machine (tools/audit/bus_logic.py, tools/audit/margins.py).

Firmware contract (docs/bbc_card.h, shipped with this board; no firmware exists yet):
  A0-A7 GP0-7, D0-D7 GP8-15, E_N 16 (1MHzE inverted, Schmitt), R/W 17, NPGFC 18, NPGFD 19, NRST 20 (Schmitt), DRIVE 21
  (data '245 DIR; OE* in hardware), IRQ_PULL 22 and NMI_PULL 23 (open drain to NIRQ / NNMI, each behind an open
  solder jumper), AUD_PWM 24 (PWM4 A, RC-filtered to Analogue In behind an open jumper), the S3 link on UART1: TX 36,
  RX 37, CTS 38, RTS 39; debug UART0 TX 44 / RX 45, LED 47.  The hot inputs sit in GPIO0-20: one sio_hw->gpio_in read.
  Registers: DATA / STATUS / CONTROL in FRED at &FCD8 by default (set in firmware, no switch: AN003's user range
  &FCC0-&FCFE, clear of MAME's 1MHz bus devices and of the Electron AP5's Tube at &FCE0-&FCEF); JIM paging through
  &FCFF reserved for 256-byte sector transfers later.

Circuit provenance: the RP2354B core, its regulator corner and the rp-core drawing are FujiNet-ZX / StudioII / O2
Rev0's; the ESP32-S3 half, the USB-C and the power chain are FujiNet-TRS80M1 Rev0's, as the C1P, ISA and ZX cards took
them; the TPS2116 power mux and the solder jumpers are FujiNet-ISA Rev0's; the pipeline is FujiNet-ZX Rev0's.
"""

LIB = 'FujiNet-BBC'
PROJECT = 'FujiNet-BBC-Rev0'
NO_CONNECT = None  # explicit no-connect

SHEETS = [  # (file stem, title, page) -- in signal-flow order, the BBC side first
    ('bbc-bus', 'BBC 1MHz bus: J1, receivers, data buffer, glue, J2', 2),
    ('rp-core', 'RP2354B: GPIO, core, RUN, SWD, S3 links', 3),
    ('fujinet', 'FujiNet (ESP32-S3), microSD, LEDs, buttons', 4),
    ('usb', 'USB-C + CP2102N', 5),
    ('power', 'Power: aux input, power mux, S3 buck, RP LDO', 6),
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

# ---- the bus: J1 (from the BBC) and J2 (the feed-through) alike -----------------------------------------------
# pin -> (net, symbol pin name).  Pin numbers are the IDC header's (odd row / even row, pin 1 at the key's left
# looking into the header; a straight ribbon joins pin n to pin n).
BUS_PIN = {2: ('BBC_RNW', 'R/~{W}'), 4: ('BBC_E', '1MHzE'), 6: ('BBC_NNMI', '~{NMI}'), 8: ('BBC_NIRQ', '~{IRQ}'),
           10: ('BBC_NPGFC', '~{PGFC}'), 12: ('BBC_NPGFD', '~{PGFD}'), 14: ('BBC_NRST', '~{RST}'),
           16: ('BBC_AIN', 'Analogue In')}
BUS_PIN.update({18 + idx: ('BBC_D%d' % idx, 'D%d' % idx) for idx in range(8)})
BUS_PIN.update({27 + idx: ('BBC_A%d' % idx, 'A%d' % idx) for idx in range(8)})
BUS_PIN.update({pin: ('GND', '0V') for pin in list(range(1, 18, 2)) + [26]})
assert sorted(BUS_PIN) == list(range(1, 35))
BUS_GND_PINS = sorted(pin for pin, (net, _unused) in BUS_PIN.items() if net == 'GND')
BUS_NET_PIN = {net: pin for pin, (net, _unused) in BUS_PIN.items() if net != 'GND'}
bus_order = lambda net: BUS_NET_PIN[net]

# ---- the receivers and the data buffer -----------------------------------------------------------------------
# '245 channel k: A pin 2 + k, B pin 18 - k.
CH245 = [(2 + kdx, 18 - kdx) for kdx in range(8)]
ADDR = ['BBC_A%d' % idx for idx in range(8)]
DATA = ['BBC_D%d' % idx for idx in range(8)]
# 74LVC2G17 (DBV, SOT-23-6): (input pin, output pin) per Schmitt channel; VCC 5, GND 2
CH2G17 = [(1, 6), (3, 4)]
# the Schmitt channels: (input net, RP-side net), two to a package; the third package's second channel is the spare
# (input to GND, output open).  1MHzE itself goes through the 74LVC1G14 (inverted: E_N); the third package's first
# channel squares up E_N's delayed copy (E_N_RC -> E_N_DLY) for the data buffer's OE*.
STROBES = [('BBC_RNW', 'RP_RNW'), ('BBC_NPGFC', 'RP_PGFC_N'), ('BBC_NPGFD', 'RP_PGFD_N'), ('BBC_NRST', 'RP_RST_N'),
           ('E_N_RC', 'E_N_DLY')]
STROBE_PKGS = [('U_CT%d' % (kdx + 1), STROBES[2 * kdx:2 * kdx + 2]) for kdx in range(3)]
# 74LVC2G07 (DCK): (input pin, open-drain output pin) per channel
CH2G07 = [(1, 6), (3, 4)]

rp_of = lambda num: 'RP_' + num[4:]          # BBC_A0 -> RP_A0 (the RP's side of a buffered line)
ds_of = lambda num: 'BBC_DS' + num[5:]       # BBC_D0 -> BBC_DS0 (the data line between its series R and the '245)

# GPIO map (docs/bbc_card.h): (RP-side net, GPIO)
RP_LINES = ([('RP_A%d' % idx2, idx2) for idx2 in range(8)] + [('RP_D%d' % idx2, 8 + idx2) for idx2 in range(8)] +
            [('RP_E_N', 16), ('RP_RNW', 17), ('RP_PGFC_N', 18), ('RP_PGFD_N', 19), ('RP_RST_N', 20), ('DRIVE', 21),
             ('IRQ_PULL', 22), ('NMI_PULL', 23), ('AUD_PWM', 24),
             ('LINK_RP_TX', 36), ('LINK_S3_TX', 37), ('LINK_S3_RTS', 38), ('LINK_RP_RTS', 39)])
RP_GPIO_NET = {gitem: NO_CONNECT for gitem in RP_GPIO_PIN}
RP_GPIO_NET.update({gitem: num for num, gitem in RP_LINES})
RP_GPIO_NET.update({44: 'DBG_TX', 45: 'DBG_RX', 47: 'RP_LED'})
assert len(RP_GPIO_NET) == 48 and set(RP_GPIO_NET) == set(RP_GPIO_PIN)
GPIO_OF = {num: gitem for num, gitem in RP_LINES}
# the RP's GPIOs in five symbol units on the rp-core sheet: A0-A7, D0-D7 + DRIVE, the bus inputs, the bus outputs
# (IRQ / NMI pulls, audio), the S3 link + debug + LED (and the spares)
RP_UNIT_GPIOS = {1: list(range(8)),
                 2: list(range(8, 16)) + [21],
                 3: [16, 17, 18, 19, 20],
                 4: [22, 23, 24]}
RP_UNIT_GPIOS[5] = [gitem for gitem in sorted(RP_GPIO_PIN) if not any(gitem in gpio for gpio in RP_UNIT_GPIOS.values())]
RP_CORE_UNIT = 6
# the hot signals sit in GPIO0-20, one sio_hw->gpio_in read (bbc_card.h)
assert all(gitem <= 20 for num, gitem in RP_LINES if num.startswith(('RP_A', 'RP_D', 'RP_E', 'RP_RNW', 'RP_PG', 'RP_RST')))
# the link is UART1's function on GP36-39 (RP2350 datasheet, GPIO function table: F2 = UART1 TX / RX / CTS / RTS)
assert [GPIO_OF[num] for num in ('LINK_RP_TX', 'LINK_S3_TX', 'LINK_S3_RTS', 'LINK_RP_RTS')] == [36, 37, 38, 39]

# ESP32-S3-WROOM-1 module pad -> function (pads per the KiCad symbol)
S3_PAD = {'GND': [1, 40, 41], '3V3': 2, 'EN': 3, 'IO4': 4, 'IO5': 5, 'IO6': 6,
          'IO7': 7, 'IO15': 8, 'IO16': 9, 'IO17': 10, 'IO18': 11, 'IO8': 12,
          'IO19': 13, 'IO20': 14, 'IO3': 15, 'IO46': 16, 'IO9': 17, 'IO10': 18,
          'IO11': 19, 'IO12': 20, 'IO13': 21, 'IO14': 22, 'IO21': 23,
          'IO47': 24, 'IO48': 25, 'IO45': 26, 'IO0': 27, 'IO35': 28,
          'IO36': 29, 'IO37': 30, 'IO38': 31, 'IO39': 32, 'IO40': 33,
          'IO41': 34, 'IO42': 35, 'RXD0': 36, 'TXD0': 37, 'IO2': 38, 'IO1': 39}
# The fujiversal on-cart S3 map (SD 38-41, card detect 42, UART0 43/44, LED strip 48, the RP's USB on IO19 / IO20,
# RUN / BOOTSEL forcing on IO4 / IO5), as FujiNet-ZX Rev0, plus what fujinet-nio takes: the RP link UART on IO17 (TX)
# / IO18 (RX) / IO15 (RTS) / IO16 (CTS), button A = IO0 (BOOT), button B on IO14, and two GPIO LEDs (active low, as
# NIO's led_manager drives them): WiFi on IO2, bus on IO1.  IO35-37 stay free (the N16R8's octal PSRAM).
S3_NET = {'EN': 'S3_EN', 'IO0': 'S3_IO0', 'IO4': 'RUN_CTL', 'IO5': 'BOOTSEL_CTL',
          'IO19': 'USB_DM', 'IO20': 'USB_DP', 'IO38': 'SD_MOSI', 'IO39': 'SD_SCK',
          'IO40': 'SD_MISO', 'IO41': 'SD_CS', 'IO42': 'SD_CD', 'IO48': 'LED_STRIP',
          'RXD0': 'S3_RXD', 'TXD0': 'S3_TXD',
          'IO17': 'LINK_S3_TX', 'IO18': 'LINK_RP_TX', 'IO15': 'LINK_S3_RTS', 'IO16': 'LINK_RP_RTS',
          'IO14': 'BTN_B', 'IO2': 'LED_WIFI', 'IO1': 'LED_BUS'}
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
CAP = {'15pF': (C0603, 'CL10C150JB8NNNC', 'C1644'),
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
       'SN74LVC2G07DCKR': 'Texas Instruments', 'SN74LVC1G08DBVR': 'Texas Instruments',
       'SN74LVC1G14DBVR': 'Texas Instruments', 'SN74AHCT1G32DBVR': 'Texas Instruments',
       'TPS2116DRLR': 'Texas Instruments', 'SMD1206B110TFT': 'Brightking', 'SMD1206B075TF/16': 'Brightking',
       'BH254V-34P': 'XFCN', 'B2B-XH-A(LF)(SN)': 'JST'}
for _part in list(RES.values()) + list(RES0402.values()):
    MFR.setdefault(_part[0], 'UNI-ROYAL')

# gates drawn by sch_layout.gate(): ((input pins), output pin) per gate
GATE_PINS = {'74LVC1G08': [((1, 2), 4)], '74AHCT1G32': [((1, 2), 4)], '74LVC1G14': [((2,), 4)]}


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


TI_245 = 'https://www.ti.com/lit/ds/symlink/sn74lvc245a.pdf'
TI_2G17 = 'https://www.ti.com/lit/ds/symlink/sn74lvc2g17.pdf'
TI_2G07 = 'https://www.ti.com/lit/ds/symlink/sn74lvc2g07.pdf'
AN003 = 'https://chrisacorns.computinghistory.org.uk/docs/Acorn/AN/003.pdf'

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
           mpn='RP2354B', lcsc='C39843328', desc='RP2350B + 2MB flash in package; serves FRED and JIM on the 1MHz bus',
           key='U_RP', datasheet='https://datasheets.raspberrypi.com/rp2350/rp2350-datasheet.pdf')

# =========================================================================
sheet('bbc-bus')
# -- J1: the ribbon from the BBC's 1MHz bus; J2: the feed-through, pin for pin.  XFCN BH254V-34P, a 2 x 17 shrouded
# (box) header, 2.54 mm, keyed, vertical: the standard 34-way IDC socket on a straight ribbon plugs in one way only.
_bus = {pin: net for pin, (net, _unused) in BUS_PIN.items()}
add('J', '%s:BBC_1MHz_Bus' % LIB, '1MHz bus', FOOTPRINT('IDC-Header_2x17_P2.54mm_Vertical_BH254V'), dict(_bus),
    mpn='BH254V-34P', lcsc='C48687631',
    desc='1MHz bus in: 2 x 17 shrouded header, keyed, for the 34-way ribbon from the BBC (pin n to pin n)',
    key='J_BBC', datasheet=AN003)
add('J', '%s:BBC_1MHz_Bus' % LIB, '1MHz bus out', FOOTPRINT('IDC-Header_2x17_P2.54mm_Vertical_BH254V'), dict(_bus),
    mpn='BH254V-34P', lcsc='C48687631',
    desc='1MHz bus feed-through: J1 pin for pin, for the next device on the bus (AN003 section 3)',
    key='J_THRU', datasheet=AN003)

# -- A0-A7: a 74LVC245A, A -> B (DIR high, OE low, always on), each input pulled down by 330k to GND: defined with the
# ribbon out, and no back-feed into +3V3_RP when the BBC is on and the card has no power
pins = {1: RP_RAIL, 10: 'GND', 19: 'GND', 20: RP_RAIL}
for (first2, second), line2 in zip(CH245, ADDR):
    pins[first2], pins[second] = line2, rp_of(line2)
add('U', '%s:74LVC245A_Fn' % LIB, '74LVC245A', FOOTPRINT('TSSOP-20_4.4x6.5mm_P0.65mm'), pins,
    mpn='SN74LVC245APWR', lcsc='C7848', desc='address receiver A0-A7 (A -> B, always on)', key='U_AB', datasheet=TI_245)
capacitor('100nF', RP_RAIL, desc='U_AB decoupling', key='C_AB')
res_array('4x330k', ADDR[:4], 'GND', desc='address pull-downs (ribbon out; 15 uA at 5 V, under one LS load)',
          key='RN_A1')
res_array('4x330k', ADDR[4:], 'GND', desc='address pull-downs (ribbon out; 15 uA at 5 V, under one LS load)',
          key='RN_A2')

# -- D0-D7: 74LVC245A, A = the RP, B = the bus through 33R (damping on the ribbon).  DIR = DRIVE (GP21; 1 = onto the
# bus), 4.7k pull-down (under RP2350-E9's 8.2k).  OE* = DB_OE_N = DRIVE . E_N_DLY (74LVC1G08): with DRIVE low the
# '245 listens (bus -> RP) in every cycle; with DRIVE high it drives only while 1MHzE is high and lets go when the
# delayed E_N rises, 36-88 ns after 1MHzE falls, whatever the firmware is doing (tools/audit/bus_logic.py, margins.py)
pins = {1: 'DRIVE', 10: 'GND', 19: 'DB_OE_N', 20: RP_RAIL}
for (first2, second), line2 in zip(CH245, DATA):
    pins[first2], pins[second] = rp_of(line2), ds_of(line2)
add('U', '%s:74LVC245A_Fn_BA' % LIB, '74LVC245A', FOOTPRINT('TSSOP-20_4.4x6.5mm_P0.65mm'), pins,
    mpn='SN74LVC245APWR', lcsc='C7848', desc='data transceiver D0-D7 (DIR = DRIVE, OE* = DRIVE . E_N_DLY)',
    key='U_DB', datasheet=TI_245)
capacitor('100nF', RP_RAIL, desc='U_DB decoupling', key='C_DB')
series_array('4x33R', [(num, ds_of(num)) for num in DATA[:4]], desc='data series (damping on the ribbon)', key='RS_D1')
series_array('4x33R', [(num, ds_of(num)) for num in DATA[4:]], desc='data series (damping on the ribbon)', key='RS_D2')
res_array('4x330k', DATA[:4], 'GND', desc='data pull-downs (ribbon out)', key='RN_D1')
res_array('4x330k', DATA[4:], 'GND', desc='data pull-downs (ribbon out)', key='RN_D2')
resistor('4.7k', 'DRIVE', 'GND', desc='DRIVE pull-down: the data buffer listens through reset', key='R_DRIVE')
add('U', '74xGxx:74LVC1G08', '74LVC1G08', FOOTPRINT('SOT-23-5'),
    {1: 'DRIVE', 2: 'E_N_DLY', 3: 'GND', 4: 'DB_OE_N', 5: RP_RAIL},
    mpn='SN74LVC1G08DBVR', lcsc='C7666', desc='data transceiver OE* = DRIVE . E_N_DLY', key='U_DOE',
    datasheet='https://www.ti.com/lit/ds/symlink/sn74lvc1g08.pdf')
capacitor('100nF', RP_RAIL, desc='74LVC1G08 decoupling', key='C_DOE')

# -- 1MHzE: a 74LVC1G14 Schmitt inverter (5 V-tolerant input) -> E_N, the RP's clock input (GP16), undelayed.  E_N also
# charges 56 pF through 1k (E_N_RC: tau 56 ns) into a Schmitt channel (E_N_DLY): the data buffer's late release.
add('U', '74xGxx:74LVC1G14', '74LVC1G14', FOOTPRINT('SOT-23-5'),
    {1: NO_CONNECT, 2: 'BBC_E', 3: 'GND', 4: 'RP_E_N', 5: RP_RAIL},
    mpn='SN74LVC1G14DBVR', lcsc='C7835', desc='1MHzE Schmitt receiver, inverted (E_N)', key='U_E',
    datasheet='https://www.ti.com/lit/ds/symlink/sn74lvc1g14.pdf')
capacitor('100nF', RP_RAIL, desc='74LVC1G14 decoupling', key='C_E')
resistor('1k', 'RP_E_N', 'E_N_RC', desc='E_N delay (1k x 56 pF): the data buffer lets go 36-88 ns after 1MHzE falls',
         key='R_EDLY')
capacitor('56pF', 'E_N_RC', desc='E_N delay (C0G)', key='C_EDLY')

# -- R/W, NPGFC, NPGFD, NRST and the delayed E_N: five Schmitt channels (three 74LVC2G17, the last channel spare); the
# bus inputs pulled down by 330k (E included, on the same array)
for key, chans in STROBE_PKGS:
    pins = {2: 'GND', 5: RP_RAIL}
    for (first2, ypos), (n_in, n_out) in zip(CH2G17, chans):
        pins[first2], pins[ypos] = n_in, n_out
    if len(chans) == 1:                         # the spare channel: input held low, output open
        pins[CH2G17[1][0]], pins[CH2G17[1][1]] = 'GND', NO_CONNECT
    add('U', '%s:74LVC2G17_Fn' % LIB, '74LVC2G17', FOOTPRINT('SOT-23-6'), pins,
        mpn='SN74LVC2G17DBVR', lcsc='C10429', desc='Schmitt receivers: ' + ', '.join(num for num, _unused in chans),
        key=key, datasheet=TI_2G17)
    capacitor('100nF', RP_RAIL, desc='%s decoupling' % key, key='C_' + key[2:])
res_array('4x330k', ['BBC_E', 'BBC_RNW', 'BBC_NPGFC', 'BBC_NPGFD'], 'GND',
          desc='1MHzE / R/W / select pull-downs (ribbon out)', key='RN_CT')
resistor('330k', 'BBC_NRST', 'GND', desc='NRST pull-down (ribbon out)', key='R_RSTPD')
capacitor('10uF', RP_RAIL, desc='bus-buffer bulk (+3V3_RP)', key='C_BUFBULK')

# -- NIRQ and NNMI: open drain, low only (74LVC2G07, 5 V-tolerant outputs), onto the BBC's own 3k3 pull-ups, each
# through a solder jumper that ships OPEN (interrupts are for later firmware; Disc and Econet lean on NMI).  4.7k
# pull-downs on the inputs.
add('U', '%s:74LVC2G07_Fn' % LIB, '74LVC2G07', FOOTPRINT('SOT-363_SC-70-6'),
    {1: 'IRQ_PULL', 2: 'GND', 3: 'NMI_PULL', 4: 'NMI_HOOK', 5: RP_RAIL, 6: 'IRQ_HOOK'},
    mpn='SN74LVC2G07DCKR', lcsc='C7849', desc='NIRQ and NNMI open-drain drivers (low only)', key='U_IRQ',
    datasheet=TI_2G07)
capacitor('100nF', RP_RAIL, desc='74LVC2G07 decoupling', key='C_IRQ')
resistor('4.7k', 'IRQ_PULL', 'GND', desc='IRQ_PULL pull-down: off through reset', key='R_IRQPD')
resistor('4.7k', 'NMI_PULL', 'GND', desc='NMI_PULL pull-down: off through reset', key='R_NMIPD')
jumper('IRQ_HOOK', 'BBC_NIRQ', 'IRQ', 'NIRQ hook (GP22): open as shipped', key='JP_IRQ')
jumper('NMI_HOOK', 'BBC_NNMI', 'NMI', 'NNMI hook (GP23): open as shipped', key='JP_NMI')

# -- Analogue In (pin 16): GP24's PWM -> 1k / 10 nF (16 kHz low-pass) -> 1 uF -> 10k to GND -> a solder jumper (OPEN as
# shipped) -> the BBC's audio amplifier input (9k; 3 V RMS is full volume: the PWM's 3.3 V p-p is at most ~1.2 V RMS)
resistor('1k', 'AUD_PWM', 'AUD_RC', desc='audio PWM low-pass (series)', key='R_AUD')
capacitor('10nF', 'AUD_RC', desc='audio PWM low-pass (16 kHz)', key='C_AUDF')
capacitor('1uF', 'AUD_RC', 'AUD_OUT', desc='audio DC block', key='C_AUDB')
resistor('10k', 'AUD_OUT', 'GND', desc='audio output bias / load (Hardware Guide 6.2: 10k on pin 16 stops the buzz)',
         key='R_AUDB')
jumper('AUD_OUT', 'BBC_AIN', 'AUDIO', 'Analogue In hook (GP24 PWM): open as shipped', key='JP_AUD')

# -- the logic-analyser header (not fitted): the bus inputs and the buffer controls, a ground beside each, for a 2x10
# probe lead (README "Bring-up")
LA_NETS = ['RP_E_N', 'RP_RNW', 'RP_PGFC_N', 'RP_PGFD_N', 'DRIVE', 'DB_OE_N', 'E_N_DLY', 'RP_A0', 'RP_D0', 'RP_D7']
la_pins = {2 * idx + 1: net for idx, net in enumerate(LA_NETS)}
la_pins.update({2 * idx + 2: 'GND' for idx in range(10)})
add('J', '%s:LA_Probe_2x10' % LIB, 'LA probe', FOOTPRINT('PinHeader_2x10_P2.54mm_Vertical_SMD'), la_pins,
    desc='logic-analyser header (DNP): E_N, R/W, PGFC, PGFD, DRIVE, OE*, E_N_DLY, A0, D0, D7 (RP side); even pins GND',
    bom=False, dnp=True, key='J_LA')

# =========================================================================
sheet('rp-core')
# activity LED on GP47 (bbc_card.h BBC_LED_PIN); red, so a 3.3 V pin lights it (~2 mA)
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
# neither chip's reset drives the other's.  It does not reset the BBC (BREAK does).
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
    mpn='ESP32-S3-WROOM-1-N16R8', lcsc='C2913202', desc='FujiNet core (fujinet-nio, or fujiversal-bbc later)',
    key='U_S3')
capacitor('22uF', '+3V3', desc='S3 bulk (WiFi TX bursts)', key='C_S3BULK')
capacitor('100nF', '+3V3', desc='S3 decoupling', key='C_S3')
resistor('10k', '+3V3', 'S3_EN', desc='EN pull-up', key='R_EN')
capacitor('1uF', 'S3_EN', desc='EN power-on delay', key='C_EN')
SW('S3_RST', 'S3_EN', 'ESP32-S3 EN', key='SW_S3EN')
SW('S3_BOOT', 'S3_IO0', 'ESP32-S3 BOOT (IO0); NIO button A', key='SW_S3BOOT')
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
# NIO's status LEDs: GPIO LEDs, active low (anode to +3V3 through 1k, cathode to the pin: ~1 mA)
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
    mpn='TYPE-C-31-M-12', lcsc='C165948', desc='power (with the aux lead) + S3 programming / console', key='J_USB')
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
# Two sources, the 1MHz bus carrying none: a lead from the BBC's auxiliary power output (Model B: the 6-way AMP on the
# PSU's case under the machine, +5V at 1.25 A for every add-on together -- Service Manual Fig. 10; the card takes about
# 0.5 A at its peaks) into J_AUX, and USB-C's VBUS.  Each through a resettable fuse into a TPS2116 power mux in
# priority mode, as FujiNet-ISA Rev0: the BBC's lead (VIN1, PR1 = 33k / 10k: valid above ~4.3 V) wins, USB (VIN2)
# runs the card on the bench or on an Electron.  Reverse current blocked both ways: USB never back-feeds the BBC, nor
# the BBC the USB host.
add('J', 'Connector_Generic:Conn_01x02', 'AUX 5V', FOOTPRINT('JST_XH_B2B-XH-A_1x02_P2.50mm_Vertical'),
    {1: 'AUX_5V', 2: 'GND'}, mpn='B2B-XH-A(LF)(SN)', lcsc='C158012',
    desc='+5V in from the BBC\'s auxiliary power output (a made-up lead: README "Power"); pin 1 +5V, pin 2 0V',
    key='J_AUX')
add('F', 'Device:Polyfuse', '0.75A', FOOTPRINT('Fuse_1206_3216Metric'), {1: 'AUX_5V', 2: 'AUX_5V_F'},
    mpn='SMD1206B075TF/16', lcsc='C269118', desc='aux +5V resettable fuse, 0.75 A hold / 1.5 A trip (under the BBC\'s '
    '1.25 A aux rating)', key='F_AUX')
add('F', 'Device:Polyfuse', '1.1A', FOOTPRINT('Fuse_1206_3216Metric'), {1: 'VBUS', 2: 'VBUS_F'},
    mpn='SMD1206B110TFT', lcsc='C269119', desc='VBUS resettable fuse, 1.1 A hold / 2.2 A trip', key='F_VBUS')
add('U', 'Power_Management:TPS2116DRL', 'TPS2116', FOOTPRINT('SOT-583-8'),
    {1: 'GND', 2: '+5V', 3: 'AUX_5V_F', 4: 'MUX_PR1', 5: 'AUX_5V_F', 6: 'VBUS_F', 7: '+5V', 8: NO_CONNECT},
    mpn='TPS2116DRLR', lcsc='C3235557', desc='power mux, priority mode: the BBC\'s aux +5V (VIN1) over USB (VIN2)',
    key='U_MUX', datasheet='https://www.ti.com/lit/ds/symlink/tps2116.pdf')
resistor('33k', 'AUX_5V_F', 'MUX_PR1', desc='PR1 divider: VIN1 valid above 1.0 V x 43 / 10 = 4.3 V', key='R_PR1H')
resistor('10k', 'MUX_PR1', 'GND', desc='PR1 divider', key='R_PR1L')
capacitor('1uF', 'AUX_5V_F', desc='mux VIN1 (datasheet: 1 uF)', key='C_MUX1')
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
# RP rail: a fast LDO (AP2112K: ~20 us start-up) off +5V, so the RP and the bus buffers come up
# together and first
add('U', 'Regulator_Linear:AP2112K-3.3', 'AP2112K-3.3', FOOTPRINT('SOT-23-5'),
    {1: '+5V', 2: 'GND', 3: '+5V', 4: NO_CONNECT, 5: RP_RAIL},
    mpn='AP2112K-3.3TRG1', lcsc='C51118', desc='RP2354B + bus buffers 3.3V LDO, 600mA, fast start',
    key='U_LDO')
capacitor('1uF', '+5V', desc='LDO input', key='C_LDOIN')
capacitor('1uF', RP_RAIL, desc='LDO output', key='C_LDOOUT')
test_pad('VBUS', 'VBUS', desc='bring-up pad: USB VBUS', key='TP_VBUS')
test_pad('AUX_5V', 'AUX_5V', desc='bring-up pad: the BBC\'s aux +5V', key='TP_AUX')
test_pad('+5V', '+5V', desc='bring-up pad: +5V (the mux output)', key='TP_5V')
test_pad(RP_RAIL, '+3V3_RP', desc='bring-up pad: +3V3_RP (RP LDO)', key='TP_3V3')
test_pad('+3V3', '+3V3', desc='bring-up pad: +3V3 (buck: S3 side)', key='TP_3V3S3')


# PWR_FLAGs: nets whose drivers are passive pins (VBUS and AUX_5V the connectors, +3V3 the inductor; +5V is the
# mux's VOUT, a power output)
PWR_FLAG_NETS = ['GND', 'VBUS', 'AUX_5V', '+3V3', 'DVDD', 'VREG_AVDD']
# nets drawn as power symbols (global, never prefixed)
RAIL_NETS = ['GND', 'VBUS', 'AUX_5V', '+5V', '+3V3', RP_RAIL, 'DVDD']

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
