#!/usr/bin/env python3
"""Electrical margins of FujiNet-PCjr Rev0 against datasheet limits: the PCjr's TTL drivers through the bus switches
into the RP2354B, the RP's drivers back out onto the slot, the load the card puts on each line, the read-timing
budget of the PCjr's 8088 at 4.77 MHz, the expansion RAM's levels, timing and supply, the power mux threshold, the status
LED's data level, the power tree and the PCjr's sidecar power budget (about 400 mA for all of them: USB-C first, by the
mux).  Values come from design.py (resistors, parts) and the datasheets below; every line is a margin
(positive = inside the limit).  Exit 1 if any margin is negative.

Sources:
  IBM 5150 / 5160 Technical Reference, I/O channel: the motherboard drives the slot with 74LS parts (LS245 data
      transceiver, LS244 / LS373 address and control): VOH >= 2.7 V at -1 mA (LS: 2.4 V at -3 mA for the '244/'245),
      VOL <= 0.5 V at 8 mA (24 mA for the '244/'245); an LS input loads IIL -0.4 mA (LS245: -0.2), IIH 20 uA
  8088 (Intel 231456): T = 209.5 ns at 4.77 MHz; read data must be valid tDVCL 30 ns before the clock ending T3; the
      8288 asserts MRDC TCLML <= 35 ns into T2; the XT inserts one wait state on I/O cycles, none on memory
  SN74CB3T3245 (TI SCDS136E): ron 5 ohm typ / 8.5 max, tpd 0.25 ns, Cio(ON) 13 pF; output ~VCC for VI >= VCC + 1 V
  RP2350 (RP2354B) datasheet Table 1436, IOVDD 3.3 V: VIH 2.0 V, VIL 0.8 V; FT pins 5.5 V max only while IOVDD is up;
      VOH >= 2.62 V and VOL <= 0.5 V at the drive setting (4 mA default); 100 mA total IOVDD current
  TPS2116 (TI SLVSFG1A): VREF 0.92-1.08 V on PR1, 2.5 A, RON 40 mohm.  TLV62569: VFB 0.588-0.612 V, 2 A.
  AP2112K-3.3: 600 mA, dropout 250 mV.  ESP32-S3-WROOM-1U: 3.0-3.6 V, ~355 mA peak TX; VOH >= 0.8 x VDD
  SK6812SIDE-A-RVS (OPSCO): VDD 3.7-5.5 V, VIH 2.6 V at VDD 5 V (datasheet section 10)
  SN74AHCT1G125 (TI SCLS379): VIH 2.0 V, VIL 0.8 V at 4.5-5.5 V; VOH >= 3.94 V at -8 mA (4.5 V)
  The firmware's read answer (pico/fujiversal, 300 MHz): PIO sees the strobe in 2 cycles + core1 decodes and
      answers; estimated 150-250 ns strobe-to-data (not measured: bring-up M9 measures it on a real XT)
  IBM PCjr Technical Reference: the channel drives five expansion adapters plus the modem and diskette adapters at one
      standard TTL load (IIL 1.6 mA) each (2-22); +5 Vdc +-5 % (2-136); the 8088 in minimum mode, -MEMR / -MEMW
      formed from RD* / WR* by a 74LS257, the data through an LS245 (B-3); no wait states on sidecar memory (2-22)
  8088 minimum mode (Intel 231456): TCLAV <= 110 ns (address), TCLRL <= 165 ns (RD*), TCVCTV <= 110 ns (WR*),
      TCLDV <= 110 ns (write data), TDVCL 30 ns (read data setup)
  CY62148E (Infineon 38-05442 Rev *S), 45 ns, 4.5-5.5 V: VIH 2.2 V, VIL 0.8 V (0.6 V in switching, note 10), VOH
      >= 2.4 V at -1 mA, VOL <= 0.4 V at 2.1 mA; tAA = tACE 45 ns, tDOE 22 ns, tPWE 35 ns, tSD 25 ns, tHD 0;
      ICC <= 20 mA at fmax; CIN, COUT <= 10 pF
  74HCT151 (Nexperia, Rev. 11): VIH 2.0 V; tpd <= 38 ns at 4.5 V, 50 pF; ICC 160 uA + 450 uA per input at a TTL high;
      CI 3.5 pF.  SMD1206B050TF (Brightking): R1max 0.70 ohm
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
    vcc = (3.2, 3.4)                       # +3V3_RP: the AP2112K, 3.3 V +- 2 %
    ron = 8.5                              # the switch's worst on-resistance
    # ---- the slot's drivers into the RP, through a bus switch ----
    m('LS VOH (-1 mA) - RP VIH, address / control (the PCjr\'s LS245 / LS244 drivers)', 2.7 - 1e-3 * ron, 2.0, 'V')
    m('LS244 / LS245 VOH (-3 mA) - RP VIH', 2.4 - 3e-3 * ron, 2.0, 'V', note='the weakest TTL high on the slot')
    m('RP VIL - LS VOL (8 mA)', 0.8, 0.5 + 8e-3 * ron * 0, 'V', note='the switch passes a low unchanged')
    m('RP pin max (FT, IOVDD up) - switch output for a 5.5 V input', 5.5, vcc[1], 'V',
      note='the switch clamps to ~VCC (Figure 7-1): the RP never sees the slot\'s 5 V')
    m('RP pin max with IOVDD = 0 (3.63 V) - switch output with VCC = 0', 3.63, 0.0, 'V',
      note='the switch\'s VCC is the RP\'s IOVDD: both down together, Ioff isolates')
    # ---- the RP's drivers onto the slot (D0-D7 in its own reads), through the switch ----
    loads = 0.2e-3 + 7 * 0.2e-3            # the motherboard's LS245 + seven other cards' LS245 B ports, low
    m('RP VOH (4 mA) - LS VIH 2.0 V', 2.62 - 4e-3 * ron, 2.0, 'V')
    m('LS VIL 0.8 V - RP VOL (4 mA)', 0.8, 0.5 + 4e-3 * ron, 'V')
    m('RP drive 4 mA - eight LS245 loads low (mA)', 4.0, loads * 1e3, 'mA', note='the firmware leaves the default drive')
    m('RP IOVDD 100 mA - eight data pins at 4 mA (mA)', 100, 8 * 4, 'mA')
    # ---- the card's load on each line: a switch channel + an RP input (+ 100k on the strobes) ----
    pu = R('RN_STB')
    m('LS IOL 8 mA - strobe load low (100k pull-up + leakage), uA', 8000, (vcc[1] / pu + 1e-6 + 10e-6) * 1e6, 'uA')
    # the expansion RAM adds the SRAM's pin to A0-A18 / D0-D7 / -MEMR / -MEMW and the '151's to A17-A19
    worst_c = 13 + 5 + 10 + 3.5            # A17 / A18: switch + RP pad + SRAM + '151
    m('LS245 / LS373 rated load 45 pF - this card on its worst line (A17 / A18), pF', 45, worst_c, 'pF',
      note='the Tech Ref rates the channel in TTL loads, not pF; more sidecars slow its edges (jr-IDE and the '
           'BackBit 512K load it the same way)')
    worst_dc = 10 + 1 + 1 + vcc[1] / pu * 1e6     # -MEMR: switch leakage, RP pad, SRAM, the 100k pull-up (uA)
    m('one standard TTL load per attachment (IIL 1.6 mA) - this card\'s worst line, DC (uA)', 1600, worst_dc, 'uA')
    # ---- read timing, 8088 at 4.77 MHz (memory read: no wait state) ----
    t = 209.5
    budget = 2 * t - 35 - 30 - 18          # MRDC in T2 (8288) .. data valid tDVCL before T3 ends; the LS245 18 ns
    m('8088 4.77 MHz memory-read budget - the firmware\'s answer, worst estimate (ns)', budget, 250 + 0.25, 'ns',
      note='estimate; bring-up M9 measures it')
    m('8088 4.77 MHz I/O-read budget (1 wait state) - answer (ns)', budget + t, 250 + 0.25, 'ns')
    # ---- the expansion RAM: levels, the PCjr's own (minimum-mode) timing, its supply ----
    m('LS VOH (-1 mA) - SRAM VIH 2.2 V, address and strobes', 2.7, 2.2, 'V')
    m('LS245 VOH (-3 mA) - SRAM VIH 2.2 V, data in a CPU write', 2.4, 2.2, 'V',
      note='the thinnest level on the card, as on any CMOS SRAM sidecar; a CMOS load draws microamps')
    m('SRAM VIL in switching 0.6 V - LS VOL 0.5 V', 0.6, 0.5, 'V')
    m('LS VOH (-1 mA) - 74HCT151 VIH 2.0 V', 2.7, 2.0, 'V')
    m('SRAM VOH (-1 mA) - LS245 VIH 2.0 V', 2.4, 2.0, 'V')
    m('LS245 VIL 0.8 V - SRAM VOL (2.1 mA)', 0.8, 0.4, 'V')
    m('SRAM IOL 2.1 mA - eight LS245 loads low (mA)', 2.1, loads * 1e3, 'mA')
    rd = 2 * t - 165 - 18 - 30 - 18        # -MEMR (RD* <= 165 ns into T2, the LS257 18 ns) .. data at the 8088
    m('PCjr read from -MEMR (minimum mode) - SRAM tDOE 22 ns (ns)', rd, 22, 'ns')
    m('PCjr address to read data (TCLAV 110 + LS373 25 ns) - 74HCT151 38 + SRAM tACE 45 ns (ns)',
      3 * t - 110 - 25 - 30 - 18, 38 + 45, 'ns')
    m('-MEMW width (WR* <= 110 ns into T2 .. T4, LS257 18 ns) - SRAM tPWE 35 ns (ns)', 2 * t - 110 - 18, 35, 'ns')
    m('write data (TCLDV 110 ns) before -MEMW rises - SRAM tSD 25 ns (ns)', 2 * t - 110 - 18, 25, 'ns')
    m('write data hold after -MEMW rises (0: the PCjr\'s LS245 may let go with it) - SRAM tHD 0 ns', 0, 0, 'ns')
    m('PCjr +5V min 4.75 V less 0.1 V of connector - SRAM VCC min 4.5 V', 4.75 - 0.1, 4.5, 'V',
      note='ahead of the card\'s fuse: its 0.7 ohm would take 0.36 V of a 0.52 A WiFi burst')

    # ---- the power mux ----
    r1, r2 = R('R_PR1H'), R('R_PR1L')
    v_hi = 1.08 * (r1 + r2) / r2
    v_lo = 0.92 * (r1 + r2) / r2
    m('USB VBUS min (4.75 V) - PR1 switch-over max', 4.75, v_hi, 'V', note='VIN1 (USB) wins whenever it is plugged in')
    m('PR1 switch-over min - 3.6 V (a sagging USB port still counts)', v_lo, 3.6, 'V')
    # ---- the status LED's data ----
    m('S3 VOH (0.8 x 3.0 V, worst) - 74AHCT1G125 VIH 2.0 V', 0.8 * 3.0, 2.0, 'V')
    m('74AHCT1G125 VIL 0.8 V - S3 VOL 0.1 x 3.6 V', 0.8, 0.36, 'V')
    m('74AHCT1G125 VOH (4.5 V, -8 mA) - SK6812SIDE VIH 2.6 V', 3.94, 2.6, 'V',
      note='the S3 alone (2.4 V worst) would miss the LED\'s 2.6 V')
    # ---- power ----
    vout = (0.588 * (1 + R('R_FBH') / R('R_FBL')), 0.612 * (1 + R('R_FBH') / R('R_FBL')))
    m('+3V3 (buck) min - ESP32-S3 VDD min 3.0', vout[0], 3.0, 'V')
    m('ESP32-S3 VDD max 3.6 - +3V3 max', 3.6, vout[1], 'V')
    i_s3 = 0.355 + 0.010 + 0.100                       # S3 TX peak, CP2102N, microSD write
    i_5v_buck = 3.3 * i_s3 / 0.85 / 4.75
    i_rp = 0.080 + 0.005 * 5                           # RP2354B at 300 MHz / 1.2 V core, the switches' ICC
    i_led = 0.036
    i_5v = i_5v_buck + i_rp + i_led
    m('USB fuse hold 1.1 A - peak draw at 5 V', 1.1, i_5v, 'A')
    m('TPS2116 2.5 A - peak draw', 2.5, i_5v, 'A')
    m('AP2112K 600 mA - RP rail', 0.6, i_rp, 'A')
    m('AP2112K dissipation (5.25 V in) under 0.25 W', 0.25, (5.25 - 3.3) * i_rp, 'W')
    m('TLV62569 2 A - S3 rail peak', 2.0, i_s3, 'A')
    avg = 3.3 * 0.12 / 0.85 / 5 + i_rp + 0.012
    m('a USB 2.0 port 0.5 A - average draw (A)', 0.5, avg, 'A', note='WiFi associated, idle; TX bursts ride on the bulk')
    i_ram = 0.020 + 160e-6 + 3 * 450e-6 + 5.25 / R('R_RAMEN')   # SRAM at fmax, the '151 (S0-S2 at TTL highs), its pull-up
    m('the PCjr\'s sidecar budget 0.4 A - average draw without USB, the RAM included (A)', 0.4, avg + i_ram, 'A',
      note='shared with every sidecar; USB-C takes the card (not its RAM) off it')
    m('the PCjr\'s sidecar budget 0.4 A - the RAM alone, USB-C plugged in (A)', 0.4, i_ram, 'A')
    m('PCjr fuse hold 0.5 A - average draw (A)', 0.5, avg, 'A', note='the RAM is ahead of the fuse')
    print('NOTE: WiFi TX bursts peak at ~%.2f A from +5V for a few ms; on the PCjr alone they ride on the 22 uF and the '
          'PCjr supply\'s own bulk -- with other sidecars fitted, plug in USB-C' % i_5v)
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
