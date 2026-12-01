#!/usr/bin/env python3
"""The numbers behind the design review: bus levels both ways through the 330R, contention and
back-drive currents, the console-5V sense, the power mux threshold, the cart's draw against the
console's supply, LED current, crystal load, the RP LDO.  Values come from tools/design.py; limits
are the datasheet figures cited on each line.  Exit 1 if any margin is negative.

Sources:
  2650   Signetics 2650 Microprocessor (1975), Table 1 "Preliminary 2650 DC electrical
         characteristics", p.8: VIL max 0.8 V, VIH min 2.2 V, ILI 10 uA, VOL max 0.45 V (1.6 mA),
         VOH min 2.4 V (-100 uA), CIN / COUT 10 pF; the bus drives "100 pF and one TTL load"
  RP2350 datasheet Table 1683 (p.1336): FT pins at IOVDD 3.3 V: VIH min 2.0 V, max 5.5 V (IOVDD
         powered), VIL max 0.8 V, VOH min 2.62 V and VOL max 0.5 V at the selected drive (2-12 mA)
  ADV-1  Emerson ADV-1 service manual p.1: 12 V / 0.5 A adapter, console 580 mA max; U13 7805 (p.12)
  TPS2116 datasheet: PR1 reference 0.92-1.08 V (the 4.3 x divider gives 3.96-4.64 V)

Usage: python3 tools/audit/margins.py
"""
import os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import design as D

K = D.KEY
neg = []


def ohms(key):
    v = D.BY_REF[K[key]].value
    m = re.match(r'([\d.]+)([kMR]?)', v)
    return float(m.group(1)) * {'k': 1e3, 'M': 1e6, 'R': 1.0, '': 1.0}[m.group(2)]


def margin(what, m, unit='V'):
    print('%-78s margin %+.2f %s' % (what, m, unit))
    if m < 0:
        neg.append(what)


def main():
    rs = ohms('R_D0')
    assert all(ohms('R_D%d' % i) == rs for i in range(8)) and all(ohms('R_A%d' % i) == rs for i in range(14))
    # ---- cart -> console: D0-D7, RP pad -> 330R -> the 2650 (+ 2114s, 2637, LS parts on the bus)
    i_load = 100e-6                     # 2650 10 uA + the bus's other inputs / tri-state leakages, generous
    print('bus DC load per line taken as %.0f uA (2650 ILI 10 uA + 2114 x2 + 2637 + LS leakage)' % (i_load * 1e6))
    margin('D high: RP VOH 2.62 V (spec min) - %g R x %.0f uA vs 2650 VIH 2.2 V' % (rs, i_load * 1e6),
           2.62 - rs * i_load - 2.2)
    margin('D high, typical: 3.3 V - drop vs 2650 VIH 2.2 V', 3.3 - rs * i_load - 2.2)
    margin('D low: RP VOL 0.5 V (spec max) + drop vs 2650 VIL 0.8 V', 0.8 - (0.5 + rs * i_load))
    c_bus = 100e-12                     # the 2650's rated bus load
    print('D edge: %g R x %.0f pF = %.0f ns (3 tau %.0f ns) in a 3.35 us 2650 memory cycle'
          % (rs, c_bus * 1e12, rs * c_bus * 1e9, 3 * rs * c_bus * 1e9))
    # ---- console -> cart: A0-A13
    margin('A high: 2650 VOH 2.4 V (A8-A12 also 2.2k to +5V) vs RP VIH 2.0 V (FT)', 2.4 - 2.0)
    margin('A low: 2650 VOL 0.45 V vs RP VIL 0.8 V', 0.8 - 0.45)
    margin('A max: 5.25 V (the console rail) vs RP FT max 5.5 V (IOVDD powered: +3V3_RP LDO)', 5.5 - 5.25)
    # ---- currents the 330R bounds
    print('contention (RP high vs a console driver low, the release after A12 rises): <= %.1f mA per line'
          % (3.3 / rs * 1e3))
    print('back-drive into a console that is off (RP 3.3 V vs the 2650 input clamp ~0.6 V): <= %.1f mA per line, '
          '%.0f mA for 8 lines -- the firmware VSENSE gate (README) keeps D0-D7 released'
          % ((3.3 - 0.6) / rs * 1e3, 8 * (3.3 - 0.6) / rs * 1e3))
    print('a console line at 5 V into a pad while IOVDD is still rising: <= %.1f mA per line' % ((5.0 - 0.3) / rs * 1e3))
    # ---- console 5 V sense on GPIO26 (ADC0: not FT, VPIN max IOVDD + 0.3 V; digital VIH 2.0 V)
    hi, lo = ohms('R_VSH'), ohms('R_VSL')
    k = lo / (hi + lo)
    margin('VSENSE at a 5.25 V console (%.2f V) vs IOVDD + 0.3 = 3.6 V (GP26 not FT)' % (5.25 * k), 3.6 - 5.25 * k)
    margin('VSENSE at a 4.50 V console (%.2f V) vs VIH 2.0 V' % (4.5 * k), 4.5 * k - 2.0)
    z = hi * lo / (hi + lo)
    margin('VSENSE source %.1f kOhm vs RP2350-E9\'s 8.2 kOhm' % (z / 1e3), (8.2e3 - z) / 1e3, 'kOhm')
    print('VSENSE filter tau %.2f ms' % (z * 100e-9 * 1e3))
    # ---- power mux: VBUS priority threshold
    ph, pl = ohms('R_PRH'), ohms('R_PRL')
    g = (ph + pl) / pl
    margin('TPS2116 switches to USB above %.2f-%.2f V: under a 4.75 V USB source' % (0.92 * g, 1.08 * g), 4.75 - 1.08 * g)
    margin('... and above a 3.5 V droop floor', 0.92 * g - 3.5)
    # ---- the cart's draw on the console's supply (no USB)
    eff = 0.85
    s3_avg, s3_peak = 0.110, 0.400      # ESP32-S3 WiFi average / TX burst at 3.3 V (Espressif: ~355 mA TX peak)
    rp, misc = 0.040, 0.020             # RP2350 at 250 MHz flat out (LDO, same current at 5 V), CP2102N idle + LEDs
    avg = s3_avg * 3.3 / 5.0 / eff + rp + misc
    peak = s3_peak * 3.3 / 5.0 / eff + rp + misc
    print('cart draw at 5 V without USB: ~%.0f mA average, ~%.0f mA peak (S3 via the buck at %.0f%%, RP via its LDO)'
          % (avg * 1e3, peak * 1e3, eff * 100))
    print('console: 12 V / 0.5 A adapter, 580 mA max drain, 7805 (ADV-1 manual): the cart adds %.0f-%.0f%%; '
          'run it with USB-C power where possible (bring-up check: 7805 temperature, adapter)'
          % (avg / 0.580 * 100, peak / 0.580 * 100))
    # ---- small parts
    r = ohms('R_LED')
    print('RP LED: (3.3 - 1.9 V) / %d R = %.1f mA' % (r, (3.3 - 1.9) / r * 1e3))
    print('crystal load: 15*15/30 + 3 = %.1f pF (ABM8-272-T3 CL 10 pF)' % (15 * 15 / 30 + 3))
    for ma in (16, 40):
        print('AP2112K at %d mA from 5.0 V: %.0f mW -> Tj %.0f C at 25 C ambient (SOT-23-5, 250 C/W)'
              % (ma, (5.0 - 3.3) * ma, 25 + (5.0 - 3.3) * ma / 1e3 * 250))
    print('%d negative margins' % len(neg))
    return 1 if neg else 0


if __name__ == '__main__':
    sys.exit(main())
