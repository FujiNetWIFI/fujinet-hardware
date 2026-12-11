#!/usr/bin/env python3
"""Cross-check the FujiNet-PCjr Rev0 schematic netlist against the firmware that has to run on it --
independently of tools/design.py.

Exports a fresh netlist with kicad-cli and reads, from the fujinet-firmware repository ($FUJINET_FIRMWARE,
default ~/Workspace/fujinet-firmware) at the git ref $FUJINET_FIRMWARE_REF (default origin/master; the files'
sha256 are printed), and from its pico/fujiversal submodule at the commit that ref pins:
  pico/fujiversal boards/isa_proto_260402.pio    A0_PIN, D0_PIN, MEMR / MEMW / IOR / IOW, AEN, CLK, RESET, SPARE,
                                                 LED, JUMPER_IO0-FD4, DATA_WIDTH, ADDR_WIDTH
  pico/fujiversal ISACard.cpp                    ALE (GP34, set up as an input)
  pico/fujiversal diag_uart.cpp                  the diagnostic UART's TX pin
  include/pinmap/fujiversal-isa.h                S3 SD / LED / UART pins, RUN / BOOTSEL (if any)
and checks every one of them, plus the PCjr I/O channel's pinout (its own copy, below), against the pin
*functions* the netlist reports (GPIOn on the RP2354B, IOn on the S3, the bus switches' A / B pins): each line must
reach exactly its GPIO through exactly one SN74CB3T3245 channel (-CARD SLCTD to AEN_PIN, which the firmware drives
in PCjr mode), every switch on the RP's rail with OE* low, CLK_PIN held low through 1k (PCjr mode), the hooks only
through their (open) solder jumpers, the strobes pulled up.  The expansion RAM, which no firmware touches, is checked
against the PCjr's memory map instead: its address and data pins on the slot's A0-A18 / D0-D7 (in any order: an SRAM's
lines are interchangeable), OE* / WE* on -MEMR / -MEMW, the '151's straps selecting exactly 20000h-9FFFFh, its enable
on the DIP switch's sixth position, the RAM on the PCjr's fused +5V and nowhere near the RP.

Firmware that does not yet match this board is reported as NOTE lines, not failures: the README lists the
changes.

Usage: python3 tools/check_nets.py         exit 1 on any failure
"""
import hashlib, os, re, subprocess, sys, tempfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.dirname(HERE)
FW = os.environ.get('FUJINET_FIRMWARE', os.path.expanduser('~/Workspace/fujinet-firmware'))
REF = os.environ.get('FUJINET_FIRMWARE_REF', 'origin/master')
SUB = 'pico/fujiversal'
SCH = os.path.join(PRJ, 'FujiNet-PCjr-Rev0.kicad_sch')
PIO = 'boards/isa_proto_260402.pio'
CARD = 'ISACard.cpp'
DIAG = 'diag_uart.cpp'
PINMAP = 'include/pinmap/fujiversal-isa.h'

# The PCjr I/O channel (IBM PCjr Technical Reference p.2-22): an independent copy of the map
# (tools/audit/edge_pinout.py checks it against two more sources).
_A = ['D0', '+12V', 'D3', 'D5', 'D6', '+5V', 'A1', 'A3', 'A4', 'GND', 'A7', 'A9', 'A10', 'DRQ0', 'A13', 'A14', 'A16',
      'GND', 'A18', '-IOR', '-IOW', 'GND', 'HLDA', 'CLK', 'RESET', '+5V', '-HRQ', 'IRQ1', 'IRQ2', 'RESERVED']
_B = ['D1', 'D2', 'D4', 'GND', 'D7', 'A0', 'A2', 'GND', 'A5', 'A6', 'A8', '-DACK0', 'A11', 'A12', 'GND', 'A15', 'GND',
      'A17', 'A19', 'GND', '-MEMR', '-MEMW', 'ALE', 'GND', 'IO/-M', 'READY', '-CARD SLCTD', 'GND', 'IRQ7', 'AUDIO IN']
SLOT = {'%s%d' % (row, n + 1): sig for row, sigs in (('A', _A), ('B', _B)) for n, sig in enumerate(sigs)}
assert len(SLOT) == 60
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


def git(*args):
    return subprocess.run(['git', '-C', FW] + list(args), check=True, capture_output=True, text=True).stdout


SUB_COMMIT = None


def read(path, sub=False):
    global SUB_COMMIT
    if sub:
        if SUB_COMMIT is None:
            SUB_COMMIT = git('ls-tree', REF, SUB).split()[2]
        return subprocess.run(['git', '-C', os.path.join(FW, SUB), 'show', '%s:%s' % (SUB_COMMIT, path)],
                              check=True, capture_output=True, text=True).stdout
    return git('show', '%s:%s' % (REF, path))


