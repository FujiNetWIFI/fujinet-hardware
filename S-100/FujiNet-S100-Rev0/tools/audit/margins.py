#!/usr/bin/env python3
"""Electrical and timing margins of FujiNet-S100 Rev0 against data-sheet limits: the wait-state, PHANTOM* and DI timing for
an 8080 at 2 MHz (Altair 8800, IMSAI 8080) and Z80s at 4 and 6 MHz, logic levels and loading at the bus, the power tree and
its heat.  Component values come from design.py; every row is a margin, positive inside the limit.  Exit 1 if one is negative.

Delays are the longest path through the netlist's own gates (tools/audit/bus_logic.py's list), so a changed gate changes the
answer.  Data-sheet maxima, 4.5 V (3.0 V for LVC), 50 pF, -40..85 C or wider, ns:
  SN74AHCT541 9.5 (SCLS261); SN74HC688 53 P / Q, 30 G* (SCLS010); SN74AHCT00 / 08 9, 32 10; SN74ACT74 clock to Q 14
  (13 in the data sheet), clear 11.5 (SCAS520); SN74LVC2G17 5.9; SN74LVC1G08 3.6; SN74LVC07A 4.1; SN74LVC245A 6.3;
  MC74ACT541 data 8, enable 10.5, disable 10
Machine budgets, as pico/s100's host_test/test_timing.c: from pSYNC's rise, PRDY must be low within 400 (8080, 2 MHz), 180
(Z80, 4 MHz), 120 (6 MHz); PHANTOM* 30 before pDBIN (450 / 250 / 166); status valid 40 after pSYNC on an 8080 (the 8212
status latch), 0 on an IEEE 696 master; DI on and off within 70 of pDBIN.
Levels: IEEE 696 2.7: VIH 2.0, VIL 0.8, VOL 0.5 at 24 mA; one card's load <= 0.5 mA low, 80 uA high, 25 pF.  IMSAI's 8T97
drivers: VOH 2.4 at -5.2 mA, VOL 0.5 at 48 mA; its front panel's LEDs (220 ohm) hang on the address and status lines.
Power: IEEE 696 +8 V: above 7 V, average below 11 V, peaks to 25 V.
"""
import os, sys, tempfile, subprocess
HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
sys.dont_write_bytecode = True
import bus_logic   # noqa: E402
import design      # noqa: E402

rows, notes = [], []
DELAY = {'tri': 9.5, '245': 6.3, '688': 53, '00': 9, '08': 9, '32': 10, 'buf': 5.9, 'od': 4.1}
MACHINES = (('8080 2 MHz', 40, 400, 450), ('Z80 4 MHz', 0, 180, 250), ('Z80 6 MHz', 0, 120, 166))


def check_margin(what, value, limit, unit, higher_is_ok=False, note=''):
    rows.append((what, value, limit, (value - limit) if higher_is_ok else (limit - value), unit, note))


def parse_value(key):
    val = design.BY_KEY[key].value.replace('4x', '')
    return float(val.rstrip('kR')) * (1e3 if val.endswith('k') else 1)


def longest(card, target, starts, cut=()):
    """The slowest path to net `target`: starts = {net: arrival}; anything not reachable from them is settled."""
    memo = {}

    def arrive(net):
        if net in starts:
            return starts[net], [net]
        if net in memo or net in cut or net in card.rail:
            return memo.get(net, (None, []))
        memo[net] = (None, [])
        best = (None, [])
        paths = [(kind, ins) for kind, ins, out, _sup in card.comb if out == net and kind != '245r']
        for (_ref, _unit), _dat, clk, clr, _pre, out, inv, _sup in card.seq:
            if net in (out, inv):
                paths += [('ck', [clk]), ('clr', [clr])]
        for kind, ins in paths:
            for idx, item in enumerate(ins):
                when, path = arrive(item)
                if when is not None:
                    cost = {'ck': 14, 'clr': 11.5}.get(kind, DELAY.get(kind))
                    if kind == '688' and idx == 0:
                        cost = 30
                    if kind == '08' and net == 'RST_N':
                        cost = 3.6
                    if kind == 'tri' and net.startswith('BUS_DI'):
                        cost = 8 if idx == 0 else 10.5
                    if best[0] is None or when + cost > best[0]:
                        best = (when + cost, path + [net])
        memo[net] = best
        return best
    return arrive(target)


