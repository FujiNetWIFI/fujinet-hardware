#!/usr/bin/env python3
"""Electrical margins of FujiNet-C1P Rev0 against datasheet limits: the 600 board's drivers into the card's
buffers, the card's drivers into the 600 board, DD against the 600's own pull-up, the load the card puts on
each line, the turn-round overlap with the 600's 8T28s, the read-timing budget (in step with the firmware's
host_test/test_timing.c), and the power tree.  Values come from design.py (resistors, parts) and the
datasheets below; every line is a margin (positive = inside the limit).  Exit 1 if any margin is negative.

Sources:
  SAMS C1P service manual, 600 board (PDF page 15): the address lines come straight from the 6502, the data lines
      through U6 / U7 (8T28 line transceivers), their direction pin (U6 and U7 pins 1 and 15, DD) held by R9 220R
      to +5V and R74 390R to GND (3.19 V, 141R)
  R6502 (Rockwell): VOH >= 2.4 V at -100 uA, VOL <= 0.4 V at 1.6 mA (one TTL load); Phi2 from the 600's clock
  DS8T28 (National): VOL <= 0.45 V at 16 mA, VOH >= 2.4 V at -5.2 mA; enable / disable ~25-30 ns
  SN74LVC245A (TI SCAS218): VIH 2.0 V, VIL 0.8 V (2.7-3.6 V); VOH >= 2.4 V at -12 mA (3.0 V); tpd 6.3,
      ten 8.5, tdis 7.5 ns max at 3.3 +- 0.3 V; II +-5 uA; Ioff; absolute maximum output current 50 mA
  SN74LVC2G17 (TI SCES195): VT+ 1.5-1.87 V, VT- 0.84-1.14 V, hysteresis >= 0.56 V at 3.0 V (2.16-2.74 /
      1.41-1.79 at 4.5 V); tpd 5.4 ns max at 3.3 V
  SN74LVC1G10, SN74LVC1G11: tpd 4.1 ns max at 3.3 V.  SN74LVC3G07 (TI SCES403): VOL <= 0.55 V at 24 mA (3.0 V), 0.4 V at
      16 mA, absolute maximum 50 mA; tpd 3.7 ns; Ioff, 5 V-tolerant outputs
  TLV62569 (TI SLVSDG1C): VFB 0.588-0.612 V, VIN 2.5-5.5 V, 2 A.  AP2112K-3.3: 600 mA, dropout 250 mV
  ESP32-S3-WROOM-1: 3.0-3.6 V, ~355 mA peak TX (datasheet 5.5)
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import design as D   # noqa: E402

rows = []


def m(what, value, limit, unit, higher_is_ok=True, note=''):
    margin = (value - limit) if higher_is_ok else (limit - value)
    rows.append((what, value, limit, margin, unit, note))


def ohms(v):
    v = v.replace('4x', '')
    return float(v.rstrip('kMR')) * {'k': 1e3, 'M': 1e6, 'R': 1}.get(v[-1], 1)


def main():
    R = lambda key: ohms(D.BY_KEY[key].value)
    VCC = (3.0, 3.6)                       # +3V3_RP, the LDO: 3.3 V +- 1.5 % at worst well inside
    # ---- the 600 board's drivers into the card's receivers ----
    m('6502 VOH (-100 uA) - LVC245 VIH, address', 2.4, 2.0, 'V')
    m('LVC245 VIL - 6502 VOL (1.6 mA), address', 0.8, 0.4, 'V')
    vt_hi = 1.87 + (2.74 - 1.87) * (VCC[1] - 3.0) / 1.5     # VT+ max at 3.6 V (linear between 3.0 and 4.5)
    vt_lo = 0.84                                            # VT- min at 3.0 V
    m('Phi2 / R/W VOH 2.4 V - 2G17 VT+ max at 3.6 V', 2.4, vt_hi, 'V', note='the tightest input: the 100k pull-up helps')
    m('2G17 VT- min - Phi2 / R/W VOL 0.4 V', vt_lo, 0.4, 'V')
    m('2G17 hysteresis (ringing it rejects)', 0.56, 0.3, 'V', note='>= 0.3 V asked of a ribbon receiver')
    m('8T28 VOH (-5.2 mA) - LVC245 VIH, BD', 2.4, 2.0, 'V')
    m('LVC245 VIL - 8T28 VOL (16 mA), BD', 0.8, 0.45, 'V')
    # ---- the card's load on each line: one LVC input and a 100k pull-up to +3V3_RP ----
    pu = ohms(D.BY_KEY['RN_AH1'].value)
    assert all(D.BY_KEY[k].pins['5'] == D.RP_RAIL for k in ('RN_AH1', 'RN_AH2', 'RN_AL1', 'RN_AL2', 'RN_D1',
                                                            'RN_D2', 'RN_ST')), 'the bus pulls are pull-ups'
    i_lo = VCC[1] / pu + 5e-6                  # driven low: the pull-up's current plus the LVC input's II
    m('6502 IOL 1.6 mA - card load low (100k pull-up + LVC II), uA', 1600, i_lo * 1e6, 'uA')
    m('6502 IOH 100 uA - card load high (II), uA', 100, 5.0, 'uA', note='the pull-up sources, the 6502 sinks nothing')
    m('undriven input: +3V3_RP min - II x 100k - LVC VIH', VCC[0] - 5e-6 * pu, 2.0, 'V',
      note='J1 unplugged: Phi2 / R/W / address idle high; a stuck-high Phi2 is the firmware\'s dead-bus case')
    i_bf = 26 * 3.6 / pu
    m('back-feed into an unpowered +3V3_RP (26 x 3.6 V / 100k) under 10 % of its 70 mA draw, mA', 7.0,
      i_bf * 1e3, 'mA', note='too little to start the RP; gone once USB powers the card')
    # ---- DD: the 3G07's open drain against the 600 board's divider (220R to +5V, 390R to GND) ----
    r_up, r_dn = 220.0, 390.0
    i_dd = lambda vol: (5.0 - vol) / r_up - vol / r_dn
    m('3G07 sink 24 mA (VOL 0.55 V) - DD low current %.1f mA at 0.5 V' % (i_dd(0.5) * 1e3), 24.0, i_dd(0.5) * 1e3, 'mA',
      note='tight: the 600 board\'s DD pull-up is strong (141R Thevenin)')
    m('8T28 DD low threshold: 0.8 V - 3G07 VOL at 20 mA (~0.5 V)', 0.8, 0.5, 'V')
    m('DD high 3.19 V (600 divider) - 3G07 Vcc+3.6 V abs, V', 3.6 + 0.5, 3.19, 'V', note='5 V-tolerant output')
    # ---- the card driving BD0-BD7 into the 600's 8T28s (DD low: they receive) ----
    rs = ohms(D.BY_KEY['RS_D1'].value)
    m('LVC245 VOH (-12 mA, 3.0 V) - 75R drop at 100 uA - 8T28 VIH', 2.4 - rs * 0.1e-3, 2.0, 'V')
    m('8T28 VIL - (LVC245 VOL + 75R drop)', 0.8, 0.55 + rs * 0.1e-3, 'V')
    # ---- the turn-round overlap: DD falls, the 8T28s stop driving BD (tpHZ ~ 25 ns) while the card's
    # '245 turns on.  Both start at the NAND: DD through the 3G07 (3.7 ns), the '245's /OE through the 1G11
    # (4.1 ns) and then its enable (8.5 ns): the worst overlap is ~25 - (4.1 + 8.5 - 3.7) = 16 ns.
    overlap = 25 - (4.1 + 8.5 - 3.7)
    i_hi = (3.6 - 0.1) / (rs + 10)            # an 8T28 high (3.6 V typ.) against the card's low (Ron ~10R)
    i_lo2 = (3.2 - 0.4) / (rs + 15)           # an 8T28 low (0.4 V) against the card's high (3.2 V, Ron ~15R)
    m('LVC245 abs max 50 mA - contention current through %gR, 8T28 high vs card low (%.0f ns)' % (rs, overlap),
      50, i_hi * 1e3, 'mA', note='an 8T28 high output sources less than this; check on the bench')
    m('LVC245 abs max 50 mA - contention current through %gR, 8T28 low vs card high' % rs, 50, i_lo2 * 1e3, 'mA')
    # ---- the release at Phi2's fall, in hardware: the card's '245 lets go (2G17 + NAND + 1G11 + tdis) before
    # the 600's 8T28s retake BD (2G17 + NAND + 3G07 releases DD, then the 8T28's ~25 ns turn) ----
    card_off = 5.4 + 4.1 + 4.1 + 7.5
    t28_on = 5.4 + 4.1 + 3.7 + 25
    m('8T28 retakes BD (%.1f ns) - the card\'s \'245 off (%.1f ns) after Phi2 falls, max delays' % (t28_on, card_off),
      t28_on, card_off, 'ns', note='no overlap at the release; the bench check covers the 8T28\'s real turn')
    # ---- read timing (firmware pico/osic1p/firmware/host_test/test_timing.c, the same model) ----
    cpus = [('6502 0.983 MHz (stock)', 1017, 300, 100), ('6502A 1.966 MHz (speed-up)', 508, 150, 50)]
    lvc_in, gate, lvc245, lvc07, t28_turn, t28 = 7, 5, 7, 5, 30, 25     # test_timing.c's constants
    cyc = lambda n: n * 1000 // 200
    for name, t, adr, su in cpus:
        phi2 = t // 2
        for tag, chore in (('worst', 50), ('typical', 0)):
            chore_end = phi2 + cyc(10 + chore) - t
            decoded = max(adr + lvc_in + cyc(2), chore_end) + cyc(20)
            driven = max(phi2 + lvc_in + cyc(2 + 8), decoded)
            data = driven + max(2 * gate + lvc245, gate + lvc07 + t28_turn) + t28   # the '245 now via 2 gates
            if name.startswith('6502 0') or tag == 'typical':
                m('read deadline - data at the CPU, %s, %s' % (name, tag), t - su, data, 'ns',
                  note='test_timing.c: same model' if tag == 'worst' else 'speed-up: typical only (a chore may hit it)')
    # ---- pull-ups / pull-downs on the RP pins (RP2350-E9: 8.2 kOhm or stronger) ----
    m('DRIVE pull-down under 8.2 kOhm (E9)', 8.2e3, R('R_DRIVE'), 'Ohm', higher_is_ok=True)
    m('GP26 current holding DRIVE high (mA) under 4 mA', 4.0, 3.3 / R('R_DRIVE') * 1e3, 'mA', higher_is_ok=True)
    # ---- power ----
    r1, r2 = R('R_FBH'), R('R_FBL')
    vout = (0.588 * (1 + r1 / r2), 0.612 * (1 + r1 / r2))
    m('+3V3 (buck) min - ESP32-S3 VDD min 3.0', vout[0], 3.0, 'V')
    m('ESP32-S3 VDD max 3.6 - +3V3 max', 3.6, vout[1], 'V', higher_is_ok=True)
    i_s3 = 0.355 + 0.020 + 0.010 + 0.100                       # S3 TX peak, CP2102N, LEDs on 3V3, microSD write
    i_5v_buck = 3.3 * i_s3 / 0.85 / 4.75
    i_rp = 0.060 + 0.010                                       # RP2354B at 200 MHz + the bus buffers
    i_ws = 0.060
    i_5v = i_5v_buck + i_rp + i_ws
    m('fuse hold 1.1 A - peak draw at 5 V', 1.1, i_5v, 'A')
    m('a 1.5 A charger - peak draw', 1.5, i_5v, 'A', note='a PC USB 2.0 port (0.5 A) may sag in WiFi bursts')
    m('AP2112K 600 mA - RP rail', 0.6, i_rp, 'A')
    m('AP2112K dissipation (5 V in) under 0.25 W', 0.25, (5.25 - 3.3) * i_rp, 'W', higher_is_ok=True)
    m('TLV62569 2 A - S3 rail peak', 2.0, i_s3, 'A')
    w = max(len(r[0]) for r in rows)
    bad = 0
    for what, v, lim, mg, unit, note in rows:
        flag = 'ok ' if mg >= 0 else 'NEG'
        bad += mg < 0
        print('%s %-*s %10.3g %s  (limit %.3g, margin %+.3g)%s' % (flag, w, what, v, unit, lim, mg,
                                                                  '  -- ' + note if note else ''))
    print('%d margins, %d negative' % (len(rows), bad))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
