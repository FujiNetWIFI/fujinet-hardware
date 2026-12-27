#!/usr/bin/env python3
"""The glue of FujiNet-S100 Rev0 as logic: S-100 bus cycles run through the netlist's gates, against the firmware's model.

check_nets.py checks that each wire goes where the firmware contract says; this checks that the gates do what the firmware
assumes (the C1P lesson: emulation runs a card's C model, never its gates).  It exports a fresh netlist, simulates every
bus-side part from its data-sheet function and pin numbers (not from design.py), and compares each cycle with the
firmware's own s100_glue.h, compiled from docs/.  Bus pins are edge_pinout's, RP pins docs/s100_card.h's.

Parts: 74AHCT541 / 74ACT541, 74LVC245A, 74HC688, 74HCT165, 74AHCT00 / 08 / 32, 74ACT74, 74LVC2G17, 74LVC1G08, 74LVC07A,
the DIP switches, resistors to a rail (weak), solder jumpers (open).  Levels 0, 1, None (floating or unknown); an unpowered
part drives nothing.  BUS_PWR's divider is a logic input: high while the bus's +8 V is up.

Checks: DECODE, the block code, PHANTOM*, PRDY, WAITQ and the DI drive, for directed cycles (each block, each near miss,
each qualifier) and random ones; what the RP reads; the DI byte; the ARM, ROM_ON and POJ_ARMED flip-flops through reset,
POC and the RP's pulses; the switch read-back, bit by bit; no net with two drivers; nothing driven onto the bus with the
machine off, the card off, or outside a decoded read.

Usage: python3 tools/audit/bus_logic.py [netlist.xml]    exit 1 on any failure
"""
import ctypes, os, random, re, subprocess, sys, tempfile
import xml.etree.ElementTree as ElementTree

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
from edge_pinout import ALTAIR                  # noqa: E402  (the bus, independent of design.py)

DOCS = os.path.join(PRJ, 'docs')
RAILS = ('GND', '+3V3_RP', '+3V3', '+5V', 'VBUS', 'BUS_8V', 'BUS_8V_F')
RANDOM_CYCLES = 3000
PIN_OF = {name: pin for pin, name in ALTAIR.items()}
PIN_OF['PHANTOM'] = 67
QUAD = [((1, 2), 3), ((4, 5), 6), ((9, 10), 8), ((12, 13), 11)]
MODEL = r'''
#include "s100_glue.h"
int model(int pipe, int sio, int page, int sio_en, int fdc_en, int rom_on, int poj, int ph,
          int sinp, int sout, int smemr, int sinta, int addr, int arm, int dbin)
{
    glue_cfg_t cfg = {pipe, sio, page, sio_en, fdc_en, rom_on, poj, ph};
    glue_cycle_t cyc = {sinp, sout, smemr, sinta, addr};
    glue_ff_t flop = {arm};
    glue_out_t out = glue_decode(&cfg, &cyc);
    return out.decode | out.blk << 1 | out.phantom << 3 | glue_prdy_low(&flop, &out) << 4 | glue_di_oe(&out, &cyc, dbin) << 5;
}
'''
fails = count = 0


def chk(desc, passed):
    global fails, count
    count += 1
    if not passed:
        fails += 1
        if fails <= 25:
            print('FAIL:', desc)
    return passed


def define(name):
    return int(re.search(r'#define\s+S100_%s\s+(\S+)' % name, open(os.path.join(DOCS, 's100_card.h')).read()).group(1), 0)


def compile_model():
    work = tempfile.mkdtemp(prefix='fujinet-s100-glue-')
    src, lib = os.path.join(work, 'model.c'), os.path.join(work, 'model.so')
    open(src, 'w').write(MODEL)
    subprocess.run(['cc', '-shared', '-fPIC', '-O1', '-Wall', '-I', DOCS, '-o', lib, src], check=True)
    return ctypes.CDLL(lib).model


both = lambda vals: 0 if 0 in vals else None if None in vals else 1
either = lambda vals: 1 if 1 in vals else None if None in vals else 0
flip = lambda val: None if val is None else 1 - val