def main():
    path = os.path.join(tempfile.mkdtemp(prefix='fujinet-s100-'), 'bus.xml')
    subprocess.run(['kicad-cli', 'sch', 'export', 'netlist', '--format', 'kicadxml', '-o', path,
                    os.path.join(PRJ, 'FujiNet-S100-Rev0.kicad_sch')], check=True, capture_output=True)
    card = bus_logic.Card(path)
    lines = [card.bus[name] for name in ['A%d' % kdx for kdx in range(16)] + ['SINP', 'SOUT', 'SMEMR', 'SINTA']]
    for name, status, budget, dbin in MACHINES:
        starts = {net: status for net in lines}
        starts[card.bus['PSYNC']] = 0
        when, route = longest(card, card.bus['RDY'], starts)
        check_margin('%s: PRDY low after pSYNC rises' % name, when, budget, 'ns', note=' > '.join(route) if name[0] == '8' else '')
        when, _route = longest(card, card.bus['PHANTOM'], starts)
        check_margin('%s: PHANTOM* low, 30 ns before pDBIN' % name, when, dbin - 30, 'ns')
    when, _route = longest(card, card.bus['DI0'], {card.bus['PDBIN']: 0})
    check_margin('DI on after pDBIN rises', when, 70, 'ns')
    check_margin('DI off after pDBIN falls', when - 0.5, 70, 'ns')
    when, _route = longest(card, card.gpio[19], {net: 0 for net in lines + [card.bus['PSYNC']]})
    check_margin('WAITQ valid at the RP, against the 50 ns its PIO waits after pSYNC falls (one 500 ns state later)', when, 550, 'ns')
    when4, _route = longest(card, card.gpio[19], {net: 0 for net in lines + [card.bus['PSYNC']]})
    check_margin('the same at 6 MHz (166 ns + 50 ns)', when4, 216, 'ns')
    when, _route = longest(card, card.bus['RDY'], {'WAITCLR_N': 0})
    notes.append('/WAIT_CLR to PRDY released: %.1f ns' % when)
    check_margin('/WAIT_CLR pulse (s100_bus.pio: 8 cycles at 150 MHz) - the ACT74 needs 6 ns', 53, 6, 'ns', True)
    # ---- levels ---------------------------------------------------------------------------------------------------
    check_margin('bus VOH 2.4 V - AHCT541 / LVC245A VIH 2.0 V', 2.4, 2.0, 'V', True)
    check_margin('AHCT541 / LVC245A VIL 0.8 V - bus VOL 0.5 V', 0.8, 0.5, 'V', True)
    vt_high = 2.0 + (3.1 - 2.0) * 0.35 / 1.5
    check_margin('bus VOH 2.4 V - LVC2G17 VT+ max at 3.35 V (pSYNC, pDBIN, RESET*, POC*)', 2.4, vt_high, 'V', True)
    check_margin('LVC2G17 VT- min 0.8 V - bus VOL 0.5 V', 0.8, 0.5, 'V', True)
    check_margin('LVC 3.3 V outputs: VOH 2.9 V - AHCT / ACT / HCT VIH 2.0 V', 2.9, 2.0, 'V', True)
    check_margin('AHCT VOH 4.4 V (light load, 4.5 V) - HC688 VIH 3.15 V', 4.4, 3.15, 'V', True)
    check_margin('LVC07A VOL 0.55 V at 24 mA - bus VIL 0.8 V', 0.55, 0.8, 'V')
    check_margin('PRDY: the machine\'s pull-ups at 24 mA: smallest total pull-up to 5.25 V (ohm)', 5.25 / 24e-3, 330, 'ohm')
    check_margin('MC74ACT541 VOL 0.44 V at 24 mA - IEEE 696 VOL 0.5 V', 0.44, 0.5, 'V')
    pull = parse_value('RN_P1')
    check_margin('load on a line, high (330k at 5.25 V + 5 uA leakage)', 5.25 / pull * 1e6 + 5, 80, 'uA')
    check_margin('load on a line, low (leakage)', 5, 500, 'uA')
    check_margin('capacitance on a line: 10 pF input + 6 cm of 0.2 mm track (0.6 pF / cm, two-layer) + finger 3 pF', 10 + 3.6 + 3, 25, 'pF')
    # ---- the bus power sense ---------------------------------------------------------------------------------------
    ratio = parse_value('R_BPL') / (parse_value('R_BPL') + parse_value('R_BPH'))
    check_margin('BUS_PWR at 7 V - AHCT VIH 2.0 V', 7 * ratio, 2.0, 'V', True)
    check_margin('BUS_PWR at 11 V average - AHCT input 5.5 V', 11 * ratio, 5.5, 'V')
    tau = parse_value('R_BPL') * parse_value('R_BPH') / (parse_value('R_BPL') + parse_value('R_BPH')) * 100e-9
    crest = 11 * ratio + (25 - 11) * ratio / (1 + (6.2832 * 120 * tau) ** 2) ** 0.5
    check_margin('BUS_PWR with 25 V crests at 120 Hz on 11 V, through its filter - AHCT absolute maximum 7 V', crest, 7.0, 'V')
    # ---- power ------------------------------------------------------------------------------------------------------
    i_s3 = 0.355 + 0.010 + 0.100                       # the S3 transmitting, the CP2102N, a microSD write
    i_33 = 3.33 * i_s3 / 0.88 / 5.0
    i_rp = 0.100 + 0.030                               # the RP2354B busy, the LVC parts driving
    i_glue = 0.060 + 0.020                              # AHCT / HC / ACT at bus rates, the switches' pull-downs
    i_led = 0.036 + 0.004                               # the WS2812 at full white, the GPIO LEDs
    i_5v = i_33 + i_rp + i_glue + i_led
    i_8v = i_5v * 5.0 / 0.90 / 7.0
    notes.append('peak draw: %.2f A at 5 V, %.2f A from +8 V at 7 V (%.2f A at 9 V)' % (i_5v, i_8v, i_5v * 5 / 0.9 / 9))
    check_margin('the bus fuse holds 1.1 A (0.85 of it at 40 C)', i_8v, 1.1 * 0.85, 'A')
    check_margin('the VBUS fuse holds 1.1 A (0.85 of it at 40 C)', i_5v, 1.1 * 0.85, 'A')
    check_margin('AP63205: 2 A', i_5v, 2.0, 'A')
    p_buck5 = i_5v * 5.0 * (1 / 0.90 - 1)
    check_margin('AP63205 junction at 50 C inside the cabinet (89 C/W), limit 125 C', 50 + 89 * p_buck5, 125, 'C')
    check_margin('AP63205 input: the TVS clamps at 38.9 V at its full surge; the bus peaks at 25 V, limit 32 V', 25, 32, 'V')
    check_margin('TVS stand-off 24 V over the bus\'s 11 V average', 11, 24, 'V')
    check_margin('AP63205 headroom: +8 V at 7 V, less the fuse (0.2 ohm) - 5.0 V / 0.9 duty', 7 - 0.2 * i_8v, 5.0 / 0.9, 'V', True)
    check_margin('TPS2116: 2.5 A', i_5v, 2.5, 'A')
    check_margin('AP2112K: 600 mA', i_rp, 0.6, 'A')
    check_margin('AP2112K junction at 50 C (SOT-23-5, 250 C/W)', 50 + 250 * (5.0 - 3.3) * i_rp, 125, 'C')
    check_margin('TLV62569: 2 A', i_s3, 2.0, 'A')
    part1 = parse_value('R_PR1L') / (parse_value('R_PR1L') + parse_value('R_PR1H'))
    check_margin('the mux takes the bus while BUCK5 is above (VREF max 1.08 V)', 1.08 / part1, 4.9, 'V')
    linear = (9 - 5) * i_5v
    notes.append('a 7805 in the buck\'s place would burn %.1f W at 9 V; the buck burns %.2f W' % (linear, p_buck5))
    width = max(len(row[0]) for row in rows)
    bad = 0
    for what, val, lim, margin, unit, note in rows:
        bad += margin < 0
        print('%s %-*s %8.3g %s  (limit %.3g, margin %+.3g)' % ('ok ' if margin >= 0 else 'NEG', width, what, val, unit, lim, margin))
        if note:
            print('      ' + note)
    for line in notes:
        print('NOTE:', line)
    print('margins: %d, %d negative' % (len(rows), bad))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
