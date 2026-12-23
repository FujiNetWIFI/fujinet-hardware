#!/usr/bin/env python3
"""The bus glue of FujiNet-BBC Rev0 as logic: every 1MHz bus cycle the firmware meets, run through the netlist.

check_nets.py checks that each wire goes where the firmware contract says; this checks that the glue does what the
contract assumes (the C1P lesson, 2026-12-03: emulation runs the card's C model, never its gates).  It exports a fresh
netlist with kicad-cli and simulates the bus side in three states (0, 1, Z, plus U for a floating input driven on and
X for a fight), from the parts' data-sheet functions, not from design.py:
  74LVC245A (TSSOP-20): DIR 1, OE* 19, A1-A8 = pins 2-9, B1-B8 = pins 18-11, VCC 20.  OE* high = both sides off;
      DIR high = A drives B, low = B drives A
  74LVC1G08 (DBV): A 1, B 2 -> Y 4 (AND).  74LVC1G14 (DBV): A 2 -> Y 4 (Schmitt inverter).  VCC 5 on each
  74LVC2G17 (DBV): 1A 1 -> 1Y 6, 2A 3 -> 2Y 4 (Schmitt buffers).  74LVC2G07 (DCK): 1A 1 -> 1Y 6, 2A 3 -> 2Y 4 (open drain)
  a part whose VCC pin is not at 1 is unpowered: its outputs float (LVC Ioff)
  resistors under 1k (the 33R data series) are wires; 1k and up from a rail are weak pulls, the stronger winning; the
      E_N delay (1k into 56 pF) is settled -- a wire -- except in the scenes that hold its capacitor at the old level
  solder jumpers ship open: their two pads are two nets, unless a scene closes them
and the BBC side (Acorn AN003): A0-A7 always driven (IC71, a 74LS244), 1MHzE and R/W driven, NRST driven; D0-D7
driven by IC72 (a 74LS245) only in a write while NPGFC or NPGFD is low, else an input or off; NIRQ / NNMI open collector
on 3k3 pull-ups; with the BBC off every line near 0 V.  The J1 pins are AN003's (bus_pinout.AN003), not design.py's.
The RP (docs/bbc_card.h): every pin an input but its outputs; DRIVE high and D0-D7 out only while it answers a read of
its own register; D0-D7 released before DRIVE drops; IRQ / NMI pulls low but for a request; in reset every pin floats.

Checks, per cycle: no net with two drivers that disagree; the RP reads the address, the strobes and (whenever it is not
driving) the data bus; the card drives D0-D7 only while it answers a read, still holds it in the delay after 1MHzE
falls, and lets go after it whatever the firmware does; with the BBC off the card drives nothing, even with DRIVE
stuck high; the card never drives NIRQ / NNMI high, and only through a closed jumper; Analogue In is untouched with
its jumper open; J2 is J1 pin for pin.

Usage: python3 tools/audit/bus_logic.py [netlist.xml]    exit 1 on any failure
"""
import os, re, subprocess, sys, tempfile
import xml.etree.ElementTree as ElementTree

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import bus_pinout                  # noqa: E402  (AN003's pin table: the bus, independent of design.py)

SCH = os.path.join(PRJ, 'FujiNet-BBC-Rev0.kicad_sch')
CARD = os.path.join(PRJ, 'docs', 'bbc_card.h')
fails = 0
count = 0


def chk(desc, passed):
    global fails, count
    count += 1
    if not passed:
        fails += 1
        print('FAIL:', desc)
    return passed


def define(name):
    text = open(CARD).read()
    return int(re.search(r'#define\s+%s\s+(\d+)' % name, text).group(1))


def ohms(value):
    found = re.match(r'(?:\dx)?([\d.]+)([kMR]?)', value)
    return float(found.group(1)) * {'k': 1e3, 'M': 1e6, 'R': 1, '': 1}[found.group(2)] if found else None


def load(path):
    tree = ElementTree.parse(path)
    canon = lambda name: name if name.startswith('unconnected') else name.rsplit('/', 1)[-1]
    node_net, gpio = {}, {}
    parts = {comp.get('ref'): comp.findtext('value') for comp in tree.iter('comp')}
    rp_ref = next(ref for ref, val in parts.items() if val == 'RP2354B')
    for net in tree.iter('net'):
        for node in net.iter('node'):
            node_net[(node.get('ref'), node.get('pin'))] = canon(net.get('name'))
            found = re.match(r'GPIO(\d+)', node.get('pinfunction') or '')
            if node.get('ref') == rp_ref and found:
                gpio[int(found.group(1))] = canon(net.get('name'))
    return node_net, parts, gpio