def pio_define(name):
    m = re.search(r'\.define\s+public\s+%s\s+(\S+)' % re.escape(name), read(PIO, True))
    if not m:
        raise SystemExit('%s: no .define public %s' % (PIO, name))
    return int(m.group(1), 0)


def c_define(path, name, sub=False, default=None):
    m = re.search(r'#define\s+%s\s+(\S+)' % re.escape(name), read(path, sub))
    if not m:
        if default is not None:
            return default
        raise SystemExit('%s: no #define %s' % (path, name))
    val = m.group(1)
    if val == 'GPIO_NUM_NC':
        return -1
    m2 = re.match(r'GPIO_NUM_(\d+)', val)
    if m2:
        return int(m2.group(1))
    return int(val.rstrip('uUlL'), 0)


def main():
    for path, sub in ((PIO, True), (CARD, True), (DIAG, True), (PINMAP, False)):
        print('firmware %s%s @ %s: sha256 %s' % (SUB + '/' if sub else '', path, REF,
                                                 hashlib.sha256(read(path, sub).encode()).hexdigest()[:16]))
    print('firmware %s pinned at %s' % (SUB, SUB_COMMIT))
    fn = os.path.join(tempfile.gettempdir(), 'fujinet-pcjr-rev0-check.xml')
    subprocess.run(['kicad-cli', 'sch', 'export', 'netlist', '--format', 'kicadxml', '-o', fn, SCH],
                   check=True, capture_output=True)
    tree = ET.parse(fn)
    node_net, func_net, nets = {}, {}, {}
    canon = lambda n: n if n.startswith('unconnected') else n.rsplit('/', 1)[-1]
    for net in tree.iter('net'):
        name = canon(net.get('name'))
        for nd in net.iter('node'):
            ref, pin, fnc = nd.get('ref'), nd.get('pin'), (nd.get('pinfunction') or '')
            fnc = re.sub(r'_%s$' % re.escape(pin), '', fnc)   # kicad-cli appends _<pin>
            node_net[(ref, pin)] = name
            func_net.setdefault((ref, fnc), name)
            nets.setdefault(name, []).append((ref, pin, fnc))
    parts = {c.get('ref'): (c.findtext('value'), c.findtext('footprint'), c) for c in tree.iter('comp')}
    by_value = lambda v: sorted(r for r, (val, _, _) in parts.items() if val == v)
    unconnected = lambda n: n is None or n.startswith('unconnected')

    rp_ref = by_value('RP2354B')[0]
    s3_ref = by_value('ESP32-S3-WROOM-1-N16R8')[0]
    edge = by_value('PCjr I/O channel')[0]
    switches = by_value('SN74CB3T3245')
    dip = by_value('IO0 IO1 ROM0 ROM1 FD4 RAM')
    chk('five SN74CB3T3245 bus switches, one 6-way DIP switch', (len(switches), len(dip)) == (5, 1))

    def rp(gpio):
        for (ref, fnc), net in func_net.items():
            if ref == rp_ref and re.match(r'GPIO%d(/|$)' % gpio, fnc):
                return net
        return None

    rp_rail = func_net.get((rp_ref, 'IOVDD'))
    chk('RP IOVDD on +3V3_RP', rp_rail == '+3V3_RP')
    for sw in switches:
        chk('%s VCC on the RP\'s IOVDD rail (it isolates the bus whenever the RP is unpowered)' % sw,
            func_net.get((sw, 'VCC')) == rp_rail)
        chk('%s OE* on GND (always on)' % sw, func_net.get((sw, '~{OE}')) == 'GND')
        chk('%s GND on GND' % sw, func_net.get((sw, 'GND')) == 'GND')

    def through_switch(net):
        """[(switch, channel, the other side's net)] for every switch channel on net."""
        out = []
        for (ref, pin, fnc) in nets.get(net, []):
            if ref in switches and re.match(r'[AB]\d$', fnc):
                other = ('B' if fnc[0] == 'A' else 'A') + fnc[1]
                out.append((ref, fnc, func_net.get((ref, other))))
        return out

    def via_jumper(net):
        """Nets reached from net through exactly one solder jumper."""
        out = []
        for (ref, pin, fnc) in nets.get(net, []):
            if ref.startswith('JP'):
                out.append(node_net.get((ref, '2' if pin == '1' else '1')))
        return out

    # ---- the slot: every line the firmware uses, through one switch channel to its GPIO --------------
    gp = {'A0': pio_define('A0_PIN'), 'D0': pio_define('D0_PIN'), '-MEMR': pio_define('MEMR_PIN'),
          '-MEMW': pio_define('MEMW_PIN'), '-IOR': pio_define('IOR_PIN'), '-IOW': pio_define('IOW_PIN'),
          '-CARD SLCTD': pio_define('AEN_PIN'), 'RESET': pio_define('RESET_PIN')}
    chk('isa_proto_260402.pio: AEN_PIN is "AEN on a PC; /CARD SLCTD on a PCjr"',
        re.search(r'AEN_PIN\s+\d+\s*;\s*AEN on a PC; /CARD SLCTD on a PCjr', read(PIO, True)) is not None)
    chk('isa_proto_260402.pio: DATA_WIDTH 8, ADDR_WIDTH 20', (pio_define('DATA_WIDTH'), pio_define('ADDR_WIDTH')) == (8, 20))
    ale = 34   # no name in the firmware: the Universal-proto wires ALE to GP34 (JP35), which ISACard::setupPIO()
               # makes an input with every other bus pin (A0_PIN .. RESET_PIN, pulls off)
    chk('ISACard.cpp makes GP%d .. GP%d inputs, pulls off (ALE GP34 among them)' % (gp['A0'], gp['RESET']),
        'for (uint pin = A0_PIN; pin <= RESET_PIN; pin++)' in read(CARD, True) and 'gpio_disable_pulls(pin)' in
        read(CARD, True) and gp['A0'] < ale < gp['RESET'])
    gp['ALE'] = ale
    want = {}
    for k in range(20):
        want['A%d' % k] = gp['A0'] + k
    for k in range(8):
        want['D%d' % k] = gp['D0'] + k
    for sig in ('-MEMR', '-MEMW', '-IOR', '-IOW', '-CARD SLCTD', 'RESET', 'ALE'):
        want[sig] = gp[sig]
    chk('the firmware\'s bus GPIOs are distinct', len(set(want.values())) == len(want))
    pad_of = {sig: pad for pad, sig in SLOT.items()}
    for sig, gpio in sorted(want.items(), key=lambda kv: kv[1]):
        pad = pad_of[sig]
        net = node_net.get((edge, pad))
        hops = through_switch(net)
        chk('slot %s (%s) -> one bus-switch channel -> GPIO%d' % (sig, pad, gpio),
            len(hops) == 1 and hops[0][2] == rp(gpio) and rp(gpio) is not None)
        chk('slot %s (%s) touches no RP pin directly' % (sig, pad),
            not any(ref == rp_ref for ref, _, _ in nets.get(net, [])))
    # ---- the hooks: GP36 -> a channel -> JP -> I/O CH RDY; GP38 -> a channel -> JPs -> IRQ2/3/4/5/7 ----
    for gpio, sigs in ((36, ['READY']), (38, ['IRQ2', 'IRQ7'])):
        hops = through_switch(rp(gpio))
        chk('GP%d -> one bus-switch channel' % gpio, len(hops) == 1)
        hook = hops[0][2] if hops else None
        reach = sorted(via_jumper(hook)) if hook else []
        chk('GP%d\'s hook reaches %s, each only through its solder jumper' % (gpio, '/'.join(sigs)),
            reach == sorted(node_net.get((edge, pad_of[s])) for s in sigs))
        for sig in sigs:
            chk('slot %s has no copper path but its jumper' % sig,
                {r for r, _, _ in nets.get(node_net.get((edge, pad_of[sig])), [])} - {edge} <=
                {r for r in parts if r.startswith('JP')})
    note('the firmware drives neither hook (GP36 / GP38): the jumpers ship open')
    # ---- power, grounds, the unused fingers ---------------------------------------------------------
    for pad, sig in SLOT.items():
        net = node_net.get((edge, pad))
        if sig == 'GND':
            chk('slot GND (%s) on GND' % pad, net == 'GND')
        elif sig == '+5V':
            chk('PCjr +5V (%s) on PCJR_5V' % pad, net == 'PCJR_5V')
        elif sig not in want and sig not in ('READY', 'IRQ2', 'IRQ7'):
            chk('PCjr %s (%s) not connected' % (sig, pad), unconnected(net))
    clk = pio_define('CLK_PIN')
    on_clk = nets.get(rp(clk), [])
    strap = [r for r, p, f in on_clk if r.startswith('R') and parts[r][0] == '1k' and
             node_net.get((r, '1' if p == '2' else '2')) == 'GND']
    chk('CLK_PIN GP%d held low through 1k to GND, nothing else on it (PCjr mode)' % clk,
        len(strap) == 1 and {r for r, _, _ in on_clk} == {rp_ref, strap[0]})
    m = re.search(r'clockStopped\(\)', read(CARD, True))
    chk('ISACard.cpp picks PCjr mode from a stopped clock (clockStopped())', m is not None)
    # ---- the strobes' pull-ups (RP side, to the RP rail) ---------------------------------------------
    for sig in ('-MEMR', '-MEMW', '-IOR', '-IOW'):
        net = rp(want[sig])
        ups = [r for r in parts if r.startswith('RN') for k in range(1, 5)
               if node_net.get((r, str(k))) == net and node_net.get((r, str(9 - k))) == rp_rail]
        chk('%s (GP%d) pulled up to the RP rail' % (sig, want[sig]), len(ups) == 1 and parts[ups[0]][0] == '4x100k')
    # ---- the jumpers (GP41-45): to the DIP switch, its other side GND, pulled up --------------------
    for k, name in enumerate(('JUMPER_IO0', 'JUMPER_IO1', 'JUMPER_ROM0', 'JUMPER_ROM1', 'JUMPER_FD4')):
        gpio = pio_define(name)
        net = rp(gpio)
        on_dip = [pin for (ref, pin, _) in nets.get(net, []) if ref in dip]
        chk('%s (GP%d) -> DIP switch %d' % (name, gpio, k + 1), on_dip == [str(k + 1)])
        chk('DIP switch %d\'s other side on GND' % (k + 1), dip and node_net.get((dip[0], str(12 - k))) == 'GND')
        pulled = any(node_net.get((r, '1')) == rp_rail and node_net.get((r, '2')) == net for r in parts
                     if r.startswith('R') and not r.startswith('RN')) or \
            any(node_net.get((r, str(j))) == net and node_net.get((r, str(9 - j))) == rp_rail
                for r in parts if r.startswith('RN') for j in range(1, 5))
        chk('%s pulled up (10k) besides the RP\'s own pull-up' % name, pulled)
    # ---- the expansion RAM: 512K at 20000h-9FFFFh, on the slot side, its own decoder -----------------
    sram, dec = by_value('CY62148ELL-45ZSXI'), by_value('74HCT151')
    chk('one CY62148E SRAM and one 74HCT151 decoder', (len(sram), len(dec)) == (1, 1))
    if sram and dec:
        sram, dec = sram[0], dec[0]
        slot = lambda sig: node_net.get((edge, pad_of[sig]))
        ram = lambda f: func_net.get((sram, f))
        de = lambda f: func_net.get((dec, f))
        chk('SRAM A0-A18 on the slot\'s A0-A18 (one each, any order)',
            sorted(ram('A%d' % k) or '' for k in range(19)) == sorted(slot('A%d' % k) for k in range(19)))
        chk('SRAM I/O0-7 on the slot\'s D0-D7 (one each, any order)',
            sorted(ram('I/O%d' % k) or '' for k in range(8)) == sorted(slot('D%d' % k) for k in range(8)))
        chk('SRAM OE* on -MEMR, WE* on -MEMW', (ram('~{OE}'), ram('~{WE}')) == (slot('-MEMR'), slot('-MEMW')))
        chk('decoder S0 / S1 / S2 on the slot\'s A17 / A18 / A19',
            (de('S0'), de('S1'), de('S2')) == (slot('A17'), slot('A18'), slot('A19')))
        ram_rail = ram('VCC')
        chk('SRAM and decoder on the slot\'s +5V (PCJR_5V, ahead of the card\'s fuse), VSS / GND on GND',
            ram_rail == slot('+5V') == 'PCJR_5V' and de('VCC') == ram_rail and (ram('VSS'), de('GND')) == ('GND', 'GND'))
        sel = {k for k in range(8) if de('I%d' % k) == ram_rail}
        chk('decoder inputs: high exactly for A19..A17 = 1-4 (20000h-9FFFFh), the rest on GND',
            sel == {1, 2, 3, 4} and all(de('I%d' % k) == 'GND' for k in set(range(8)) - sel))
        chk('decoder Y* -> SRAM CE*, nothing else on it; Y open',
            de('~{Z}') == ram('~{CE}') and {r for r, _, _ in nets.get(ram('~{CE}'), [])} == {sram, dec} and
            unconnected(de('Z')))
        en = de('~{E}')
        on_dip = [pin for (ref, pin, _) in nets.get(en, []) if ref in dip]
        chk('decoder E* on DIP switch 6, its other side on GND', on_dip == ['6'] and
            node_net.get((dip[0], '7')) == 'GND')
        chk('decoder E* pulled up (10k) to the RAM\'s rail: switch 6 OFF = the RAM disabled',
            any(parts[r][0] == '10k' and {node_net.get((r, '1')), node_net.get((r, '2'))} == {ram_rail, en}
                for r in parts if r.startswith('R') and not r.startswith('RN')))
        rp_side = {n for (r, p), n in node_net.items() if r == rp_ref}
        rp_side |= {func_net.get((sw, 'B%d' % k)) for sw in switches for k in range(1, 9)}
        chk('the RAM touches no RP-side net (it is on the slot side of the switches)',
            not ({n for (r, p), n in node_net.items() if r in (sram, dec)} & (rp_side - {'GND'})))
    # ---- LED, the select side-set, the diagnostic UART ----------------------------------------------
    led = pio_define('LED_PIN')
    chk('LED_PIN GP%d -> a resistor -> an LED' % led,
        any(f == 'A' or f == 'K' for r, p, f in nets.get(next((n for (rr, pp), n in node_net.items()
            if rr.startswith('R') and node_net.get((rr, '1' if pp == '2' else '2')) == rp(led) and n != rp(led)),
            ''), [])))
    spare = pio_define('SPARE_PIN')
    la = by_value('LA probe')
    chk('SPARE_PIN GP%d (the PC-mode select side-set) on a test pad and the (unfitted) probe header only' % spare,
        {r for r, _, _ in nets.get(rp(spare), [])} - {rp_ref} - set(la) and
        all(r.startswith('TP') for r in {r for r, _, _ in nets.get(rp(spare), [])} - {rp_ref} - set(la)))
    m = re.search(r'#define\s+DIAG_PIN\s+(\d+)', read(DIAG, True))
    diag = int(m.group(1)) if m else 40
    chk('diagnostic UART TX GP%d on a test pad' % diag, any(r.startswith('TP') for r, _, _ in nets.get(rp(diag), [])))
    # ---- the S3 -------------------------------------------------------------------------------------
    s3 = lambda io: func_net.get((s3_ref, {19: 'USB_D-', 20: 'USB_D+'}.get(io, 'IO%d' % io)))
    for name in ('PIN_SD_HOST_CS', 'PIN_SD_HOST_SCK', 'PIN_SD_HOST_MISO', 'PIN_SD_HOST_MOSI'):
        io = c_define(PINMAP, name)
        chk('%s IO%d reaches the microSD' % (name, io), any(r.startswith('J') for r, _, _ in nets.get(s3(io), [])))
    led_io = c_define(PINMAP, 'PIN_LED_RGB', default=-2)
    if led_io == -2:
        led_io = c_define(PINMAP, 'PIN_LED_STRIP', default=48)
    chk('status LED IO%d -> a resistor -> the SK6812' % led_io, s3(led_io) == 'LED_STRIP')
    chk('S3 USB (IO19 / IO20) -> 27R -> RP USB_DM / USB_DP',
        all(any(node_net.get((r, a)) == s3(io) and node_net.get((r, b)) == func_net.get((rp_ref, f))
                for r in parts if r.startswith('R') for a, b in (('1', '2'), ('2', '1')))
            for io, f in ((19, 'USB_DM'), (20, 'USB_DP'))))
    run_pin = c_define(PINMAP, 'PIN_RP2040_RUN', default=-2)
    bsel_pin = c_define(PINMAP, 'PIN_RP2040_BOOTSEL', default=-2)
    chk('S3 IO4 -> 1k -> RP RUN; S3 IO5 -> 1k -> RP QSPI_SS (the fujiversal RUN / BOOTSEL forcing pins)',
        s3(4) == 'RUN_CTL' and s3(5) == 'BOOTSEL_CTL')
    if (run_pin, bsel_pin) != (4, 5):
        note('%s defines PIN_RP2040_RUN / BOOTSEL as %s / %s: the board wires IO4 / IO5 -- firmware change '
             '(README "Firmware changes")' % (PINMAP, run_pin if run_pin != -2 else 'none',
                                              bsel_pin if bsel_pin != -2 else 'none'))
    board = re.search(r'PICO_BOARD\s+"?([\w-]+)', read('CMakeLists.txt', True))
    note('the RP firmware builds for PICO_BOARD %s (16 MB flash); the RP2354B has 2 MB in package and the image is '
         '~90 KB, written by the S3 over PICOBOOT' % (board.group(1) if board else '?'))
    print('check_nets: %d checks, %d failures' % (count, fails))
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
