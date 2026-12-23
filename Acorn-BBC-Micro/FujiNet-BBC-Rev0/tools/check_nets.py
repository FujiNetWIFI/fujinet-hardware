#!/usr/bin/env python3
"""Cross-check the FujiNet-BBC Rev0 schematic netlist against its firmware contract -- independently of tools/design.py.

Exports a fresh netlist with kicad-cli and reads docs/bbc_card.h (BBC_*_PIN for the RP2354B, BBC_S3_* for the
ESP32-S3; its sha256 is printed), then checks them against the pin *functions* the netlist reports (GPIOn on the RP,
IOn on the S3, the buffers' A / B pins and the gates' pins by their data-sheet numbers) and the 1MHz bus according to
an independent source (tools/audit/bus_pinout.py's copy of Acorn AN003's table):
  * A0-A7: J1 pin -> one 74LVC245 A pin -> its B pin = GPIO(A0 + k); that '245's DIR high, OE low
  * D0-D7: J1 pin -> 33R -> a 74LVC245 B pin -> its A pin = GPIO(D0 + k); that '245's DIR = the DRIVE GPIO, its OE
    from a 74LVC1G08 whose inputs are DRIVE and E_N's delayed copy (E_N -> 1k -> 56 pF to GND -> a 74LVC2G17 channel)
  * 1MHzE: J1 pin -> a 74LVC1G14 -> GPIO(E_N); R/W, NPGFC, NPGFD, NRST: J1 pin -> one 74LVC2G17 channel -> GPIO
  * IRQ / NMI pull: GPIO -> a 74LVC2G07 input; its open-drain output -> a solder jumper -> NIRQ / NNMI
  * audio: GPIO -> 1k -> (10 nF to GND) -> 1 uF -> (10k to GND) -> a solder jumper -> Analogue In
  * the link UART: RP TX / RX / CTS / RTS on the S3's RX / TX / RTS / CTS; debug UART on test pads; the LED
  * the S3: SD on the microSD's CS / CLK / DO / DI / CD, UART0 on the CP2102N, RUN / BOOTSEL through 1k to the RP's
    RUN / QSPI_SS, USB D- / D+ through 27R to the RP's USB, the buttons, the GPIO LEDs (active low), the WS2812's data
    through a 74AHCT1G32 on +5V and 330R

Usage: python3 tools/check_nets.py         exit 1 on any failure
"""
import hashlib, os, re, subprocess, sys, tempfile
import xml.etree.ElementTree as ElementTree

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(HERE, 'audit'))
sys.dont_write_bytecode = True
import bus_pinout                  # noqa: E402  (AN003's table, independent of design.py)

SCH = os.path.join(PRJ, 'FujiNet-BBC-Rev0.kicad_sch')
CARD_H = os.path.join(PRJ, 'docs', 'bbc_card.h')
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
    found = re.search(r'#define\s+%s\s+(\S+)' % re.escape(name), open(CARD_H).read())
    if not found:
        raise SystemExit('%s: no #define %s' % (CARD_H, name))
    return int(found.group(1).rstrip('uUlL'), 0)