class Card:
    def __init__(self, path):
        tree = ElementTree.parse(path)
        self.parts = {comp.get('ref'): comp.findtext('value') for comp in tree.iter('comp')}
        self.pin_net, self.gpio = {}, {}
        rp_ref = next(ref for ref, val in self.parts.items() if val == 'RP2354B')
        for net in tree.iter('net'):
            name = net.get('name')
            name = name if name.startswith('unconnected') else name.rsplit('/', 1)[-1]
            for node in net.iter('node'):
                self.pin_net[(node.get('ref'), node.get('pin'))] = name
                found = re.match(r'GPIO(\d+)', node.get('pinfunction') or '')
                if node.get('ref') == rp_ref and found:
                    self.gpio[int(found.group(1))] = name
        edge = next(ref for ref, val in self.parts.items() if val == 'S-100')
        self.bus = {name: self.pin_net[(edge, str(pin))] for name, pin in PIN_OF.items()}
        self.switches = {}                    # (value, position) -> closed
        self.ffs = {}                         # (ref, unit) -> Q
        self.last_ck = {}
        self.shift = {}                       # ref -> 8 bits, D7 first
        self.last_sh = {}
        self.driven = {}                      # nets driven from outside: the machine and the RP
        self.rail = {name: 0 for name in RAILS}
        self.val = {}
        self.clash = set()
        self.card_drives = {}
        self.build()

    def build(self):
        """The netlist as three lists of primitives."""
        net = lambda ref, pin: self.pin_net.get((ref, str(pin)))
        self.comb, self.pulls, self.sws, self.seq, self.sreg = [], [], [], [], []
        for ref, val in self.parts.items():
            pin = lambda num, ref=ref: net(ref, num)
            if val in ('74AHCT541', '74ACT541'):
                for kdx in range(8):
                    self.comb.append(('tri', [pin(2 + kdx), pin(1), pin(19)], pin(18 - kdx), pin(20)))
            elif val == '74LVC245A':
                for kdx in range(8):
                    self.comb.append(('245', [pin(2 + kdx), pin(19), pin(1)], pin(18 - kdx), pin(20)))
                    self.comb.append(('245r', [pin(18 - kdx), pin(19), pin(1)], pin(2 + kdx), pin(20)))
            elif val == '74HC688':
                pairs = ((2, 3), (4, 5), (6, 7), (8, 9), (11, 12), (13, 14), (15, 16), (17, 18))
                self.comb.append(('688', [pin(1)] + [pin(num) for pair in pairs for num in pair], pin(19), pin(20)))
            elif val in ('74AHCT00', '74AHCT08', '74AHCT32'):
                for ins, out in QUAD:
                    self.comb.append((val[-2:], [pin(num) for num in ins], pin(out), pin(14)))
            elif val == '74LVC1G08':
                self.comb.append(('08', [pin(1), pin(2)], pin(4), pin(5)))
            elif val == '74LVC2G17':
                self.comb += [('buf', [pin(1)], pin(6), pin(5)), ('buf', [pin(3)], pin(4), pin(5))]
            elif val == '74LVC07A':
                for first, out in ((1, 2), (3, 4), (5, 6), (9, 8), (11, 10), (13, 12)):
                    self.comb.append(('od', [pin(first)], pin(out), pin(14)))
            elif val == '74ACT74':
                for unit, (dat, clk, clr, pre, out, inv) in enumerate(((2, 3, 1, 4, 5, 6), (12, 11, 13, 10, 9, 8))):
                    self.seq.append(((ref, unit), pin(dat), pin(clk), pin(clr), pin(pre), pin(out), pin(inv), pin(14)))
            elif val == '74HCT165':
                self.sreg.append((ref, [pin(num) for num in (6, 5, 4, 3, 14, 13, 12, 11)], pin(1), pin(2), pin(15),
                                  pin(10), pin(9), pin(16)))
            elif re.match(r'(4x)?[\d.]+[kR]?$', val or ''):
                pairs = [(pin(num), pin(9 - num)) for num in range(1, 5)] if val.startswith('4x') else [(pin(1), pin(2))]
                for end_a, end_b in pairs:
                    if (end_a in RAILS) != (end_b in RAILS):
                        rail, sig = (end_a, end_b) if end_a in RAILS else (end_b, end_a)
                        if sig != 'BUS_PWR':
                            self.pulls.append((sig, rail))
            elif ref.startswith('SW') and val in ('PIPE', 'SIO', 'PAGE', 'OPTIONS'):
                size = {'PIPE': 6, 'SIO': 6, 'PAGE': 8, 'OPTIONS': 8}[val]
                for kdx in range(1, size + 1):
                    far = size + kdx if val != 'OPTIONS' else 17 - kdx
                    far = far if (ref, str(far)) in self.pin_net else 2 * size + 1 - kdx
                    self.sws.append(((val, kdx), pin(kdx), pin(far)))

    def get(self, net):
        return self.rail[net] if net in self.rail else self.val.get(net)

    def settle(self):
        for _round in range(60):
            strong, weak, own = {}, {}, {}
            for net, level in self.driven.items():
                strong.setdefault(net, []).append(level)

            def drive(net, level):
                if net is not None and not net.startswith('unconnected'):
                    strong.setdefault(net, []).append(level)
                    own.setdefault(net, []).append(level)
            weak_on = lambda net, level: weak.setdefault(net, []).append(level)
            for sig, rail in self.pulls:
                weak_on(sig, self.rail[rail])
            weak_on('BUS_PWR', self.rail['BUS_8V'])
            for key, near, far in self.sws:
                if self.switches.get(key):
                    rail, sig = (far, near) if far in self.rail else (near, far)
                    if rail in self.rail and not sig.startswith('unconnected'):
                        strong.setdefault(sig, []).append(self.rail[rail])
            for kind, ins, out, sup in self.comb:
                if self.get(sup) != 1:
                    continue
                vals = [self.get(net) for net in ins]
                if kind == 'tri':
                    off = either(vals[1:])
                    if off != 1:
                        drive(out, vals[0] if off == 0 else None)
                elif kind in ('245', '245r'):
                    if vals[1] != 1 and vals[2] != (0 if kind == '245' else 1):
                        drive(out, vals[0] if vals[1] == 0 and vals[2] is not None else None)
                elif kind == '688':
                    pairs = [None if None in pair else int(pair[0] == pair[1]) for pair in zip(vals[1::2], vals[2::2])]
                    drive(out, flip(both([flip(vals[0])] + pairs)))
                elif kind == '00':
                    drive(out, flip(both(vals)))
                elif kind == '08':
                    drive(out, both(vals))
                elif kind == '32':
                    drive(out, either(vals))
                elif kind == 'buf':
                    drive(out, vals[0])
                elif kind == 'od' and vals[0] != 1:
                    drive(out, vals[0])
            for key, dat, clk, clr, pre, out, inv, sup in self.seq:
                if self.get(sup) != 1:
                    continue
                clock, last = self.get(clk), self.last_ck.get(key)
                if self.get(clr) == 0:
                    self.ffs[key] = 0
                elif self.get(clr) is None or self.get(pre) != 1:
                    self.ffs[key] = None
                elif last == 0 and clock == 1:
                    self.ffs[key] = self.get(dat)
                elif clock is None:
                    self.ffs[key] = None
                self.last_ck[key] = clock
                drive(out, self.ffs.get(key))
                drive(inv, flip(self.ffs.get(key)))
            old = dict(self.shift)
            for ref, dats, load, clk, inh, serial, out, sup in self.sreg:
                if self.get(sup) != 1:
                    continue
                clock, last = self.get(clk), self.last_sh.get(ref)
                if self.get(load) == 0:
                    self.shift[ref] = [self.get(net) for net in dats]
                elif self.get(load) == 1 and last == 0 and clock == 1 and self.get(inh) == 0:
                    before = next((old[key][0] for key, *_rest, q_net, _sup in
                                   [(item[0], item[6], item[7]) for item in self.sreg] if q_net == serial and key in old),
                                  self.get(serial))
                    self.shift[ref] = old[ref][1:] + [before]
                self.last_sh[ref] = clock
                drive(out, self.shift.get(ref, [None])[0])
            new, self.clash = {}, set()
            for net in set(strong) | set(weak):
                levels = strong.get(net)
                if levels:
                    if len(levels) > 1 and len(set(levels)) > 1:
                        self.clash.add(net)
                    new[net] = levels[0] if len(set(levels)) == 1 else None
                else:
                    new[net] = weak[net][0] if len(set(weak[net])) == 1 else None
            self.card_drives = own
            if new == self.val:
                return
            self.val = new
        raise SystemExit('bus_logic: no fixed point (a loop in the glue?)')

    # ---- the machine and the RP ------------------------------------------------------------------------------------
    def power(self, card, bus):
        for name in ('+3V3_RP', '+3V3', '+5V'):
            self.rail[name] = card
        self.rail['BUS_8V'] = self.rail['BUS_8V_F'] = bus

    def lines(self, **levels):
        for name, level in levels.items():
            self.driven[self.bus[name]] = level

    def cycle(self, sinp=0, sout=0, smemr=0, sinta=0, addr=0, data=0):
        self.lines(SINP=sinp, SOUT=sout, SMEMR=smemr, SINTA=sinta)
        self.lines(**{'A%d' % kdx: addr >> kdx & 1 for kdx in range(16)})
        self.lines(**{'DO%d' % kdx: data >> kdx & 1 for kdx in range(8)})

    def pulse(self, name, idle):
        self.driven[name] = 1 - idle
        self.settle()
        self.driven[name] = idle
        self.settle()


