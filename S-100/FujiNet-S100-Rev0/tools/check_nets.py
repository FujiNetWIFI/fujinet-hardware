#!/usr/bin/env python3
"""Cross-check the FujiNet-S100 Rev0 schematic netlist against its firmware contract -- independently of tools/design.py.

Exports a fresh netlist with kicad-cli and reads docs/s100_card.h (S100_PIN_*, the RP2354B) and docs/s3_pins.txt (the
ESP32-S3: the fujiversal-s100 pin map plus this card's additions), then follows each line by the pin functions the netlist
reports and the parts' data-sheet pin numbers:
  * A0-A7: card edge -> a 74AHCT541 -> a 74LVC245A (A to B, always on) -> GPIO(A0 + k);  A8-A15: -> a 74AHCT541
  * DO0-DO7: card edge -> a 74LVC245A -> GPIO(DO0 + k)
  * DI0-DI7: GPIO(DI0 + k) -> the 74ACT541 -> card edge
  * sINP, sOUT, sMEMR, WAITQ, BLK0, BLK1, PINTE, DIP_Q: a 74LVC245A output -> its GPIO; pSYNC through a 74LVC2G17
  * the RP's outputs on the parts they clock, clear or drive; nothing of the RP on a 5 V net
  * the edge's inputs: each with one receiver and a 330k pull; the drivers: PRDY, PHANTOM*, INT* open drain only
  * the S3: SD, UART0, RUN / BOOTSEL through 1k, USB through 27R, buttons, LEDs, the WS2812
What the gates do is tools/audit/bus_logic.py's; the edge's pin numbers tools/audit/edge_pinout.py's.

Usage: python3 tools/check_nets.py         exit 1 on any failure
"""
import os, re, subprocess, sys, tempfile
import xml.etree.ElementTree as ElementTree

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(HERE, 'audit'))
sys.dont_write_bytecode = True
from edge_pinout import ALTAIR     # noqa: E402  (the bus, independent of design.py)

SCH = os.path.join(PRJ, 'FujiNet-S100-Rev0.kicad_sch')
CARD_H = os.path.join(PRJ, 'docs', 's100_card.h')
S3_PINS = os.path.join(PRJ, 'docs', 's3_pins.txt')
fails = 0
count = 0


def chk(desc, good):
    global fails, count
    count += 1
    if not good:
        fails += 1
        print('FAIL:', desc)
    return good


def c_define(name):
    found = re.search(r'#define\s+S100_PIN_%s\s+(\S+)' % re.escape(name), open(CARD_H).read())
    if not found:
        raise SystemExit('%s: no S100_PIN_%s' % (CARD_H, name))
    return int(found.group(1), 0)


def s3_pins():
    return {key: int(gpio) for key, gpio in re.findall(r'^(\w+)\s+(\d+)\b', open(S3_PINS).read(), re.M)}


