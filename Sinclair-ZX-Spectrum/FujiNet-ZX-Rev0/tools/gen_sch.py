#!/usr/bin/env python3
"""Generate the FujiNet-ZX Rev0 schematic (root + 6 sheets) from design.py.

design.py says what connects to what; sch_layout.py says how each sheet is
drawn: parts placed left to right in signal-flow order (the cartridge edge on
the left) and joined by wires, rails as power symbols, and hierarchical
labels where a net leaves a sheet, wired on the root's block diagram
(sch_draw.py has the conventions).  Each sheet is connectivity-checked
while it is drawn (sch_draw.Sheet.check), the hierarchy against design.py
(check_hierarchy: every net that crosses sheets leaves each of its sheets on
a hierarchical label and every label has its sheet pin), and the written
schematic once more through kicad-cli's netlist against design.py, net by
net, names included (the last element of KiCad's /sheet/NET path).  Symbols come from
tools/symcache.sexpr (stock KiCad symbols as flattened by eeschema, see
harvest_symbols.py) plus the project library, which this script also
(re)writes: FujiNet-ZX.kicad_sym.  The sheet list in the .kicad_pro is
kept in step.  (The drawing toolkit and the S3 / USB / power sheets are FujiNet-StudioII Rev0's.)

Usage: python3 tools/gen_sch.py      (writes into the project directory)
"""
import os, sys, uuid, copy, json, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexpr import parse, dump, find, findall, Q
import design as design
import sch_draw

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.dirname(HERE)
DATE = '2026-12-14'
TITLE = 'FujiNet ZX Spectrum Rev0'
COMMENT2 = 'CERN-OHL-W-2.0; RP2350 regulator corner: Raspberry Pi RP2350A minimal design (MIT)'
COMMENT3 = 'Rev0 2026-12-14: RP2354B + ESP32-S3 on the ZX Spectrum edge; pins: pico/zxspectrum zx_card.h'
COMMENT4 = 'Edge: MAME spectrum/exp.h, 48K / 128K / +3 manuals (tools/audit/edge_pinout.py)'
NAMESPACE = uuid.UUID('5b1e6f20-9a43-4c1d-8e57-3d0a7c9b2002')   # the ZX Rev0 namespace


def uid(*args):
    return Q(str(uuid.uuid5(NAMESPACE, '/'.join(map(str, args)))))


def font(size=1.27):
    return ['effects', ['font', ['size', size, size]]]


def hidden():
    return ['effects', ['font', ['size', 1.27, 1.27]], ['hide', 'yes']]


