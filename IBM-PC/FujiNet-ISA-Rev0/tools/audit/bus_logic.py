#!/usr/bin/env python3
"""The bus side of FujiNet-ISA Rev0 as logic: every bus phase the firmware meets, run through the netlist.

The card has no glue gates: every slot line reaches the RP2354B through one SN74CB3T3245 channel.  What can still
go wrong is in the netlist: a switch whose OE* or VCC is wrong (the bus never reaches the RP, or reaches it while
the RP is unpowered), a hook jumper wired straight through, a line on two channels, a pull that fights a driver.
So the netlist (kicad-cli) is run as switch-level logic, part by part from its datasheet:

  SN74CB3T3245   channel k joins A(k+1) and B(k+1) while OE* is low and VCC is up (datasheet 7.1: VCC = 0 means
                 Ioff isolation); the side away from a 5 V driver sits at ~VCC (Figure 7-1)
  solder jumper  open as shipped (scenarios may close one)
  resistor array a weak pull toward its common net's level
  the RP2354B    the firmware (fujiversal isa_proto_260402.pio, ISACard.cpp): every bus pin an input, pulls off
                 (setupPIO); D0-D7 driven only while it answers one of its own reads (out pins, then out pindirs
                 with the select side-set), the select open drain low at the same time (GP37 on a PC, GP32 on a
                 PCjr); GP36 / GP38 never driven; in reset or unpowered every pin floats
  the slot       the PC drives A0-A19, the strobes, AEN, CLK, ALE, RESET DRV; D0-D7 only in a CPU write (or another
                 card's answer, here: the motherboard's transceiver in a read of RAM); IOCHRDY pulled up on the
                 motherboard, the IRQ lines driven by whoever owns them (here: nobody)

Every scenario asserts what the firmware assumes: the RP reads every line it samples, it drives only in its own
answers, nothing drives a line twice, the RP's pins never see more than the RP's own rail, and the card puts
nothing on the bus -- hooks included -- unless the firmware answers.

Mutation test (2026-12-06): OE* of the data switch on the rail, VCC of a switch on the S3's +3V3, the IOCHRDY
jumper bridged -- each fails this gate (tools/audit/bus_logic_mutants.py).

Usage: python3 tools/audit/bus_logic.py        exit 1 on any failure
"""
import os, re, subprocess, sys, tempfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
PRJ = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
sys.dont_write_bytecode = True
import check_nets as CN      # noqa: E402  (the firmware readers and the slot table)

fails = 0
count = 0


def chk(desc, ok):
    global fails, count
    count += 1
    if not ok:
        fails += 1
        print('FAIL:', desc)


def netlist():
    path = os.environ.get('BUS_LOGIC_XML')      # a given netlist (the gate's own mutation test)
    if not path:
        path = os.path.join(tempfile.mkdtemp(prefix='fujinet-isa-'), 'bus.xml')
        subprocess.run(['kicad-cli', 'sch', 'export', 'netlist', '--format', 'kicadxml', '-o', path,
                        os.path.join(PRJ, 'FujiNet-ISA-Rev0.kicad_sch')], check=True, capture_output=True)
    tree = ET.parse(path)
    parts = {c.get('ref'): c.findtext('value') for c in tree.iter('comp')}
    pin_net, fn_net = {}, {}
    for net in tree.iter('net'):
        name = net.get('name')
        name = name if name.startswith('unconnected') else name.rsplit('/', 1)[-1]
        for nd in net.iter('node'):
            fnc = re.sub(r'_%s$' % re.escape(nd.get('pin')), '', nd.get('pinfunction') or '')
            pin_net[(nd.get('ref'), nd.get('pin'))] = name
            fn_net[(nd.get('ref'), fnc)] = name
    return parts, pin_net, fn_net


class Group:
    """Union-find over nets joined by closed switches / jumpers."""
    def __init__(self):
        self.par = {}

    def find(self, a):
        while self.par.setdefault(a, a) != a:
            self.par[a] = self.par[self.par[a]]
            a = self.par[a]
        return a

    def join(self, a, b):
        self.par[self.find(a)] = self.find(b)


