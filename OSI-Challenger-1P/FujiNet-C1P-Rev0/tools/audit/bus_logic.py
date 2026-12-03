#!/usr/bin/env python3
"""The bus glue of FujiNet-C1P Rev0 as logic: every 6502 cycle the firmware meets, run through the netlist.

check_nets.py checks that each wire goes where the design says; this checks that the design does what the
firmware assumes.  It exports a fresh netlist with kicad-cli and simulates the bus side in three states
(0, 1, Z, plus U for a floating input driven on), from the parts' datasheet functions, not from design.py:
  74LVC245A (TSSOP-20): DIR pin 1, OE* pin 19; A1-A8 = pins 2-9, B1-B8 = pins 18-11.  OE* high = both sides
      off; DIR high = A drives B, low = B drives A
  74LVC1G10 / 1G11 (DBV): A 1, B 3, C 6 -> Y 4 (NAND3 / AND3).  74LVC1G08 (DBV): A 1, B 2 -> Y 4 (AND2)
  74LVC2G17 (DBV): 1A 1 -> 1Y 6, 2A 3 -> 2Y 4 (buffers).  74LVC3G07 (DCT): 1A 1 -> 1Y 7, 2A 3 -> 2Y 5,
      3A 6 -> 3Y 2 (open drain: low or off)
  resistors under 1k (the 75R data series) are wires here; 1k and up to +3V3_RP or GND are weak pulls
and the outside world:
  the 600 board (SAMS 600 schematic, PDF p.15): the 6502 drives A0-A15, R/W and Phi2; its 8T28s drive BD0-BD7
      toward J1 whenever DD is high, and listen while a card pulls DD low; R9 220R / R74 390R hold DD at 3.19 V
      (a weak 1 here) while the C1P is on
  the RP (pico/osic1p/firmware/src/main.c, core1): DRIVE low and the data pins inputs, except from Phi2's
      rise in a read it answers (drive(): DRIVE high, then the data pins out) until after Phi2 falls
      (release(): the data pins in, then DRIVE low).  In reset every RP pin floats.

Checks, per cycle and phase: the RP sees the 6502's byte in Phi2 of every write; the card puts a byte on BD
and pulls DD low only in Phi2 of a read it answers, and lets go when Phi2 falls even if core1 is late; no
net has two drivers that disagree; the address and strobes reach the RP in every cycle; DD low exactly when
DRIVE . Phi2 . R/W; nothing on J1 is driven while the RP is in reset, the C1P is off or the cable is out.

Usage: python3 tools/audit/bus_logic.py [netlist.xml]    exit 1 on any failure
"""
import os, re, subprocess, sys, tempfile
import xml.etree.ElementTree as ElementTree

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.dirname(os.path.dirname(HERE))
SCH = os.path.join(PRJ, 'FujiNet-C1P-Rev0.kicad_sch')
FIRMWARE = os.environ.get('FUJINET_FIRMWARE', os.path.expanduser('~/Workspace/fn-osic1p'))
FIRMWARE_REF = os.environ.get('FUJINET_FIRMWARE_REF', '')
CARD = 'pico/osic1p/firmware/include/c1p_card.h'

# J1 of the Challenger 1P, OSI's numbering (an independent copy, as in check_nets.py)
J1_SIGNALS = {1: 'IRQ*', 2: 'NMI*', 3: 'DD', 4: 'BD0', 5: 'BD1', 6: 'BD2', 7: 'BD3', 12: 'A2', 13: 'A1', 14: 'A0',
              31: 'PHI2', 32: 'RW', 33: 'BD7', 34: 'BD6', 35: 'BD5', 36: 'BD4'}
J1_SIGNALS.update({15 + line: 'A%d' % (3 + line) for line in range(13)})

RAILS = {'+3V3_RP': '1', 'GND': '0'}
fails = 0
count = 0


def chk(desc, passed):
    global fails, count
    count += 1
    if not passed:
        fails += 1
        print('FAIL:', desc)


def define(name):
    if FIRMWARE_REF:
        text = subprocess.run(['git', '-C', FIRMWARE, 'show', '%s:%s' % (FIRMWARE_REF, CARD)], check=True,
                              capture_output=True, text=True).stdout
    else:
        text = open(os.path.join(FIRMWARE, CARD)).read()
    return int(re.search(r'#define\s+%s\s+(\d+)' % name, text).group(1))