# ---------------------------------------------------------------------------
# project-library symbols
def _unit(name, unit, left, right=(), bottom=(), top=(), width=15.24, tb_x=0, pitch=2.54, tb_pitch=2.54):
    """One unit's body and pins (lib coordinates, y up): left/right/bottom/top are lists of
    (number, name, etype[, shape]); None in a list leaves a gap of one pitch.  Every pin end on
    the 2.54 grid (w a multiple of 5.08, pitches multiples of 2.54).  Returns (body, pins, box)."""
    num2 = max(len(left), len(right), 1)
    y_start = ((num2 - 1) // 2) * pitch
    top_y = y_start + pitch
    bot_y = y_start - num2 * pitch
    half = width / 2
    body = ['symbol', Q('%s_%d_1' % (name, unit)) if unit else Q(name + '_0_1'),
            ['rectangle', ['start', -half, top_y], ['end', half, bot_y],
             ['stroke', ['width', 0.254], ['type', 'default']], ['fill', ['type', 'background']]]]
    pins = []

    def pin(num, name, e_top, xpos, ypos, ang, shape='line'):
        pins.append(['pin', e_top, shape, ['at', xpos, ypos, ang], ['length', 2.54],
                     ['name', Q(name), font()], ['number', Q(str(num)), font()]])
    for idx, elem in enumerate(left):
        if elem:
            pin(*elem[:3], -half - 2.54, y_start - idx * pitch, 0, *elem[3:])
    for idx, elem in enumerate(right):
        if elem:
            pin(*elem[:3], half + 2.54, y_start - idx * pitch, 180, *elem[3:])
    for idx, elem in enumerate(bottom):
        if elem:
            xpos = tb_x - ((len(bottom) - 1) // 2) * tb_pitch + idx * tb_pitch
            pin(*elem[:3], xpos, bot_y - 2.54, 90, *elem[3:])
    for idx, elem in enumerate(top):
        if elem:
            xpos = tb_x - ((len(top) - 1) // 2) * tb_pitch + idx * tb_pitch
            pin(*elem[:3], xpos, top_y + 2.54, 270, *elem[3:])
    return body, pins, (top_y, bot_y)


def box_symbol(name, ref, value, footprint, desc, left, right=(), bottom=(), top=(), width=15.24, tb_x=0, datasheet='',
               pitch=2.54, tb_pitch=2.54):
    """A single-unit project symbol (see _unit)."""
    body, pins, (top_y, bot_y) = _unit(name, 0, left, right, bottom, top, width, tb_x, pitch, tb_pitch)
    return ['symbol', Q(name), ['pin_names', ['offset', 1.016]], ['exclude_from_sim', 'no'],
            ['in_bom', 'yes'], ['on_board', 'yes'],
            ['property', Q('Reference'), Q(ref), ['at', 0, top_y + 1.27, 0], font()],
            ['property', Q('Value'), Q(value), ['at', 0, bot_y - 5.08, 0], font()],
            ['property', Q('Footprint'), Q(footprint), ['at', 0, 0, 0], hidden()],
            ['property', Q('Datasheet'), Q(datasheet), ['at', 0, 0, 0], hidden()],
            ['property', Q('Description'), Q(desc), ['at', 0, 0, 0], hidden()],
            body, ['symbol', Q(name + '_1_1')] + pins]


def multi_symbol(name, ref, value, footprint, desc, units, datasheet=''):
    """A project symbol with several units (not interchangeable): units = [dict(left=, right=,
    bottom=, top=, width=, tb_x=, pitch=, tb_pitch=)], unit 1 first."""
    out = ['symbol', Q(name), ['pin_names', ['offset', 1.016]], ['exclude_from_sim', 'no'],
           ['in_bom', 'yes'], ['on_board', 'yes'],
           ['property', Q('Reference'), Q(ref), ['at', 0, 2.54, 0], font()],
           ['property', Q('Value'), Q(value), ['at', 0, -2.54, 0], font()],
           ['property', Q('Footprint'), Q(footprint), ['at', 0, 0, 0], hidden()],
           ['property', Q('Datasheet'), Q(datasheet), ['at', 0, 0, 0], hidden()],
           ['property', Q('Description'), Q(desc), ['at', 0, 0, 0], hidden()],
           ['property', Q('ki_locked'), Q(''), ['at', 0, 0, 0], hidden()]]
    for idx, spec in enumerate(units, 1):
        body, pins, _unused = _unit(name, idx, **spec)
        body[1] = Q('%s_%d_1' % (name, idx))
        body += pins
        out.append(body)
    return out


# The RP2354B in six units, all on the rp-core sheet (KiCad's MCU_RaspberryPi:RP2354B pin names and numbers,
# checked by verify_pin_tables; the stacked hidden supply pins unstacked so each wires to its own capacitor):
#   units 1-5: the 48 GPIOs, one unit per bus group (sch_layout.RP_LEFT: the buses from c1p-bus land on their
#           left sides); unit 5 the DIP switches (left), LED, debug UART and the spare GPIOs (right)
#   unit 6: supplies, the core regulator, crystal, RUN, SWD, USB, QSPI
from sch_layout import RP_LEFT, RP_RIGHT


def stock_pins(stock):
    pins = {}
    for sub in findall(stock, 'symbol'):
        for pin in findall(sub, 'pin'):
            pins[str(find(pin, 'number')[1])] = (str(find(pin, 'name')[1]), str(pin[1]))
    return pins


# unit 6's sides as on FujiNet-StudioII / O2 Rev0 (the same drawing and pins), in 2.54 mm slots (None =
# an empty slot):
#   top     IOVDD 76, QSPI_SS (BOOTSEL), the QSPI pins, QSPI_IOVDD, USB_OTP_VDD, USB D+/D-, then the
#           core regulator: VREG_FB, VREG_VIN, VREG_LX, VREG_AVDD
#   right   IOVDD 60, ADC_AVDD, DVDD 51, IOVDD 50 / 41
#   bottom  IOVDD 24 / 29, XIN, XOUT, DVDD 32, SWD, RUN, grounds      left  IOVDD 5, DVDD 10, IOVDD 15
def _slots(spec):
    out = []
    for pin, gap in spec:
        out += [pin] + [None] * gap
    return out[:-1] if out and out[-1] is None else out


RP_B_TOP = _slots([(76, 6), (75, 3), (74, 0), (73, 0), (72, 0), (71, 0), (70, 3), (69, 6), (68, 6), (67, 2),
                   (66, 4), (65, 3), (64, 6), (63, 4), (61, 0)])
RP_B_RIGHT = _slots([(60, 6), (59, 6), (51, 6), (50, 6), (41, 0)])
RP_B_BOTTOM = _slots([(24, 6), (29, 6), (30, 4), (31, 6), (32, 6), (33, 3), (34, 3), (35, 8), (62, 2), (81, 0)])
RP_B_LEFT = _slots([(5, 6), (10, 6), (15, 0)])


def sym_w(top, pitch=2.54, margin=5.08):
    """The narrowest body (a multiple of 5.08) that holds a top row of len(top) slots."""
    import math
    need = (len(top) - 1) * pitch + 2 * margin
    return math.ceil(need / 5.08) * 5.08


def rp_split_symbol(stock):
    """FujiNet-C1P:RP2354B_Split from the stock symbol's pins."""
    pins = stock_pins(stock)
    gpio = {key: str(val) for key, val in design.RP_GPIO_PIN.items()}
    used = set()

    def pin_of(num, power=False):
        num = str(num)
        used.add(num)
        name, e_top = pins[num]
        if power and e_top == 'passive':      # the stock symbol stacks these hidden behind a visible one
            e_top = 'power_in'
        return (num, name, e_top)
    units = []
    for unit in sorted(design.RP_UNIT_GPIOS):
        left = [pin_of(gpio[gitem]) if gitem is not None else None for gitem in RP_LEFT.get(unit, [])]
        right = [pin_of(gpio[gitem]) if gitem is not None else None for gitem in RP_RIGHT.get(unit, [])]
        drawn = {gitem for gitem in RP_LEFT.get(unit, []) + RP_RIGHT.get(unit, []) if gitem is not None}
        assert drawn == set(design.RP_UNIT_GPIOS[unit]), (unit, sorted(drawn ^ set(design.RP_UNIT_GPIOS[unit])))
        units.append(dict(left=left, right=right, top=[], bottom=[], width=25.4 if unit < 5 else 30.48, tb_x=0))
    sup = lambda lst: [pin_of(num, True) if num is not None else None for num in lst]
    units.append(dict(top=sup(RP_B_TOP), right=sup(RP_B_RIGHT), bottom=sup(RP_B_BOTTOM),
                      left=sup(RP_B_LEFT), width=sym_w(RP_B_TOP), tb_pitch=2.54))
    assert len(units) == design.RP_CORE_UNIT
    assert used == set(pins), sorted(set(pins) - used)
    return multi_symbol('RP2354B_Split', 'U', 'RP2354B', design.FOOTPRINT('QFN-80-1EP_10x10mm_P0.4mm_EP3.4x3.4mm'),
                        'RP2354B (RP2350B + 2 MB flash), KiCad MCU_RaspberryPi:RP2354B pins in six units: '
                        '1-5 = GPIO0-47 by bus group, 6 = supplies / regulator / crystal / RUN / SWD / USB / QSPI',
                        units, datasheet='https://datasheets.raspberrypi.com/rp2350/rp2350-datasheet.pdf')


# J1 / J2: the socket onto the Spectrum's edge and the through-port fingers, each in units (sch_layout.J1_UNITS /
# J2_UNITS, in Sinclair's pad names B1-B28 upper, A1-A28 lower: the lines by buffer group, then the straight-through
# lines, the grounds and one unit per glued line).  J1's pins carry the socket's own pad numbers (design.J1_PAD) and
# Sinclair's names, plus a last unit for its spare and key positions (no connect); J2's pins are the finger names.
# J2's through units face left, toward J1's.
from sch_layout import J1_UNITS, J2_UNITS, J2_FACE


def edge_symbol(name, value, descr, footprint, units, faces, number=lambda pnt: pnt, extra=None):
    used, spec = [], []
    for unit in sorted(units):
        ents = [(number(pnt), design.EDGE[pnt][1], 'passive') if pnt else None for pnt in units[unit]]
        used += [pnt for pnt in units[unit] if pnt]
        wide = 25.4 if unit >= 5 else 15.24
        spec.append(dict(left=ents if faces(unit) == 'L' else [], right=ents if faces(unit) == 'R' else [], top=[],
                         bottom=[], width=wide, tb_x=0))
    assert sorted(used) == sorted(design.EDGE), sorted(set(design.EDGE) ^ set(used))
    if extra:
        spec.append(extra)
    return multi_symbol(name, 'J', value, design.FOOTPRINT(footprint), descr, spec, datasheet=design.ZX_DS)


def edge_symbols():
    no_conn = lambda pads, what: [(pad, '%s %s' % (what, design.J1_NAME.get(pad, 'pos %d' % ((int(pad) + 1) // 2 - 1))),
                                   'no_connect')
                                  for pad in pads]
    spare = [(pad, 'spare (sawn off)', 'no_connect') for pad in design.J1_SPARE_PADS]
    key = [(pad, 'key (position 5)', 'no_connect') for pad in design.J1_KEY_PADS]
    socket = edge_symbol('ZX_Socket_ER60', 'ZX edge socket',
                         'Socket onto the ZX Spectrum\'s rear edge (WingTAT ER60BGFBK, 30 positions, on the underside): '
                         'pins by the socket\'s pad numbers, named by Sinclair\'s edge pads (B = upper contacts, A = '
                         'lower); units by buffer group, then straight-through lines; the last unit the spare positions '
                         'sawn off and the key position (no connect)',
                         'ZX_Socket_ER60BGFBK', J1_UNITS, lambda unit: 'R', number=lambda pnt: design.J1_PAD[pnt],
                         extra=dict(left=[], right=spare + key, top=[], bottom=[], width=25.4, tb_x=0))
    fingers = edge_symbol('ZX_Edge', 'ZX through-port',
                          'ZX Spectrum through-port: the card\'s rear edge (gold fingers), Sinclair pad names; units as '
                          'J1\'s, the through units facing left', 'ZX_Edge_28_North', J2_UNITS, J2_FACE)
    return socket, fingers


def _box(name, value, footprint, datasheet, desc, left, right, bottom, width, pitch=5.08, top=()):
    body, pins, (top_y, bot_y) = _unit(name, 0, left, right, bottom, top, width=width, tb_x=0, pitch=pitch,
                                       tb_pitch=2.54)
    return ['symbol', Q(name), ['pin_names', ['offset', 1.016]], ['exclude_from_sim', 'no'],
            ['in_bom', 'yes'], ['on_board', 'yes'],
            ['property', Q('Reference'), Q('U'), ['at', 0, top_y + 1.27, 0], font()],
            ['property', Q('Value'), Q(value), ['at', 0, bot_y - 7.62, 0], font()],
            ['property', Q('Footprint'), Q(design.FOOTPRINT(footprint)), ['at', 0, 0, 0], hidden()],
            ['property', Q('Datasheet'), Q(datasheet), ['at', 0, 0, 0], hidden()],
            ['property', Q('Description'), Q(desc), ['at', 0, 0, 0], hidden()],
            body, ['symbol', Q(name + '_1_1')] + pins], pins


# The 74LVC245A by function (74xx:74HC245 pin names and numbers), channel for channel at 5.08 mm (a line
# and its pull-up between each), in two drawings: 74LVC245A_Fn with the A port on the left (the
# address receivers: the bus in on A) and 74LVC245A_Fn_BA with the B port on the left (the data
# transceiver: the bus on B).  The foot, left to right: VCC, GND, /OE (CE), DIR -- DIR nearest the RP.
def buf_symbol(stock, b_to_a=False):
    pins = stock_pins(stock)
    pin_of = lambda num, e_top=None: (str(num), pins[str(num)][0], e_top or pins[str(num)][1])
    # the data transceiver's channels run reversed (design.py: B8 = D7 west on the board), so its drawing lists them
    # 8 down to 1 and the rows stay in edge order like the address receivers'
    chans = list(reversed(design.CH245)) if b_to_a else design.CH245
    a_side = [pin_of(first) for first,
              second in chans] + [None]      # an empty slot: the foot's names clear the last channel
    b_side = [pin_of(second) for first, second in chans] + [None]
    left, right = (b_side, a_side) if b_to_a else (a_side, b_side)
    bottom = [pin_of(20, 'power_in'), None, pin_of(10, 'power_in'), None, pin_of(19), None, pin_of(1)]
    name = '74LVC245A_Fn_BA' if b_to_a else '74LVC245A_Fn'
    sym, pins2 = _box(name, '74LVC245A', 'TSSOP-20_4.4x6.5mm_P0.65mm',
                      'https://www.ti.com/lit/ds/symlink/sn74lvc245a.pdf',
                      'Octal bus transceiver, 5V-tolerant at 3.3V (74xx:74HC245 pins by function, %s port on the '
                      'left): A->B (DIR) high = A to B, CE (/OE) low = enabled' % ('B' if b_to_a else 'A'),
                      left, right, bottom, width=20.32)
    assert {str(find(pnt, 'number')[1]) for pnt in pins2} == set(pins)
    return sym


# The 74LVC2G17 / 74LVC3G07 as one box each (74xGxx pin numbers and types; the stock symbols draw
# each gate as its own unit): inputs left, outputs right, channel for channel at 5.08 mm; VCC and GND
# on the foot
def g2s_symbol(stock):
    """74LVC2G17 in three units, one Schmitt channel each (input left, output right) and the supply: every channel
    is drawn on its own line, the supply apart (the package's two channels need not sit together)."""
    pins = stock_pins(stock)
    pin_of = lambda num, name: (str(num), name, pins[str(num)][1])
    units = [dict(left=[pin_of(first, '%dA' % (idx + 1))], right=[pin_of(ypos, '%dY' % (idx + 1))], top=[], bottom=[],
                  width=10.16)
             for idx, (first, ypos) in enumerate(design.CH2G17)]
    units.append(dict(left=[], right=[], top=[pin_of(5, 'VCC')], bottom=[pin_of(2, 'GND')], width=10.16))
    assert {pnt[0] for unit in units for kval in ('left', 'right', 'top', 'bottom') for pnt in unit[kval]} == set(pins)
    return multi_symbol('74LVC2G17_Fn', 'U', '74LVC2G17', design.FOOTPRINT('SOT-23-6'),
                        'Dual Schmitt-trigger buffer, 5V-tolerant inputs (74xGxx:74LVC2G17 pins): units 1-2 the '
                        'channels, 3 the supply', units, datasheet='https://www.ti.com/lit/ds/symlink/sn74lvc2g17.pdf')


def g2_symbol(stock):
    """74LVC2G07 as one box: the open-drain outputs left (toward the bus), the inputs right (from the RP)."""
    pins = stock_pins(stock)
    pin_of = lambda num, name: (str(num), name, pins[str(num)][1])
    right = [pin_of(first, '%dA' % (idx + 1)) for idx, (first, ypos) in enumerate(design.CH2G07)] + [None]
    left = [pin_of(ypos, '%dY' % (idx + 1)) for idx, (first, ypos) in enumerate(design.CH2G07)] + [None]
    sym, pins2 = _box('74LVC2G07_Fn', '74LVC2G07', 'SOT-363_SC-70-6',
                      'https://www.ti.com/lit/ds/symlink/sn74lvc2g07.pdf',
                      'Dual buffer, open-drain outputs, 5V-tolerant (74xGxx:74LVC2G07 pins in one box): the outputs '
                      'on the left, toward the bus',
                      left, right, [pin_of(5, 'VCC'), None, pin_of(2, 'GND')], width=10.16)
    assert {str(find(pnt, 'number')[1]) for pnt in pins2} == set(pins)
    return sym


def de9_symbol():
    """The DE9 plug with its pins to the right, in the order the 74LVC165's inputs take them (5.08 mm apart)."""
    right = [(6, 'FIRE', 'passive'), (1, 'UP', 'passive'), (2, 'DOWN', 'passive'), (3, 'LEFT', 'passive'),
             (4, 'RIGHT', 'passive'), (5, 'NC (paddle)', 'passive'), (7, '+5V', 'passive'), (8, 'GND', 'passive'),
             (9, 'NC (paddle)', 'passive')]
    return box_symbol('DE9_Male', 'J', 'Kempston', design.FOOTPRINT('DE9_Male_RA_CONNFLY_DS1037'),
                      'DE9 plug, Atari joystick pinout (1 up, 2 down, 3 left, 4 right, 6 fire, 7 +5V, 8 GND); '
                      'shell on pins 10 / 11', left=[], right=right,
                      bottom=[(10, 'SH', 'passive'), (11, 'SH', 'passive')], width=15.24, pitch=5.08)


def sr_symbol(stock):
    """The 74LVC165 (74xx:74HC165's pins) with its eight parallel inputs and SER on the left, 5.08 mm apart, in the
    order the ports sheet draws them; the controls on top, the serial outputs on the right."""
    pins = stock_pins(stock)
    pin_of = lambda num, name, e_top=None: (str(num), name, e_top or pins[str(num)][1])
    left = [pin_of(10, 'SER'), pin_of(11, 'A'), pin_of(12, 'B'), pin_of(13, 'C'), pin_of(14, 'D'), pin_of(3, 'E'),
            pin_of(4, 'F'), pin_of(5, 'G'), pin_of(6, 'H')]
    right = [pin_of(9, 'QH'), pin_of(7, '~{QH}')]
    top = [pin_of(16, 'VCC', 'power_in'), None, pin_of(1, '~{PL}'), pin_of(2, 'CP'), pin_of(15, '~{CE}')]
    sym, pins2 = _box('74LVC165_Fn', '74LVC165A', 'TSSOP-16_4.4x5mm_P0.65mm',
                      'https://www.ti.com/lit/ds/symlink/sn74lvc165a.pdf',
                      '8-bit parallel-load shift register (74xx:74HC165 pins): inputs A-H and SER left, load / clock / '
                      'inhibit on top, QH right; H is shifted out first', left, right, [pin_of(8, 'GND', 'power_in')],
                      width=15.24, pitch=5.08, top=top)
    assert {str(find(pnt, 'number')[1]) for pnt in pins2} == set(pins)
    return sym


def dip3_symbol():
    left = [(1, '1', 'passive'), (2, '2', 'passive'), (3, '3', 'passive')]
    right = [(6, '', 'passive'), (5, '', 'passive'), (4, '', 'passive')]
    return box_symbol('SW_DIP_x03_Fn', 'SW', 'DIP', design.FOOTPRINT('SW_DIP_SPSTx03_SMD_P2.54mm_HX'),
                      '3-way DIP switch, switch k joins pins k and 7-k; drawn 5.08 mm apart', left=left, right=right,
                      width=10.16, pitch=5.08)


def jack_symbol():
    left = [(3, 'TIP', 'passive'), (1, 'SLEEVE', 'passive'), (2, 'NC', 'passive'), (4, 'NC', 'passive'),
            (5, 'NC', 'passive')]
    return box_symbol('AudioJack3_PJ307C', 'J', 'EAR', design.FOOTPRINT('AudioJack3_PJ-307C'),
                      '3.5 mm jack, BOOMELE PJ-307C: sleeve on pad 1, tip assumed on pad 3', left=left, width=15.24)


# The logic-analyser header (Connector_Generic:Conn_02x10_Odd_Even's pins) in ten units, one per probed
# line: the signal (odd pin) on the left, its ground (the even pin beside it) on the right, a slim body
# that sits in the row under the line it taps
def probe_symbol(stock):
    pins = stock_pins(stock)
    out = ['symbol', Q('LA_Probe_2x10'), ['pin_names', ['offset', 0.508]], ['exclude_from_sim', 'no'],
           ['in_bom', 'no'], ['on_board', 'yes'],
           ['property', Q('Reference'), Q('J'), ['at', 0, 2.54, 0], font()],
           ['property', Q('Value'), Q('LA probe'), ['at', 0, -2.54, 0], font()],
           ['property', Q('Footprint'), Q(design.FOOTPRINT('PinHeader_2x10_P2.54mm_Vertical_SMD')), ['at', 0, 0, 0],
            hidden()],
           ['property', Q('Datasheet'), Q(''), ['at', 0, 0, 0], hidden()],
           ['property', Q('Description'), Q('2x10 2.54 mm logic-analyser header (Connector_Generic:'
                                            'Conn_02x10_Odd_Even pins), one unit per probed line: odd = signal, '
                                            'even = its ground'), ['at', 0, 0, 0], hidden()],
           ['property', Q('ki_locked'), Q(''), ['at', 0, 0, 0], hidden()]]
    for unit in range(1, 11):
        sig, gnd = str(2 * unit - 1), str(2 * unit)
        body = ['symbol', Q('LA_Probe_2x10_%d_1' % unit),
                ['rectangle', ['start', -2.54, 1.016], ['end', 2.54, -1.016],
                 ['stroke', ['width', 0.254], ['type', 'default']], ['fill', ['type', 'background']]]]
        for num, xpos, ang in ((sig, -5.08, 0), (gnd, 5.08, 180)):
            body.append(['pin', pins[num][1], 'line', ['at', xpos, 0, ang], ['length', 2.54],
                         ['name', Q(''), font()], ['number', Q(num), font(1.0)]])
        out.append(body)
    return out



# The USB-C receptacle as it sits on the power sheet's right edge: VBUS on top (to its rail and
# shunts along the top of the page), CC1 / CC2 and the two D- / D+ pairs facing left, grounds below;
# the stock symbol's stacked VBUS and GND pins stacked again, hidden.
def usbc_symbol(stock):
    pins = {}
    for sub in findall(stock, 'symbol'):
        for pin in findall(sub, 'pin'):
            pins[str(find(pin, 'number')[1])] = (str(find(pin, 'name')[1]), str(pin[1]))
    pin_of = lambda num: (num,) + pins[num] if num else None
    left = [pin_of(num) for num in ('A5', None, None, 'B5', None, None, None, 'A7', 'B7', None, 'A6', 'B6', None, 'A8',
                                    'B8',
                                    None, None)]
    body, pins2, (top_y, bot_y) = _unit('USB_C_USB2.0_16P_Fn', 0, left, (), [pin_of('A1'), None, pin_of('SH')],
                                        [pin_of('A4')], width=15.24, tb_x=0, tb_pitch=5.08)
    for main, extra in (('A4', ('A9', 'B4', 'B9')), ('A1', ('A12', 'B1', 'B12'))):
        at_node = find(next(pnt for pnt in pins2 if find(pnt, 'number')[1] == Q(main)), 'at')
        for num in extra:
            pins2.append(['pin', pins[num][1], 'line', list(at_node), ['length', 2.54], ['hide', 'yes'],
                          ['name', Q(pins[num][0]), font()], ['number', Q(num), font()]])
    assert {str(find(pnt, 'number')[1]) for pnt in pins2} == set(pins)
    return ['symbol', Q('USB_C_USB2.0_16P_Fn'), ['pin_names', ['offset', 1.016]], ['exclude_from_sim', 'no'],
            ['in_bom', 'yes'], ['on_board', 'yes'],
            ['property', Q('Reference'), Q('J'), ['at', 0, top_y + 1.27, 0], font()],
            ['property', Q('Value'), Q('USB-C'), ['at', 0, bot_y - 5.08, 0], font()],
            ['property', Q('Footprint'), Q(design.FOOTPRINT('USB_C_Receptacle_HRO_TYPE-C-31-M-12')), ['at', 0, 0, 0],
             hidden()],
            ['property', Q('Datasheet'), Q('https://www.usb.org/sites/default/files/documents/usb_type-c.zip'),
             ['at', 0, 0, 0], hidden()],
            ['property', Q('Description'), Q('USB 2.0-only 16P Type-C receptacle, KiCad '
                                             'Connector:USB_C_Receptacle_USB2.0_16P pins by function'),
             ['at', 0, 0, 0], hidden()],
            body, ['symbol', Q('USB_C_USB2.0_16P_Fn_1_1')] + pins2]


# The ESP32-S3 module by function (KiCad's RF_Module:ESP32-S3-WROOM-1 pin names, numbers and
# types; GND 40 / 41 stacked hidden behind GND 1 as there), each group facing the parts it serves
# on the page: BOOT and the RP2354B's RUN / BOOTSEL / USB on the left, toward the rp-core
# sheet; EN beside 3V3 on top, to its power-on RC and button; the UART to the USB bridge top
# right; the WS2812 and the microSD's SPI lines along the bottom, spaced for the pull-ups between
# them; the 23 spare GPIOs, in GPIO order, down the right.
S3_LEFT = [None, None, None, None, None, None, 'IO0', None, None, None, None, None, None,
           'IO4', 'IO5', None, 'IO20', 'IO19']
S3_RIGHT = ['TXD0', 'RXD0', None] + ['IO%d' % gitem for gitem in (1, 2, 3, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16,
                                                         17, 18, 21, 35, 36, 37, 45, 46, 47)] + [None] * 2
S3_TOP = ['EN', None, None, None, None, None, '3V3']
S3_BOTTOM = ['IO48', None, 'GND', None, 'IO42', None, None, None, None, 'IO41', None, None, None,
             'IO40', None, None, None, 'IO39', None, 'IO38']


def s3_symbol(stock):
    pins = {}
    for sub in findall(stock, 'symbol'):
        for pin in findall(sub, 'pin'):
            pins[str(find(pin, 'number')[1])] = (str(find(pin, 'name')[1]), str(pin[1]))
    by_fn = {}
    for key, pad in design.S3_PAD.items():
        for pin in (pad if isinstance(pad, list) else [pad]):
            by_fn.setdefault(key, []).append(str(pin))
    used = set()

    def pin_of(fname):
        if fname is None:
            return None
        num = by_fn[fname][0]
        used.add(num)
        return (num,) + pins[num]
    body, pins2, (top_y, bot_y) = _unit('ESP32-S3-WROOM-1_Fn', 0, [pin_of(fobj) for fobj in S3_LEFT],
                                        [pin_of(fobj) for fobj in S3_RIGHT],
                                      [pin_of(fobj) for fobj in S3_BOTTOM], [pin_of(fobj) for fobj in S3_TOP], width=55.88, tb_x=-2.54)
    pin_g1 = next(pnt for pnt in pins2 if find(pnt, 'number')[1] == Q('1'))
    for num in by_fn['GND'][1:]:              # 40 and 41: stacked on GND 1, hidden, as in the stock symbol
        used.add(num)
        pins2.append(['pin', pins[num][1], 'line', list(find(pin_g1, 'at')), ['length', 2.54], ['hide', 'yes'],
                      ['name', Q(pins[num][0]), font()], ['number', Q(num), font()]])
    assert used == set(pins), sorted(set(pins) - used)
    return ['symbol', Q('ESP32-S3-WROOM-1_Fn'), ['pin_names', ['offset', 1.016]], ['exclude_from_sim', 'no'],
            ['in_bom', 'yes'], ['on_board', 'yes'],
            ['property', Q('Reference'), Q('U'), ['at', 0, top_y + 1.27, 0], font()],
            ['property', Q('Value'), Q('ESP32-S3-WROOM-1'), ['at', 0, bot_y - 5.08, 0], font()],
            ['property', Q('Footprint'), Q(design.FOOTPRINT('ESP32-S3-WROOM-1')), ['at', 0, 0, 0], hidden()],
            ['property', Q('Datasheet'), Q('https://www.espressif.com/sites/default/files/documentation/'
                                           'esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf'), ['at', 0, 0, 0], hidden()],
            ['property', Q('Description'), Q('ESP32-S3-WROOM-1 module, KiCad RF_Module:ESP32-S3-WROOM-1 pins '
                                             'grouped by function'), ['at', 0, 0, 0], hidden()],
            body, ['symbol', Q('ESP32-S3-WROOM-1_Fn_1_1')] + pins2]


def project_symbols(stock=None):
    socket, fingers = edge_symbols()
    # microSD drawn in the S3's SPI pin order, signals 5.08 apart (room for their names)
    sdcard = box_symbol('MicroSD_TF015', 'J', 'microSD', design.FOOTPRINT('TF-SMD_TF-015'),
                        'microSD push-push socket, SOFNG TF-015 (LCSC C113206); CD closes to the shell with a card in',
                        left=[(8, 'DAT1', 'bidirectional'), None, (1, 'DAT2', 'bidirectional'), None,
                              (3, 'CMD/DI', 'input'), None, (5, 'CLK', 'input'), None,
                              (7, 'DAT0/DO', 'bidirectional'), None, (2, 'DAT3/CS', 'bidirectional'), None,
                              (9, 'CD', 'passive'), None, (4, 'VDD', 'power_in'), (6, 'VSS', 'power_in')],
                        bottom=[(10, 'SH', 'passive'), (11, 'SH', 'passive'),
                                (12, 'SH', 'passive'), (13, 'SH', 'passive')], width=20.32)
    rpx = rp_split_symbol(stock['MCU_RaspberryPi:RP2354B'])
    s3_pins = s3_symbol(stock['RF_Module:ESP32-S3-WROOM-1'])
    usbc = usbc_symbol(stock['Connector:USB_C_Receptacle_USB2.0_16P'])
    buf = buf_symbol(stock['74xx:74HC245'])
    buf_ba = buf_symbol(stock['74xx:74HC245'], b_to_a=True)
    gate3 = g2s_symbol(stock['74xGxx:74LVC2G17'])
    gate2 = g2_symbol(stock['74xGxx:74LVC2G07'])
    len_pos = probe_symbol(stock['Connector_Generic:Conn_02x10_Odd_Even'])
    mine = [socket, fingers, sdcard, rpx, s3_pins, usbc, buf, buf_ba, gate3, gate2, len_pos, de9_symbol(), jack_symbol(), sr_symbol(stock['74xx:74HC165']),
            dip3_symbol()]
    lib = ['kicad_symbol_lib', ['version', 20241209], ['generator', Q('fujinet_gen')],
           ['generator_version', Q('1.0')]] + mine
    open(os.path.join(PRJ, design.LIB + '.kicad_sym'), 'w').write(dump(lib) + '\n')
    cache = {}
    for sval in mine:
        clone = copy.deepcopy(sval)
        clone[1] = Q(design.LIB + ':' + sval[1])
        cache[clone[1]] = clone
    return cache


# ---------------------------------------------------------------------------
def load_symbols():
    tree = parse(open(os.path.join(HERE, 'symcache.sexpr')).read())
    syms = {sval[1]: sval for sval in tree[1:]}
    syms.update(project_symbols(syms))
    return syms


def pin_names(sym):
    """pin number -> name."""
    out = {}
    for sub in findall(sym, 'symbol'):
        for pin in findall(sub, 'pin'):
            out[str(find(pin, 'number')[1])] = str(find(pin, 'name')[1])
    return out


units_of = sch_draw.units_of


def verify_pin_tables(syms):
    """design.py's hand-written pin numbers against the symbols they index."""
    names = pin_names(syms['MCU_RaspberryPi:RP2354B'])
    if pin_names(syms[design.LIB + ':RP2354B_Split']) != names:
        raise SystemExit('RP2354B_Split: pin names differ from the stock RP2354B symbol')
    for key, pin in design.RP_GPIO_PIN.items():
        val = names.get(str(pin), '')
        if not re.match(r'GPIO%d(/|$)' % key, val):
            raise SystemExit('RP_GPIO_PIN: GPIO%d -> pin %d, but the symbol calls that pin %r' % (key, pin, val))
    for pin in design.RP_IOVDD_PINS:
        if names.get(str(pin)) != 'IOVDD':
            raise SystemExit('RP_IOVDD_PINS: pin %d is %r' % (pin, names.get(str(pin))))
    for pin in design.RP_DVDD_PINS:
        if names.get(str(pin)) != 'DVDD':
            raise SystemExit('RP_DVDD_PINS: pin %d is %r' % (pin, names.get(str(pin))))
    if pin_names(syms[design.LIB + ':USB_C_USB2.0_16P_Fn']) != pin_names(syms['Connector:USB_C_Receptacle_USB2.0_16P']):
        raise SystemExit('USB_C_USB2.0_16P_Fn: pin names differ from the stock USB-C symbol')
    names = pin_names(syms['RF_Module:ESP32-S3-WROOM-1'])
    if pin_names(syms[design.LIB + ':ESP32-S3-WROOM-1_Fn']) != names:
        raise SystemExit('ESP32-S3-WROOM-1_Fn: pin names differ from the stock ESP32-S3-WROOM-1 symbol')
    for fname, pad in design.S3_PAD.items():
        for pnt in (pad if isinstance(pad, list) else [pad]):
            val = names[str(pnt)]
            if val != fname and not (fname == 'IO19' and val == 'USB_D-') and not (fname == 'IO20' and val == 'USB_D+'):
                raise SystemExit('S3_PAD: %s -> pad %d, but the symbol calls it %r' % (fname, pnt, val))
    buck = pin_names(syms['Regulator_Switching:TLV62569DBV'])
    for pin, val in ((1, 'EN'), (2, 'GND'), (3, 'SW'), (4, 'VIN'), (5, 'FB')):
        if buck[str(pin)] != val:                 # TLV62569 datasheet 6 (pin functions, DBV)
            raise SystemExit('TLV62569DBV pin %d is %r, want %s' % (pin, buck[str(pin)], val))
    for lib_id, want in (('74xGxx:74LVC1G08', {3: 'GND', 5: 'VCC'}), ('74xGxx:74AHCT1G32', {3: 'GND', 5: 'VCC'}),
                         ('74xGxx:74LVC1G126', {3: 'GND', 5: 'VCC'}),
                         ('74xGxx:74LVC2G17', {2: 'GND', 5: 'VCC'}),
                         ('74xGxx:74LVC2G07', {2: 'GND', 5: 'VCC'}),
                         ('74xx:74HC165', {8: 'GND', 16: 'VCC', 1: '~{PL}', 2: 'CP', 9: 'Q7', 10: 'DS', 15: '~{CE}',
                                           6: 'D7', 11: 'D0'})):
        names = pin_names(syms[lib_id])
        for pin, val in want.items():
            if names[str(pin)] != val:
                raise SystemExit('%s pin %d is %r, want %s' % (lib_id, pin, names[str(pin)], val))
    types = {str(find(pnt, 'number')[1]): str(pnt[1]) for sub in findall(syms['74xGxx:74LVC2G17'], 'symbol')
             for pnt in findall(sub, 'pin')}
    for first, ypos in design.CH2G17:                        # SN74LVC2G17 DBV: 1A 1, 1Y 6, 2A 3, 2Y 4
        if (types[str(first)], types[str(ypos)]) != ('input', 'output'):
            raise SystemExit('74LVC2G17 channel %d -> %d is %s -> %s' % (first, ypos, types[str(first)],
                                                                         types[str(ypos)]))
    names = pin_names(syms['74xx:74HC245'])
    for idx, (first, second) in enumerate(design.CH245):        # SN74LVC245A: A1-A8 on 2-9, B1-B8 on 18-11
        if (names[str(first)], names[str(second)]) != ('A%d' % idx, 'B%d' % idx):
            raise SystemExit('74HC245 channel %d: pins %d / %d are %r / %r' % (idx, first, second, names[str(first)],
                                                                               names[str(second)]))


# ---------------------------------------------------------------------------
def field(name, value, pos, rot, hide=False, mirror=None):
    """A property at an absolute position; text kept horizontal on rotated symbols.
    pos's justification is as seen on the sheet; eeschema applies the symbol's
    own flip to it, so a 90/180-degree or y-mirrored symbol gets it swapped."""
    xpos, ypos, jdx = pos
    if jdx and ((rot in (90, 180)) != (mirror == 'y')):
        jdx = {'left': 'right', 'right': 'left'}[jdx]
    eff = ['effects', ['font', ['size', 1.27, 1.27]]]
    if jdx:
        eff.append(['justify', jdx])
    if hide:
        eff.append(['hide', 'yes'])
    return ['property', Q(name), Q(value), ['at', xpos, ypos, 90 if rot in (90, 270) else 0], eff]


def serialize(sheet, title, root_uuid, sheet_uuid, pwr):
    """sch_draw.Sheet -> kicad_sch tree.  pwr: running #PWR / #FLG counter (dict)."""
    stem = sheet.stem
    path = '/%s/%s' % (root_uuid, sheet_uuid)
    items, used = [], {}

    def inst(lib_id, xpos, ypos, rot, mirror, unit, ref, uuid_, fields, pins, bom=True, board=True, dnp=False):
        sym = sheet.syms[lib_id]
        used[lib_id] = sym
        elem = ['symbol', ['lib_id', Q(lib_id)], ['at', xpos, ypos, rot]]
        if mirror:
            elem.append(['mirror', mirror])
        elem += [['unit', unit], ['exclude_from_sim', 'no'], ['in_bom', 'yes' if bom else 'no'],
                 ['on_board', 'yes' if board else 'no'], ['dnp', 'yes' if dnp else 'no'], ['uuid', uuid_]]
        elem += fields
        for num in pins:
            elem.append(['pin', Q(num), ['uuid', uid(stem, ref, unit, 'pin', num)]])
        elem.append(['instances',
                     ['project', Q(design.PROJECT), ['path', Q(path), ['reference', Q(ref)], ['unit', unit]]]])
        items.append(elem)

    for (ref, unit2), val in sheet.placed.items():
        pnt = val['part']
        sym = sheet.syms[pnt.lib_id]
        datasheet = pnt.ds or next((prop[2] for prop in findall(sym, 'property') if prop[1] == 'Datasheet'), '')
        xpos, ypos, rot = val['x'], val['y'], val['rot']
        hid = (xpos, ypos, None)
        hid_f = val.get('hide_fields', ())
        fill = [field('Reference', ref, val['fields'][0], rot, 'Reference' in hid_f, mirror=val['mirror']),
                field('Value', pnt.value, val['fields'][1], rot, 'Value' in hid_f, mirror=val['mirror']),
                field('Footprint', pnt.footprint, hid, rot, True), field('Datasheet', datasheet, hid, rot, True),
                field('Description', pnt.desc, hid, rot, True)]
        for kval, val2 in (('MPN', pnt.mpn), ('Manufacturer', pnt.mfr), ('LCSC', pnt.lcsc)):
            if val2:
                fill.append(field(kval, val2, hid, rot, True))
        pins = sorted({num for (uuid_, num, *_rot) in sch_draw.lib_pins(sym) if uuid_ in (0, unit2)})
        # symbol uuid: the same key as the shelf-placed sheets had (the board's paths follow it)
        inst(pnt.lib_id, xpos, ypos, rot, val['mirror'], unit2, ref, uid(stem, ref, unit2), fill, pins,
             bom=pnt.bom, dnp=pnt.dnp)
    for net, xpos, ypos, rot in sheet.rails:
        lib = sch_draw.Sheet.RAILS[net]
        pwr['pwr'] += 1
        ref = '#PWR%03d' % pwr['pwr']
        origin_x, origin_y = (0, 1) if net == 'GND' else (0, -1)         # the symbol's tip direction...
        for _unused in range(rot // 90):                         # ...turned with it (CCW on the sheet)
            origin_x, origin_y = origin_y, -origin_x
        width = 0.9 * 1.27 * len(net) / 2
        via_x, via_y = xpos + origin_x * (3.3 + width), ypos + origin_y * 3.81           # value beyond the tip
        inst(lib, xpos, ypos, rot, None, 1, ref, uid(stem, 'rail', net, xpos, ypos),
             [field('Reference', ref, (xpos, ypos + 6.35 if net == 'GND' else ypos - 6.35, None), rot, True),
              field('Value', net, (via_x, via_y, None), rot), field('Footprint', '', (xpos, ypos, None), 0, True),
              field('Datasheet', '', (xpos, ypos, None), 0, True), field('Description', '', (xpos, ypos, None), 0,
                                                                         True)],
             ['1'], bom=False, board=False)
    for net, xpos, ypos in sheet.flags:
        pwr['flg'] += 1
        ref = '#FLG%02d' % pwr['flg']
        inst('power:PWR_FLAG', xpos, ypos, 0, None, 1, ref, uid(stem, 'flag', net),
             [field('Reference', ref, (xpos, ypos - 1.905, None), 0, True),
              field('Value', 'PWR_FLAG', (xpos, ypos - 3.81, None), 0), field('Footprint', '', (xpos, ypos, None), 0,
                                                                              True),
              field('Datasheet', '', (xpos, ypos, None), 0, True), field('Description', '', (xpos, ypos, None), 0,
                                                                         True)],
             ['1'], bom=False, board=False)
    stroke = ['stroke', ['width', 0], ['type', 'default']]
    for first, second in sheet.wires:
        items.append(['wire', ['pts', ['xy', first[0], first[1]], ['xy', second[0], second[1]]], stroke,
                      ['uuid', uid(stem, 'w', first, second)]])
    for first, second in sheet.buses:
        items.append(['bus', ['pts', ['xy', first[0], first[1]], ['xy', second[0], second[1]]], stroke,
                      ['uuid', uid(stem, 'b', first, second)]])
    for (xpos, ypos), (delta_x, delta_y) in sheet.entries:
        items.append(['bus_entry', ['at', xpos, ypos], ['size', delta_x, delta_y], stroke,
                      ['uuid', uid(stem, 'e', xpos, ypos)]])
    for (xpos, ypos) in sheet.junctions:
        items.append(['junction', ['at', xpos, ypos], ['diameter', 0], ['color', 0, 0, 0, 0],
                      ['uuid', uid(stem, 'j', xpos, ypos)]])
    for (xpos, ypos) in sheet.ncs:
        items.append(['no_connect', ['at', xpos, ypos], ['uuid', uid(stem, 'nc', xpos, ypos)]])
    for kind, net, xpos, ypos, ang, shape in sheet.labels:
        just = 'left' if ang in (0, 90) else 'right'
        elem = [kind, Q(net)]
        if kind != 'label':
            elem.append(['shape', shape])
        elem += [['at', xpos, ypos, ang]]
        if kind != 'label':
            elem.append(['fields_autoplaced', 'yes'])
        elem += [['effects', ['font', ['size', 1.27, 1.27]], ['justify', just] if kind != 'label'
                  else ['justify', just, 'bottom']], ['uuid', uid(stem, kind, net, xpos, ypos)]]
        items.append(elem)
    for sval, xpos, ypos, size, jdx in sheet.texts:
        items.append(['text', Q(sval.replace('\n', '\\n')), ['exclude_from_sim', 'no'], ['at', xpos, ypos, 0],
                      ['effects', ['font', ['size', size, size]], ['justify', jdx, 'top']], ['uuid', uid(stem, 'text', xpos, ypos)]])
    lib_symbols = ['lib_symbols'] + [used[kval] for kval in sorted(used)]
    toks_b = ['title_block', ['title', Q(TITLE + ' - ' + title)], ['date', Q(DATE)],
              ['rev', Q('0')], ['company', Q('FujiNet')],
              ['comment', 1, Q('Generated from tools/design.py + tools/sch_layout.py - edit those, not this file')],
              ['comment', 2, Q(COMMENT2)],
              ['comment', 3, Q(COMMENT3)],
              ['comment', 4, Q(COMMENT4)]]
    return ['kicad_sch', ['version', 20250114], ['generator', Q('eeschema')],
            ['generator_version', Q('9.0')], ['uuid', Q(sheet_uuid)], ['paper', Q(sheet.paper)], toks_b,
            lib_symbols] + items + [['embedded_fonts', 'no']]


def serialize_root(sheet, root_uuid, sheet_uuids):
    """The root: the block diagram (sheet symbols with their pins, the wires and
    buses between them, net labels on every wire) and the notes."""
    items = []
    page = {sval: page2 for sval, tval, page2 in design.SHEETS}
    title = {sval: tval for sval, tval, page2 in design.SHEETS}
    stroke = ['stroke', ['width', 0], ['type', 'default']]
    for block in sheet.blocks:
        stem, xpos, ypos, width, height = block['stem'], block['x'], block['y'], block['w'], block['h']
        elem = ['sheet', ['at', xpos, ypos], ['size', width, height], ['exclude_from_sim', 'no'], ['in_bom', 'yes'],
                ['on_board', 'yes'], ['dnp', 'no'], ['fields_autoplaced', 'yes'],
                ['stroke', ['width', 0.1524], ['type', 'solid']], ['fill', ['color', 255, 255, 225, 1.0]],
                ['uuid', Q(sheet_uuids[stem])],
                ['property', Q('Sheetname'), Q(stem), ['at', xpos, round(ypos - 0.7, 3), 0],
                 ['effects', ['font', ['size', 1.524, 1.524], 'bold'], ['justify', 'left', 'bottom']]],
                ['property', Q('Sheetfile'), Q(stem + '.kicad_sch'), ['at', xpos, round(ypos + height + 0.6, 3), 0],
                 ['effects', ['font', ['size', 1.27, 1.27]], ['justify', 'left', 'top']]]]
        for key, val in block['pins'].items():
            left = val.dx < 0
            elem.append(['pin', Q(key), block['shapes'][key], ['at', val[0], val[1], 180 if left else 0],
                         ['uuid', uid('rootpin', stem, key)],
                         ['effects', ['font', ['size', 1.27, 1.27]], ['justify', 'left' if left else 'right']]])
        elem.append(['instances',
                     ['project', Q(design.PROJECT), ['path', Q('/' + root_uuid), ['page', Q(str(page[stem]))]]]])
        items.append(elem)
    for first, block in sheet.wires:
        items.append(['wire', ['pts', ['xy', first[0], first[1]], ['xy', block[0], block[1]]], stroke,
                      ['uuid', uid('root', 'w', first, block)]])
    for first, block in sheet.buses:
        items.append(['bus', ['pts', ['xy', first[0], first[1]], ['xy', block[0], block[1]]], stroke,
                      ['uuid', uid('root', 'b', first, block)]])
    for (xpos, ypos), (delta_x, delta_y) in sheet.entries:
        items.append(['bus_entry', ['at', xpos, ypos], ['size', delta_x, delta_y], stroke,
                      ['uuid', uid('root', 'e', xpos, ypos)]])
    for (xpos, ypos) in sheet.junctions:
        items.append(['junction', ['at', xpos, ypos], ['diameter', 0], ['color', 0, 0, 0, 0], ['uuid', uid('root', 'j', xpos, ypos)]])
    for kind, net, xpos, ypos, ang, shape in sheet.labels:
        assert kind == 'label', kind
        items.append(['label', Q(net), ['at', xpos, ypos, ang],
                      ['effects', ['font', ['size', 1.27, 1.27]], ['justify', 'left' if ang in (0, 90) else 'right', 'bottom']],
                      ['uuid', uid('root', 'label', net, xpos, ypos)]])
    for seg_start, xpos, ypos, size, jdx in sheet.texts:
        items.append(['text', Q(seg_start.replace('\n', '\\n')), ['exclude_from_sim', 'no'], ['at', xpos, ypos, 0],
                      ['effects', ['font', ['size', size, size]], ['justify', jdx, 'top']], ['uuid', uid('root', 'text', xpos, ypos)]])
    for idx, (pts, dash) in enumerate(sheet.graphics):
        items.append(['polyline', ['pts'] + [['xy', xpos, ypos] for xpos, ypos in pts],
                      ['stroke', ['width', 0.254], ['type', 'dash' if dash else 'solid']], ['fill', ['type', 'none']],
                      ['uuid', uid('root', 'poly', idx)]])
    toks_b = ['title_block', ['title', Q(TITLE)], ['date', Q(DATE)], ['rev', Q('0')],
              ['company', Q('FujiNet')],
              ['comment', 1, Q('Generated from tools/design.py + tools/sch_layout.py - edit those, not this file')],
              ['comment', 2, Q(COMMENT2)],
              ['comment', 3, Q(COMMENT3)],
              ['comment', 4, Q(COMMENT4)]]
    return ['kicad_sch', ['version', 20250114], ['generator', Q('eeschema')],
            ['generator_version', Q('9.0')], ['uuid', Q(root_uuid)], ['paper', Q(sheet.paper)], toks_b,
            ['lib_symbols']] + items + [['sheet_instances', ['path', Q('/'), ['page', Q('1')]]],
                                        ['embedded_fonts', 'no']]


def bus_members(name):
    """'A[0..15]' -> ['A0', ..., 'A15']."""
    found = re.match(r'(\w+)\[(\d+)\.\.(\d+)\]$', name)
    if not found:
        raise SystemExit('bad bus name %r' % name)
    return ['%s%d' % (found.group(1), idx) for idx in range(int(found.group(2)), int(found.group(3)) + 1)]


def check_hierarchy(sheets, root):
    """Every net that has pins on two or more sheets (rails aside) leaves each of
    those sheets on a hierarchical label -- its own, or a bus label whose vector
    holds it with the member's local label on the sheet; no other net does; each
    sheet's hierarchical labels are exactly its block's pins on the root; and a
    bus has one vector everywhere (KiCad joins differing vectors by position)."""
    where = design.sheet_nets()
    cross = {key for key, pin_ss in where.items() if len(pin_ss) > 1 and key not in design.RAIL_NETS}
    bad, vectors = [], {}
    for stem, val in sheets.items():
        hier = {label[1] for label in val.labels if label[0] == 'hierarchical_label'}
        local = {label[1] for label in val.labels if label[0] == 'label'}
        covered = {num for num in hier if '[' not in num}
        for block in (num for num in hier if '[' in num):
            vectors.setdefault(re.match(r'\w+', block).group(0), set()).add(block)
            covered |= {member for member in bus_members(block) if member in local}
        mine = {num for num in cross if stem in where[num]}
        for num in sorted(mine - covered):
            bad.append('%s: net %s (also on %s) has no hierarchical label' % (stem, num, sorted(where[num] - {stem})))
        for num in sorted(covered - mine):
            bad.append('%s: hierarchical %s carries no net that crosses sheets here' % (stem, num))
        blk = next((block for block in root.blocks if block['stem'] == stem), None)
        if blk is None:
            bad.append('root: no block for %s' % stem)
        elif set(blk['pins']) != hier:
            bad.append('root: %s pins %s / labels %s' % (stem, sorted(set(blk['pins']) - hier),
                                                         sorted(hier - set(blk['pins']))))
    for block in root.blocks:
        for name in block['pins']:
            if '[' in name:
                vectors.setdefault(re.match(r'\w+', name).group(0), set()).add(name)
    for base, verts in vectors.items():
        if len(verts) > 1:
            bad.append('bus %s used with different vectors %s' % (base, sorted(verts)))
    if bad:
        raise SystemExit('hierarchy:\n  ' + '\n  '.join(bad))


def canon(num):
    """KiCad's net name -> design.py's: /NET (root label), /sheet/NET (a sheet's
    own net) and NET (power symbols) all name NET; unconnected-(...) stays."""
    return num if num.startswith('unconnected-') else num.rsplit('/', 1)[-1]


def netlist_parity():
    """The written schematic's netlist (kicad-cli) against design.py, net by net:
    the same name and the same (ref, pad) set, NC pins on KiCad's unconnected-(...) nets."""
    import subprocess, tempfile
    fdesc, fname = tempfile.mkstemp(prefix='fujinet-zx-parity-', suffix='.net')
    os.close(fdesc)
    try:
        subprocess.run(['kicad-cli', 'sch', 'export', 'netlist', '--format', 'kicadsexpr', '-o', fname,
                        os.path.join(PRJ, design.PROJECT + '.kicad_sch')], check=True, capture_output=True)
        tree = parse(open(fname).read())
    finally:
        os.remove(fname)
    got, full = {}, {}
    for net in findall(find(tree, 'nets'), 'net'):
        name = canon(str(find(net, 'name')[1]))
        if name in got:    # two KiCad nets, one design net: a missing sheet pin or label
            raise SystemExit('netlist parity: %s and %s are separate nets' % (full[name], str(find(net, 'name')[1])))
        full[name] = str(find(net, 'name')[1])
        got[name] = {(str(find(node, 'ref')[1]), str(find(node, 'pin')[1])) for node in findall(net, 'node')}
    want = {key: set(val) for key, val in design.nets().items()}
    bad = []
    for net, val in want.items():
        if got.get(net) != val:
            bad.append('%s: want %s, got %s' % (net, sorted(val)[:8], sorted(got.get(net, ()))[:8]))
    for net, val in got.items():
        if net not in want and not (net.startswith('unconnected-') and len(val) == 1):
            bad.append('extra net %s %s' % (net, sorted(val)[:8]))
        if net.startswith('unconnected-'):
            (ref, pad), = val
            if design.BY_REF[ref].pins.get(pad) is not None:
                bad.append('%s %s is unconnected, design.py says %s' % (ref, pad, design.BY_REF[ref].pins[pad]))
    if bad:
        raise SystemExit('netlist parity:\n  ' + '\n  '.join(bad[:40]))
    print('netlist parity: %d nets match design.py' % len(want))
    # the names KiCad gives the nets are what the board will carry (/cart-bus/A0, /USB_DP, GND, ...):
    # frozen in tools/nets.lock once the hierarchy is final, so a redraw can change geometry only
    names = sorted(full.values()) + sorted(num for num in got if num.startswith('unconnected-'))
    lock = os.path.join(HERE, 'nets.lock')
    if '--lock-nets' in sys.argv:
        json.dump(names, open(lock, 'w'), indent=0)
        open(lock, 'a').write('\n')
        print('nets.lock: %d net names written' % len(names))
    elif os.path.exists(lock):
        old = json.load(open(lock))
        if old != names:
            raise SystemExit('nets.lock: the net names changed (the board carries the locked ones):\n  -%s\n  +%s'
                             % (sorted(set(old) - set(names))[:20], sorted(set(names) - set(old))[:20]))
        print('nets.lock: %d net names unchanged' % len(names))


def write_project(root_uuid, sheet_uuids):
    fname = os.path.join(PRJ, design.PROJECT + '.kicad_pro')
    pro = json.load(open(fname))
    pro['meta']['filename'] = design.PROJECT + '.kicad_pro'
    pro['sheets'] = [[root_uuid, 'Root']] + [[sheet_uuids[sheet[0]], sheet[0]] for sheet in design.SHEETS]
    pro['erc']['rule_severities']['same_local_global_label'] = 'warning'   # no global labels left
    # KiCad 10 opens the schematic by this entry (a template's project file can name another root)
    pro['schematic']['top_level_sheets'] = [{'filename': design.PROJECT + '.kicad_sch', 'name': design.PROJECT,
                                             'uuid': '00000000-0000-0000-0000-000000000000'}]
    json.dump(pro, open(fname, 'w'), indent=2)
    open(fname, 'a').write('\n')


def main():
    import sch_layout
    syms = load_symbols()
    verify_pin_tables(syms)
    root_uuid = str(uid('root'))
    sheet_uuids = {sval[0]: str(uid('sheet', sval[0])) for sval in design.SHEETS}
    pwr = {'pwr': 0, 'flg': 0}
    drawn = {}
    where = design.sheet_nets()
    for stem, title, page in design.SHEETS:
        parts = [part for part in design.PARTS if stem in part.sheets()]
        cross = {key for key, val in where.items() if len(val) > 1 and key not in design.RAIL_NETS and stem in val}
        sheet = sch_layout.draw(stem, syms, parts, cross)
        sheet.center()
        sheet.check()
        if sheet.wired:
            print('%s: drawn, %d wire crossings' % (stem, sheet.crossings))
        drawn[stem] = sheet
        sch = serialize(sheet, title, root_uuid, sheet_uuids[stem], pwr)
        open(os.path.join(PRJ, stem + '.kicad_sch'), 'w').write(dump(sch) + '\n')
    root = sch_layout.draw_root(syms, drawn)
    root.check()
    check_hierarchy(drawn, root)
    open(os.path.join(PRJ, design.PROJECT + '.kicad_sch'), 'w').write(dump(serialize_root(root, root_uuid, sheet_uuids)) + '\n')
    write_project(root_uuid, sheet_uuids)
    netlist_parity()
    print('schematic written')


if __name__ == '__main__':
    main()