def main():
    parts, pin_net, fn_net = netlist()
    by_value = lambda v: sorted(r for r, val in parts.items() if val == v)
    rp_ref = by_value('RP2354B')[0]
    edge = by_value('ISA 8-bit')[0]
    switches = by_value('SN74CB3T3245')
    jumpers = sorted(r for r in parts if r.startswith('JP'))
    rail = fn_net[(rp_ref, 'IOVDD')]
    gpio = {}
    for (ref, fnc), net in fn_net.items():
        m = re.match(r'GPIO(\d+)', fnc)
        if ref == rp_ref and m:
            gpio[int(m.group(1))] = net
    slot = {sig: pin_net.get((edge, pad)) for pad, sig in CN.SLOT.items()}
    pio = lambda n: CN.pio_define(n)
    a0, d0 = pio('A0_PIN'), pio('D0_PIN')
    strobes = {'-MEMR': pio('MEMR_PIN'), '-MEMW': pio('MEMW_PIN'), '-IOR': pio('IOR_PIN'), '-IOW': pio('IOW_PIN')}
    aen, clk, reset, spare = pio('AEN_PIN'), pio('CLK_PIN'), pio('RESET_PIN'), pio('SPARE_PIN')
    sampled = {**{'A%d' % k: a0 + k for k in range(20)}, **{'D%d' % k: d0 + k for k in range(8)}, **strobes,
               'AEN': aen, 'CLK': clk, 'RESET DRV': reset}
    pullups = {}
    for ref, val in parts.items():
        if ref.startswith('RN'):
            for k in range(1, 5):
                line, common = pin_net.get((ref, str(k))), pin_net.get((ref, str(9 - k)))
                if line and common in (rail, 'GND', '+3V3'):
                    pullups[line] = 'H' if common != 'GND' else 'L'

    def scene(name, pc='on', card='on', mode='pc', cycle='idle', answer=False, closed=(), rp_state='run'):
        """Resolve one bus phase.  pc: on / off / out (card out of a slot); card: on / off (its rails);
        cycle: idle / mem_read_ours / mem_read_other / io_read_ours / write / dma; closed: jumpers closed."""
        grp = Group()
        powered = card == 'on'
        for sw in switches:
            on = powered and pin_net.get((sw, '19')) == 'GND' and pin_net.get((sw, '20')) == rail
            for k in range(8):
                na, nb = pin_net.get((sw, str(2 + k))), pin_net.get((sw, str(18 - k)))
                if on and na and nb and not na.startswith('unconnected'):
                    grp.join(na, nb)
        for jp in closed:
            grp.join(pin_net[(jp, '1')], pin_net[(jp, '2')])
        drivers = {}      # group -> [(who, level)]  level: '0' / '1' / '5' (a 5 V high) / 'L' / 'H' (weak)

        def drive(net, who, level):
            if net:
                drivers.setdefault(grp.find(net), []).append((who, level))
        # the slot
        if pc == 'on':
            for k in range(20):
                drive(slot['A%d' % k], 'PC', '5')
            reading = cycle in ('mem_read_ours', 'mem_read_other', 'io_read_ours')
            for sig, low in (('-MEMR', cycle in ('mem_read_ours', 'mem_read_other')),
                             ('-MEMW', cycle == 'write'), ('-IOR', cycle == 'io_read_ours'), ('-IOW', False)):
                drive(slot[sig], 'PC', '0' if low else '5')
            drive(slot['AEN'], 'PC', '5' if cycle == 'dma' else '0')
            drive(slot['CLK'], 'PC', '5')
            drive(slot['ALE'], 'PC', '0')
            drive(slot['RESET DRV'], 'PC', '0')
            drive(slot['I/O CH RDY'], 'motherboard pull-up', 'H')
            if cycle == 'write':
                for k in range(8):
                    drive(slot['D%d' % k], 'PC', '5')
            if cycle == 'mem_read_other':
                for k in range(8):
                    drive(slot['D%d' % k], 'motherboard RAM', '5')
        elif pc == 'off':
            for sig, net in slot.items():           # an unpowered motherboard: its TTL inputs and outputs at 0 V
                if net and not net.startswith('unconnected') and sig not in ('GND', '+5V'):
                    drive(net, 'unpowered PC', 'L')
        # the card's weak pulls (RP side)
        if powered:
            for net, lvl in pullups.items():
                drive(net, 'pull-up', lvl)
        # the RP (firmware)
        rp_runs = powered and rp_state == 'run'
        select = gpio[spare] if mode == 'pc' else gpio[aen]
        if rp_runs and answer:
            for k in range(8):
                drive(gpio[d0 + k], 'RP', '1')
            drive(select, 'RP select', '0')
        # resolve
        def level(net):
            lv = drivers.get(grp.find(net), []) if net else []
            strong = {l for w, l in lv if l in '015'}
            weak = {l for w, l in lv if l in 'LH'}
            if len({'1' if l == '5' else l for l in strong}) > 1:
                return 'X', lv
            if strong:
                return strong.pop(), lv
            if len(weak) == 1:
                return weak.pop(), lv
            return 'Z' if not weak else 'X', lv
        tag = '[%s] ' % name
        # 1. no contention: two strong drivers on one line must agree (two open-drain / low drivers may meet)
        for g, lv in drivers.items():
            levels = {'1' if l == '5' else l for w, l in lv if l in '015'}
            chk(tag + 'no two drivers disagree on %s (%s)' % (g, sorted(lv)), len(levels) <= 1)
        # 2. the RP reads every sampled line the PC drives, never above its rail
        for sig, gp in sampled.items():
            lvl, lv = level(gpio[gp])
            if rp_runs and pc == 'on':
                if sig.startswith('D') and cycle not in ('write', 'mem_read_other') and not answer:
                    continue                          # the data bus floats between cycles
                chk(tag + 'GPIO%d sees the slot\'s %s (%s)' % (gp, sig, lvl), lvl in '015H')
            # level at the RP pin: a 5 V driver beyond a switch arrives at ~VCC (the switch's clamp); a pin joined
            # straight to a 5 V driver would be over the RP2350's VPIN_FT with IOVDD at 3.3 V only through a switch
            direct5 = any(l == '5' for w, l in lv) and not any(
                pin_net.get((sw, str(p))) == gpio[gp] for sw in switches for p in range(11, 19))
            chk(tag + 'GPIO%d (%s) never joined to a 5 V driver but through a bus switch' % (gp, sig), not direct5)
            if not powered:
                chk(tag + 'GPIO%d (%s) isolated from the slot while the card is unpowered' % (gp, sig),
                    grp.find(gpio[gp]) != grp.find(slot[sig]) if slot.get(sig) else True)
        # 3. the card drives the slot only in its own answers
        for sig, net in slot.items():
            if not net or net.startswith('unconnected') or sig in ('GND', '+5V'):
                continue
            lv = drivers.get(grp.find(net), [])
            card = {w for w, l in lv if w.startswith('RP') and l in '01'}
            if card:
                chk(tag + 'the card drives %s only in its own read answer' % sig,
                    answer and (sig.startswith('D') or (sig == 'AEN' and mode == 'pcjr')))
        # 4. the hooks: off the slot unless a jumper is closed
        for sig in ('I/O CH RDY', 'IRQ2', 'IRQ3', 'IRQ4', 'IRQ5', 'IRQ7'):
            hooked = any(grp.find(slot[sig]) == grp.find(gpio[g]) for g in (36, 38))
            if not closed:
                chk(tag + '%s reaches no RP pin with the jumpers open' % sig, not hooked)
        return level
    # the cycles the firmware meets, PC mode
    scene('PC idle')
    lvl = scene('our ROM read, answering', cycle='mem_read_ours', answer=True)
    chk('our ROM read: D0-D7 on the slot carry the RP\'s byte',
        all(lvl(slot['D%d' % k])[0] == '1' for k in range(8)))
    chk('our ROM read: the select side-set (GP%d) low' % spare, lvl(gpio[spare])[0] == '0')
    scene('our I/O read, answering', cycle='io_read_ours', answer=True)
    scene('a RAM read (not ours): the RP listens', cycle='mem_read_other')
    lvl = scene('a CPU write: the RP samples D0-D7', cycle='write')
    chk('CPU write: the RP sees every data bit high', all(lvl(gpio[d0 + k])[0] in '15' for k in range(8)))
    lvl = scene('a DMA cycle: AEN high', cycle='dma')
    chk('DMA: the RP sees AEN high (GP%d)' % aen, lvl(gpio[aen])[0] in '15')
    scene('RP in reset, PC running a write', cycle='write', rp_state='reset')
    scene('card rails down, PC running (power-up ramp)', card='off', cycle='write')
    scene('card rails down, PC reading RAM', card='off', cycle='mem_read_other')
    scene('PC off, card on USB power', pc='off')
    scene('card out of a slot, on USB power', pc='out')
    lvl = scene('out of a slot: the strobes idle high', pc='out')
    chk('out of a slot: every strobe pulled high (no phantom cycles)',
        all(lvl(gpio[g])[0] == 'H' for g in strobes.values()))
    # PCjr mode (a card on USB power that booted before the PC sees CLK stopped): the select moves to AEN's pin
    lvl = scene('PCjr-mode answer on a PC (before usePC())', mode='pcjr', cycle='mem_read_ours', answer=True)
    chk('PCjr mode on a PC: the select pulls AEN low only where the PC holds it low (not a DMA cycle)',
        lvl(slot['AEN'])[0] == '0')
    print('NOTE: a PCjr-mode misfire on a PC (card booted on USB power before the PC, before usePC() sees CLK run) '
          'could pull AEN low in a DMA read of the card\'s own ROM window: no such DMA on a PC (refresh reads 0-FFFFh); '
          'an LS driver\'s high side limits the current through 5 ohm + the RP pin')
    # the hooks with a jumper closed and the firmware not driving them: the motherboard's pull-up wins
    rdy = next(j for j in jumpers if 'ISA_IOCHRDY' in (pin_net.get((j, '1')), pin_net.get((j, '2'))))
    lvl = scene('IOCHRDY jumper closed, GP36 undriven', closed=(rdy,))
    chk('IOCHRDY with its jumper closed and GP36 undriven: ready (high)', lvl(slot['I/O CH RDY'])[0] in 'H1')
    print('bus_logic: %d checks, %d failures' % (count, fails))
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
