#!/usr/bin/env python3
"""Electrical and timing margins of FujiNet-BBC Rev0 against data-sheet limits: the BBC's LS-TTL levels into the LVC
receivers and the card's load on each bus line, the card's drive back out, the 1MHz bus timing (read set-up and hold,
write hold) with the E_N delay that times the data buffer's release, the open-drain hooks, the audio level, the status
LEDs and the power tree.  Values come from design.py (resistors, capacitors, parts) and the sources below; every line
is a margin, positive inside the limit.  Exit 1 if any margin is negative.

Sources:
  Acorn AN003 "1MHz Bus" (datasheets/AN003-1MHz-bus-excerpt.txt): A0-A7 through a 74LS244 (IC71), D0-D7 through a
      74LS245 (IC72), NIRQ / NNMI open collector on 3k3 pull-ups, Analogue In 9k (3 V RMS = full volume), one LS-TTL
      load per line at most; timing (ns): address and R/W set-up 300 before 1MHzE rises, hold 30 after it falls;
      NPGFC / NPGFD set-up 250, hold 30; write data valid within 150 of the rise, held 50 after the fall; read data
      wanted 200 before the fall, held 30 after it; 1MHzE a 1 MHz 50 % square wave (500 ns high)
  74LS244 / 74LS245 (TI SDLS144 / SDLS146): VOH >= 2.4 V at -3 mA, VOL <= 0.5 V at 24 mA; an LS input: VIH 2.0 V, VIL
      0.8 V, IIH 20 uA at 2.7 V, IIL -0.4 mA; '245 tpd <= 12 ns
  SN74LVC245A (TI SCAS218Y, 3.3 V +- 0.3 V, -40..85 C): VIH 2.0 V, VIL 0.8 V; VOH >= 2.4 V at -12 mA, VOL <= 0.4 V at
      12 mA; II / IOZ +- 5 uA; tpd 1.5-6.3 ns, ten 1.5-8.5 ns, tdis 1.7-7.5 ns
  SN74LVC2G17 (TI SCES381): VT+ 1.3-2.0 V / VT- 0.8-1.3 V at VCC 3 V, 1.9-3.1 / 1.1-2.0 at 4.5 V (here taken at
      3.35 V by straight-line interpolation); tpd 2.2-5.9 ns at 3.3 V
  SN74LVC1G14 (TI): VT+ 1.5-1.87 V / VT- 0.84-1.14 V at 3 V, 2.16-2.74 / -- at 4.5 V; tpd 1.5-5.5 ns at 3.3 V
  SN74LVC1G08 (TI): tpd 0.8-3.6 ns at 3.3 V.  SN74LVC2G07 (TI): VOL <= 0.55 V at 24 mA, outputs to 5.5 V
  6502A / 65C12: VIL 0.8 V
  SN74AHCT1G32 (TI): VCC 4.5-5.5 V, VIH 2.0 V; VOH >= 3.8 V at -8 mA.  WS2812B-2020-V6: VIH >= 0.55 x VDD
  TPS2116 (TI SLVSFG1A): VREF 0.92-1.08 V, 2.5 A.  TLV62569: 2 A.  AP2112K-3.3: 600 mA, 3.3 V +- 1.5 %
  BBC Model B Service Manual Fig. 10: the auxiliary power output, +5V at 1.25 A for every add-on together
  RP2354B at 150 MHz (the firmware's choice; docs/bbc_card.h): a PIO input synchronizer of 2 cycles (13.3 ns); the
      contract's read answer: DRIVE and D0-D7 out within 150 ns of 1MHzE's rise (a budget for the firmware, not a
      measurement); ESP32-S3-WROOM-1: ~355 mA peak in TX
"""
import math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import design as design   # noqa: E402

rows = []
notes = []


def check_margin(what, value, limit, unit, higher_is_ok=True, note=''):
    margin = (value - limit) if higher_is_ok else (limit - value)
    rows.append((what, value, limit, margin, unit, note))


