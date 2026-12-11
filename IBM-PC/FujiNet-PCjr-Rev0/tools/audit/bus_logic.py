#!/usr/bin/env python3
"""The bus side of FujiNet-PCjr Rev0 as logic: every bus phase the firmware meets, run through the netlist.

Every slot line reaches the RP2354B through one SN74CB3T3245 channel; the expansion RAM sits on the slot side with its
own decoder.  What can go wrong is in the netlist: a switch whose OE* or VCC is wrong (the bus never reaches the RP, or
reaches it while the RP is unpowered), a hook jumper wired straight through, a line on two channels, a pull that fights
a driver, a RAM that answers outside 20000h-9FFFFh or while switched off, or lives on a rail the PCjr does not power.
So the netlist (kicad-cli) is run as switch-level logic, part by part from its datasheet:

  SN74CB3T3245   channel k joins A(k+1) and B(k+1) while OE* is low and VCC is up (datasheet 7.1: VCC = 0 means
                 Ioff isolation); the side away from a 5 V driver sits at ~VCC (Figure 7-1)
  solder jumper  open as shipped (scenarios may close one)
  74HCT151       Y* = NOT I[S2 S1 S0] while E* is low, high while E* is high (Nexperia datasheet, function table);
                 powered with its VCC's rail
  CY62148E       drives I/O0-7 while CE* and OE* are low and WE* is high (datasheet, read cycle); else its I/O float
  DIP switch     position 6 (RAM) ON joins the '151's E* to GND; its 10k pulls E* to the RAM's rail
  resistor array a weak pull toward its common net's level
  the RP2354B    the firmware (fujiversal isa_proto_260402.pio, ISACard.cpp): every bus pin an input, pulls off
                 (setupPIO); D0-D7 driven only while it answers one of its own reads (out pins, then out pindirs
                 with the select side-set), the select open drain low at the same time (GP37 on a PC, GP32 on a
                 PCjr); GP36 / GP38 never driven; in reset or unpowered every pin floats
  the PCjr       drives A0-A19 (each scenario's address), the strobes, ALE, RESET; D0-D7 only in a CPU write (or the
                 main board's answer: its RAM below 20000h, video, the BIOS); -CARD SLCTD and READY pulled up on the PCjr (open collector), the IRQ lines driven by
                 whoever owns them (here: nobody).  CLK does not reach the card: GP33 sits on its 1k to GND, so the
                 firmware runs in PCjr mode and drives -CARD SLCTD from GP32 in its answers

Every scenario asserts what the firmware assumes: the RP reads every line it samples, it drives only in its own
answers, nothing drives a line twice, the RP's pins never see more than the RP's own rail, and the card puts
nothing on the bus -- hooks included -- unless the firmware answers or the RAM is read at 20000h-9FFFFh with its
switch on; the RAM is unpowered whenever the PCjr is off.

Mutation test (tools/audit/bus_logic_mutants.py): OE* of the data switch on the rail, VCC of a switch on the S3's
+3V3, the READY jumper bridged; the RAM decoder's input 0 or 5 high, the SRAM on +5V, its OE* / WE* swapped -- each
fails this gate.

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
        path = os.path.join(tempfile.mkdtemp(prefix='fujinet-pcjr-'), 'bus.xml')
        subprocess.run(['kicad-cli', 'sch', 'export', 'netlist', '--format', 'kicadxml', '-o', path,
                        os.path.join(PRJ, 'FujiNet-PCjr-Rev0.kicad_sch')], check=True, capture_output=True)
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
    edge = by_value('PCjr I/O channel')[0]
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
               'RESET': reset}
    sram = by_value('CY62148ELL-45ZSXI')[0]
    dec = by_value('74HCT151')[0]
    dip = next(r for r, v in parts.items() if r.startswith('SW') and v.endswith(' RAM'))
    ram_lo, ram_hi = 0x20000, 0x9FFFF
    pullups = {}
    for ref, val in parts.items():
        if ref.startswith('RN'):
            for k in range(1, 5):
                line, common = pin_net.get((ref, str(k))), pin_net.get((ref, str(9 - k)))
                if line and common in (rail, 'GND', '+3V3'):
                    pullups[line] = 'H' if common != 'GND' else 'L'

    def scene(name, pc='on', card='on', mode='pcjr', cycle='idle', answer=False, closed=(), rp_state='run', addr=0,
              ram_switch='on'):
        """Resolve one bus phase.  pc: on / off / out (card out of a slot); card: on / off (its rails);
        cycle: idle / mem_read_ours / mem_read_other / io_read_ours / write; addr: what the PCjr puts on A0-A19;
        ram_switch: the DIP's RAM position; closed: jumpers closed."""
        grp = Group()
        powered = card == 'on'
        # which rails are up: the PCjr's +5V (and its fused copy) with the PCjr; the mux output with either; the
        # card's 3.3 V rails with the card
        up = {'PCJR_5V': pc == 'on', 'PCJR_5V_F': pc == 'on', '+5V': pc == 'on' or powered, rail: powered,
              '+3V3': powered, 'GND': True}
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
        # the PCjr
        if pc == 'on':
            for k in range(20):
                drive(slot['A%d' % k], 'PC', '5' if addr >> k & 1 else '0')
            for sig, low in (('-MEMR', cycle in ('mem_read_ours', 'mem_read_other', 'mem_read_ram')),
                             ('-MEMW', cycle == 'write'), ('-IOR', cycle == 'io_read_ours'), ('-IOW', False)):
                drive(slot[sig], 'PC', '0' if low else '5')
            drive(slot['ALE'], 'PC', '0')
            drive(slot['RESET'], 'PC', '0')
            drive(slot['READY'], 'PCjr pull-up', 'H')
            drive(slot['-CARD SLCTD'], 'PCjr pull-up', 'H')
            if cycle == 'write':
                for k in range(8):
                    drive(slot['D%d' % k], 'PC', '5')
            if cycle == 'mem_read_other':
                for k in range(8):
                    drive(slot['D%d' % k], 'the PCjr (%05Xh)' % addr, '5')
        elif pc == 'off':
            for sig, net in slot.items():           # an unpowered PCjr: its TTL inputs and outputs at 0 V
                if net and not net.startswith('unconnected') and sig not in ('GND', '+5V'):
                    drive(net, 'unpowered PC', 'L')
        if powered:
            drive(gpio[clk], 'CLK strap 1k', 'L')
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
        # resolve (lazily: the RAM's decoder reads the levels the drivers above set)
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
        # the expansion RAM: the '151 on its rail, then the SRAM on its CE* / OE* / WE*
        dec_up, ram_up = up.get(fn_net.get((dec, 'VCC'))), up.get(fn_net.get((sram, 'VCC')))
        en = fn_net.get((dec, '~{E}'))
        if ram_switch == 'on' and pin_net.get((dip, '6')) == en and pin_net.get((dip, '7')) == 'GND':
            drive(en, 'DIP RAM switch', '0')
        for ref in parts:
            if ref.startswith('R') and not ref.startswith('RN'):
                a, b = pin_net.get((ref, '1')), pin_net.get((ref, '2'))
                for line, other in ((a, b), (b, a)):
                    if line == en and up.get(other):
                        drive(en, 'E* pull-up', 'H')
        hi = lambda n: (n != 'GND' and bool(up[n])) if n in up else level(n)[0] in '15H'   # a rail: its own level
        if dec_up:
            if hi(en):
                y = '1'
            else:
                sel = sum(hi(fn_net.get((dec, 'S%d' % k))) << k for k in range(3))
                y = '0' if hi(fn_net.get((dec, 'I%d' % sel))) else '1'
            drive(fn_net.get((dec, '~{Z}')), 'decoder', y)
        ram_reads = bool(ram_up and not hi(fn_net.get((sram, '~{CE}'))) and not hi(fn_net.get((sram, '~{OE}'))) and
                         hi(fn_net.get((sram, '~{WE}'))))
        if ram_reads:
            for k in range(8):
                drive(fn_net.get((sram, 'I/O%d' % k)), 'RAM', '5')
        tag = '[%s] ' % name
        # the RAM answers exactly the PCjr's reads of 20000h-9FFFFh with its switch on, and lives only with the PCjr
        want_ram = pc == 'on' and cycle in ('mem_read_ram', 'mem_read_other', 'mem_read_ours') and \
            ram_lo <= addr <= ram_hi and ram_switch == 'on'
        chk(tag + 'the RAM answers %s' % ('(a read of %05Xh)' % addr if want_ram else 'nothing'), ram_reads == want_ram)
        chk(tag + 'the RAM and its decoder are powered only while the PCjr is', bool(ram_up) == bool(dec_up) == (pc == 'on'))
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
                    answer and (sig.startswith('D') or sig == '-CARD SLCTD'))
            if any(w == 'RAM' for w, l in lv):
                chk(tag + 'the RAM drives %s only in a read of 20000h-9FFFFh' % sig, sig.startswith('D') and want_ram)
        # 4. the hooks: off the slot unless a jumper is closed
        for sig in ('READY', 'IRQ2', 'IRQ7'):
            hooked = any(grp.find(slot[sig]) == grp.find(gpio[g]) for g in (36, 38))
            if not closed:
                chk(tag + '%s reaches no RP pin with the jumpers open' % sig, not hooked)
        return level
    # the cycles the firmware meets, PCjr mode
    lvl = scene('PCjr idle')
    chk('GP%d (CLK) reads low: PCjr mode' % clk, lvl(gpio[clk])[0] == 'L')
    lvl = scene('our ROM read, answering', cycle='mem_read_ours', answer=True, addr=0xCC000)
    chk('our ROM read: D0-D7 on the PCjr carry the RP\'s byte', all(lvl(slot['D%d' % k])[0] == '1' for k in range(8)))
    chk('our ROM read: -CARD SLCTD pulled low (GP%d)' % aen, lvl(slot['-CARD SLCTD'])[0] == '0')
    lvl = scene('our I/O read, answering', cycle='io_read_ours', answer=True, addr=0x2C0)
    chk('our I/O read: -CARD SLCTD pulled low', lvl(slot['-CARD SLCTD'])[0] == '0')
    lvl = scene('an on-board RAM read (not ours): the RP listens', cycle='mem_read_other', addr=0x1C000)
    chk('not ours: -CARD SLCTD left high (the PCjr\'s pull-up)', lvl(slot['-CARD SLCTD'])[0] == 'H')
    for a in (0x00000, 0x1FFFF, 0xA0000, 0xB8000, 0xF0000, 0xFFFF0):        # the main board answers; the RAM stays off
        scene('a read of %05Xh: the main board answers' % a, cycle='mem_read_other', addr=a)
    for a in (0x20000, 0x3FFFF, 0x40000, 0x5A5A5, 0x60000, 0x80000, 0x9FFFF):
        lvl = scene('expansion RAM read, %05Xh' % a, cycle='mem_read_ram', addr=a)
        chk('expansion read %05Xh: D0-D7 on the PCjr carry the RAM\'s byte' % a,
            all(lvl(slot['D%d' % k])[0] == '5' for k in range(8)))
        chk('expansion read %05Xh: the RP sees it, -CARD SLCTD left high' % a,
            all(lvl(gpio[d0 + k])[0] in '15' for k in range(8)) and lvl(slot['-CARD SLCTD'])[0] == 'H')
    lvl = scene('expansion read with the RAM switch OFF', cycle='mem_read_ram', addr=0x20000, ram_switch='off')
    chk('RAM switch OFF: D0-D7 left floating (nobody answers)', all(lvl(slot['D%d' % k])[0] == 'Z' for k in range(8)))
    scene('our ROM read with the RAM switch OFF', cycle='mem_read_ours', answer=True, addr=0xCC000, ram_switch='off')
    lvl = scene('a CPU write into the expansion RAM: the RP samples D0-D7', cycle='write', addr=0x30000)
    chk('CPU write: the RP sees every data bit high', all(lvl(gpio[d0 + k])[0] in '15' for k in range(8)))
    scene('a CPU write to on-board RAM', cycle='write', addr=0x10000)
    scene('RP in reset, PCjr reading expansion RAM', cycle='mem_read_ram', addr=0x50000, rp_state='reset')
    scene('RP in reset, PCjr running a write', cycle='write', rp_state='reset')
    scene('card rails down, PCjr running (power-up ramp)', card='off', cycle='write')
    scene('card rails down, PCjr reading RAM', card='off', cycle='mem_read_other')
    scene('card rails down, PCjr reading expansion RAM', card='off', cycle='mem_read_ram', addr=0x70000)
    scene('PCjr off, sidecar on USB power', pc='off')
    lvl = scene('off the PCjr, on USB power', pc='out')
    chk('off the PCjr: every strobe pulled high (no phantom cycles)',
        all(lvl(gpio[g])[0] == 'H' for g in strobes.values()))
    rdy = next(j for j in jumpers if 'JR_READY' in (pin_net.get((j, '1')), pin_net.get((j, '2'))))
    lvl = scene('READY jumper closed, GP36 undriven', closed=(rdy,))
    chk('READY with its jumper closed and GP36 undriven: ready (high)', lvl(slot['READY'])[0] in 'H1')
    print('bus_logic: %d checks, %d failures' % (count, fails))
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