def ohms(value):
    found = re.match(r'(?:\dx)?([\d.]+)([kMR]?)', value)
    return float(found.group(1)) * {'k': 1e3, 'M': 1e6, 'R': 1, '': 1}[found.group(2)]


def load(path):
    tree = ElementTree.parse(path)
    canon = lambda name: name if name.startswith('unconnected') else name.rsplit('/', 1)[-1]
    node_net = {}
    for net in tree.iter('net'):
        for node in net.iter('node'):
            node_net[(node.get('ref'), node.get('pin'))] = canon(net.get('name'))
    parts = {comp.get('ref'): comp.findtext('value') for comp in tree.iter('comp')}
    return node_net, parts


class Board:
    """The bus-side parts as drivers: links (sub-1k series parts), weak pulls, and logic outputs."""

    def __init__(self, node_net, parts):
        self.node_net, self.parts = node_net, parts
        pin = lambda ref, num: node_net.get((ref, str(num)))
        self.parent = {}
        self.pulls = []          # (net, '0' / '1')
        self.gates = []          # (kind, [input nets], output net)
        self.xcvrs = []          # (dir net, oe net, [(a net, b net)])
        for ref, val in parts.items():
            if ref.startswith('RN'):
                pairs = [(pin(ref, unit), pin(ref, 9 - unit)) for unit in range(1, 5)]
            elif ref.startswith('R'):
                pairs = [(pin(ref, 1), pin(ref, 2))]
            else:
                pairs = []
            for end_a, end_b in pairs:
                if end_a is None or end_b is None:
                    continue
                if ohms(val) < 1e3:
                    self.link(end_a, end_b)
                elif end_a in RAILS or end_b in RAILS:
                    rail, sig = (end_a, end_b) if end_a in RAILS else (end_b, end_a)
                    if sig not in RAILS:
                        self.pulls.append((sig, RAILS[rail]))
            if val == '74LVC245A':
                chans = [(pin(ref, 2 + bit), pin(ref, 18 - bit)) for bit in range(8)]
                self.xcvrs.append((pin(ref, 1), pin(ref, 19), chans))
            elif val == '74LVC1G10':
                self.gates.append(('nand', [pin(ref, 1), pin(ref, 3), pin(ref, 6)], pin(ref, 4)))
            elif val == '74LVC1G11':
                self.gates.append(('and', [pin(ref, 1), pin(ref, 3), pin(ref, 6)], pin(ref, 4)))
            elif val == '74LVC1G08':
                self.gates.append(('and', [pin(ref, 1), pin(ref, 2)], pin(ref, 4)))
            elif val == '74LVC2G17':
                self.gates += [('buf', [pin(ref, 1)], pin(ref, 6)), ('buf', [pin(ref, 3)], pin(ref, 4))]
            elif val == '74LVC3G07':
                self.gates += [('od', [pin(ref, inp)], pin(ref, out)) for inp, out in ((1, 7), (3, 5), (6, 2))]

    def find(self, net):
        while self.parent.get(net, net) != net:
            net = self.parent[net]
        return net

    def link(self, net_a, net_b):
        self.parent.setdefault(net_a, net_a)
        self.parent.setdefault(net_b, net_b)
        self.parent[self.find(net_a)] = self.find(net_b)

    def solve(self, strong_ext, weak_ext):
        """Net values for external strong / weak drivers {net: '0'/'1'/'U'}.  Returns (value of, contention list,
        drivers).  A net's value: its strong drivers (disagreeing = contention, 'X'), else its weak ones, else Z."""
        root = self.find
        val = {}

        def value(net):
            if net in RAILS:
                return RAILS[net]
            return val.get(root(net), 'Z')

        def as_in(level):                   # an LVC input: Z floats (U), X is unknown
            return level if level in '01' else 'U'

        for _round in range(40):
            strong, weak = {}, {}
            for net, level in strong_ext.items():
                strong.setdefault(root(net), []).append(('ext', level))
            for net, level in weak_ext.items():
                weak.setdefault(root(net), []).append(level)
            for net, level in self.pulls:
                weak.setdefault(root(net), []).append(level)
            for kind, ins, out in self.gates:
                levels = [as_in(value(inp)) for inp in ins]
                if kind == 'od':
                    if levels[0] != '1':
                        strong.setdefault(root(out), []).append((kind, '0' if levels[0] == '0' else 'U'))
                    continue
                if kind == 'buf':
                    result = levels[0]
                else:
                    result = '0' if '0' in levels else ('1' if all(lvl == '1' for lvl in levels) else 'U')
                    if kind == 'nand':
                        result = {'0': '1', '1': '0'}.get(result, 'U')
                strong.setdefault(root(out), []).append((kind, result))
            for dir_net, oe_net, chans in self.xcvrs:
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
                    pulls = set(weak[net])
                    new[net] = pulls.pop() if len(pulls) == 1 else 'X'
            if new == val:
                return value, clash, strong
            val = new
        raise SystemExit('bus_logic: no fixed point (a loop in the glue?)')


