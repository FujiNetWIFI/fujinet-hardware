#!/usr/bin/env python3
"""Cross-check the FujiNet-C1P Rev0 schematic netlist against the firmware that has to run on it --
independently of tools/design.py.

Exports a fresh netlist with kicad-cli and reads, from the fujinet-firmware tree ($FUJINET_FIRMWARE,
default ~/Workspace/fn-osic1p: the C1P bring-up's dev tree) at the git ref $FUJINET_FIRMWARE_REF (default '':
the working tree; the files' sha256 are printed):
  pico/osic1p/firmware/include/c1p_card.h          C1P_PIN_A0, D0, RW, PHI2, DRIVE, IRQ, NMI, DIP0, TXD, RXD, LED
  pico/osic1p/firmware/boards/fujiosic1p_rp2354b.h  the RP2354B (B variant, 2 MB flash)
  include/pinmap/fujiversal-osic1p.h                S3 SD / LED strip / UART / RUN / BOOTSEL pins
and checks every one of them, plus the C1P's J1 (its own copy of the pinout), against the pin *functions*
the netlist reports (GPIOn on the RP2354B, IOn on the S3, the buffers' A / B / Y pins): each J1 line must
reach exactly its GPIO through exactly its buffer, the data lines through their 75R too, DD through the NAND
gate's open-drain copy, J2 must repeat J1 pin for pin, and every bus-side input must have its 100k pull-up.

Firmware that does not yet match this board is reported as NOTE lines, not failures: the README lists the
changes.

Usage: python3 tools/check_nets.py         exit 1 on any failure
"""
import hashlib, os, re, subprocess, sys, tempfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.dirname(HERE)
FW = os.environ.get('FUJINET_FIRMWARE', os.path.expanduser('~/Workspace/fn-osic1p'))
REF = os.environ.get('FUJINET_FIRMWARE_REF', '')
SCH = os.path.join(PRJ, 'FujiNet-C1P-Rev0.kicad_sch')
CARD = 'pico/osic1p/firmware/include/c1p_card.h'
BOARD = 'pico/osic1p/firmware/boards/fujiosic1p_rp2354b.h'
PINMAP = 'include/pinmap/fujiversal-osic1p.h'

# J1 of the Challenger 1P (SAMS 600 / 610 schematics), OSI's numbering: an independent copy of the map
# (tools/audit/j1_pinout.py checks it against the scans).
J1 = {1: 'IRQ*', 2: 'NMI*', 3: 'DD', 4: 'BD0', 5: 'BD1', 6: 'BD2', 7: 'BD3', 11: 'NC', 12: 'A2', 13: 'A1',
      14: 'A0', 31: 'PHI2', 32: 'RW', 33: 'BD7', 34: 'BD6', 35: 'BD5', 36: 'BD4'}
J1.update({p: 'GND' for p in (8, 9, 10, 28, 29, 30, 37, 38, 39, 40)})
J1.update({15 + k: 'A%d' % (3 + k) for k in range(13)})
assert sorted(J1) == list(range(1, 41))
# RP2350 datasheet Table 1674: GPIO0-39 on the QFN-80 are FT; nothing here puts 5 V on the RP
fails = 0
count = 0


def chk(desc, ok):
    global fails, count
    count += 1
    if not ok:
        fails += 1
        print('FAIL:', desc)


def note(desc):
    print('NOTE:', desc)


def read(path):
    if REF:
        return subprocess.run(['git', '-C', FW, 'show', '%s:%s' % (REF, path)], check=True,
                              capture_output=True, text=True).stdout
    return open(os.path.join(FW, path)).read()


def define(path, name, default=None):
    m = re.search(r'#define\s+%s\s+(\S+)' % re.escape(name), read(path))
    if not m:
        if default is not None:
            return default
        raise SystemExit('%s: no #define %s' % (path, name))
    v = m.group(1)
    if v == 'GPIO_NUM_NC':
        return -1
    m2 = re.match(r'GPIO_NUM_(\d+)', v)
    if m2:
        return int(m2.group(1))
    return int(v.rstrip('uUlL'), 0)