def main():
    if len(sys.argv) > 1:
        path = sys.argv[1]
    else:
        path = os.path.join(tempfile.mkdtemp(prefix='fujinet-s100-'), 'bus.xml')
        subprocess.run(['kicad-cli', 'sch', 'export', 'netlist', '--format', 'kicadxml', '-o', path,
                        os.path.join(PRJ, 'FujiNet-S100-Rev0.kicad_sch')], check=True, capture_output=True)
    model = compile_model()
    card = Card(path)
    rp_pin = {name: card.gpio[define('PIN_' + name)] for name in
          ('SINP', 'SOUT', 'SMEMR', 'WAITQ', 'BLK0', 'WAITCLR', 'PSYNC', 'RESET', 'PINTE', 'DIP_LD', 'DIP_CK', 'DIP_Q', 'ROMOFF',
           'POJCLR', 'INT')}
    rp_pin['BLK1'] = card.gpio[define('PIN_BLK0') + 1]
    rp_bus = lambda name: [card.gpio[define('PIN_' + name) + kdx] for kdx in range(8)]
    rp_do, rp_a, rp_di = rp_bus('DO0'), rp_bus('A0'), rp_bus('DI0')
    byte = lambda nets: None if any(card.get(net) is None for net in nets) else sum(card.get(net) << kdx
                                                                                    for kdx, net in enumerate(nets))
    bus_di = [card.bus['DI%d' % kdx] for kdx in range(8)]
    listened = [net for name, net in card.bus.items() if net.startswith('BUS_') and net != 'BUS_8V' and name[:2] != 'DI' and
                name not in ('RDY', 'INT', 'PHANTOM', 'UNPROT', 'SSWDSB', 'PROT')]

    def setup(cfg):
        """Set the switches as the README and docs/s100_card.h describe them."""
        for kdx in range(6):
            card.switches[('PIPE', kdx + 1)] = cfg['pipe'] >> (kdx + 2) & 1
            card.switches[('SIO', kdx + 1)] = cfg['sio'] >> (kdx + 2) & 1
        for kdx in range(8):
            card.switches[('PAGE', kdx + 1)] = cfg['page'] >> kdx & 1
        for kdx, name in enumerate(('fdc_en', 'sio_en', 'boot', 'ph', 'poj', 'con0', 'con1')):
            card.switches[('OPTIONS', kdx + 1)] = cfg.get(name, 0)

    def start(cfg, line='RESET'):
        setup(cfg)
        card.power(1, 1)
        card.driven = {net: 0 for net in rp_di}
        card.driven.update({rp_pin['WAITCLR']: 1, rp_pin['ROMOFF']: 1, rp_pin['POJCLR']: 1, rp_pin['DIP_LD']: 1, rp_pin['DIP_CK']: 0, rp_pin['INT']: 1})
        card.cycle()
        card.lines(PINTE=0, PSYNC=0, PDBIN=0, RESET=1, POC=1)
        card.lines(**{line: 0})
        card.settle()
        chk('%s low: the RP sees reset, ARM clear' % line, card.get(rp_pin['RESET']) == 0 and card.get(rp_pin['WAITQ']) == 0)
        card.lines(**{line: 1})
        card.settle()
        chk('%s high: the RP sees no reset' % line, card.get(rp_pin['RESET']) == 1)
        return {'rom_on': cfg['boot'], 'poj': cfg['poj']}

    def compare(tag, cfg, state, cyc, arm, dbin, answer=0x5A):
        want = model(cfg['pipe'], cfg['sio'], cfg['page'], cfg['sio_en'], cfg['fdc_en'], state['rom_on'], state['poj'],
                     cfg['ph'], cyc['sinp'], cyc['sout'], cyc['smemr'], cyc['sinta'], cyc['addr'], arm, dbin)
        for kdx, net in enumerate(rp_di):
            card.driven[net] = answer >> kdx & 1
        card.lines(PDBIN=dbin)
        card.settle()
        decode, blk, phantom, prdy, di_on = want & 1, want >> 1 & 3, want >> 3 & 1, want >> 4 & 1, want >> 5 & 1
        what = '%s %s arm %d dbin %d' % (tag, cyc, arm, dbin)
        chk('%s: DECODE %d' % (what, decode), card.get('DECODE') == decode)
        if decode:
            chk('%s: block %d' % (what, blk), (card.get(rp_pin['BLK1']), card.get(rp_pin['BLK0'])) == (blk >> 1, blk & 1))
        chk('%s: PHANTOM* %s' % (what, 'low' if phantom else 'off'), card.card_drives.get(card.bus['PHANTOM'], []) == [0] * phantom)
        chk('%s: PRDY %s' % (what, 'low' if prdy else 'off'), card.card_drives.get(card.bus['RDY'], []) == [0] * prdy)
        chk('%s: WAITQ %d' % (what, prdy), card.get(rp_pin['WAITQ']) == prdy)
        chk('%s: DI %s' % (what, 'on' if di_on else 'off'),
            all((net in card.card_drives) == bool(di_on) for net in bus_di) and (not di_on or byte(bus_di) == answer))
        chk('%s: the RP reads A0-A7, DO, the status' % what, byte(rp_a) == cyc['addr'] & 255 and byte(rp_do) == cyc['data'] and
            all(card.get(rp_pin[name]) == cyc[name.lower()] for name in ('SINP', 'SOUT', 'SMEMR')))
        chk('%s: no net has two drivers (%s)' % (what, sorted(card.clash)), not card.clash)
        chk('%s: the card drives no line it listens to' % what, not any(net in card.card_drives for net in listened))
        chk('%s: INT* hook off' % what, card.bus['INT'] not in card.card_drives)

    def run(tag, cfg, state, cyc, dbins=(0, 1)):
        """One bus cycle: status and address, pSYNC up, the wait, the RP's pulse."""
        card.lines(PSYNC=0, PDBIN=0)
        card.cycle(**cyc)
        card.settle()
        compare(tag, cfg, state, cyc, 0, 0)
        card.lines(PSYNC=1)
        card.settle()
        chk('%s the RP sees pSYNC' % tag, card.get(rp_pin['PSYNC']) == 1)
        compare(tag, cfg, state, cyc, 1, 0)
        card.lines(PSYNC=0)
        for dbin in dbins:
            compare(tag, cfg, state, cyc, 1, dbin)
        card.pulse(rp_pin['WAITCLR'], 1)
        compare(tag, cfg, state, cyc, 0, dbins[-1])          # the wait over, the data still up while pDBIN is
        card.lines(PDBIN=0)

    kinds = {'in': (1, 0, 0, 0), 'out': (0, 1, 0, 0), 'memory read': (0, 0, 1, 0), 'other': (0, 0, 0, 0),
             'interrupt acknowledge': (0, 0, 0, 1), 'in + sINTA': (1, 0, 0, 1), 'out + sINTA': (0, 1, 0, 1),
             'memory + sINTA': (0, 0, 1, 1)}
    as_cycle = lambda kind, addr, data=0: dict(zip(('sinp', 'sout', 'smemr', 'sinta'), kinds[kind]), addr=addr, data=data)
    shipped = {'pipe': define('DEF_PIPE_BASE'), 'sio': define('DEF_SIO_BASE'), 'page': define('DEF_PAGE'), 'sio_en': 1,
               'fdc_en': 1, 'boot': 1, 'poj': 0, 'ph': 0}
    # directed: the shipped switches, each block's base, every address one bit away, each kind of cycle
    for changes in ({}, {'ph': 1}, {'sio_en': 0}, {'fdc_en': 0}, {'boot': 0}, {'boot': 0, 'poj': 1, 'ph': 1},
                    {'pipe': 0x08, 'sio': 0x08}, {'pipe': 0x14}):
        cfg = dict(shipped, **changes)
        state = start(cfg, line='POC' if changes.get('ph') else 'RESET')
        bases = {cfg['pipe'], cfg['sio'], define('FDC_BASE')}
        addrs = {base | base << 8 for base in bases} | {base ^ 1 << bit for base in bases for bit in range(8)}
        addrs |= {cfg['page'] << 8 | 0x33} | {(cfg['page'] << 8 | 0x33) ^ 1 << bit for bit in range(16)} | {0, 0xFFFF}
        for addr in sorted(addrs):
            for kind in (kinds if addr in bases or addr >> 8 == cfg['page'] else ('in', 'out', 'memory read')):
                run('%s' % (changes or 'shipped'), cfg, state, as_cycle(kind, addr, addr & 255 ^ 0xA5), dbins=(1,))
    # the flags: the RP's pulses clear them, reset sets them again
    cfg = dict(shipped, poj=1)
    state = start(cfg)
    run('power-on jump armed', cfg, state, as_cycle('memory read', 0x0000))
    card.pulse(rp_pin['POJCLR'], 1)
    state['poj'] = 0
    run('power-on jump done', cfg, state, as_cycle('memory read', 0x0000))
    run('power-on jump done, the page', cfg, state, as_cycle('memory read', 0xFF00))
    card.pulse(rp_pin['ROMOFF'], 1)
    state['rom_on'] = 0
    run('ROM off', cfg, state, as_cycle('memory read', 0xFF00))
    state = start(cfg)
    run('reset again', cfg, state, as_cycle('memory read', 0xFF00))
    # a reset in the middle of a wait lets the CPU go
    card.cycle(**as_cycle('in', shipped['pipe']))
    card.lines(PSYNC=1)
    card.settle()
    chk('waiting before the reset', card.get(rp_pin['WAITQ']) == 1)
    card.lines(PSYNC=0, RESET=0)
    card.settle()
    chk('RESET* ends the wait', card.get(rp_pin['WAITQ']) == 0 and card.bus['RDY'] not in card.card_drives)
    card.lines(RESET=1, PINTE=1)
    card.settle()
    chk('the RP reads PINTE', card.get(rp_pin['PINTE']) == 1)
    # the RP still starting (every pin of it an input): a decoded cycle waits, nothing fights
    start(shipped)
    for net in list(card.driven):
        if net in card.gpio.values():
            del card.driven[net]
    card.cycle(**as_cycle('in', shipped['pipe']))
    card.lines(PSYNC=1)
    card.settle()
    chk('RP starting: the cycle waits', card.card_drives.get(card.bus['RDY']) == [0] and not card.clash)
    chk('RP starting: ROM_ON not cleared, INT* off', card.get('ROMON_N') == 0 and card.bus['INT'] not in card.card_drives)
    # the switches, read back in the order docs/s100_card.h gives: one bit set at a time, then random
    rand = random.Random(100)
    want_bits = lambda cfg: ([cfg['pipe'] >> kdx & 1 for kdx in range(2, 8)] + [cfg['page'] >> kdx & 1 for kdx in range(8)] +
                             [cfg['con0'], cfg['con1'], cfg['ph'], cfg['poj']])
    for turn in range(define('DIP_BITS') + 6):
        val = 1 << turn if turn < define('DIP_BITS') else rand.getrandbits(18)
        cfg = {'pipe': (val & 63) << 2, 'page': val >> 6 & 255, 'con0': val >> 14 & 1, 'con1': val >> 15 & 1, 'ph': val >> 16 & 1,
               'poj': val >> 17 & 1, 'sio': rand.getrandbits(6) << 2, 'sio_en': 1, 'fdc_en': 0, 'boot': 1}
        start(cfg)
        card.pulse(rp_pin['DIP_LD'], 1)
        got = []
        for _bit in range(define('DIP_BITS')):
            got.append(card.get(rp_pin['DIP_Q']))
            card.pulse(rp_pin['DIP_CK'], 0)
        chk('switch read-back %05X: %s' % (val, got), got == want_bits(cfg))
    # random switches and cycles, half of them aimed at a block
    for turn in range(RANDOM_CYCLES):
        if turn % 50 == 0:
            cfg = {'pipe': rand.getrandbits(6) << 2, 'sio': rand.getrandbits(6) << 2, 'page': rand.getrandbits(8)}
            cfg.update({name: rand.getrandbits(1) for name in ('sio_en', 'fdc_en', 'boot', 'poj', 'ph')})
            state = start(cfg, line=rand.choice(('RESET', 'POC')))
            if turn % 100 == 0:
                card.pulse(rp_pin['POJCLR'], 1)
                state['poj'] = 0
        low = rand.choice((cfg['pipe'], cfg['sio'], 8, rand.getrandbits(8))) | rand.getrandbits(2)
        high = rand.choice((cfg['page'], low, rand.getrandbits(8)))
        run('random %d' % turn, cfg, state, as_cycle(rand.choice(('in', 'out', 'memory read', rand.choice(list(kinds)))),
                                                    high << 8 | low, rand.getrandbits(8)), dbins=(1,))
    # power: the card on USB in a dead machine; the machine up round a dead card
    start(shipped)
    card.power(1, 0)
    for name, net in card.bus.items():
        if net.startswith('BUS_') and net != 'BUS_8V':
            card.driven.pop(net, None)
    for kdx, net in enumerate(rp_di):
        card.driven[net] = 1
    card.settle()
    touched = sorted(net for net in card.card_drives if net.startswith('BUS_') and net != 'BUS_PWR')
    chk('machine off, card on USB: nothing driven onto the bus (%s)' % touched, not touched)
    card.driven[card.bus['PDBIN']] = card.driven[card.bus['SINP']] = 1        # even with the lines pulled about
    for kdx in range(8):
        card.driven[card.bus['A%d' % kdx]] = shipped['pipe'] >> kdx & 1
    card.settle()
    chk('machine off: DI stays off whatever the lines do', not any(net in card.card_drives for net in bus_di))
    start(shipped)
    card.power(0, 1)
    card.cycle(**as_cycle('in', shipped['pipe']))
    card.lines(PSYNC=1, PDBIN=1)
    card.settle()
    chk('card off, machine on: the card drives nothing', not card.card_drives)
    print('bus_logic: %d checks, %d failed' % (count, fails))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
