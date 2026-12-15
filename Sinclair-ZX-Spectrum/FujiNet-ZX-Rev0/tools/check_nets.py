#!/usr/bin/env python3
"""Cross-check the FujiNet-ZX Rev0 schematic netlist against the firmware that has to run on it -- independently of
tools/design.py.

Exports a fresh netlist with kicad-cli and reads, from the firmware working tree $FUJINET_FIRMWARE (default
~/Workspace/fn-zx, the bring-up's dev tree; the files' sha256 are printed):
  pico/zxspectrum/firmware/include/zx_card.h    ZX_*_PIN: A0 / D0 bases, the strobes, DRIVE, ROMCS, DENY, ROM2OE, CLK,
                                                 /INT, /RESET sense and pull, /NMI pull, EAR, the 165's three pins,
                                                 PWROK, the debug UART, the LED
  pico/zxspectrum/firmware/src/main.c           the 165's bit order (enum zx_shift_bit, first shifted out first) and
                                                 the Kempston byte (bits & 0x1F = 000FUDLR)
  include/pinmap/fujiversal-zxspectrum.h        the S3's SD, LED strip, UART0, RUN / BOOTSEL pins
and checks them against the pin *functions* the netlist reports (GPIOn on the RP2354B, IOn on the S3, the buffers'
A / B pins, the gates' pins by their data-sheet numbers) and the Spectrum edge according to an independent source
(tools/audit/edge_pinout.py's copy of MAME's exp.h table), J1's pads mapped to edge positions by the socket's own
geometry (pad 2p-1 / 2p = socket position p = Spectrum position p - 1, odd = upper), not by design.py's table:
  * A0-A15: edge pad -> one 74LVC245 A pin -> its B pin = GPIO(A0 + k); the address '245s DIR high, OE low
  * D0-D7: edge pad -> 33R -> a 74LVC245 B pin -> its A pin = GPIO(D0 + k); that '245's DIR = the DRIVE GPIO and its
    OE from a 74LVC1G08's output whose inputs are the DRIVE GPIO and the /RD GPIO
  * the strobes, CLK, /INT, /RESET: edge pad -> one 74LVC2G17 channel -> GPIO; PWROK: the edge's +5V -> 10k -> a
    node with 100k to GND -> a 2G17 channel -> GPIO
  * ROMCS: GPIO -> the OE of the 74LVC1G126s whose outputs are /ROMCS (lower 25) and /ROM1 OE (upper 4), their A
    inputs high; ROM2OE: GPIO -> a 1G126 -> /ROM2 OE (lower 15); DENY: GPIO -> an OR gate with the edge's A15 ->
    the through-port's A15 (J2 B1), the gate on the edge's own +5V
  * RESET / NMI pull: GPIO -> a 74LVC2G07 input; its open-drain output = /RESET (lower 20) / /NMI (upper 14)
  * EAR: GPIO -> 1k -> (1k to GND) -> 1 uF -> the jack's tip (pad 3), sleeve (pad 1) to GND
  * the 165: load / clock / data on its PL / CP / QH, CE low; its inputs in the firmware's bit order (H first,
    SER the ninth): the Kempston DE9's Atari pins through 1k, the NMI button and the DIP switches to GND, each
    input pulled up to +3V3_RP
  * debug UART TX / RX on test pads, the LED through a resistor to an LED to GND
  * the S3: SD on the microSD's CS / CLK / DO / DI, the LED strip through 330R to the WS2812's DIN, UART0 on the
    CP2102N, RUN / BOOTSEL through 1k to the RP's RUN / QSPI_SS (low = assert), USB D- / D+ (IO19 / IO20) through
    27R to the RP's USB pins
Firmware that does not yet match the board is reported as NOTE lines, not failures.

Usage: python3 tools/check_nets.py         exit 1 on any failure
"""
import hashlib, os, re, subprocess, sys, tempfile
import xml.etree.ElementTree as ElementTree

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(HERE, 'audit'))
sys.dont_write_bytecode = True
import edge_pinout                 # noqa: E402  (MAME's exp.h table, independent of design.py)

