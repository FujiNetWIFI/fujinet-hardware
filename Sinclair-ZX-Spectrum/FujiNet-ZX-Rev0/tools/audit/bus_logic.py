#!/usr/bin/env python3
"""The bus glue of FujiNet-ZX Rev0 as logic: every Z80 cycle the firmware meets, run through the netlist.

check_nets.py checks that each wire goes where the firmware says; this checks that the glue does what the firmware
assumes (the C1P lesson, 2026-12-03: emulation runs the card's C model, never its gates).  It exports a fresh netlist
with kicad-cli and simulates the bus side in three states (0, 1, Z, plus U for a floating input driven on and X for
a fight), from the parts' data-sheet functions, not from design.py:
  74LVC245A (TSSOP-20): DIR 1, OE* 19, A1-A8 = pins 2-9, B1-B8 = pins 18-11, VCC 20.  OE* high = both sides off;
      DIR high = A drives B, low = B drives A
  74LVC1G08 (DBV): A 1, B 2 -> Y 4 (AND).  74AHCT1G32 (DBV): A 1, B 2 -> Y 4 (OR).  74LVC1G126 (DBV): OE 1, A 2 ->
      Y 4 (Y follows A while OE high, else Z).  VCC 5 on each
  74LVC2G17 (DBV): 1A 1 -> 1Y 6, 2A 3 -> 2Y 4 (buffers).  74LVC2G07 (DCK): 1A 1 -> 1Y 6, 2A 3 -> 2Y 4 (open drain)
  a part whose VCC pin is not at 1 is unpowered: its outputs float (LVC Ioff; the AHCT on the machine's own +5V)
  resistors under 1k (the 33R data series) are wires; 1k and up from a rail are weak pulls, the stronger winning
and the outside world, model by model:
  the Z80 drives A0-A15 and the strobes, D0-D7 in writes; the ULA drives CLK and /INT; /RESET and /NMI sit on the
      machine's pull-ups; the internal ROM drives D0-D7 in a read of 0000h-3FFFh while its select is low
  48K / 128K / +2: the ULA pulls /ROMCS (lower 25) low through R33 = 680R (48K service manual 1.5.1)
  +2A / +3: the gate array pulls ROM1 OE (upper 4) and ROM2 OE (lower 15) low through R7 / R8 = 1k (+3 service
      manual circuit diagram); the chip-1 ROM (ROM 0 / 1) on ROM1 OE, the chip-2 ROM (ROM 2 / 3) on ROM2 OE
  the RP (pico/zxspectrum/firmware, main.c / zx_card.h): every pin an input but its outputs; DRIVE high and D0-D7
      out only while it answers a read (data_drive()), released after /RD rises (data_release()); ROMCS_EN and
      A15_DENY high while its window is in, ROM2OE_EN too on an identified +2A / +3 (zx_outputs()); RESET / NMI
      pulls low but for a pulse; in reset or unpowered every pin floats
Checks, per cycle: no net with two drivers that disagree; the RP reads the address, the strobes and (whenever it is
not driving) the data bus; the card drives D0-D7 only while it answers a read and lets go when /RD rises even with
core1 late; the internal ROM is off whenever the card answers in the window; the card never drives /RESET or /NMI
high, never touches lower 15 unless ROM2OE_EN is up; the through-port's A15 is A15 OR A15_DENY, and plain A15 with
the card unpowered; nothing reaches the edge with the card unpowered or in reset.

Known firmware follow-up, reported in a NOTE: zx_power_lost() leaves the window state unchanged, so ROMCS_EN can
stay high with the Spectrum off and push the RP's 3.3 V into the dead machine through R33 (680R) / R7-R8 (1k).

Usage: python3 tools/audit/bus_logic.py [netlist.xml]    exit 1 on any failure
"""
import os, re, subprocess, sys, tempfile
import xml.etree.ElementTree as ElementTree

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import edge_pinout                 # noqa: E402  (MAME's exp.h table: the edge, independent of design.py)