class Board:
    """The bus-side parts as drivers: links (sub-1k series parts), weak pulls, logic outputs with their supplies."""

    def __init__(self, node_net, parts, closed=()):
        pin = lambda ref, num: node_net.get((ref, str(num)))
        self.parent = {}
        self.pulls = []          # (net, rail net, ohms)
        self.gates = []          # (kind, [input nets], output net, supply net)
        self.xcvrs = []          # (dir net, oe net, [(a net, b net)], supply net)
        self.rails = {'GND', '+3V3_RP', '+3V3', '+5V', 'VBUS', 'AUX_5V'}
        self.delay = []          # (from net, to net): the RC delay's resistor, a wire once settled
        for ref, val in parts.items():
            if ref.startswith('RN') or ref.startswith('RS'):
                pairs = [(pin(ref, unit), pin(ref, 9 - unit)) for unit in range(1, 5)]
            elif re.match(r'R\d', ref):
                pairs = [(pin(ref, 1), pin(ref, 2))]
            elif re.match(r'JP\d', ref) and ref in closed:
                self.link(pin(ref, 1), pin(ref, 2))
                pairs = []
            else:
                pairs = []
            for end_a, end_b in pairs:
                rval = ohms(val)
                if end_a is None or end_b is None or rval is None:
                    continue
                if rval < 1e3:
                    self.link(end_a, end_b)
                elif (end_a in self.rails) != (end_b in self.rails):
                    rail, sig = (end_a, end_b) if end_a in self.rails else (end_b, end_a)
                    self.pulls.append((sig, rail, rval))
                elif end_a not in self.rails and end_b not in self.rails:
                    self.delay.append((end_a, end_b))
            if val == '74LVC245A':
                chans = [(pin(ref, 2 + bit), pin(ref, 18 - bit)) for bit in range(8)]
                self.xcvrs.append((pin(ref, 1), pin(ref, 19), chans, pin(ref, 20)))
            elif val == '74LVC1G08':
                self.gates.append(('and', [pin(ref, 1), pin(ref, 2)], pin(ref, 4), pin(ref, 5)))
            elif val == '74LVC1G14':
                self.gates.append(('inv', [pin(ref, 2)], pin(ref, 4), pin(ref, 5)))
            elif val == '74LVC2G17':
                self.gates += [('buf', [pin(ref, 1)], pin(ref, 6), pin(ref, 5)), ('buf', [pin(ref, 3)], pin(ref, 4), pin(ref, 5))]
            elif val == '74LVC2G07':
                self.gates += [('od', [pin(ref, 1)], pin(ref, 6), pin(ref, 5)), ('od', [pin(ref, 3)], pin(ref, 4), pin(ref, 5))]

    def find(self, net):
        while self.parent.get(net, net) != net:
            net = self.parent[net]
        return net

    def link(self, net_a, net_b):
        self.parent.setdefault(net_a, net_a)
        self.parent.setdefault(net_b, net_b)
        self.parent[self.find(net_a)] = self.find(net_b)

    def solve(self, rails, strong_ext, weak_ext, held=None):
        """rails: {rail net: '0' / '1'}; strong_ext {net: level}; weak_ext {net: (level, ohms)}; held {net: level}:
        an RC node its capacitor still holds (else the delay's resistor is a wire).  Returns (value of, clashes,
        drivers)."""
        root = self.find
        held = held or {}
        val = {}

        def value(net):
            if net in rails:
                return rails[net]
            return val.get(root(net), 'Z')

        def as_in(level):
            return level if level in '01' else 'U'

        for _round in range(60):
            strong, weak = {}, {}
            for net, level in strong_ext.items():
                strong.setdefault(root(net), []).append(('ext', level))
            for net, level in held.items():
                strong.setdefault(root(net), []).append(('rc', level))
            for src, dst in self.delay:
                if dst not in held and src not in held:
                    level = value(src)
                    if level in '01':
                        strong.setdefault(root(dst), []).append(('rc', level))
            for net, (level, rval) in weak_ext.items():
                weak.setdefault(root(net), []).append((rval, level))
            for net, rail, rval in self.pulls:
                weak.setdefault(root(net), []).append((rval, rails.get(rail, '0')))
            for kind, ins, out, sup in self.gates:
                if value(sup) != '1':
                    continue                                  # unpowered: the output floats
                levels = [as_in(value(inp)) for inp in ins]
                if kind == 'od':
                    if levels[0] != '0':
                        strong.setdefault(root(out), []).append((kind, '0' if levels[0] == '1' else 'U'))
                    continue
                if kind == 'buf':
                    result = levels[0]
                elif kind == 'inv':
                    result = {'0': '1', '1': '0'}.get(levels[0], 'U')
                else:
                    result = '0' if '0' in levels else ('1' if all(lvl == '1' for lvl in levels) else 'U')
                strong.setdefault(root(out), []).append((kind, result))
            for dir_net, oe_net, chans, sup in self.xcvrs:
                if value(sup) != '1':
                    continue
                dir_level, oe_level = as_in(value(dir_net)), as_in(value(oe_net))
                if oe_level == '1':
                    continue
                for side_a, side_b in chans:
                    if dir_level == '1':
                        strong.setdefault(root(side_b), []).append(
                            ('245', as_in(value(side_a)) if oe_level == '0' else 'U'))
                    elif dir_level == '0':
                        strong.setdefault(root(side_a), []).append(
                            ('245', as_in(value(side_b)) if oe_level == '0' else 'U'))
                    else:
                        strong.setdefault(root(side_a), []).append(('245', 'U'))
                        strong.setdefault(root(side_b), []).append(('245', 'U'))
            new, clash = {}, []
            for net in set(strong) | set(weak):
                if net in strong:
                    levels = {lvl for _kind, lvl in strong[net]}
                    if len(strong[net]) > 1 and ('U' in levels or len(levels) > 1):
                        clash.append(net)
                        new[net] = 'X'
                    else:
                        new[net] = levels.pop()
                else:
                    best = min(rval for rval, _unused_l in weak[net])
                    levels2 = {layer for rval, layer in weak[net] if rval == best}
                    new[net] = levels2.pop() if len(levels2) == 1 else 'X'
            if new == val:
                return value, clash, strong
            val = new
        raise SystemExit('bus_logic: no fixed point (a loop in the glue?)')