def main():
    fname = os.path.join(tempfile.gettempdir(), 'fujinet-s100-rev0-check-%d.xml' % os.getpid())
    subprocess.run(['kicad-cli', 'sch', 'export', 'netlist', '--format', 'kicadxml', '-o', fname, SCH],
                   check=True, capture_output=True)
    tree = ElementTree.parse(fname)
    node_net, func_net, nets = {}, {}, {}
    canon = lambda num: num if num.startswith('unconnected') else num.rsplit('/', 1)[-1]
    for net in tree.iter('net'):
        name = canon(net.get('name'))
        for node in net.iter('node'):
            ref, pin, fnc = node.get('ref'), node.get('pin'), (node.get('pinfunction') or '')
            fnc = re.sub(r'_%s$' % re.escape(pin), '', fnc)   # kicad-cli appends _<pin>
            node_net[(ref, pin)] = name
            func_net.setdefault((ref, fnc), name)
            nets.setdefault(name, []).append((ref, pin, fnc))
    parts = {cval.get('ref'): cval.findtext('value') for cval in tree.iter('comp')}
    by_value = lambda val2: sorted(key for key, val in parts.items() if val == val2)
    pins_on = lambda net: nets.get(net, [])
    other_end = lambda ref, pin: node_net.get((ref, '2' if pin == '1' else '1'))

    rp_ref = by_value('RP2354B')[0]
    s3_ref = by_value('ESP32-S3-WROOM-1U-N16R8')[0]
    edge = by_value('S-100')[0]
    s3_pin = s3_pins()
    b541, b245, s17 = by_value('74AHCT541'), by_value('74LVC245A'), by_value('74LVC2G17')
    dio, od7, g32 = by_value('74ACT541'), by_value('74LVC07A'), by_value('74AHCT1G32')
    chk('3 x 74AHCT541, 3 x 74LVC245A, 2 x 74LVC2G17, a 74ACT541, a 74LVC07A, a 74AHCT1G32 (LED shifter)',
        [len(refs) for refs in (b541, b245, s17, dio, od7, g32)] == [3, 3, 2, 1, 1, 1])

    def rp(gpio):
        for (ref, fnc), net in func_net.items():
            if ref == rp_ref and re.match(r'GPIO%d(/|$)' % gpio, fnc):
                return net
        return None

    def s3(gpio):
        for (ref, fnc), net in func_net.items():
            if ref == s3_ref and fnc in ('IO%d' % gpio, {43: 'TXD0', 44: 'RXD0', 19: 'USB_D-', 20: 'USB_D+'}.get(gpio, '-')):
                return net
        return None

    sig_pin = {sig: pin for pin, sig in ALTAIR.items()}
    sig_pin['PHANTOM'] = 67
    bus = lambda sig: node_net.get((edge, str(sig_pin[sig])))
    GRID = {name: c_define(name) for name in (
        'DO0', 'A0', 'SINP', 'SOUT', 'SMEMR', 'WAITQ', 'BLK0', 'DI0', 'WAITCLR', 'PSYNC', 'RESET', 'PINTE', 'DIP_LD', 'DIP_CK',
        'DIP_Q', 'ROMOFF', 'POJCLR', 'INT', 'TXD', 'RXD', 'LED')}
    span = {'DO0': 8, 'A0': 8, 'DI0': 8, 'BLK0': 2}
    used = [GRID[key] + kdx for key in GRID for kdx in range(span.get(key, 1))]
    chk('s100_card.h: every GPIO distinct (%d)' % len(used), len(set(used)) == len(used))
    chk('every RP GPIO the contract names is wired', all(rp(gpio) and not rp(gpio).startswith('unconnected') for gpio in used))
    chk('no other RP GPIO is', all((rp(gpio) or 'unconnected').startswith('unconnected') for gpio in range(48) if gpio not in used))
    chk('RP IOVDD on +3V3_RP', func_net.get((rp_ref, 'IOVDD')) == '+3V3_RP')

    def through(start, bufs, first, last):
        """start net -> an octal buffer's input pin (first-last) -> the net on the pin across it."""
        return [(ref, node_net.get((ref, str(20 - int(pin))))) for ref, pin, _fnc in pins_on(start)
                if ref in bufs and pin.isdigit() and first <= int(pin) <= last]

    def receivers(net):
        return [ref for ref, _pin, _fnc in pins_on(net) if parts[ref] in active and ref != edge]
    active = {'74AHCT541', '74LVC245A', '74LVC2G17', '74ACT541', '74LVC07A', 'RP2354B'}
    for ref in b541:
        chk('%s: always on, on +5V' % ref, [node_net[(ref, num)] for num in ('1', '19', '10', '20')] == ['GND', 'GND', 'GND', '+5V'])
    for ref in b245:
        chk('%s: A to B, always on, on +3V3_RP' % ref,
            [node_net[(ref, num)] for num in ('1', '19', '10', '20')] == ['+3V3_RP', 'GND', 'GND', '+3V3_RP'])
    for kdx in range(16):
        hop = through(bus('A%d' % kdx), b541, 2, 9)
        chk('A%d: edge -> one 74AHCT541' % kdx, len(hop) == 1 and len(receivers(bus('A%d' % kdx))) == 1)
        if kdx < 8 and hop:
            hop = through(hop[0][1], b245, 2, 9)
            chk('A%d: -> a 74LVC245A -> GPIO%d' % (kdx, GRID['A0'] + kdx), [net for _ref, net in hop] == [rp(GRID['A0'] + kdx)])
    for kdx in range(8):
        hop = through(bus('DO%d' % kdx), b245, 2, 9)
        chk('DO%d: edge -> one 74LVC245A -> GPIO%d' % (kdx, GRID['DO0'] + kdx),
            [net for _ref, net in hop] == [rp(GRID['DO0'] + kdx)] and len(receivers(bus('DO%d' % kdx))) == 1)
        hop = through(rp(GRID['DI0'] + kdx), dio, 2, 9)
        chk('DI%d: GPIO%d -> the 74ACT541 -> edge' % (kdx, GRID['DI0'] + kdx), [net for _ref, net in hop] == [bus('DI%d' % kdx)])
        chk('DI%d: nothing else of the card on the line' % kdx,
            sorted(ref for ref, _pin, _fnc in pins_on(bus('DI%d' % kdx))) == sorted([edge, dio[0]]))
    chk('the 74ACT541 on +5V, both enables gated', node_net[(dio[0], '20')] == '+5V' and
        'GND' not in (node_net[(dio[0], '1')], node_net[(dio[0], '19')]) and node_net[(dio[0], '1')] != node_net[(dio[0], '19')])
    back = lambda gpio, bufs: [node_net.get((ref, str(20 - int(pin)))) for ref, pin, _fnc in pins_on(rp(gpio))
                               if ref in bufs and pin.isdigit() and 11 <= int(pin) <= 18]
    for sig in ('SINP', 'SOUT', 'SMEMR', 'SINTA'):
        hop = through(bus(sig), b541, 2, 9)
        chk('%s: edge -> one 74AHCT541' % sig, len(hop) == 1 and len(receivers(bus(sig))) == 1)
        if sig != 'SINTA' and hop:
            chk('%s: -> a 74LVC245A -> GPIO%d' % (sig, GRID[sig]), back(GRID[sig], b245) == [hop[0][1]])
    chk('PINTE: edge -> a 74LVC245A -> GPIO%d' % GRID['PINTE'], back(GRID['PINTE'], b245) == [bus('PINTE')])
    for key, off, name in (('WAITQ', 0, 'WAITQ'), ('BLK0', 0, 'BLK0'), ('BLK0', 1, 'BLK1'), ('DIP_Q', 0, 'DIP_Q')):
        chk('%s: the glue -> a 74LVC245A -> GPIO%d' % (name, GRID[key] + off), back(GRID[key] + off, b245) == [name])
    schmitt = lambda net: [node_net.get((ref, {'1': '6', '3': '4'}[pin])) for ref, pin, _fnc in pins_on(net)
                           if ref in s17 and pin in ('1', '3')]
    for ref in s17 + od7:
        chk('%s on +3V3_RP' % ref, node_net[(ref, '5' if ref in s17 else '14')] == '+3V3_RP')
    chk('pSYNC: edge -> a Schmitt buffer -> GPIO%d' % GRID['PSYNC'], schmitt(bus('PSYNC')) == [rp(GRID['PSYNC'])])
    for sig in ('PDBIN', 'RESET', 'POC'):
        chk('%s: edge -> one Schmitt buffer' % sig, len(schmitt(bus(sig))) == 1 and len(receivers(bus(sig))) == 1)
    # the parts the RP's own outputs work: (contract name, value, pins)
    for key, value, want in (('WAITCLR', '74AHCT08', {'12'}), ('ROMOFF', '74ACT74', {'1'}), ('POJCLR', '74ACT74', {'13'}),
                             ('DIP_LD', '74HCT165', {'1'}), ('DIP_CK', '74HCT165', {'2'}), ('INT', '74LVC07A', {'5'})):
        hits = [(ref, pin) for ref, pin, _fnc in pins_on(rp(GRID[key])) if parts[ref] == value]
        chk('GPIO%d (%s) on %s pin %s' % (GRID[key], key, value, '/'.join(want)),
            len(hits) == (3 if value == '74HCT165' else 1) and {pin for _ref, pin in hits} == want)
    # open drain onto the bus
    outs = lambda net: [(ref, pin) for ref, pin, _fnc in pins_on(net) if ref in od7 and pin in ('2', '4', '6', '8', '10', '12')]
    for sig in ('RDY', 'PHANTOM'):
        chk('%s: a 74LVC07A output and nothing else' % sig, len(outs(bus(sig))) == 1 and len(pins_on(bus(sig))) == 2)
    jump = [(ref, pin) for ref, pin, _fnc in pins_on(bus('INT')) if ref.startswith('JP')]
    chk('INT*: only through its solder jumper, to a 74LVC07A output',
        len(jump) == 1 and len(pins_on(bus('INT'))) == 2 and len(outs(other_end(*jump[0]))) == 1)
    # every line the card listens to: one 330k, down, but RESET* and POC* up
    for sig in ['A%d' % kdx for kdx in range(16)] + ['DO%d' % kdx for kdx in range(8)] + \
            ['SINP', 'SOUT', 'SMEMR', 'SINTA', 'PINTE', 'PSYNC', 'PDBIN', 'RESET', 'POC']:
        ends = [node_net[(ref, str(9 - int(pin)) if parts[ref].startswith('4x') else str(3 - int(pin)))]
                for ref, pin, _fnc in pins_on(bus(sig)) if parts[ref] in ('4x330k', '330k')]
        chk('%s: one 330k to %s' % (sig, '+3V3_RP' if sig in ('RESET', 'POC') else 'GND'),
            ends == ['+3V3_RP' if sig in ('RESET', 'POC') else 'GND'])
    five = {node_net[(ref, pin)] for (ref, pin) in node_net if parts.get(ref) in ('74HC688', '74AHCT00', '74AHCT32', '74HCT165')
            and pin in ('19', '3', '6', '8', '11', '9')}
    chk('no RP pin on a 5 V output', not any(rp(gpio) in five - {'GND', '+5V'} for gpio in used))
    # ---- debug UART, LED --------------------------------------------------------------------------------------------
    for key, value in (('TXD', 'DBG_TX'), ('RXD', 'DBG_RX')):
        chk('%s GPIO%d on a test pad' % (key, GRID[key]), any(parts.get(ref) == value for ref, _pin, _fnc in pins_on(rp(GRID[key]))))
    led_res = [(ref, pin) for ref, pin, _fnc in pins_on(rp(GRID['LED'])) if parts.get(ref, '').endswith('R')]
    chk('LED GPIO%d -> resistor -> LED -> GND' % GRID['LED'],
        len(led_res) == 1 and any(parts.get(ref) == 'red' for ref, _pin, _fnc in pins_on(other_end(*led_res[0]))))
    # ---- the S3 ---------------------------------------------------------------------------------------------------
    sdcard = by_value('microSD')[0]
    for key, fn_ in (('SD_CS', 'DAT3/CS'), ('SD_SCK', 'CLK'), ('SD_MISO', 'DAT0/DO'), ('SD_MOSI', 'CMD/DI'), ('SD_CD', 'CD')):
        gpio2 = s3_pin[key]
        chk('S3 IO%d (%s) on the microSD\'s %s' % (gpio2, key, fn_), s3(gpio2) == func_net.get((sdcard, fn_)) and s3(gpio2))
    gpio2 = s3_pin['LED_STRIP']
    ws_led = by_value('WS2812B-2020-V6')[0]
    sh_ = [radius for radius, pnt, fobj in pins_on(s3(gpio2)) if radius in g32 and pnt in ('1', '2')]
    other_in = node_net.get((sh_[0], '2')) if sh_ else None
    out5 = node_net.get((sh_[0], '4')) if sh_ else None
    rval = [(radius, pnt) for radius, pnt, fobj in pins_on(out5) if parts.get(radius) == '330R'] if out5 else []
    chk('S3 IO%d (LED strip) -> a 74AHCT1G32 on +5V (other input low) -> 330R -> the WS2812\'s DIN' % gpio2,
        len(sh_) == 1 and other_in == 'GND' and node_net.get((sh_[0], '5')) == '+5V' and len(rval) == 1 and
        other_end(*rval[0]) == node_net.get((ws_led, '3')))
    uart_ref = by_value('CP2102N-A02-GQFN28')[0]
    chk('S3 UART0 TX (IO%d) -> CP2102N RXD, RX (IO%d) <- CP2102N TXD' % (s3_pin['UART0_TX'], s3_pin['UART0_RX']),
        (s3(s3_pin['UART0_TX']), s3(s3_pin['UART0_RX'])) == (func_net.get((uart_ref, 'RXD')),
                                                                              func_net.get((uart_ref, 'TXD'))))
    for key, target in (('RP_RUN', 'RUN'), ('RP_BOOTSEL', '~{QSPI_SS}')):
        gpio2 = s3_pin[key]
        rval = [(radius, pnt) for radius, pnt, fobj in pins_on(s3(gpio2)) if parts.get(radius) == '1k']
        chk('S3 IO%d (%s) -> 1k -> RP %s' % (gpio2, key, target),
            len(rval) == 1 and other_end(*rval[0]) == func_net.get((rp_ref, target)))
    for key, fn_ in (('USB_DM', 'USB_DM'), ('USB_DP', 'USB_DP')):
        gpio2 = s3_pin[key]
        rval = [(radius, pnt) for radius, pnt, fobj in pins_on(s3(gpio2)) if parts.get(radius) == '27R']
        chk('S3 IO%d -> 27R -> RP %s' % (gpio2, fn_), len(rval) == 1 and other_end(*rval[0]) == func_net.get((rp_ref, fn_)))
    for key in ('BUTTON_A', 'BUTTON_B'):
        gpio2 = s3_pin[key]
        chk('S3 IO%d (%s): a button to GND' % (gpio2, key),
            any(parts.get(ref) in ('S3_BOOT', 'BTN_B') and other_end(ref, pin) == 'GND' for ref, pin, _fnc in pins_on(s3(gpio2))))
    for key, colour in (('LED_WIFI', 'green'), ('LED_BUS', 'red')):
        gpio2 = s3_pin[key]
        led2 = [(ref, pin) for ref, pin, _fnc in pins_on(s3(gpio2)) if parts.get(ref) == colour]
        anode = other_end(*led2[0]) if len(led2) == 1 else None
        res2 = [(ref, pin) for ref, pin, _fnc in pins_on(anode) if parts.get(ref) == '1k'] if anode else []
        chk('S3 IO%d (%s): the %s LED\'s cathode, its anode through 1k to +3V3 (active low)' % (gpio2, key, colour),
            len(led2) == 1 and led2[0][1] == '1' and len(res2) == 1 and other_end(*res2[0]) == '+3V3')
    print('check_nets: %d checks, %d failed' % (count, fails))
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