SCH = os.path.join(PRJ, 'FujiNet-ZX-Rev0.kicad_sch')
FIRMWARE = os.path.expanduser(os.environ.get('FUJINET_FIRMWARE', '~/Workspace/fn-zx'))
CARD = 'pico/zxspectrum/firmware/include/zx_card.h'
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
    text = open(os.path.join(FIRMWARE, CARD)).read()
    return int(re.search(r'#define\s+%s\s+(\d+)' % name, text).group(1))


def ohms(value):
    found = re.match(r'(?:\dx)?([\d.]+)([kMR]?)', value)
    return float(found.group(1)) * {'k': 1e3, 'M': 1e6, 'R': 1, '': 1}[found.group(2)] if found else None


def load(path):
    tree = ElementTree.parse(path)
    canon = lambda name: name if name.startswith('unconnected') else name.rsplit('/', 1)[-1]
    node_net, gpio = {}, {}
    parts = {comp.get('ref'): comp.findtext('value') for comp in tree.iter('comp')}
    rp_pins = next(ref for ref, val in parts.items() if val == 'RP2354B')
    for net in tree.iter('net'):
        for node in net.iter('node'):
            node_net[(node.get('ref'), node.get('pin'))] = canon(net.get('name'))
            found = re.match(r'GPIO(\d+)', node.get('pinfunction') or '')
            if node.get('ref') == rp_pins and found:
                gpio[int(found.group(1))] = canon(net.get('name'))
    return node_net, parts, gpio