def main():
    if len(sys.argv) > 1:
        path = sys.argv[1]
    else:
        path = os.path.join(tempfile.mkdtemp(prefix='fujinet-c1p-'), 'bus.xml')
        subprocess.run(['kicad-cli', 'sch', 'export', 'netlist', '--format', 'kicadxml', '-o', path, SCH],
                       check=True, capture_output=True)
    node_net, parts = load(path)
    board = Board(node_net, parts)
    jref = next(ref for ref, val in parts.items() if val == 'C1P J1')
    rpref = next(ref for ref, val in parts.items() if val == 'RP2354B')
    j1_net = {sig: node_net[(jref, str(num))] for num, sig in J1_SIGNALS.items()}
    pin_a0, pin_d0 = define('C1P_PIN_A0'), define('C1P_PIN_D0')
    pin_rw, pin_phi2, pin_drive = define('C1P_PIN_RW'), define('C1P_PIN_PHI2'), define('C1P_PIN_DRIVE')
    pin_irq, pin_nmi = define('C1P_PIN_IRQ'), define('C1P_PIN_NMI')

    # the RP's GPIO nets, from the pin functions kicad-cli reports
    tree = ElementTree.parse(path)
    gpio = {}
    for net in tree.iter('net'):
        for node in net.iter('node'):
            found = re.match(r'GPIO(\d+)', node.get('pinfunction') or '')
            if node.get('ref') == rpref and found:
                gpio[int(found.group(1))] = net.get('name').rsplit('/', 1)[-1]
    rp_data = [gpio[pin_d0 + bit] for bit in range(8)]
    rp_addr = [gpio[pin_a0 + bit] for bit in range(16)]
    drive_net, rw_rp, phi_rp = gpio[pin_drive], gpio[pin_rw], gpio[pin_phi2]
    bus_data = [j1_net['BD%d' % bit] for bit in range(8)]

    ADDR, CPU, OURS, BUS = 0xC2A5, 0x3C, 0x96, 0x5A   # an address; bytes the 6502, the card and the 600 put out
    bits = lambda byte: ['01'[(byte >> bit) & 1] for bit in range(8)]

    def scene(name, c1p='on', phi2=0, read_write=1, cpu_writes=False, rp_state='idle', expect_listen=None,
              card_drives=False):
        """Run one cycle phase and check it.  c1p: on / off / unplugged; rp_state: idle (DRIVE low, data in),
        drive (DRIVE high, data out), late (drive() state after Phi2 fell), reset (all RP pins float)."""
        strong, weak = {}, {}
        if c1p == 'on':
            strong[j1_net['PHI2']] = '01'[phi2]
            strong[j1_net['RW']] = '01'[read_write]
            for bit in range(16):
                strong[j1_net['A%d' % bit]] = '01'[(ADDR >> bit) & 1]
            weak[j1_net['DD']] = '1'                      # R9 220R / R74 390R
        elif c1p == 'off':
            weak[j1_net['DD']] = '0'                      # the divider with +5V gone
        if rp_state in ('idle', 'drive', 'late'):
            strong[drive_net] = '1' if rp_state in ('drive', 'late') else '0'
            strong[gpio[pin_irq]] = strong[gpio[pin_nmi]] = '1'
        if rp_state in ('drive', 'late'):
            for net, level in zip(rp_data, bits(OURS)):
                strong[net] = level
        # the 600's 8T28s drive BD toward J1 while DD is high: solve once to find DD, then again with them on
        value, clash, drivers = board.solve(strong, weak)
        if c1p == 'on' and value(j1_net['DD']) == '1':
            for net, level in zip(bus_data, bits(CPU if cpu_writes else BUS)):
                strong[net] = level
            value, clash, drivers = board.solve(strong, weak)
        tag = '%s:' % name
        chk('%s no two drivers disagree on any net%s' % (tag, (' (' + ', '.join(sorted(clash)) + ')') if clash else ''),
            not clash)
        card_on_bd = any(any(kind != 'ext' for kind, _lvl in drivers.get(board.find(net), [])) for net in bus_data)
        dd_low = value(j1_net['DD']) == '0' and any(kind == 'od' for kind, _lvl in drivers.get(board.find(j1_net['DD']), []))
        if card_drives:
            chk('%s the card drives its byte onto BD0-BD7' % tag, [value(net) for net in bus_data] == bits(OURS))
            chk('%s DD pulled low (the 600 listens)' % tag, dd_low)
        else:
            chk('%s the card drives nothing onto BD0-BD7' % tag, not card_on_bd)
            chk('%s DD released' % tag, not dd_low)
        for sig in ('IRQ*', 'NMI*'):
            chk('%s %s released' % (tag, sig),
                not any(kind == 'od' and lvl == '0' for kind, lvl in drivers.get(board.find(j1_net[sig]), [])))
        if expect_listen is not None:
            chk('%s the RP reads the byte on BD0-BD7 (%02X)' % (tag, expect_listen),
                [value(net) for net in rp_data] == bits(expect_listen))
        if c1p == 'on':
            chk('%s the RP reads the address, R/W and Phi2' % tag,
                [value(net) for net in rp_addr] == ['01'[(ADDR >> bit) & 1] for bit in range(16)] and
                value(rw_rp) == '01'[read_write] and value(phi_rp) == '01'[phi2])
        return value

    # cycles the firmware sees (main.c c1p_core1_main)
    scene('read the card answers, Phi1 (decode)', phi2=0, read_write=1, expect_listen=BUS)
    scene('read the card answers, Phi2 (drive())', phi2=1, read_write=1, rp_state='drive', card_drives=True)
    scene('read the card answers, Phi2 fell, core1 late', phi2=0, read_write=1, rp_state='late')
    scene('read of another address, Phi2', phi2=1, read_write=1, expect_listen=BUS)
    scene('write the card claims, Phi1', phi2=0, read_write=0, cpu_writes=True, expect_listen=CPU)
    scene('write the card claims, Phi2 (write_sample())', phi2=1, read_write=0, cpu_writes=True, expect_listen=CPU)
    scene('a write while core1 is late in drive() state', phi2=1, read_write=0, cpu_writes=True, rp_state='late')
    scene('RP in reset, C1P running, Phi2', phi2=1, read_write=1, rp_state='reset')
    scene('RP in reset, C1P writing, Phi2', phi2=1, read_write=0, cpu_writes=True, rp_state='reset')
    scene('C1P off, card idle', c1p='off')
    scene('cable unplugged, card idle', c1p='unplugged')
    scene('cable unplugged, RP in reset', c1p='unplugged', rp_state='reset')

    # DD = the card's own-read window exactly: low iff DRIVE . Phi2 . R/W (8 combinations, C1P on)
    for drive in (0, 1):
        for phi2 in (0, 1):
            for read_write in (0, 1):
                strong = {drive_net: '01'[drive], j1_net['PHI2']: '01'[phi2], j1_net['RW']: '01'[read_write],
                          gpio[pin_irq]: '1', gpio[pin_nmi]: '1'}
                value, _clash, _drivers = board.solve(strong, {j1_net['DD']: '1'})
                chk('DD with DRIVE %d, Phi2 %d, R/W %d is %s' % (drive, phi2, read_write, 'low' if drive & phi2 & read_write else 'high'),
                    value(j1_net['DD']) == ('0' if drive & phi2 & read_write else '1'))

    print('%d checks, %d failed' % (count, fails))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