def main():
    print('contract docs/bbc_card.h: sha256 %s' % hashlib.sha256(open(CARD_H, 'rb').read()).hexdigest()[:16])
    fname = os.path.join(tempfile.gettempdir(), 'fujinet-bbc-rev0-check-%d.xml' % os.getpid())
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
    s3_ref = by_value('ESP32-S3-WROOM-1-N16R8')[0]
    j_in = by_value('1MHz bus')[0]
    b245, s17, g07 = by_value('74LVC245A'), by_value('74LVC2G17'), by_value('74LVC2G07')
    g08, g14, g32 = by_value('74LVC1G08'), by_value('74LVC1G14'), by_value('74AHCT1G32')
    chk('2 x 74LVC245A, 3 x 74LVC2G17, 1 x 74LVC2G07, 1 x 74LVC1G08, 1 x 74LVC1G14, 1 x 74AHCT1G32 (LED shifter)',
        [len(xpos) for xpos in (b245, s17, g07, g08, g14, g32)] == [2, 3, 1, 1, 1, 1])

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

    sig_pin = {sig: pin for pin, sig in bus_pinout.AN003.items() if sig != '0V'}
    bus = lambda sig: node_net.get((j_in, str(sig_pin[sig])))
    GRID = {name: c_define('BBC_%s_PIN' % name) for name in (
        'A0', 'D0', 'E_N', 'RNW', 'PGFC_N', 'PGFD_N', 'RST_N', 'DRIVE', 'IRQ_PULL', 'NMI_PULL', 'AUDIO', 'LINK_TX',
        'LINK_RX', 'LINK_CTS', 'LINK_RTS', 'DEBUG_TX', 'DEBUG_RX', 'LED')}
    used = [GRID[key] + kdx for key in GRID for kdx in (range(8) if key in ('A0', 'D0') else range(1))]
    chk('bbc_card.h: every GPIO distinct (%d)' % len(used), len(set(used)) == len(used))
    chk('bbc_card.h: the bus inputs in GPIO0-20 (one gpio_in read)',
        max(GRID['A0'] + 7, GRID['D0'] + 7, GRID['E_N'], GRID['RNW'], GRID['PGFC_N'], GRID['PGFD_N'], GRID['RST_N']) <= 20)
    chk('RP IOVDD on +3V3_RP', func_net.get((rp_ref, 'IOVDD')) == '+3V3_RP')

    def hops245(start, side_in):
        """start net -> the 245 channel it meets on side_in ('A' / 'B') -> the net on the other side."""
        out = []
        for ref, pin, fnc in pins_on(start):
            if ref in b245 and pin.isdigit():
                num = int(pin)
                if side_in == 'A' and 2 <= num <= 9:
                    out.append((ref, node_net.get((ref, str(20 - num)))))
                if side_in == 'B' and 11 <= num <= 18:
                    out.append((ref, node_net.get((ref, str(20 - num)))))
        return out
    # ---- A0-A7 ---------------------------------------------------------------------------------------------------
    addr_bufs = set()
    for kdx in range(8):
        hop = hops245(bus('A%d' % kdx), 'A')
        good = chk('A%d: J1 -> one 74LVC245 A pin -> its B pin = GPIO%d' % (kdx, GRID['A0'] + kdx),
                   len(hop) == 1 and hop[0][1] == rp(GRID['A0'] + kdx) and rp(GRID['A0'] + kdx))
        if good:
            addr_bufs.add(hop[0][0])
        chk('A%d: J1 touches no RP pin' % kdx, not any(ref == rp_ref for ref, _pin, _fnc in pins_on(bus('A%d' % kdx))))
    for buf in sorted(addr_bufs):
        chk('%s (address): DIR high (+3V3_RP), OE low, VCC +3V3_RP' % buf,
            (node_net.get((buf, '1')), node_net.get((buf, '19')), node_net.get((buf, '20'))) == ('+3V3_RP', 'GND', '+3V3_RP'))
    # ---- D0-D7 ---------------------------------------------------------------------------------------------------
    data_bufs = set()
    for kdx in range(8):
        series = [(ref, pin) for ref, pin, _fnc in pins_on(bus('D%d' % kdx)) if parts.get(ref) == '4x33R']
        mid = None
        if len(series) == 1:
            ref, pin = series[0]
            mid = node_net.get((ref, str(9 - int(pin))))
        hop = hops245(mid, 'B') if mid else []
        good = chk('D%d: J1 -> 33R -> one 74LVC245 B pin -> its A pin = GPIO%d' % (kdx, GRID['D0'] + kdx),
                   len(hop) == 1 and hop[0][1] == rp(GRID['D0'] + kdx) and rp(GRID['D0'] + kdx))
        if good:
            data_bufs.add(hop[0][0])
    chk('one data buffer', len(data_bufs) == 1)
    e_n = rp(GRID['E_N'])
    for buf in sorted(data_bufs):
        chk('%s (data): DIR = the DRIVE GPIO%d' % (buf, GRID['DRIVE']), node_net.get((buf, '1')) == rp(GRID['DRIVE']))
        oe_net = node_net.get((buf, '19'))
        gate = [ref for ref in g08 if node_net.get((ref, '4')) == oe_net]
        ins = {node_net.get((gate[0], '1')), node_net.get((gate[0], '2'))} if gate else set()
        dly = (ins - {rp(GRID['DRIVE'])}).pop() if len(ins) == 2 and rp(GRID['DRIVE']) in ins else None
        # the delayed copy: E_N -> 1k -> node (56 pF to GND) -> a 2G17 channel -> dly
        chan = [ref for ref in s17 if node_net.get((ref, '6')) == dly or node_net.get((ref, '4')) == dly]
        rc_node = None
        if chan:
            ref = chan[0]
            rc_node = node_net.get((ref, '1')) if node_net.get((ref, '6')) == dly else node_net.get((ref, '3'))
        res = [(ref, pin) for ref, pin, _fnc in pins_on(rc_node) if parts.get(ref) == '1k'] if rc_node else []
        caps = [(ref, pin) for ref, pin, _fnc in pins_on(rc_node) if parts.get(ref) == '56pF'] if rc_node else []
        chk('%s OE = AND(DRIVE, delayed E_N): 74LVC1G08 <- 2G17 <- node (56 pF to GND) <- 1k <- E_N GPIO%d' % (buf, GRID['E_N']),
            len(gate) == 1 and dly is not None and len(res) == 1 and other_end(*res[0]) == e_n and len(caps) == 1 and
            other_end(*caps[0]) == 'GND')
    # ---- 1MHzE, the strobes ------------------------------------------------------------------------------------------
    inv = [ref for ref in g14 if node_net.get((ref, '2')) == bus('1MHzE')]
    chk('1MHzE: J1 -> a 74LVC1G14 -> GPIO%d (E_N)' % GRID['E_N'], len(inv) == 1 and node_net.get((inv[0], '4')) == e_n)
    for sig, key in (('R/W', 'RNW'), ('NPGFC', 'PGFC_N'), ('NPGFD', 'PGFD_N'), ('NRST', 'RST_N')):
        hops = [node_net.get((ref, {'1': '6', '3': '4'}[pin])) for ref, pin, _fnc in pins_on(bus(sig))
                if ref in s17 and pin in ('1', '3')]
        chk('%s: J1 -> one 74LVC2G17 channel -> GPIO%d' % (sig, GRID[key]), hops == [rp(GRID[key])] and hops[0])
    for buf in s17 + g14 + g08:
        chk('%s VCC +3V3_RP' % buf, node_net.get((buf, '5')) == '+3V3_RP')
    # ---- the hooks ---------------------------------------------------------------------------------------------------
    for key, sig in (('IRQ_PULL', 'NIRQ'), ('NMI_PULL', 'NNMI')):
        ins = [(ref, pin) for ref, pin, _fnc in pins_on(rp(GRID[key])) if ref in g07 and pin in ('1', '3')]
        out = node_net.get((ins[0][0], {'1': '6', '3': '4'}[ins[0][1]])) if ins else None
        jump = [(ref, pin) for ref, pin, _fnc in pins_on(out) if ref.startswith('JP')] if out else []
        chk('%s GPIO%d -> a 74LVC2G07 input -> open drain -> a solder jumper -> %s' % (key, GRID[key], sig),
            len(ins) == 1 and len(jump) == 1 and other_end(*jump[0]) == bus(sig))
    aud = rp(GRID['AUDIO'])
    res = [(ref, pin) for ref, pin, _fnc in pins_on(aud) if parts.get(ref) == '1k']
    node1 = other_end(*res[0]) if len(res) == 1 else None
    cap_f = [(ref, pin) for ref, pin, _fnc in pins_on(node1) if parts.get(ref) == '10nF'] if node1 else []
    cap_b = [(ref, pin) for ref, pin, _fnc in pins_on(node1) if parts.get(ref) == '1uF'] if node1 else []
    node2 = other_end(*cap_b[0]) if len(cap_b) == 1 else None
    bias = [(ref, pin) for ref, pin, _fnc in pins_on(node2) if parts.get(ref) == '10k'] if node2 else []
    jump = [(ref, pin) for ref, pin, _fnc in pins_on(node2) if ref.startswith('JP')] if node2 else []
    chk('AUDIO GPIO%d -> 1k -> (10 nF to GND) -> 1 uF -> (10k to GND) -> a solder jumper -> Analogue In' % GRID['AUDIO'],
        len(cap_f) == 1 and other_end(*cap_f[0]) == 'GND' and len(bias) == 1 and other_end(*bias[0]) == 'GND' and
        len(jump) == 1 and other_end(*jump[0]) == bus('Analogue In'))
    # ---- the link, debug UART, LED ----------------------------------------------------------------------------------
    for rp_key, s3_key in (('LINK_TX', 'BBC_S3_LINK_RX'), ('LINK_RX', 'BBC_S3_LINK_TX'), ('LINK_CTS', 'BBC_S3_LINK_RTS'),
                           ('LINK_RTS', 'BBC_S3_LINK_CTS')):
        chk('RP %s GPIO%d = S3 IO%d (%s)' % (rp_key, GRID[rp_key], c_define(s3_key), s3_key),
            rp(GRID[rp_key]) is not None and rp(GRID[rp_key]) == s3(c_define(s3_key)))
    rp_funcs = {(36, 'TX'), (37, 'RX'), (38, 'CTS'), (39, 'RTS')}
    chk('the link on UART1\'s own pins (GP36-39: TX RX CTS RTS)',
        {(GRID['LINK_' + fnc], fnc) for _gpio, fnc in rp_funcs} == rp_funcs)
    for key, value in (('DEBUG_TX', 'DBG_TX'), ('DEBUG_RX', 'DBG_RX')):
        chk('%s GPIO%d on a test pad' % (key, GRID[key]),
            any(parts.get(rval) == value for rval, pnt, fobj in pins_on(rp(GRID[key]))))
    led = rp(GRID['LED'])
    led_res = [(rval, pnt) for rval, pnt, fobj in pins_on(led) if parts.get(rval, '').endswith('R')]
    chk('LED GPIO%d -> resistor -> LED -> GND' % GRID['LED'],
        len(led_res) == 1 and any(parts.get(rval) == 'red' for rval, pnt, fobj in pins_on(other_end(*led_res[0]))))
    # ---- the S3 ---------------------------------------------------------------------------------------------------
    sdcard = by_value('microSD')[0]
    for key, fn_ in (('SD_CS', 'DAT3/CS'), ('SD_SCK', 'CLK'), ('SD_MISO', 'DAT0/DO'), ('SD_MOSI', 'CMD/DI'), ('SD_CD', 'CD')):
        gpio2 = c_define('BBC_S3_' + key)
        chk('S3 IO%d (%s) on the microSD\'s %s' % (gpio2, key, fn_), s3(gpio2) == func_net.get((sdcard, fn_)) and s3(gpio2))
    gpio2 = c_define('BBC_S3_LED_STRIP')
    ws_led = by_value('WS2812B-2020-V6')[0]
    sh_ = [radius for radius, pnt, fobj in pins_on(s3(gpio2)) if radius in g32 and pnt in ('1', '2')]
    other_in = node_net.get((sh_[0], '2')) if sh_ else None
    out5 = node_net.get((sh_[0], '4')) if sh_ else None
    rval = [(radius, pnt) for radius, pnt, fobj in pins_on(out5) if parts.get(radius) == '330R'] if out5 else []
    chk('S3 IO%d (LED strip) -> a 74AHCT1G32 on +5V (other input low) -> 330R -> the WS2812\'s DIN' % gpio2,
        len(sh_) == 1 and other_in == 'GND' and node_net.get((sh_[0], '5')) == '+5V' and len(rval) == 1 and
        other_end(*rval[0]) == node_net.get((ws_led, '3')))
    uart_ref = by_value('CP2102N-A02-GQFN28')[0]
    chk('S3 UART0 TX (IO%d) -> CP2102N RXD, RX (IO%d) <- CP2102N TXD' % (c_define('BBC_S3_UART0_TX'), c_define('BBC_S3_UART0_RX')),
        (s3(c_define('BBC_S3_UART0_TX')), s3(c_define('BBC_S3_UART0_RX'))) == (func_net.get((uart_ref, 'RXD')),
                                                                              func_net.get((uart_ref, 'TXD'))))
    for key, target in (('BBC_S3_RP_RUN', 'RUN'), ('BBC_S3_RP_BOOTSEL', '~{QSPI_SS}')):
        gpio2 = c_define(key)
        rval = [(radius, pnt) for radius, pnt, fobj in pins_on(s3(gpio2)) if parts.get(radius) == '1k']
        chk('S3 IO%d (%s) -> 1k -> RP %s' % (gpio2, key, target),
            len(rval) == 1 and other_end(*rval[0]) == func_net.get((rp_ref, target)))
    for key, fn_ in (('BBC_S3_USB_DM', 'USB_DM'), ('BBC_S3_USB_DP', 'USB_DP')):
        gpio2 = c_define(key)
        rval = [(radius, pnt) for radius, pnt, fobj in pins_on(s3(gpio2)) if parts.get(radius) == '27R']
        chk('S3 IO%d -> 27R -> RP %s' % (gpio2, fn_), len(rval) == 1 and other_end(*rval[0]) == func_net.get((rp_ref, fn_)))
    for key in ('BBC_S3_BUTTON_A', 'BBC_S3_BUTTON_B'):
        gpio2 = c_define(key)
        chk('S3 IO%d (%s): a button to GND' % (gpio2, key),
            any(parts.get(ref) in ('S3_BOOT', 'BTN_B') and other_end(ref, pin) == 'GND' for ref, pin, _fnc in pins_on(s3(gpio2))))
    for key, colour in (('BBC_S3_LED_WIFI', 'green'), ('BBC_S3_LED_BUS', 'red')):
        gpio2 = c_define(key)
        led2 = [(ref, pin) for ref, pin, _fnc in pins_on(s3(gpio2)) if parts.get(ref) == colour]
        anode = other_end(*led2[0]) if len(led2) == 1 else None
        res2 = [(ref, pin) for ref, pin, _fnc in pins_on(anode) if parts.get(ref) == '1k'] if anode else []
        chk('S3 IO%d (%s): the %s LED\'s cathode, its anode through 1k to +3V3 (active low)' % (gpio2, key, colour),
            len(led2) == 1 and led2[0][1] == '1' and len(res2) == 1 and other_end(*res2[0]) == '+3V3')
    print('check_nets: %d checks, %d failed' % (count, fails))
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