def parse_value(val):
    val = val.replace('4x', '')
    scale = {'k': 1e3, 'M': 1e6, 'R': 1, 'p': 1e-12, 'n': 1e-9, 'u': 1e-6}
    for unit in ('pF', 'nF', 'uF'):
        if val.endswith(unit):
            return float(val[:-2]) * scale[unit[0]]
    return float(val.rstrip('kMR')) * scale.get(val[-1], 1)


def interp(at_3v, at_4v5, vcc):
    return at_3v + (at_4v5 - at_3v) * (vcc - 3.0) / 1.5


def main():
    value_of = lambda key: parse_value(design.BY_KEY[key].value)
    vcc = (3.25, 3.35)                     # +3V3_RP: the AP2112K, 3.3 V +- 1.5 %
    # ---- the BBC's LS-TTL outputs into the card's receivers ----
    vt_hi_2g17 = interp(2.0, 3.1, vcc[1])
    vt_hi_1g14 = interp(1.87, 2.74, vcc[1])
    check_margin('LS VOH 2.4 V - LVC245A VIH 2.0 V (A0-A7, D0-D7 in writes)', 2.4, 2.0, 'V')
    check_margin('LVC245A VIL 0.8 V - LS VOL 0.5 V', 0.8, 0.5, 'V')
    check_margin('LS VOH 2.4 V - LVC2G17 VT+ max at 3.35 V (R/W, NPGFC, NPGFD, NRST)', 2.4, vt_hi_2g17, 'V')
    check_margin('LVC2G17 VT- min 0.8 V - LS VOL 0.5 V', 0.8, 0.5, 'V')
    check_margin('LS VOH 2.4 V - LVC1G14 VT+ max at 3.35 V (1MHzE)', 2.4, vt_hi_1g14, 'V')
    check_margin('LVC1G14 VT- min 0.84 V - LS VOL 0.5 V', 0.84, 0.5, 'V')
    check_margin('LVC inputs 5.5 V (any VCC, Ioff) - the BBC\'s 5.25 V', 5.5, 5.25, 'V',
                 note='no RP pin ever sees the BBC\'s 5 V; a powered BBC cannot back-feed an unpowered card')
    # ---- the card's load on each bus line (AN003: one LS-TTL load at most) ----
    rpd = value_of('RN_A1')
    i_high = 2.7 / rpd + 5e-6                           # the pull-down + the LVC input's leakage, at LS IIH's 2.7 V
    check_margin('one LS load high 20 uA - the card\'s (330k + LVC leakage at 2.7 V) (uA)', 20, i_high * 1e6, 'uA')
    check_margin('one LS load low 0.4 mA - the card\'s (LVC leakage) (uA)', 400, 5, 'uA')
    check_margin('LS244 / 245 IOH 3 mA - the card\'s draw at 5 V (uA)', 3000, (5.0 / rpd + 5e-6) * 1e6, 'uA',
                 note='even at the full 5 V the card loads a line by 20 uA')
    # ---- the card's drive onto D0-D7 (a read of its register), through 33R and the ribbon ----
    rser = value_of('RS_D1')
    check_margin('LVC245A VOH 2.4 V (12 mA) - LS245 VIH 2.0 V (IC72)', 2.4 - 0.02 * rser * 0.001, 2.0, 'V')
    check_margin('LS245 VIL 0.8 V - LVC245A VOL 0.4 V (12 mA) + 0.4 mA x 33R', 0.8, 0.4 + 0.4e-3 * rser, 'V')
    v_term = 2.5
    check_margin('into AN003\'s optional 2k2 / 2k2 termination: VOH 2.4 V at its 0.6 mA - VIH 2.0 V', 2.4, 2.0, 'V',
                 note='%.1f mA to hold a 1k1 Thevenin at 2.5 V low' % (v_term / 1.1e3 * 1e3))
    # ---- the E_N delay: 1k into the capacitor, squared up by a 2G17 channel ----
    res_d, cap_d = value_of('R_EDLY'), value_of('C_EDLY')
    tau_lo, tau_hi = res_d * 0.99 * cap_d * 0.95, res_d * 1.01 * cap_d * 1.05     # 1 % R, 5 % C0G
    vt_lo, vt_hi = interp(1.3, 1.9, vcc[1]) / vcc[1], interp(2.0, 3.1, vcc[1]) / vcc[1]
    rc_lo, rc_hi = -tau_lo * math.log(1 - vt_lo), -tau_hi * math.log(1 - vt_hi)
    release_lo = 1.5e-9 + rc_lo + 2.2e-9 + 0.8e-9 + 1.7e-9         # 1G14, the RC, 2G17, 1G08, the '245's tdis
    release_hi = 5.5e-9 + rc_hi + 5.9e-9 + 3.6e-9 + 7.5e-9
    notes.append('the data buffer lets go %.1f-%.1f ns after 1MHzE falls at J1 (tau %.1f-%.1f ns, the 2G17 at %.0f-%.0f %% '
                 'of VCC)' % (release_lo * 1e9, release_hi * 1e9, tau_lo * 1e9, tau_hi * 1e9, vt_lo * 100, vt_hi * 100))
    check_margin('read hold: the card\'s earliest release - AN003 t_dhr 30 ns (at J1)', release_lo * 1e9, 30.0, 'ns',
                 note='+ ~6 ns of ribbon round trip at the BBC end')
    check_margin('the contract\'s DRIVE hold 100 ns - the latest release (ns)', 100.0, release_hi * 1e9, 'ns',
                 note='docs/bbc_card.h rule 2: DRIVE stays high 100 ns past the fall')
    notes.append('a read-modify-write of the card\'s register (INC &FCD8) puts IC72 on the bus ~40 ns after the fall, '
                 'inside the card\'s hold: the contract forbids it (rule 4)')
    # ---- read set-up: from 1MHzE's rise to data at the 6502, against 500 ns high and 200 ns of set-up ----
    sync = 2 / 150e6
    t_answer = 150e-9                                      # the contract's budget for the firmware
    t_on = max(5.5e-9 + rc_hi + 5.9e-9 + 3.6e-9 + 8.5e-9,      # the delayed OE* turning on after the rise
               5.5e-9 + sync + t_answer + 3.6e-9 + 8.5e-9)      # the firmware's answer, then OE* / DIR
    t_ready = t_on + 3e-9 + 12e-9                         # the ribbon, IC72
    check_margin('read set-up: 1MHzE high 500 ns - data ready at the 6502 - AN003 t_dsr 200 ns (ns)',
                 (500e-9 - t_ready) * 1e9, 200.0, 'ns', note='data ready %.0f ns after the rise' % (t_ready * 1e9))
    # ---- write data: sampled at the fall as the RP sees it, against AN003's 50 ns hold ----
    seen_lo, seen_hi = 1.5e-9 + 1 / 150e6 - 6.3e-9, 5.5e-9 + sync - 1.5e-9   # E_N path + sync, less the '245's data path
    check_margin('write hold: AN003 t_dhw 50 ns - the latest bus data the RP samples (ns)', 50.0, seen_hi * 1e9, 'ns',
                 note='sampling at the fall seen through the 1G14 and the synchronizer (%.1f-%.1f ns after it)' %
                 (seen_lo * 1e9, seen_hi * 1e9))
    check_margin('write set-up: data valid 150 ns after the rise - 500 ns high (ns)', 500.0, 150.0, 'ns',
                 note='the firmware may as well sample all through the high phase')
    # ---- the open-drain hooks onto the BBC's 3k3 pull-ups ----
    i_od = 5.25 / 3.3e3
    check_margin('6502 VIL 0.8 V - LVC2G07 VOL at %.1f mA (~0.1 V, 0.55 V at 24 mA)' % (i_od * 1e3), 0.8, 0.55, 'V')
    check_margin('LVC2G07 output 5.5 V - the BBC\'s pull-up rail 5.25 V', 5.5, 5.25, 'V')
    # ---- Analogue In: the PWM's 3.3 V p-p through 1k, the 1 uF and the jumper into 9k || 10k ----
    load = 1 / (1 / 9e3 + 1 / value_of('R_AUDB'))
    v_rms = vcc[1] / 2 * load / (load + value_of('R_AUD'))
    check_margin('Analogue In 3 V RMS (full volume) - the PWM at most (V RMS)', 3.0, v_rms, 'V')
    f_c = 1 / (2 * math.pi * value_of('R_AUD') * value_of('C_AUDF'))
    notes.append('audio low-pass at %.1f kHz: a 100 kHz+ PWM carrier is down >= 16 dB before the 1 uF' % (f_c / 1e3))
    # ---- LEDs ----
    check_margin('RP 4 mA drive - its LED current (mA)', 4.0, (vcc[1] - 2.0) / value_of('R_LED') * 1e3, 'mA')
    check_margin('S3 sink 20 mA - a GPIO LED (1k from +3V3) (mA)', 20.0, (3.35 - 1.8) / value_of('R_LWIFI') * 1e3, 'mA')
    # ---- the power tree ----
    i_s3 = 0.355 + 0.010 + 0.100                       # S3 TX peak, CP2102N, microSD write
    i_5v_buck = 3.3 * i_s3 / 0.85 / 4.6
    i_rp = 0.080 + 0.020                               # the RP2354B busy + the logic
    i_led = 0.012 + 0.003                              # the WS2812 at full white, the GPIO LEDs
    i_5v = i_5v_buck + i_rp + i_led
    notes.append('peak draw at 5 V: %.2f A (the S3 transmitting, the RP busy)' % i_5v)
    check_margin('aux fuse hold 0.75 A - peak draw at 5 V', 0.75, i_5v, 'A')
    check_margin('the BBC\'s aux +5V 1.25 A (every add-on together) - the card\'s peak', 1.25, i_5v, 'A',
                 note='leaves %.2f A for other aux loads; on a disc-laden machine use USB-C' % (1.25 - i_5v))
    check_margin('VBUS fuse hold 1.1 A - peak draw at 5 V', 1.1, i_5v, 'A')
    check_margin('TPS2116 2.5 A - peak draw', 2.5, i_5v, 'A')
    pr1 = value_of('R_PR1L') / (value_of('R_PR1H') + value_of('R_PR1L'))
    check_margin('the BBC\'s aux +5V 4.75 V - the mux\'s switch-over at most (VREF 1.08 V)', 4.75, 1.08 / pr1, 'V',
                 note='the mux takes the aux lead above %.2f-%.2f V' % (0.92 / pr1, 1.08 / pr1))
    v5_min = 4.75 - i_5v * (0.35 + 0.06)              # 4.75 V in, the fuse's 0.35 ohm (max) and the mux's 60 mohm at the peak
    check_margin('+5V at its lowest - the AHCT\'s 4.5 V minimum (the WS2812 shifter)', v5_min, 4.5, 'V',
                 note='a 4.75 V source at the peak draw; typical 5.0 V leaves 0.3 V')
    check_margin('AHCT VOH 3.8 V - the WS2812\'s VIH 0.55 x 5.25 V', 3.8, 0.55 * 5.25, 'V')
    check_margin('AP2112K 600 mA - RP rail', 0.6, i_rp, 'A')
    check_margin('AP2112K dissipation (5.25 V in) under 0.3 W', 0.3, (5.25 - 3.3) * i_rp, 'W')
    check_margin('AP2112K dropout: +5V low - 3.3 V - 0.25 V at 100 mA', v5_min, 3.3 + 0.25, 'V')
    check_margin('TLV62569 2 A - S3 rail peak', 2.0, i_s3, 'A')
    width = max(len(row[0]) for row in rows)
    bad = 0
    for what, val, lim, margin, unit, note in rows:
        flag = 'ok ' if margin >= 0 else 'NEG'
        bad += margin < 0
        print('%s %-*s %10.3g %s  (limit %.3g, margin %+.3g)%s' % (flag, width, what, val, unit, lim, margin,
                                                                  '  -- ' + note if note else ''))
    for line in notes:
        print('NOTE:', line)
    print('margins: %d, %d negative' % (len(rows), bad))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