def ohms(v):
    m = re.match(r'([\d.]+)([kMR]?)', v.replace('4x', ''))
    return float(m.group(1)) * {'k': 1e3, 'M': 1e6, 'R': 1, '': 1}[m.group(2)]


def main():
    for f in (CARD, BOARD, PINMAP):
        print('firmware %s%s: sha256 %s' % (f, ' @' + REF if REF else ' (working tree of %s)' % FW,
                                             hashlib.sha256(read(f).encode()).hexdigest()[:16]))
    fn = os.path.join(tempfile.gettempdir(), 'fujinet-c1p-rev0-check.xml')
    subprocess.run(['kicad-cli', 'sch', 'export', 'netlist', '--format', 'kicadxml', '-o', fn, SCH],
                   check=True, capture_output=True)
    t = ET.parse(fn)
    node_net, func_net, nets = {}, {}, {}
    canon = lambda n: n if n.startswith('unconnected') else n.rsplit('/', 1)[-1]   # /c1p-bus/C1_A0 -> C1_A0
    for n in t.iter('net'):
        name = canon(n.get('name'))
        for nd in n.iter('node'):
            ref, pin, fn_ = nd.get('ref'), nd.get('pin'), (nd.get('pinfunction') or '')
            fn_ = re.sub(r'_%s$' % re.escape(pin), '', fn_)   # kicad-cli appends _<pin>
            node_net[(ref, pin)] = name
            func_net.setdefault((ref, fn_), name)
            nets.setdefault(name, []).append((ref, pin, fn_))
    parts = {c.get('ref'): (c.findtext('value'), c.findtext('footprint'), c) for c in t.iter('comp')}
    by_value = lambda v: sorted(r for r, (val, _, _) in parts.items() if val == v)
    field = lambda ref, k: next((f.text for f in parts[ref][2].iter('field') if f.get('name') == k), None)
    unconnected = lambda n: n is None or n.startswith('unconnected')

    U1 = by_value('RP2354B')[0]
    U2 = by_value('ESP32-S3-WROOM-1-N16R8')[0]
    J1R, J2R = by_value('C1P J1')[0], by_value('C1P J2')[0]
    JSD = by_value('microSD')[0]
    UCP = by_value('CP2102N-A02-GQFN28')[0]
    WS = by_value('WS2812B-2020-V6')[0]
    LDO = by_value('AP2112K-3.3')[0]
    BUCK = by_value('TLV62569DBV')[0]
    ESD = by_value('USBLC6-2SC6')[0]
    B245 = by_value('74LVC245A')
    G17 = by_value('74LVC2G17')
    G07 = by_value('74LVC3G07')
    G10 = by_value('74LVC1G10')
    G11 = by_value('74LVC1G11')
    DIP = by_value('RAM FLOPPY')
    chk('three 74LVC245A, one 74LVC2G17, one 74LVC3G07, one 74LVC1G10, one 74LVC1G11, one DIP switch',
        (len(B245), len(G17), len(G07), len(G10), len(G11), len(DIP)) == (3, 1, 1, 1, 1, 1))

    def rp(gpio):
        for (ref, f), n in func_net.items():
            if ref == U1 and re.match(r'GPIO%d(/|$)' % gpio, f):
                return n
        return None

    def rp_pins(fname):
        return [(pin, n) for n, nodes in nets.items() for (ref, pin, f) in nodes if ref == U1 and f == fname]

    def s3(io):
        return func_net.get((U2, 'IO%d' % io))

    def through_r(a, b, arrays=False):
        """a and b joined by exactly one resistor (an array element too, with arrays); its value."""
        for r, (val, fp, _) in parts.items():
            if r.startswith('R') and not r.startswith('RN'):
                if {node_net.get((r, '1')), node_net.get((r, '2'))} == {a, b}:
                    return val
            if arrays and r.startswith('RN'):
                for k in range(1, 5):
                    if {node_net.get((r, str(k))), node_net.get((r, str(9 - k)))} == {a, b}:
                        return val
        return None

    def across(net, kinds):
        """[(part, in_pin_function, out_net)] for every buffer channel whose input sits on net."""
        out = []
        for (ref, pin, f) in nets.get(net, []):
            if ref in B245 and re.match(r'[AB]\d$', f):
                other = ('B' if f[0] == 'A' else 'A') + f[1]
                out.append((ref, f, func_net.get((ref, other))))
            elif ref in G17 + G07 and re.match(r'\dA$', f):
                out.append((ref, f, func_net.get((ref, f[0] + 'Y'))))
            elif ref in G07 + G17 and re.match(r'\dY$', f):
                out.append((ref, f, func_net.get((ref, f[0] + 'A'))))
        return out

    # ---- firmware contracts ----
    a0, d0 = define(CARD, 'C1P_PIN_A0'), define(CARD, 'C1P_PIN_D0')
    grw, gphi = define(CARD, 'C1P_PIN_RW'), define(CARD, 'C1P_PIN_PHI2')
    drive, girq, gnmi = define(CARD, 'C1P_PIN_DRIVE'), define(CARD, 'C1P_PIN_IRQ'), define(CARD, 'C1P_PIN_NMI')
    dip0, txd, rxd, led = (define(CARD, n) for n in ('C1P_PIN_DIP0', 'C1P_PIN_TXD', 'C1P_PIN_RXD', 'C1P_PIN_LED'))
    hot = [a0 + i for i in range(16)] + [d0 + i for i in range(8)] + [grw, gphi, drive]
    chk('c1p_card.h: the hot pins are GPIO0-31 (one sio_hw->gpio_in read) and distinct',
        all(g < 32 for g in hot) and len(set(hot)) == len(hot))
    chk('c1p_card.h: Phi2 on an odd pin (PWM-B counts it)', gphi % 2 == 1)
    chk('fujiosic1p_rp2354b.h: the B variant (PICO_RP2350A 0), 2 MB flash',
        define(BOARD, 'PICO_RP2350A') == 0 and re.search(r'PICO_FLASH_SIZE_BYTES \(2 \* 1024 \* 1024\)', read(BOARD)))
    if 'provisional' in read(CARD):
        note('c1p_card.h still calls its pin map provisional: this board implements it (README "Firmware changes")')

    # ---- J1 and J2: every pin ----
    hp = lambda p: node_net.get((J1R, str(p)))
    h2 = lambda p: node_net.get((J2R, str(p)))
    chk('J1 and J2 carry all 40 pins', sorted(int(p) for (r, p) in node_net if r == J1R) == list(range(1, 41))
        and sorted(int(p) for (r, p) in node_net if r == J2R) == list(range(1, 41)))
    for p, sig in J1.items():
        n = hp(p)
        if sig == 'GND':
            chk('J1.%d is GND' % p, n == 'GND')
        elif sig == 'NC':
            chk('J1.%d is not connected' % p, unconnected(n))
        chk('J2.%d is on J1.%d\'s net' % (p, p), h2(p) == n or (sig == 'NC' and unconnected(h2(p))))
    pd = lambda net: through_r(net, '+3V3_RP', arrays=True)     # the bus inputs' 100k pull-ups
    pdn = lambda net: through_r(net, 'GND', arrays=True)
    sig_pin = lambda sig: next(q for q, s_ in J1.items() if s_ == sig)
    # address: J1 -> '245 A -> B -> GPIO, always on, 100k pull-up
    for i in range(16):
        p = sig_pin('A%d' % i)
        n = hp(p)
        hops = across(n, None)
        ok = len(hops) == 1 and hops[0][0] in B245 and hops[0][1].startswith('A') and hops[0][2] == rp(a0 + i)
        chk('J1.%d A%d -> 74LVC245A A -> B -> GP%d (C1P_PIN_A0 + %d)' % (p, i, a0 + i, i), ok)
        chk('A%d pulled up by 100k' % i, pd(n) == '4x100k')
        chk('A%d net touches only J1, J2, its receiver and its pull-up' % i, len(nets.get(n, [])) == 4)
        chk('GP%d (A%d) touches only its receiver (and the unfitted probe header)' % (a0 + i, i),
            len([x for x in nets.get(rp(a0 + i), []) if not parts[x[0]][0] == 'LA probe']) == 2)
    for ref in B245:
        if any(f.startswith('A') and f[1:].isdigit() and node_net.get((ref, pin), '').startswith('C1_A')
               for (r, pin, f) in sum(nets.values(), []) if r == ref):
            chk('%s (address): DIR high (+3V3_RP), /OE low' % ref,
                func_net.get((ref, 'A->B')) == '+3V3_RP' and func_net.get((ref, 'CE')) == 'GND')
        chk('%s VCC on +3V3_RP, GND' % ref, func_net.get((ref, 'VCC')) == '+3V3_RP' and func_net.get((ref, 'GND')) == 'GND')
    # data: J1 -> 75R -> '245 B <-> A -> GPIO; 100k pull-up on the buffer side
    dbuf = None
    for i in range(8):
        p = sig_pin('BD%d' % i)
        n = hp(p)
        ds = next((node_net.get((r, str(9 - k))) for (r, pin, f) in nets.get(n, []) if r.startswith('RN')
                   for k in (int(pin),) if k <= 4), None)
        chk('J1.%d BD%d -> 75R' % (p, i), ds is not None and through_r(n, ds, arrays=True) == '4x75R')
        hops = across(ds, None)
        ok = len(hops) == 1 and hops[0][0] in B245 and hops[0][1].startswith('B') and hops[0][2] == rp(d0 + i)
        chk('BD%d -> 74LVC245A B <-> A -> GP%d (C1P_PIN_D0 + %d)' % (i, d0 + i, i), ok)
        if ok:
            chk('BD0-BD7 share one transceiver', dbuf in (None, hops[0][0]))
            dbuf = hops[0][0]
        chk('BD%d pulled up by 100k (buffer side)' % i, pd(ds) == '4x100k')
    # Phi2, R/W: J1 -> 74LVC2G17 (Schmitt) -> GPIO, 100k pull-up
    for sig, g in (('PHI2', gphi), ('RW', grw)):
        p = sig_pin(sig)
        n = hp(p)
        hops = across(n, None)
        chk('J1.%d %s -> 74LVC2G17 (Schmitt) -> GP%d' % (p, sig, g),
            len(hops) == 1 and hops[0][0] in G17 and hops[0][2] == rp(g))
        chk('%s pulled up by 100k' % sig, pd(n) == '4x100k')
    if dbuf:
        chk('data transceiver DIR = GP%d (C1P_PIN_DRIVE)' % drive, func_net.get((dbuf, 'A->B')) == rp(drive))
        # DD's enable: the NAND of DRIVE and the buffered strobes; the data /OE: DRIVE AND that NAND, so with
        # DRIVE low the transceiver listens in every cycle (tools/audit/bus_logic.py runs the cycles)
        g = G10[0]
        ins = {node_net.get((g, k)) for k in ('1', '3', '6')}
        nand_out = node_net.get((g, '4'))
        chk('74LVC1G10 = NAND(DRIVE, R/W, Phi2) (the buffered strobes)', ins == {rp(drive), rp(grw), rp(gphi)})
        chk('74LVC1G10 on +3V3_RP', node_net.get((g, '5')) == '+3V3_RP' and node_net.get((g, '2')) == 'GND')
        and_gate = G11[0]
        and_ins = sorted(node_net.get((and_gate, pin_num)) or '' for pin_num in ('1', '3', '6'))
        chk('data /OE = 74LVC1G11 output = AND(DRIVE, the NAND, +3V3_RP)',
            func_net.get((dbuf, 'CE')) == node_net.get((and_gate, '4')) and
            and_ins == sorted([rp(drive), nand_out, '+3V3_RP']))
        chk('74LVC1G11 on +3V3_RP',
            node_net.get((and_gate, '5')) == '+3V3_RP' and node_net.get((and_gate, '2')) == 'GND')
        dr = through_r(rp(drive), 'GND')
        chk('DRIVE pulled down (%s) under RP2350-E9\'s 8.2 kOhm' % dr, dr is not None and ohms(dr) <= 8.2e3)
        # DD: the same NAND output -> 74LVC3G07 (open drain) -> J1.3
        n = hp(sig_pin('DD'))
        hops = across(n, None)
        chk('J1.3 DD <- 74LVC3G07 open drain <- the NAND output', len(hops) == 1 and hops[0][0] in G07 and
            hops[0][2] == nand_out)
        chk('DD has no pull resistor (the 600 board\'s 220R / 390R holds it)', pd(n) is None and pdn(n) is None)
    # IRQ*, NMI*: GPIO -> 74LVC3G07 (open drain) -> J1, the driver's input pulled up
    for sig, g in (('IRQ*', girq), ('NMI*', gnmi)):
        p = sig_pin(sig)
        n = hp(p)
        hops = across(n, None)
        chk('GP%d -> 74LVC3G07 (open drain) -> J1.%d %s' % (g, p, sig),
            len(hops) == 1 and hops[0][0] in G07 and hops[0][2] == rp(g))
        chk('%s driver input pulled up (off through reset)' % sig, through_r(rp(g), '+3V3_RP') is not None)
        chk('%s has no pull resistor on the card' % sig, pd(n) is None and pdn(n) is None)
    for ref in G17 + G07:
        chk('%s VCC on +3V3_RP' % ref, func_net.get((ref, 'VCC')) == '+3V3_RP' and func_net.get((ref, 'GND')) == 'GND')
    # DIPs, debug UART, LED
    for k, n in enumerate(('RAM', 'FLOPPY')):
        g = dip0 + k
        net = rp(g)
        chk('GP%d (DIP %s) -> the switch -> GND, pulled up' % (g, n),
            net is not None and through_r(net, '+3V3_RP', arrays=True) is not None and
            any(r in DIP for (r, _, _) in nets.get(net, [])))
    for g, net in ((txd, 'DBG_TX'), (rxd, 'DBG_RX')):
        chk('GP%d (%s) on a test pad' % (g, net), rp(g) == net and any(r.startswith('TP') for r, _, _ in nets[net]))
    chk('GP%d (C1P_PIN_LED) -> R -> LED' % led, through_r(rp(led), 'RP_LED_A') is not None)
    used = set(hot) | {girq, gnmi, dip0, dip0 + 1, txd, rxd, led}
    for g in sorted(set(range(48)) - used):
        chk('GP%d unused' % g, unconnected(rp(g)))

    # ---- RP2354B support ----
    pm = PINMAP
    sd = {k: define(pm, 'PIN_SD_HOST_' + k) for k in ('CS', 'SCK', 'MISO', 'MOSI')}
    led_strip = define(pm, 'PIN_LED_STRIP')
    u0rx, u0tx = define(pm, 'PIN_UART0_RX'), define(pm, 'PIN_UART0_TX')
    run_io, bsel_io = define(pm, 'PIN_RP2040_RUN', -2), define(pm, 'PIN_RP2040_BOOTSEL', -2)
    cd_io = define(pm, 'PIN_CARD_DETECT', -2)
    if run_io < 0 or bsel_io < 0:
        note('fujiversal-osic1p.h has no PIN_RP2040_RUN / PIN_RP2040_BOOTSEL: this board wires S3 IO4 / IO5 '
             'to the RP\'s RUN / QSPI_SS (as every on-cart S3 board); the pin map needs them')
        run_io, bsel_io = 4, 5
    if cd_io < 0:
        note('fujiversal-osic1p.h PIN_CARD_DETECT is NC: this board wires the microSD card detect to IO42')
        cd_io = 42
    chk('RP USB_DP -> 27R -> S3 USB_D+ (IO20)', through_r(func_net.get((U1, 'USB_DP')), func_net.get((U2, 'USB_D+'))) == '27R')
    chk('RP USB_DM -> 27R -> S3 USB_D- (IO19)', through_r(func_net.get((U1, 'USB_DM')), func_net.get((U2, 'USB_D-'))) == '27R')
    run, ss = func_net.get((U1, 'RUN')), func_net.get((U1, '~{QSPI_SS}'))
    chk('S3 IO%d (RUN) -> 1k -> RP RUN (active low, no inverter)' % run_io, through_r(s3(run_io), run) == '1k')
    chk('S3 IO%d (BOOTSEL) -> 1k -> RP QSPI_SS' % bsel_io, through_r(s3(bsel_io), ss) == '1k')
    chk('RUN pull-up to the RP rail', through_r(run, '+3V3_RP') == '10k')
    chk('QSPI_SS pull-up to the RP rail', through_r(ss, '+3V3_RP') == '10k')
    for f in ('QSPI_SCLK', 'QSPI_SD0', 'QSPI_SD1', 'QSPI_SD2', 'QSPI_SD3'):
        chk('RP %s unconnected (the flash is in the package)' % f, unconnected(func_net.get((U1, f))))
    for f in ('IOVDD', 'QSPI_IOVDD', 'USB_OTP_VDD', 'ADC_AVDD', 'VREG_VIN'):
        pins = rp_pins(f)
        chk('RP %s present' % f, bool(pins))
        for pin, n in pins:
            chk('RP %s (pin %s) on +3V3_RP' % (f, pin), n == '+3V3_RP')
    chk('VREG_AVDD from +3V3_RP through 33R (datasheet Figure 19)', through_r('+3V3_RP', func_net.get((U1, 'VREG_AVDD'))) == '33R')
    for pin, n in rp_pins('DVDD') + rp_pins('VREG_FB'):
        chk('RP DVDD/VREG_FB (pin %s) on DVDD' % pin, n == 'DVDD')
    dvdd_caps = [r for r, _, _ in nets['DVDD'] if r.startswith('C')]
    chk('DVDD: a capacitor for each of its 3 pins + the regulator output (%d)' % len(dvdd_caps), len(dvdd_caps) >= 4)
    lx = func_net.get((U1, 'VREG_LX'))
    chk('VREG_LX -> 3.3uH -> DVDD', any(val == '3.3uH' and {node_net.get((r, '1')), node_net.get((r, '2'))} == {lx, 'DVDD'}
                                        for r, (val, _, _) in parts.items() if r.startswith('L')))
    chk('+3V3_RP is the AP2112K output', node_net.get((LDO, '5')) == '+3V3_RP')
    chk('RP LDO input and enable on +5V', node_net.get((LDO, '1')) == '+5V' and node_net.get((LDO, '3')) == '+5V')
    xo = func_net.get((U1, 'XOUT'))
    chk('crystal: XIN direct, XOUT through 1k', through_r(xo, 'XOUT_Y') == '1k')
    chk('RP GND / VREG_PGND on GND', func_net.get((U1, 'GND')) == 'GND' and func_net.get((U1, 'VREG_PGND')) == 'GND')

    # ---- power: USB only, the fuse, the buck ----
    chk('VBUS -> resettable fuse -> +5V', any(r.startswith('F') and {node_net.get((r, '1')), node_net.get((r, '2'))} ==
                                              {'VBUS', '+5V'} for r in parts))
    b = lambda f: func_net.get((BUCK, f))
    chk('TLV62569 VIN and EN on +5V (EN terminated: datasheet 7.4.1)', b('VIN') == '+5V' and b('EN') == '+5V')
    fh, fl = through_r('+3V3', b('FB')), through_r(b('FB'), 'GND')
    chk('TLV62569 FB divider from +3V3', fh is not None and fl is not None)
    if fh and fl:
        v = 0.6 * (1 + ohms(fh) / ohms(fl))
        chk('buck output %.3f V (VFB 0.588-0.612: %.2f-%.2f V) inside 3.0-3.6 V (ESP32-S3 VDD)' % (
            v, v * 0.98, v * 1.02), 3.0 <= v * 0.98 and v * 1.02 <= 3.6)
        chk('TLV62569 R2 (%s) <= 200 kOhm (datasheet 8.2.2.2)' % fl, ohms(fl) <= 200e3)
    chk('TLV62569 SW -> 2.2uH -> +3V3', any(val == '2.2uH' and {node_net.get((r, '1')), node_net.get((r, '2'))} ==
                                            {b('SW'), '+3V3'} for r, (val, _, _) in parts.items() if r.startswith('L')))

    # ---- USB-C ----
    esd = lambda p: node_net.get((ESD, p))
    chk('USBLC6: D- on I/O1 (1, 6), D+ on I/O2 (3, 4), VBUS clamp, GND',
        esd('1') == esd('6') == func_net.get((UCP, 'D-')) and esd('3') == esd('4') == func_net.get((UCP, 'D+'))
        and esd('5') == 'VBUS' and esd('2') == 'GND')
    chk('CP2102N RSTb pull-up 1k (datasheet)', through_r(func_net.get((UCP, '~{RST}')), '+3V3') == '1k')
    chk('CC1 / CC2 5.1k Rd to GND', all(through_r(n, 'GND') == '5.1k' for n in ('CC1', 'CC2')))

    # ---- S3 pins ----
    chk('SD CS  IO%d -> DAT3/CS' % sd['CS'], s3(sd['CS']) == node_net.get((JSD, '2')))
    chk('SD MOSI IO%d -> CMD' % sd['MOSI'], s3(sd['MOSI']) == node_net.get((JSD, '3')))
    chk('SD SCK IO%d -> CLK' % sd['SCK'], s3(sd['SCK']) == node_net.get((JSD, '5')))
    chk('SD MISO IO%d -> DAT0' % sd['MISO'], s3(sd['MISO']) == node_net.get((JSD, '7')))
    chk('SD card detect IO%d -> CD' % cd_io, s3(cd_io) == node_net.get((JSD, '9')))
    chk('microSD VDD on +3V3, VSS on GND', node_net.get((JSD, '4')) == '+3V3' and node_net.get((JSD, '6')) == 'GND')
    chk('LED strip IO%d -> R -> WS2812 DIN' % led_strip, through_r(s3(led_strip), node_net.get((WS, '3'))) is not None)
    chk('UART0 TX IO%d is TXD0 -> CP2102N RXD' % u0tx, u0tx == 43 and func_net.get((U2, 'TXD0')) == func_net.get((UCP, 'RXD')))
    chk('UART0 RX IO%d is RXD0 <- CP2102N TXD' % u0rx, u0rx == 44 and func_net.get((U2, 'RXD0')) == func_net.get((UCP, 'TXD')))
    for io in (3, 45, 46):
        chk('S3 strapping IO%d left alone' % io, unconnected(s3(io)))
    for io in range(26, 38):
        chk('S3 IO%d (flash/PSRAM on N16R8) unused' % io, unconnected(s3(io)))

    # ---- general ----
    for n, nodes in nets.items():
        if not n.startswith('unconnected'):
            chk('net %s has >= 2 pins' % n, len(nodes) >= 2)
    for r in parts:
        dnp = field(r, 'dnp') or parts[r][2].find('property[@name="dnp"]') is not None
        if not r.startswith(('TP', '#', 'H')) and r != by_value('LA probe')[0]:
            chk('%s has an LCSC code' % r, bool(field(r, 'LCSC')))
    print('%d checks, %d failed' % (count, fails))
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