def main():
    if len(sys.argv) > 1:
        path = sys.argv[1]
    else:
        path = os.path.join(tempfile.mkdtemp(prefix='fujinet-bbc-'), 'bus.xml')
        subprocess.run(['kicad-cli', 'sch', 'export', 'netlist', '--format', 'kicadxml', '-o', path, SCH],
                       check=True, capture_output=True)
    node_net, parts, gpio = load(path)
    headers = sorted(ref for ref, val in parts.items() if val in ('1MHz bus', '1MHz bus out'))
    j_in = next(ref for ref in headers if parts[ref] == '1MHz bus')
    j_out = next(ref for ref in headers if parts[ref] == '1MHz bus out')
    sig_pin = {sig: pin for pin, sig in bus_pinout.AN003.items() if sig != '0V'}
    bbc = lambda sig: node_net[(j_in, str(sig_pin[sig]))]
    for pin in range(1, 35):
        chk('J2 pin %d is J1 pin %d' % (pin, pin), node_net.get((j_in, str(pin))) == node_net.get((j_out, str(pin))))
    gitem = lambda name: gpio[define('BBC_%s_PIN' % name)]
    rp_addr = [gpio[define('BBC_A0_PIN') + kdx] for kdx in range(8)]
    rp_data = [gpio[define('BBC_D0_PIN') + kdx] for kdx in range(8)]
    bbc_addr = [bbc('A%d' % kdx) for kdx in range(8)]
    bbc_data = [bbc('D%d' % kdx) for kdx in range(8)]
    bits = lambda val, num=8: ['01'[(val >> kdx) & 1] for kdx in range(num)]
    CPU, OURS, OTHER = 0x3C, 0x96, 0xA5
    rc_node = next(dst for _src, dst in Board(node_net, parts).delay)

    def scene(name, bbc_on=True, card='on', clock=0, rnw=1, sel=None, addr=0xD8, answer=False, release='',
              rc_hold=None, rst=1, pulls=(0, 0), closed=(), other=False, expect=None):
        """card: on / reset / off.  clock: 1MHzE.  sel: None, 'FC' or 'FD'.  release: '' (driving as the contract
        says), 'pins' (D0-D7 released, DRIVE still high) or 'stuck' (DRIVE and D0-D7 held high: a firmware fault).
        rc_hold: the E_N delay's capacitor still at this level (the moments after a 1MHzE edge)."""
        board = Board(node_net, parts, closed=[ref for ref in parts if parts[ref] in closed])
        rails = {'GND': '0', '+3V3_RP': '1' if card != 'off' else '0', '+3V3': '1' if card != 'off' else '0',
                 '+5V': '1' if card != 'off' else '0'}
        strong, weak = {}, {}
        if bbc_on:
            for net, bit in zip(bbc_addr, bits(addr)):
                strong[net] = bit
            strong[bbc('1MHzE')] = '01'[clock]
            strong[bbc('R/W')] = '01'[rnw]
            strong[bbc('NPGFC')] = '0' if sel == 'FC' else '1'
            strong[bbc('NPGFD')] = '0' if sel == 'FD' else '1'
            strong[bbc('NRST')] = '01'[rst]
            weak[bbc('NIRQ')] = ('1', 3.3e3)
            weak[bbc('NNMI')] = ('1', 3.3e3)
            weak[bbc('Analogue In')] = ('0', 9e3)
            if sel and not rnw:                          # IC72 drives the CPU's data in a write
                for net, bit in zip(bbc_data, bits(CPU)):
                    strong[net] = bit
            if sel and rnw and other:                    # another device answers a read of its own register
                for net, bit in zip(bbc_data, bits(OTHER)):
                    strong[net] = bit
        else:
            for sig in ['A%d' % kdx for kdx in range(8)] + ['D%d' % kdx for kdx in range(8)] + \
                    ['1MHzE', 'R/W', 'NPGFC', 'NPGFD', 'NRST', 'NIRQ', 'NNMI', 'Analogue In']:
                weak[bbc(sig)] = ('0', 1e3)                  # an unpowered machine: its lines near 0 V
        if card == 'on':
            strong[gitem('IRQ_PULL')] = '01'[pulls[0]]
            strong[gitem('NMI_PULL')] = '01'[pulls[1]]
            drive = answer or release in ('pins', 'stuck')
            strong[gitem('DRIVE')] = '01'[drive]
            if answer or release == 'stuck':
                for net, bit in zip(rp_data, bits(OURS)):
                    strong[net] = bit
        held = {rc_node: '01'[rc_hold]} if rc_hold is not None else None
        value, clash, drivers = board.solve(rails, strong, weak, held)
        tag = '%s:' % name
        chk('%s no two drivers disagree%s' % (tag, (' (' + ', '.join(sorted(clash)) + ')') if clash else ''), not clash)
        card_on = lambda net: any(kval != 'ext' for kval, _unused_l in drivers.get(board.find(net), []))
        card_on_d = [net for net in bbc_data if card_on(net)]
        if answer:
            chk('%s the card drives %02X onto D0-D7' % (tag, OURS), [value(num) for num in bbc_data] == bits(OURS))
        else:
            chk('%s the card drives nothing onto D0-D7' % tag, not card_on_d)
        if card == 'on' and bbc_on:
            chk('%s the RP reads A0-A7, 1MHzE (inverted), R/W, NPGFC, NPGFD, NRST' % tag,
                [value(num) for num in rp_addr] == bits(addr) and value(gitem('E_N')) == '01'[1 - clock] and
                value(gitem('RNW')) == '01'[rnw] and value(gitem('PGFC_N')) == ('0' if sel == 'FC' else '1') and
                value(gitem('PGFD_N')) == ('0' if sel == 'FD' else '1') and value(gitem('RST_N')) == '01'[rst])
            if expect is not None:
                chk('%s the RP reads %02X on its data pins' % (tag, expect), [value(num) for num in rp_data] == bits(expect))
        for sig, idx, jp_value in (('NIRQ', 0, 'IRQ'), ('NNMI', 1, 'NMI')):
            dval = [layer for kval, layer in drivers.get(board.find(bbc(sig)), []) if kval != 'ext']
            chk('%s %s: the card never drives it high' % (tag, sig), '1' not in dval)
            if card == 'on' and bbc_on:
                want = bool(pulls[idx]) and jp_value in closed
                chk('%s %s low exactly while its pull is up and its jumper closed' % (tag, sig),
                    (value(bbc(sig)) == '0') == want)
        if 'AUDIO' not in closed:
            chk('%s Analogue In untouched (its jumper open)' % tag, not card_on(bbc('Analogue In')))
        if card in ('off', 'reset') or not bbc_on:
            # (an open-drain low on NIRQ / NNMI into a dead BBC sinks nothing: allowed, and checked never high above)
            sinks = lambda net: all(kval == 'od' and layer == '0' for kval, layer in drivers.get(board.find(net), [])
                                    if kval != 'ext')
            touched = [num for num in bbc_addr + bbc_data + [bbc(sval) for sval in ('1MHzE', 'R/W', 'NPGFC', 'NPGFD',
                                                                                 'NRST', 'NIRQ', 'NNMI', 'Analogue In')]
                       if card_on(num) and not (bbc_on is False and sinks(num))]
            chk('%s the card drives nothing on the bus (%s)' % (tag, ', '.join(touched)), not touched)
        return value, drivers

    # the cycles the firmware sees, on a running BBC: a read of the card's DATA register at &FCD8
    scene('idle (1MHzE low, no select)', clock=0, expect=0x00)
    scene('FRED read of the card, 1MHzE high, the card answers', clock=1, sel='FC', answer=True)
    scene('the same, 1MHzE just fallen: the delay still holds the data (read hold)', clock=0, sel='FC', answer=True,
          rc_hold=0)
    scene('the same, the delay run out: the card lets go though DRIVE and D0-D7 are still up', clock=0, sel='FC',
          release='stuck', rc_hold=1)
    scene('then D0-D7 released, DRIVE still high', clock=0, sel='FC', release='pins')
    scene('then DRIVE low: listening again', clock=0, expect=0x00)
    scene('1MHzE rises with DRIVE already up: off until the delay runs out (no drive before the cycle)', clock=1,
          sel='FC', release='stuck', rc_hold=1)
    scene('FRED read of another device\'s register', clock=1, sel='FC', addr=0x40, other=True, expect=OTHER)
    scene('FRED write to the card', clock=1, rnw=0, sel='FC', expect=CPU)
    scene('JIM write', clock=1, rnw=0, sel='FD', addr=0x00, expect=CPU)
    scene('JIM read of the card, the card answers', clock=1, sel='FD', addr=0x10, answer=True)
    scene('the BBC in reset (NRST low), 1MHzE running', clock=1, rst=0, expect=0x00)
    scene('NIRQ pull up, jumper open', clock=0, pulls=(1, 0))
    scene('NIRQ pull up, jumper closed', clock=0, pulls=(1, 0), closed=('IRQ',))
    scene('NNMI pull up, jumper closed', clock=0, pulls=(0, 1), closed=('NMI',))
    scene('both pulls down, both jumpers closed', clock=0, closed=('IRQ', 'NMI'))
    scene('card in reset (its pins float), the BBC reading FRED', card='reset', clock=1, sel='FC', other=True)
    scene('card unpowered, the BBC writing FRED', card='off', clock=1, rnw=0, sel='FC')
    scene('card unpowered, the BBC reading another device', card='off', clock=1, sel='FC', addr=0x40, other=True)
    scene('BBC off, the card powered and idle', bbc_on=False)
    scene('BBC off, the firmware stuck driving (DRIVE high, D0-D7 out)', bbc_on=False, release='stuck')
    scene('BBC off, pulls up, jumpers closed', bbc_on=False, pulls=(1, 1), closed=('IRQ', 'NMI'))
    # the data buffer's OE* = DRIVE . E_N_DLY, settled: listening unless driving, driving only while 1MHzE is high
    for drive in (0, 1):
        for clock in (0, 1):
            rails = {'GND': '0', '+3V3_RP': '1', '+3V3': '1', '+5V': '1'}
            value, _unused_c, _unused_d = Board(node_net, parts).solve(
                rails, {gitem('DRIVE'): '01'[drive], bbc('1MHzE'): '01'[clock]}, {})
            pin_oe = [node_net.get((key, '19')) for key, val2 in parts.items() if val2 == '74LVC245A'
                      and node_net.get((key, '1')) == gitem('DRIVE')]
            want = drive & (1 - clock)
            chk('data buffer OE* with DRIVE %d, 1MHzE %d is %d' % (drive, clock, want),
                len(pin_oe) == 1 and value(pin_oe[0]) == '01'[want])
    addr_bufs = [key for key, val2 in parts.items() if val2 == '74LVC245A' and node_net.get((key, '1')) != gitem('DRIVE')]
    chk('the address buffer always listens (DIR high, OE* low)', len(addr_bufs) == 1 and
        node_net.get((addr_bufs[0], '1')) == '+3V3_RP' and node_net.get((addr_bufs[0], '19')) == 'GND')
    print('bus_logic: %d checks, %d failed' % (count, fails))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
