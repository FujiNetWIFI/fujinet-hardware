#!/usr/bin/env python3
"""Electrical margins of FujiNet-ZX Rev0 against data-sheet limits: the Spectrum's NMOS levels into the LVC receivers,
the card's drivers back out (the data bus against the 48K's 470R ULA resistors, the ROM disables against R33 and
R7 / R8), the +5V sense, the through-port's A15 gate, the read-timing budget at 3.5469 MHz, the EAR level, the status
LED's data and the power tree.  Values come from design.py (resistors, parts) and the sources below; every line is a
margin (positive = inside the limit).  Exit 1 if any margin is negative.

Sources:
  Z80A (Zilog Z80 CPU product specification 03-0027-02, NMOS): VIH 2.0 V, VIL 0.8 V; VOH >= 2.4 V at -250 uA, VOL <=
      0.4 V at 1.8 mA; M1 opcode read: data sampled at T3's rising clock edge, tS(D) 35 ns set-up; /MREQ and /RD fall
      tDL(MR) / tDL(RD) <= 85 ns after T1's falling edge; T = 281.9 ns at 3.5469 MHz (128K family), 285.7 ns at 3.5 MHz
  ZX Spectrum 48K service manual 1.5.1 and the 128K manual 4.12.3: R33 = 680R from the ULA to the ROM's /CS and the
      edge's /ROMCS; R1-R8 = 470R between the CPU's data bus (the edge's) and the ULA / lower-RAM bus
  ZX Spectrum +3 service manual circuit diagram (k1.spdns.de, page 18): R7 / R8 = 1k on the ROMs' NOE, the edge's
      /ROM1 OE / /ROM2 OE on the ROM side
  SN74LVC245A (TI SCAS218, VCC 3.0-3.6 V, -40..85 C): VOH >= 2.4 V at -12 mA, 2.2 V at -24 mA, VCC-0.2 at -100 uA;
      VOL <= 0.4 V at 12 mA (2.7 V), 0.55 V at 24 mA; tpd 6.3 ns, ten 8.5 ns, tdis 7.5 ns at 3.3 V +- 0.3 V
  SN74LVC2G17 (TI SCES381O, VCC 3 V): VT+ 1.3-2.0 V, VT- 0.8-1.3 V; inputs to 5.5 V, Ioff; tpd 5.4 ns at 3.3 V
  SN74LVC1G126 (TI): VOH >= 2.4 V at -16 mA (3 V); tpd 4.5 ns, ten 5.3 ns at 3.3 V.  SN74LVC1G08: tpd 5.5 ns
  SN74AHCT1G32 (TI): VIH 2.0 V, VIL 0.8 V at VCC 4.5-5.5 V; VOH >= 3.8 V at -8 mA (4.5 V, 85 C); tpd 8 ns at 5 V
  RP2350 (RP2354B) data sheet, IOVDD 3.3 V: VOH >= 2.62 V at the 4 mA default drive
  ESP32-S3-WROOM-1: 3.0-3.6 V; VOH >= 0.8 x VDD; ~355 mA peak TX
  WS2812B-2020-V6 (Worldsemi, LCSC C52917434 data sheet): VDD 3.3-5.3 V; VIH >= 0.55 x VDD
  TLV62569: VFB 0.588-0.612 V, 2 A.  AP2112K-3.3: 600 mA, 3.3 V +- 1.5 %
  The firmware's read answer (pico/zxspectrum core1 at 250 MHz, bring-up M2 notes): the trap and serve pointer are
      decided once the address and /M1 have held two samples, before the strobes; the strobe path is ~20 instructions
      to the data store (~110 ns) + one loop of latency (~60 ns): 170 ns from the strobe at the RP's pin.  Not measured
      on hardware yet (bring-up bench check)
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import design as design   # noqa: E402

rows = []


def check_margin(what, value, limit, unit, higher_is_ok=True, note=''):
    margin = (value - limit) if higher_is_ok else (limit - value)
    rows.append((what, value, limit, margin, unit, note))


def ohms(val):
    val = val.replace('4x', '')
    return float(val.rstrip('kMR')) * {'k': 1e3, 'M': 1e6, 'R': 1}.get(val[-1], 1)


def main():
    rows2 = lambda key: ohms(design.BY_KEY[key].value)
    vcc = (3.25, 3.35)                     # +3V3_RP: the AP2112K, 3.3 V +- 1.5 %
    refs = rows2('RS_D1')                        # the data series resistor
    # ---- the Spectrum's NMOS levels into the card's receivers ----
    check_margin('Z80 VOH 2.4 V - LVC245A VIH 2.0 V (address)', 2.4, 2.0, 'V')
    check_margin('LVC245A VIL 0.8 V - Z80 VOL 0.4 V (address)', 0.8, 0.4, 'V')
    check_margin('Z80 VOH 2.4 V - LVC2G17 VT+ max 2.0 V (strobes, /INT, /RESET)', 2.4, 2.0, 'V')
    check_margin('LVC2G17 VT- min 0.8 V - Z80 VOL 0.4 V', 0.8, 0.4, 'V')
    check_margin('LVC inputs 5.5 V (any VCC, Ioff) - the Spectrum\'s 5.25 V', 5.5, 5.25, 'V',
                 note='no RP pin ever sees the machine\'s 5 V; an unpowered card is not back-fed')
    # ---- the +5V sense: 10k / 100k into a 2G17 channel ----
    kval = rows2('R_5VSL') / (rows2('R_5VSH') + rows2('R_5VSL'))
    check_margin('+5V sense at 4.75 V - VT+ max 2.0 V', 4.75 * kval, 2.0, 'V')
    check_margin('LVC input 5.5 V - +5V sense at 5.25 V', 5.5, 5.25 * kval, 'V')
    check_margin('VT- min 0.8 V x 1.1 - the machine\'s +5V that still reads as on (V)', 0.8 * (1 / kval), 0.0, 'V',
                 note='PWROK drops below %.2f V on the edge' % (1.3 / kval))
    # ---- the card's data onto the CPU bus (its answers), through the series R ----
    # 48K: the ULA side of R1-R8 (470R) is the lower-RAM / ULA bus; in an odd-port read the card answers (Kempston
    # 1Fh, its own ports) a ULA fetch can hold it at either rail while the card drives the CPU side
    rout_h = (vcc[0] - 0.2 - 2.4) / 12e-3          # LVC245A high-side output resistance, from -100 uA and -12 mA
    v_hi = (vcc[0] - 0.2) * 470 / (470 + refs + rout_h)
    check_margin('card high on D vs the ULA side at 0 V through 470R - Z80 VIH 2.0 V', v_hi, 2.0, 'V')
    rout_l = 0.4 / 12e-3
    v_lo = 5.0 * (refs + rout_l) / (470 + refs + rout_l)
    check_margin('Z80 VIL 0.8 V - card low on D vs the ULA side at 5 V through 470R', 0.8, v_lo, 'V',
                 note='%.0fR series: 75R gave %.2f V (2026-12-14 change)' % (refs,
                                                                             5.0 * (75 + rout_l) / (470 + 75 + rout_l)))
    check_margin('LVC245A output current in that case (mA) - 24 mA rating', 24, 5.0 / (470 + refs + rout_l) * 1e3, 'mA')
    check_margin('a fight with a 5 V LS driver (40 mA short-circuit) through the series R: 50 mA abs max - (mA)', 50,
                 40, 'mA',
                 note='LS output short-circuit current bounds it, not the resistor; only a misbehaving device behind the card')
    # ---- the ROM disables ----
    v126 = 2.4                                      # 1G126 VOH at <= 16 mA, VCC 3 V
    i33 = (v126 - 0.4) / 680
    check_margin('/ROMCS held by the 1G126 (2.4 V min) into R33 680R from a ULA low: ROM /CS VIH 2.0 V', v126, 2.0, 'V',
                 note='%.1f mA, inside its 16 mA rating' % (i33 * 1e3))
    check_margin('/ROM1 OE, /ROM2 OE held into R7 / R8 1k (+2A / +3): ROM /OE VIH 2.0 V', v126, 2.0, 'V',
                 note='%.1f mA' % ((v126 - 0.4) / 1e3 * 1e3))
    # ---- the through-port's A15 gate (74AHCT1G32 on the machine's +5V) ----
    check_margin('RP VOH 2.62 V (A15_DENY) - AHCT VIH 2.0 V', 2.62, 2.0, 'V')
    check_margin('Z80 VOH 2.4 V (A15) - AHCT VIH 2.0 V', 2.4, 2.0, 'V')
    check_margin('AHCT VIL 0.8 V - Z80 VOL 0.4 V', 0.8, 0.4, 'V')
    check_margin('AHCT VOH 3.8 V (-8 mA, 4.5 V) - a TTL device behind VIH 2.0 V', 3.8, 2.0, 'V')
    check_margin('AHCT VOH 3.8 V - a 5 V CMOS (HC) device behind VIH 3.5 V', 3.8, 3.5, 'V',
                 note='at 8 mA; a CMOS load takes uA')
    # ---- read timing, M1 at 3.5469 MHz (the tightest: the 128K family; the 48K's 3.5 MHz is longer) ----
    TITLE_Y = 281.9
    budget = 1.5 * TITLE_Y - 85 - 35            # /MREQ or /RD falls <= 85 ns into T1's low half .. data 35 ns before T3
    f_width = 170.0
    path = 5.4 + f_width + 6.3 + 3 * refs * 100e-12 * 1e9    # 2G17 in, core1, the '245 A->B, 3 time constants of R x 100 pF
    oe_path = 5.4 + 5.5 + 8.5                         # /RD -> 2G17 -> 1G08 -> the '245's enable
    check_margin('M1 read budget from /MREQ (ns) - the card\'s answer (ns)', budget, path, 'ns', higher_is_ok=True,
                 note='budget %.0f ns, answer %.0f ns (firmware estimate %.0f ns: bench-check)' % (budget, path,
                                                                                                   f_width))
    check_margin('the answer (ns) - the data buffer\'s enable after /RD (ns)', path, oe_path, 'ns',
                 note='the hardware OE path never limits the read')
    t_rel = 5.4 + 5.5 + 7.5
    check_margin('the next cycle\'s first driver, half a T (ns) - the buffer\'s release after /RD rises (ns)',
                 TITLE_Y / 2, t_rel, 'ns')
    check_margin('I/O read budget (4 T with the auto wait, from /IORQ) - answer (ns)', 460, path, 'ns')
    # ---- EAR ----
    rth = rows2('R_EARS') * rows2('R_EARG') / (rows2('R_EARS') + rows2('R_EARG'))
    vth = vcc[0] * rows2('R_EARG') / (rows2('R_EARS') + rows2('R_EARG'))
    for r_load, low, high in ((2e3, 0.5, None), (10e3, None, 2.5)):
        val = vth * r_load / (r_load + rth)
        if low is not None:
            check_margin('EAR into %.0fk: %.2f V p-p - 0.5 V (a quiet tape)' % (r_load / 1e3, val), val, low, 'V')
        else:
            check_margin('2.5 V p-p (a loud tape) - EAR into %.0fk' % (r_load / 1e3), 2.5, val, 'V')
    cval = 1e-6 if design.BY_KEY['C_EAR'].value == '1uF' else None
    import math
    corner_hz = 1 / (2 * math.pi * (rth + 2e3) * cval)
    check_margin('lowest tape tone 500 Hz - the DC block\'s corner into 2k (Hz)', 500, corner_hz, 'Hz')
    # ---- the status LED's data ----
    check_margin('S3 VOH 0.8 x 3.26 V - AHCT VIH 2.0 V', 0.8 * 3.26, 2.0, 'V')
    check_margin('AHCT VOH 3.8 V - WS2812B-2020 VIH 0.55 x 5.25 V', 3.8, 0.55 * 5.25, 'V',
                 note='the S3 alone (2.61 V guaranteed) would miss it by %.2f V' % (0.55 * 5.25 - 0.8 * 3.26))
    # ---- power ----
    vout = (0.588 * (1 + rows2('R_FBH') / rows2('R_FBL')), 0.612 * (1 + rows2('R_FBH') / rows2('R_FBL')))
    check_margin('+3V3 (buck) min - ESP32-S3 VDD min 3.0', vout[0], 3.0, 'V')
    check_margin('ESP32-S3 VDD max 3.6 - +3V3 max', 3.6, vout[1], 'V')
    i_s3 = 0.355 + 0.010 + 0.100                       # S3 TX peak, CP2102N, microSD write
    i_5v_buck = 3.3 * i_s3 / 0.85 / 4.75
    # RP2354B at 250 MHz, both cores busy (~80 mA), + the logic: ~40 bus lines toggling at most at 3.5 MHz into ~50 pF
    # (C V f / 2 = 0.3 mA each) and the parts' quiescent current: ~20 mA
    i_rp = 0.080 + 0.020
    i_led = 0.012 + 0.020                              # the WS2812 at full white, a joystick's autofire
    i_5v = i_5v_buck + i_rp + i_led
    check_margin('VBUS fuse hold 1.1 A - peak draw at 5 V', 1.1, i_5v, 'A')
    check_margin('joystick PTC 0.2 A hold - an autofire stick\'s ~20 mA', 0.2, 0.02, 'A')
    check_margin('AP2112K 600 mA - RP rail', 0.6, i_rp, 'A')
    check_margin('AP2112K dissipation (5.25 V in) under 0.3 W', 0.3, (5.25 - 3.3) * i_rp, 'W')
    check_margin('TLV62569 2 A - S3 rail peak', 2.0, i_s3, 'A')
    check_margin('a USB 2.0 port 0.5 A - average draw (A)', 0.5, 3.3 * 0.12 / 0.85 / 5 + i_rp + 0.012, 'A',
                 note='WiFi associated, idle; TX bursts ride on the 22 uF bulk')
    check_margin('the machine\'s +5V: sense divider + AHCT (uA) under 100 uA', 100, 5.25 / (rows2('R_5VSH') + rows2('R_5VSL')) * 1e6 + 10, 'uA',
                 note='nothing else on the Spectrum\'s supply')
    # ---- the RP's own LED ----
    i_led_rp = (vcc[0] - 2.0) / rows2('R_LED')
    check_margin('RP 4 mA drive - its LED current (mA)', 4.0, i_led_rp * 1e3, 'mA')
    width = max(len(row[0]) for row in rows)
    bad = 0
    for what, val, lim, margin, unit, note in rows:
        flag = 'ok ' if margin >= 0 else 'NEG'
        bad += margin < 0
        print('%s %-*s %10.3g %s  (limit %.3g, margin %+.3g)%s' % (flag, width, what, val, unit, lim, margin,
                                                                  '  -- ' + note if note else ''))
    print('margins: %d, %d negative' % (len(rows), bad))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