class Board:
    """The bus-side parts as drivers: links (sub-1k series parts), weak pulls, logic outputs with their supplies."""

    def __init__(self, node_net, parts):
        pin = lambda ref, num: node_net.get((ref, str(num)))
        self.parent = {}
        self.pulls = []          # (net, rail net, ohms)
        self.gates = []          # (kind, [input nets], output net, supply net)
        self.xcvrs = []          # (dir net, oe net, [(a net, b net)], supply net)
        self.rails = {'GND', '+3V3_RP', '+3V3', '+5V', 'ZX_5V', 'VBUS'}
        for ref, val in parts.items():
            if ref.startswith('RN') or ref.startswith('RS'):
                pairs = [(pin(ref, unit), pin(ref, 9 - unit)) for unit in range(1, 5)]
            elif re.match(r'R\d', ref):
                pairs = [(pin(ref, 1), pin(ref, 2))]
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
            if val == '74LVC245A':
                chans = [(pin(ref, 2 + bit), pin(ref, 18 - bit)) for bit in range(8)]
                self.xcvrs.append((pin(ref, 1), pin(ref, 19), chans, pin(ref, 20)))
            elif val == '74LVC1G08':
                self.gates.append(('and', [pin(ref, 1), pin(ref, 2)], pin(ref, 4), pin(ref, 5)))
            elif val == '74AHCT1G32':
                self.gates.append(('or', [pin(ref, 1), pin(ref, 2)], pin(ref, 4), pin(ref, 5)))
            elif val == '74LVC1G126':
                self.gates.append(('tri', [pin(ref, 1), pin(ref, 2)], pin(ref, 4), pin(ref, 5)))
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

    def solve(self, rails, strong_ext, weak_ext):
        """rails: {rail net: '0' / '1'}; strong_ext {net: level}; weak_ext {net: (level, ohms)}.  Returns (value of,
        clashes, drivers)."""
        root = self.find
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
                if kind == 'tri':
                    if levels[0] == '1':
                        strong.setdefault(root(out), []).append((kind, levels[1]))
                    elif levels[0] == 'U':
                        strong.setdefault(root(out), []).append((kind, 'U'))
                    continue
                if kind == 'buf':
                    result = levels[0]
                elif kind == 'and':
                    result = '0' if '0' in levels else ('1' if all(lvl == '1' for lvl in levels) else 'U')
                else:
                    result = '1' if '1' in levels else ('0' if all(lvl == '0' for lvl in levels) else 'U')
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
        path = os.path.join(tempfile.mkdtemp(prefix='fujinet-zx-'), 'bus.xml')
        subprocess.run(['kicad-cli', 'sch', 'export', 'netlist', '--format', 'kicadxml', '-o', path, SCH],
                       check=True, capture_output=True)
    node_net, parts, gpio = load(path)
    board = Board(node_net, parts)
    socket = next(ref for ref, val in parts.items() if val == 'ZX edge socket')
    fingers = next(ref for ref, val in parts.items() if val == 'ZX through-port')
    edge = edge_pinout.mame_rows()
    where = {}
    for (pos, side, model), sig in edge.items():
        if model == '48K' or sig in ('/ROM1OE', '/ROM2OE'):
            where.setdefault(sig, (pos, side))
    zx_net = lambda sig: node_net[(socket, str(2 * (where[sig][0] + 1) - (1 if where[sig][1] == 'U' else 0)))]
    tp_a15 = node_net[(fingers, 'B1')]
    gitem = lambda name: gpio[define('ZX_%s_PIN' % name)]
    rp_addr = [gpio[define('ZX_A0_PIN') + kdx] for kdx in range(16)]
    rp_data = [gpio[define('ZX_D0_PIN') + kdx] for kdx in range(8)]
    zx_addr = [zx_net('A%d' % kdx) for kdx in range(16)]
    zx_data = [zx_net('D%d' % kdx) for kdx in range(8)]
    strobes = {'/MREQ': 'MREQ', '/IORQ': 'IORQ', '/RD': 'RD', '/WR': 'WR', '/M1': 'M1'}
    bits = lambda val, num=8: ['01'[(val >> kdx) & 1] for kdx in range(num)]
    CPU, OURS, ROM, ULA = 0x3C, 0x96, 0xF3, 0xFF
    outs_rp = ('DRIVE', 'ROMCS', 'DENY', 'ROM2OE', 'RESET_PULL', 'NMI_PULL')

    def scene(name, model='48K', zx_on=True, card='on', cycle='mread', addr=0x0066, window=False, rom2oe=False,
              answer=False, late=False, deny=None, pulls=(0, 0), rom_chip=1, expect=None):
        """card: on / reset / off (no USB).  cycle: m1 / mread / refresh / mwrite / ioread / iowrite / inta / idle."""
        rails = {'GND': '0', '+3V3_RP': '1' if card != 'off' else '0', '+3V3': '1' if card != 'off' else '0',
                 '+5V': '1' if card != 'off' else '0', 'ZX_5V': '1' if zx_on else '0'}
        strong, weak = {}, {}
        levels = {'m1': (0, 1, 0, 1, 0), 'mread': (0, 1, 0, 1, 1), 'refresh': (0, 1, 1, 1, 0),
                  'mwrite': (0, 1, 1, 0, 1),
                  'ioread': (1, 0, 0, 1, 1), 'iowrite': (1, 0, 1, 0, 1), 'inta': (1, 0, 1, 1, 0), 'idle': (1, 1, 1, 1,
                                                                                                           1)}
        mreq, iorq, rd_n, wr_n, m1_n = levels[cycle]
        if zx_on:
            for net, bit in zip(zx_addr, bits(addr, 16)):
                strong[net] = bit
            for sig, val in zip(('/MREQ', '/IORQ', '/RD', '/WR', '/M1'), (mreq, iorq, rd_n, wr_n, m1_n)):
                strong[zx_net(sig)] = '01'[val]
            strong[zx_net('CLK')] = '1'
            strong[zx_net('/INT')] = '1'
            weak[zx_net('/RESET')] = ('1', 10e3)
            weak[zx_net('/NMI')] = ('1', 10e3)
            if model == '48K':
                weak[zx_net('/ROMCS')] = ('0', 680)              # R33
            else:
                weak[zx_net('/ROM1OE')] = ('0' if rom_chip == 1 else '1', 1e3)     # R7 / R8 from the gate array
                weak[zx_net('/ROM2OE')] = ('0' if rom_chip == 2 else '1', 1e3)
            if cycle in ('mwrite', 'iowrite'):
                for net, bit in zip(zx_data, bits(CPU)):
                    strong[net] = bit
            if cycle == 'ioread' and model == '48K':
                for net, bit in zip(zx_data, bits(ULA)):         # the floating bus through the ULA's 470R
                    weak[net] = (bit, 470)
        else:
            for net in zx_addr + zx_data + [zx_net(strobe) for strobe in strobes]:
                weak[net] = ('0', 1e3)                          # an unpowered machine: its lines near 0 V
        if card == 'on':
            window2 = window
            strong[gitem('ROMCS')] = '01'[window2]
            strong[gitem('DENY')] = '01'[window2 if deny is None else deny]
            strong[gitem('ROM2OE')] = '01'[window2 and rom2oe]
            strong[gitem('RESET_PULL')] = '01'[pulls[0]]
            strong[gitem('NMI_PULL')] = '01'[pulls[1]]
            drive = answer or late
            strong[gitem('DRIVE')] = '01'[drive]
            if drive:
                for net, bit in zip(rp_data, bits(OURS)):
                    strong[net] = bit
        rom_area = cycle in ('m1', 'mread') and addr < 0x4000
        value, clash, drivers = board.solve(rails, strong, weak)
        if zx_on and rom_area:                                  # the internal ROM: on D while its select is low
            sel = zx_net('/ROMCS') if model == '48K' else zx_net('/ROM%dOE' % rom_chip)
            if value(sel) == '0':
                for net, bit in zip(zx_data, bits(ROM)):
                    strong[net] = bit
                value, clash, drivers = board.solve(rails, strong, weak)
        tag = '%s:' % name
        chk('%s no two drivers disagree%s' % (tag, (' (' + ', '.join(sorted(clash)) + ')') if clash else ''), not clash)
        card_on_d = [net for net in zx_data if any(kval != 'ext' for kval,
                                                   _unused_l in drivers.get(board.find(net), []))]
        if answer and not late:
            chk('%s the card drives %02X onto D0-D7' % (tag, OURS), [value(num) for num in zx_data] == bits(OURS))
        else:
            chk('%s the card drives nothing onto D0-D7' % tag, not card_on_d)
        if card == 'on' and zx_on:
            chk('%s the RP reads the address and the strobes' % tag,
                [value(num) for num in rp_addr] == bits(addr, 16) and
                all(value(gitem(val)) == value(zx_net(key)) for key, val in strobes.items()))
            if expect is not None and not (answer or late):
                chk('%s the RP reads %02X on its data pins' % (tag, expect), [value(num) for num in rp_data] == bits(expect))
        # the ROM selects
        if model == '48K':
            root_c = value(zx_net('/ROMCS'))
            if card == 'on' and zx_on and window:
                chk('%s /ROMCS held high (the ROM off)' % tag, root_c == '1')
            l15 = drivers.get(board.find(zx_net('/ROM2OE')), [])
            chk('%s lower 15 (VIDEO on a 48K) untouched' % tag, not any(kval != 'ext' for kval, _unused_l in l15))
        else:
            if card == 'on' and zx_on and window:
                chk('%s ROM1 OE held high' % tag, value(zx_net('/ROM1OE')) == '1')
                if rom2oe:
                    chk('%s ROM2 OE held high' % tag, value(zx_net('/ROM2OE')) == '1')
        for sig, idx in (('/RESET', 0), ('/NMI', 1)):
            dval = [layer for kval, layer in drivers.get(board.find(zx_net(sig)), []) if kval != 'ext']
            chk('%s %s: the card never drives it high' % (tag, sig), '1' not in dval)
            if card == 'on' and zx_on:
                chk('%s %s low exactly while its pull is up' % (tag, sig),
                    (value(zx_net(sig)) == '0') == bool(pulls[idx]))
        if zx_on:
            want = '1' if (addr >> 15) & 1 or (card == 'on' and (window if deny is None else deny)) else '0'
            chk('%s the through-port\'s A15 is %s' % (tag, want), value(tp_a15) == want)
        if card in ('off', 'reset'):
            touched = [num for num in zx_addr + zx_data + [zx_net(sval) for sval in ('/ROMCS', '/ROM1OE', '/ROM2OE', '/RESET', '/NMI')]
                       if any(kval != 'ext' for kval, _unused_l in drivers.get(board.find(num), []))]
            chk('%s the card drives nothing on the edge (%s)' % (tag, ', '.join(touched)), not touched)
        return value, drivers

    # the cycles core1 sees (main.c zx_core1_main), on a 48K
    scene('M1 in the window, the card answers', cycle='m1', addr=0x0066, window=True, answer=True)
    scene('M1 refresh after it, core1 still driving', cycle='refresh', addr=0x007F, window=True, late=True)
    scene('read in the window, the card answers', cycle='mread', addr=0x1234, window=True, answer=True)
    scene('read in the window, /RD risen, core1 late', cycle='idle', addr=0x1234, window=True, late=True)
    scene('read of the internal ROM (window out)', cycle='mread', addr=0x0556, expect=ROM)
    scene('M1 of the internal ROM (window out)', cycle='m1', addr=0x0000, expect=ROM)
    scene('write to RAM', cycle='mwrite', addr=0x8000, expect=CPU)
    scene('write into the window (card RAM)', cycle='mwrite', addr=0x3F00, window=True, expect=CPU)
    scene('I/O read of a card port, the card answers', cycle='ioread', addr=0x283B, answer=True)
    scene('I/O read of the Kempston port, the card answers', cycle='ioread', addr=0x001F, answer=True)
    scene('I/O read of another port (floating bus)', cycle='ioread', addr=0x00FF, expect=ULA)
    scene('I/O write to 7FFD (the paging snoop)', cycle='iowrite', addr=0x7FFD, expect=CPU)
    scene('interrupt acknowledge', cycle='inta', addr=0x00FF)
    scene('a read above 8000h, A15_DENY up (window in)', cycle='mread', addr=0x8000, window=True)
    scene('/RESET pulled', cycle='idle', pulls=(1, 0))
    scene('/NMI pulled', cycle='idle', pulls=(0, 1))
    scene('card in reset, the Spectrum reading its ROM', card='reset', cycle='mread', addr=0x0556)
    scene('card unpowered, the Spectrum reading its ROM', card='off', cycle='mread', addr=0x0556)
    scene('card unpowered, a read below 8000h (through-port A15 = 0)', card='off', cycle='mread', addr=0x2000)
    scene('Spectrum off, the card powered and idle', zx_on=False, cycle='idle')
    # +2A / +3: the two ROM chips, each OE pulled through 1k
    scene('+3: M1 in the window, ROM 0 / 1 selected', model='+3', cycle='m1', addr=0x0066, window=True, rom2oe=True,
          answer=True, rom_chip=1)
    scene('+3: M1 in the window, ROM 2 / 3 selected', model='+3', cycle='m1', addr=0x0066, window=True, rom2oe=True,
          answer=True, rom_chip=2)
    scene('+3: read of ROM 3 (window out)', model='+3', cycle='mread', addr=0x0556, rom_chip=2, expect=ROM)
    # the data buffer's OE* = DRIVE . /RD: listens unless driving, lets go at /RD's rise
    for drive in (0, 1):
        for rd_n in (0, 1):
            rails = {'GND': '0', '+3V3_RP': '1', '+3V3': '1', '+5V': '1', 'ZX_5V': '1'}
            value, _unused_c, _unused_d = board.solve(rails, {gitem('DRIVE'): '01'[drive], zx_net('/RD'): '01'[rd_n]},
                                                      {})
            pin_oe = [node_net.get((key, '19')) for key, val2 in parts.items() if val2 == '74LVC245A'
                      and node_net.get((key, '1')) == gitem('DRIVE')]
            chk('data buffer OE* with DRIVE %d, /RD %d is %d' % (drive, rd_n, drive & rd_n),
                len(pin_oe) == 1 and value(pin_oe[0]) == '01'[drive & rd_n])
    # the through-port's A15 gate, with the Spectrum on: OR of A15 and DENY, the card on or off
    for card in ('on', 'off'):
        for a15 in (0, 1):
            for deny in ((0, 1) if card == 'on' else (0,)):
                scene('through-port A15: card %s, A15 %d, DENY %d' % (card, a15, deny), card=card, cycle='mread',
                      addr=0x8000 * a15 + 0x1000, deny=deny)
    print('NOTE: zx_power_lost() keeps the window state: with the Spectrum off and the window in, ROMCS_EN drives '
          '3.3 V into the dead machine through R33 (680R) / R7-R8 (1k) -- a firmware follow-up (drop ROMCS_EN, '
          'ROM2OE_EN and A15_DENY while PWROK is low)')
    print('bus_logic: %d checks, %d failed' % (count, fails))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