FIRMWARE = os.path.expanduser(os.environ.get('FUJINET_FIRMWARE', '~/Workspace/fn-zx'))
SCH = os.path.join(PRJ, 'FujiNet-ZX-Rev0.kicad_sch')
CARD_H = 'pico/zxspectrum/firmware/include/zx_card.h'
MAIN_C = 'pico/zxspectrum/firmware/src/main.c'
PINMAP = 'include/pinmap/fujiversal-zxspectrum.h'
# single-gate SOT-23-5 pinouts (TI SN74LVC1G08 / SN74AHCT1G32 / SN74LVC1G126 data sheets, DBV): pin -> function
GATE2 = {'1': 'A', '2': 'B', '3': 'GND', '4': 'Y', '5': 'VCC'}
BUF3 = {'1': 'OE', '2': 'A', '3': 'GND', '4': 'Y', '5': 'VCC'}
fails = 0
count = 0


def chk(desc, good):
    global fails, count
    count += 1
    if not good:
        fails += 1
        print('FAIL:', desc)
    return good


def note(desc):
    print('NOTE:', desc)


def read(path):
    return open(os.path.join(FIRMWARE, path)).read()


def c_define(path, name, default=None):
    found = re.search(r'#define\s+%s\s+(\S+)' % re.escape(name), read(path))
    if not found:
        if default is not None:
            return default
        raise SystemExit('%s: no #define %s' % (path, name))
    val = found.group(1)
    if val == 'GPIO_NUM_NC':
        return -1
    found2 = re.match(r'GPIO_NUM_(\d+)', val)
    if found2:
        return int(found2.group(1))
    return int(val.rstrip('uUlL'), 0)


def main():
    for path in (CARD_H, MAIN_C, PINMAP):
        print('firmware %s: sha256 %s' % (path, hashlib.sha256(read(path).encode()).hexdigest()[:16]))
    fname = os.path.join(tempfile.gettempdir(), 'fujinet-zx-rev0-check-%d.xml' % os.getpid())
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
    unconnected = lambda num: num is None or num.startswith('unconnected')

    rp_ref = by_value('RP2354B')[0]
    s3_ref = by_value('ESP32-S3-WROOM-1-N16R8')[0]
    socket, fingers = by_value('ZX edge socket')[0], by_value('ZX through-port')[0]
    b245, s17, g07 = by_value('74LVC245A'), by_value('74LVC2G17'), by_value('74LVC2G07')
    g08, g126, g32 = by_value('74LVC1G08'), by_value('74LVC1G126'), by_value('74AHCT1G32')
    shift_reg = by_value('74LVC165A')
    chk('3 x 74LVC245A, 5 x 74LVC2G17, 1 x 74LVC2G07, 1 x 74LVC1G08, 3 x 74LVC1G126, 2 x 74AHCT1G32 (A15 gate, LED '
        'shifter), 1 x 74LVC165A', [len(xpos) for xpos in (b245, s17, g07, g08, g126, g32, shift_reg)] == [3, 5, 1, 1,
                                                                                                           3, 2, 1])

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

    # the edge, independently: MAME's table, J1's pads by the socket's geometry, J2's by its finger names
    edge = edge_pinout.mame_rows()
    sig_pos = {}
    for (pos, side, model), sig in edge.items():
        if model == '48K' or (model == '+3' and sig in ('/ROM1OE', '/ROM2OE')):
            sig_pos.setdefault(sig, (pos, side))
    sig_pos['/RESET'] = (20, 'L')

    def j1_net(sig):
        pos, side = sig_pos[sig]
        pnt = pos + 1                                   # socket position
        return node_net.get((socket, str(2 * pnt - 1 if side == 'U' else 2 * pnt)))

    def j2_net(sig):
        pos, side = sig_pos[sig]
        return node_net.get((fingers, '%s%d' % ('B' if side == 'U' else 'A', pos)))

    for sig in sorted(sig_pos):
        if sig in ('A15', 'GND', 'NC', 'SLOT'):
            continue
        chk('J1 and J2 carry %s on the same net' % sig, j1_net(sig) == j2_net(sig) and j1_net(sig) is not None)
    chk('J2 B1 (the through-port\'s A15) is NOT the edge\'s A15', j2_net('A15') != j1_net('A15'))

    GRID = {name: c_define(CARD_H, 'ZX_%s_PIN' % name) for name in (
        'A0', 'D0', 'MREQ', 'IORQ', 'RD', 'WR', 'M1', 'DRIVE', 'ROMCS', 'DENY', 'ROM2OE', 'CLK', 'INT', 'RESET',
        'RESET_PULL', 'NMI_PULL', 'EAR', 'SR_LOAD', 'SR_CLK', 'SR_DATA', 'PWROK', 'DBG_TX', 'DBG_RX', 'LED')}
    used = [GRID[kval] for kval in GRID if kval not in ('A0', 'D0')] + [GRID['A0'] + kdx for kdx in range(16)] + [GRID['D0'] + kdx for kdx in range(8)]
    chk('zx_card.h: every GPIO distinct (%d)' % len(used), len(set(used)) == len(used))
    rail = func_net.get((rp_ref, 'IOVDD'))
    chk('RP IOVDD on +3V3_RP', rail == '+3V3_RP')

    def other_side(net, refs, first='A', second='B'):
        """[(ref, the other side's net)] for every buffer channel (A<k> / B<k>) of refs on net."""
        out = []
        for ref, pin, fnc in pins_on(net):
            found = re.fullmatch(r'([AB])(\d)', fnc)
            if ref in refs and found:
                out.append((ref, func_net.get((ref, (second if found.group(1) == first else first) + found.group(2)))))
        return out

    # ---- A0-A15 ------------------------------------------------------------------------------------------------
    addr_bufs = set()
    for kdx in range(16):
        hops = other_side(j1_net('A%d' % kdx), b245)
        good = chk('A%d: edge -> one 74LVC245 channel -> GPIO%d' % (kdx, GRID['A0'] + kdx),
                   len(hops) == 1 and hops[0][1] == rp(GRID['A0'] + kdx) and rp(GRID['A0'] + kdx) is not None)
        if good:
            addr_bufs.add(hops[0][0])
        chk('A%d: the edge touches no RP pin' % kdx,
            not any(rval == rp_ref for rval, _unused, _unused in pins_on(j1_net('A%d' % kdx))))
    for buf in sorted(addr_bufs):
        chk('%s (address): DIR high (+3V3_RP), OE low, VCC +3V3_RP' % buf,
            (func_net.get((buf, 'A->B')), func_net.get((buf, 'CE')), func_net.get((buf, 'VCC'))) == ('+3V3_RP', 'GND', '+3V3_RP'))
    # ---- D0-D7 -------------------------------------------------------------------------------------------------
    data_bufs = set()
    for kdx in range(8):
        net = j1_net('D%d' % kdx)
        refs2 = [(rval, pnt) for rval, pnt, fobj in pins_on(net) if parts.get(rval) == '4x33R']
        far = [node_net.get((rval, str(9 - int(pnt)))) for rval, pnt in refs2]
        hops = other_side(far[0], b245, first='B', second='A') if len(far) == 1 else []
        good = chk('D%d: edge -> 33R -> one 74LVC245 B pin -> its A pin = GPIO%d' % (kdx, GRID['D0'] + kdx),
                   len(refs2) == 1 and len(hops) == 1 and hops[0][1] == rp(GRID['D0'] + kdx))
        if good:
            data_bufs.add(hops[0][0])
    chk('one data buffer', len(data_bufs) == 1)
    for buf in data_bufs:
        chk('%s (data): DIR = the DRIVE GPIO%d' % (buf, GRID['DRIVE']),
            func_net.get((buf, 'A->B')) == rp(GRID['DRIVE']))
        pin_oe = func_net.get((buf, 'CE'))
        gate = [rval for rval, pnt, fobj in pins_on(pin_oe) if rval in g08 and GATE2[pnt] == 'Y']
        ins = sorted(node_net.get((gate[0], pnt)) for pnt in ('1', '2')) if gate else []
        chk('%s OE = AND(DRIVE, /RD) (74LVC1G08)' % buf,
            len(gate) == 1 and ins == sorted([rp(GRID['DRIVE']), rp(GRID['RD'])]))
    # ---- the Schmitt channels -----------------------------------------------------------------------------------
    def schmitt(net):
        out = []
        for ref, pin, fnc in pins_on(net):
            found = re.fullmatch(r'(\d)A', fnc)
            if ref in s17 and found:
                out.append(func_net.get((ref, found.group(1) + 'Y')))
        return out
    for sig, key in (('/MREQ', 'MREQ'), ('/IORQ', 'IORQ'), ('/RD', 'RD'), ('/WR', 'WR'), ('/M1', 'M1'), ('CLK', 'CLK'),
                     ('/INT', 'INT'), ('/RESET', 'RESET')):
        hops = schmitt(j1_net(sig))
        chk('%s: edge -> one 74LVC2G17 channel -> GPIO%d' % (sig, GRID[key]), hops == [rp(GRID[key])] and hops[0])
    net_5v = j1_net('+5V')
    rtop = [(rval, pnt) for rval, pnt, fobj in pins_on(net_5v) if parts.get(rval) == '10k']
    mid = node_net.get((rtop[0][0], '2' if rtop[0][1] == '1' else '1')) if len(rtop) == 1 else None
    pulldown = [rval for rval, pnt, fobj in pins_on(mid) if parts.get(rval) == '100k' and
                node_net.get((rval, '2' if pnt == '1' else '1')) == 'GND'] if mid else []
    chk('+5V sense: edge +5V -> 10k -> node -> 100k to GND, node -> one 2G17 channel -> GPIO%d (PWROK)' % GRID['PWROK'],
        len(rtop) == 1 and len(pulldown) == 1 and schmitt(mid) == [rp(GRID['PWROK'])])
    for buf in s17:
        chk('%s VCC +3V3_RP' % buf, func_net.get((buf, 'VCC')) == '+3V3_RP')
    # ---- ROM disable, A15 gate ------------------------------------------------------------------------------------
    def buf_outs(gpio_net):
        return sorted(node_net.get((rval, '4')) for rval, pnt,
                      fobj in pins_on(gpio_net) if rval in g126 and BUF3[pnt] == 'OE')
    chk('ROMCS GPIO%d -> 1G126 OE -> /ROMCS (lower 25) and /ROM1 OE (upper 4)' % GRID['ROMCS'],
        buf_outs(rp(GRID['ROMCS'])) == sorted([j1_net('/ROMCS'), j1_net('/ROM1OE')]))
    chk('ROM2OE GPIO%d -> 1G126 OE -> /ROM2 OE (lower 15)' % GRID['ROM2OE'],
        buf_outs(rp(GRID['ROM2OE'])) == [j1_net('/ROM2OE')])
    for buf in g126:
        chk('%s: A input high (+3V3_RP): the output is high or Z, never low' % buf,
            node_net.get((buf, '2')) == '+3V3_RP')
    gate = [rval for rval, pnt, fobj in pins_on(rp(GRID['DENY'])) if rval in g32]
    chk('DENY GPIO%d -> the OR gate with the edge\'s A15 -> J2 B1' % GRID['DENY'],
        len(gate) == 1 and sorted(node_net.get((gate[0], pnt)) for pnt in ('1', '2')) == sorted([rp(GRID['DENY']), j1_net('A15')])
        and node_net.get((gate[0], '4')) == j2_net('A15'))
    chk('the A15 gate runs on the edge\'s own +5V', gate and node_net.get((gate[0], '5')) == net_5v)
    # ---- /RESET, /NMI pulls ---------------------------------------------------------------------------------------
    for key, sig in (('RESET_PULL', '/RESET'), ('NMI_PULL', '/NMI')):
        hit = [(rval, fobj) for rval, pnt, fobj in pins_on(rp(GRID[key])) if rval in g07 and re.fullmatch(r'\dA', fobj)]
        chk('%s GPIO%d -> a 74LVC2G07 input -> open drain onto %s' % (key, GRID[key], sig),
            len(hit) == 1 and func_net.get((hit[0][0], hit[0][1][0] + 'Y')) == j1_net(sig))
    # ---- EAR ------------------------------------------------------------------------------------------------------
    ear = rp(GRID['EAR'])
    radius1 = [(rval, pnt) for rval, pnt, fobj in pins_on(ear) if parts.get(rval) == '1k']
    found = node_net.get((radius1[0][0], '2' if radius1[0][1] == '1' else '1')) if len(radius1) == 1 else None
    shunt = [rval for rval, pnt,
             fobj in pins_on(found) if parts.get(rval) == '1k' and rval != radius1[0][0]] if found else []
    cap = [(rval, pnt) for rval, pnt, fobj in pins_on(found) if parts.get(rval) == '1uF'] if found else []
    tip = node_net.get((cap[0][0], '2' if cap[0][1] == '1' else '1')) if len(cap) == 1 else None
    jack = by_value('EAR')[0]
    chk('EAR GPIO%d -> 1k -> (1k to GND) -> 1 uF -> the jack\'s tip (pad 3), sleeve (pad 1) GND' % GRID['EAR'],
        len(shunt) == 1 and tip == node_net.get((jack, '3')) and node_net.get((jack, '1')) == 'GND')
    # ---- the 74LVC165 --------------------------------------------------------------------------------------------
    unit = shift_reg[0]
    chk('165: PL = SR_LOAD GPIO%d, CP = SR_CLK GPIO%d, QH = SR_DATA GPIO%d, CE low' % (GRID['SR_LOAD'], GRID['SR_CLK'], GRID['SR_DATA']),
        (func_net.get((unit, '~{PL}')), func_net.get((unit, 'CP')), func_net.get((unit, 'QH')),
         func_net.get((unit, '~{CE}'))) ==
        (rp(GRID['SR_LOAD']), rp(GRID['SR_CLK']), rp(GRID['SR_DATA']), 'GND'))
    enum = re.search(r'enum zx_shift_bit \{(.*?)\};', read(MAIN_C), re.S).group(1)
    bits = [second.strip().split('=')[0].strip() for second in enum.replace('\n', ' ').split(',') if second.strip()]
    bits = [second for second in bits if second != 'ZX_SR_BITS']
    chk('main.c: nine shift-register bits', len(bits) == 9)
    order = ['H', 'G', 'F', 'E', 'D', 'C', 'B', 'A', 'SER']          # first shifted out first (74HC165: Q7 = D7 = H)
    de9 = by_value('Kempston')[0]
    joy = {'ZX_SR_RIGHT': '4', 'ZX_SR_LEFT': '3', 'ZX_SR_DOWN': '2', 'ZX_SR_UP': '1', 'ZX_SR_FIRE': '6'}  # Atari pinout
    dip = by_value('PLUS3 OFF KEMP')[0]
    btn = by_value('NMI')[0]
    for bit, inp in zip(bits, order):
        net = func_net.get((unit, inp))
        pull = [rval for rval, pnt, fobj in pins_on(net) if parts.get(rval) in ('4x10k', '10k')]
        chk('165 %s (bit %s) pulled up to +3V3_RP' % (inp, bit), len(pull) == 1)
        if bit in joy:
            refs2 = [(rval, pnt) for rval, pnt, fobj in pins_on(net) if parts.get(rval) == '1k']
            far = node_net.get((refs2[0][0], '2' if refs2[0][1] == '1' else '1')) if len(refs2) == 1 else None
            chk('165 %s (bit %s) <- 1k <- DE9 pin %s' % (inp, bit, joy[bit]), far == node_net.get((de9, joy[bit])))
        elif bit == 'ZX_SR_NMI_BUTTON':
            chk('165 %s (bit %s) <- the NMI button to GND' % (inp, bit),
                any(rval == btn for rval, pnt, fobj in pins_on(net)) and 'GND' in (node_net.get((btn, '1')), node_net.get((btn, '2'))))
        else:
            sw_node = {'ZX_SR_DIP_PLUS3': '1', 'ZX_SR_DIP_CARD_OFF': '2', 'ZX_SR_DIP_KEMPSTON': '3'}[bit]
            chk('165 %s (bit %s) <- DIP switch %s to GND' % (inp, bit, sw_node),
                node_net.get((dip, sw_node)) == net and node_net.get((dip, str(7 - int(sw_node)))) == 'GND')
    kemp = re.search(r'zx_bus\.joystick = \(uint8_t\)\(bits & 0x1F\)', read(MAIN_C))
    chk('main.c: the Kempston byte is the first five bits (000FUDLR)', bool(kemp) and bits[:5] ==
        ['ZX_SR_RIGHT', 'ZX_SR_LEFT', 'ZX_SR_DOWN', 'ZX_SR_UP', 'ZX_SR_FIRE'])
    chk('DE9 pin 7 = +5V through a PTC, pin 8 = GND', node_net.get((de9, '8')) == 'GND' and
        any(parts.get(rval) == '0.2A' for rval, pnt, fobj in pins_on(node_net.get((de9, '7')))))
    # ---- debug UART, LED ----------------------------------------------------------------------------------------
    for key in ('DBG_TX', 'DBG_RX'):
        chk('%s GPIO%d on a test pad' % (key, GRID[key]),
            any(parts.get(rval) == key for rval, pnt, fobj in pins_on(rp(GRID[key]))))
    led = rp(GRID['LED'])
    led_res = [(rval, pnt) for rval, pnt, fobj in pins_on(led) if parts.get(rval, '').endswith('R')]
    chk('LED GPIO%d -> resistor -> LED -> GND' % GRID['LED'],
        len(led_res) == 1 and any(parts.get(rval) == 'red' for rval, pnt, fobj in pins_on(node_net.get((led_res[0][0], '2' if led_res[0][1] == '1' else '1')))))
    # ---- the S3 ---------------------------------------------------------------------------------------------------
    sdcard = by_value('microSD')[0]
    for name, fn_ in (('SD_HOST_CS', 'DAT3/CS'), ('SD_HOST_SCK', 'CLK'), ('SD_HOST_MISO', 'DAT0/DO'), ('SD_HOST_MOSI', 'CMD/DI')):
        gpio2 = c_define(PINMAP, 'PIN_' + name)
        chk('S3 IO%d (%s) on the microSD\'s %s' % (gpio2, name, fn_),
            s3(gpio2) == func_net.get((sdcard, fn_)) and s3(gpio2))
    gpio2 = c_define(PINMAP, 'PIN_LED_STRIP')
    ws_led = by_value('WS2812B-2020-V6')[0]
    sh_ = [radius for radius, pnt, fobj in pins_on(s3(gpio2)) if radius in g32 and pnt in ('1', '2')]
    other_in = node_net.get((sh_[0], '2')) if sh_ else None
    out5 = node_net.get((sh_[0], '4')) if sh_ else None
    rval = [(radius, pnt) for radius, pnt, fobj in pins_on(out5) if parts.get(radius) == '330R'] if out5 else []
    chk('S3 IO%d (LED strip) -> a 74AHCT1G32 on +5V (other input low) -> 330R -> the WS2812\'s DIN' % gpio2,
        len(sh_) == 1 and other_in == 'GND' and node_net.get((sh_[0], '5')) == '+5V' and len(rval) == 1 and
        node_net.get((rval[0][0], '2' if rval[0][1] == '1' else '1')) == node_net.get((ws_led, '3')))
    uart_ref = by_value('CP2102N-A02-GQFN28')[0]
    chk('S3 UART0 TX (IO43) -> CP2102N RXD, RX (IO44) <- CP2102N TXD',
        (s3(43), s3(44)) == (func_net.get((uart_ref, 'RXD')), func_net.get((uart_ref, 'TXD'))))
    for name, target in (('PIN_RP2040_RUN', 'RUN'), ('PIN_RP2040_BOOTSEL', '~{QSPI_SS}')):
        gpio2 = c_define(PINMAP, name, default=-1)
        if gpio2 < 0:
            note('%s not defined in %s: the board wires IO4 / IO5' % (name, PINMAP))
            continue
        rval = [(radius, pnt) for radius, pnt, fobj in pins_on(s3(gpio2)) if parts.get(radius) == '1k']
        chk('S3 IO%d (%s) -> 1k -> RP %s' % (gpio2, name, target),
            len(rval) == 1 and node_net.get((rval[0][0], '2' if rval[0][1] == '1' else '1')) == func_net.get((rp_ref,
                                                                                                              target)))
    for gpio2, fn_ in ((19, 'USB_DM'), (20, 'USB_DP')):
        rval = [(radius, pnt) for radius, pnt, fobj in pins_on(s3(gpio2)) if parts.get(radius) == '27R']
        chk('S3 IO%d -> 27R -> RP %s' % (gpio2, fn_),
            len(rval) == 1 and node_net.get((rval[0][0], '2' if rval[0][1] == '1' else '1')) == func_net.get((rp_ref,
                                                                                                              fn_)))
    card_detect = c_define(PINMAP, 'PIN_CARD_DETECT', default=-1)
    if card_detect < 0:
        note('the pin map leaves PIN_CARD_DETECT NC; the board has the microSD\'s CD on IO42 with a 10k pull-up '
             '(as every on-cart S3 board)')
    chk('microSD CD on S3 IO42', func_net.get((sdcard, 'CD')) == s3(42))
    print('check_nets: %d checks, %d failed' % (count, fails))
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
