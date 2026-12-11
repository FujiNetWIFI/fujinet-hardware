# FujiNet-PCjr Rev0: design review (2026-12-08)

kicad-happy 2.2.1 on the schematic and the routed board (`tools/audit/run_sch_audit.sh`, `run_pcb_audit.sh`;
output in `analysis/`, not committed), plus this board's own gates (README "Gates"). Every finding group is triaged
below. Nothing is open.

## What was checked beyond kicad-happy

- **The I/O channel** against three pinout sources, the firmware's GPIO map against the netlist, every PCjr bus
  cycle through the bus switches (with three broken netlists to prove the gate fails), electrical margins, the
  layout's claims on the copper, the printed case against every part's box, the gerbers and both fab packages
  (README "Gates").
- **SPICE** (kicad-happy `spice`, ngspice): 16 / 16 subcircuits pass (the dividers, the buck's feedback, the S3's EN
  RC, the crystal, the rails' decoupling, the expansion RAM's).

## Schematic stage

| Rule | Finding | Triage |
|---|---|---|
| VM-001 | LED_STRIP: a 5.0 V / 3.3 V domain crossing | Intended: the 74AHCT1G125's TTL input takes the S3's 3.3 V, its 5 V output drives the SK6812 (`margins.py`). |
| PU-001 | CP2102N CHREN without a pull-up | Battery-charger detection, unused: open, as on the ISA card and the sibling carts. |
| RS-001 | VBUS_SNS has no declared source | The VBUS divider's midpoint into the CP2102N's VBUS sense pin. |
| LB-001 | Hierarchical label + sheet pin of one net on two sheets | KiCad joins them by design. |
| EP-AUD, CG-AUD, IO-001, IO-002 | The I/O channel: no ESD parts, 10 grounds among 60 pins, no EMC filter | The channel is a backplane, as IBM defined it; every used line meets an SN74CB3T3245 (Ioff, clamped outputs). |
| VD-004 | R19 (47k) package over-designed | 0603 is the board's standard passive. |
| PS-001 | TLV62569 PG unknown | The DBV package has no PG pin; the S3's EN RC holds it in reset through the ramp. |
| DO-DET, DC-DET, LS-DET, SJ-DET, PD-DET, VD-DET, PR-DET, AL-DET, RC-DET, XL-DET, LA-AUD, CERT-001, WL-001, LC-007 | Detections | Information only. ESP32-S3-WROOM-1: Espressif's modular certification covers its PCB antenna; the case keeps plastic over it (`case/case-spec.md`). |

## PCB stage

| Rule | Finding | Triage |
|---|---|---|
| KO-001 | Fiducials and holes inside keep-out zones | Deliberate: each sits in its own clear circle; KiCad DRC checks those areas and passes. |
| PM-002 | D3 (SK6812SIDE) 0.7 mm and J3 (USB-C) 0.95 mm past the edge | Deliberate: the lens and the receptacle's face meet the case's wall openings (`tools/case.sh` checks). |
| DC-002 | No decoupling near U11 | U11 is the UMH3N (auto-program): two pre-biased transistors, no supply pin. |
| TS-001, TP-001 | AP2112K (U14) estimated Tj 141 C | The estimate assumes 168 mA. Its load is the RP2354B (~60 mA), the five switches and pull-ups: ~70 mA, so (5.25 - 3.3) V x 70 mA = 137 mW, +25 C at the datasheet's 184 C/W. |
| GP-001 (4 major, 25 partial) | PCjr-side lines over plane gaps: JR_IOR_N 43 % over 10.3 mm, JR_A0 67 %, JR_A2 69 %, JR_A11 77 % | The lines between the connector and the switches cross the connector's 60 plated holes (antipads in In1 / In2) and the In2 island edges. The PCjr drives them with 74LS parts at 4.77 MHz (edges of several ns); same class as the ISA card's. |
| RP-001 | Layer changes without a GND via beside them | 352 GND stitching vias cover the board; the via-adjacency rule is for fast edges. |
| CC-002 | 0.15 mm signal tracks (20 nets) | The hand-routed escapes round the RP2354B (0.4 mm pitch), the router's necks and the last RAM taps: logic currents; JLCPCB's 4-layer minimum is 0.09 mm. |
| CK-001, CK-003 | SD_SCK on an outer layer, near the microSD | It ends at the microSD by design. |
| XT-001 | SD_CS / SD_SCK 6 mm side by side at under 0.5 mm on B.Cu; RP_D6 / RP_D7, the RAM taps (JR_A14 / JR_A9, JR_MEMR_N / JR_MEMW_N, ...) and others close | SD_CS is static during a transfer; 6 mm of coupling at SPI rates is a few percent at most. The data lines run together as a bus; the RAM taps share lanes under the connector, driven by the PCjr's 74LS parts (several-ns edges, a 4.77 MHz bus). |
| PS-002 | +3V3_RP in 10 islands, +3V3 in 2 | The island under the RP is crossed by the bus's vias; every piece connects (DRC: 0 unconnected) and the RP's own ring and corner vias carry its supply. |
| SW-001, SW-003, EE-001, EE-002, TS-005 | The buck's harmonics, hot loop, cavity resonance | The TLV62569 at 1.5 MHz with its input caps close (`layout_checks.py` 9); Tj 68 C. FCC class B pre-scan on the first board. |
| ES-002 | One GND via near the USBLC6 (U9) | Its GND pad has its plane via and the F.Cu pour. |
| TS-DET, TV-001, CC-DET, TH-DET | Zone stitching, thermal vias, power-net widths, junction estimates | Detections; TH-DET's U14 estimate is TS-001 above. |
| CP-002, OR-001, GR-004, TE-001, DFM-001 | No copper under the holes, passive orientation, paste ratio, 3 % test-point coverage, 140 x 70 mm over 100 x 100 | Information: the holes keep copper off by design; paste is per pad; the test pads sit on the bring-up nets; JLCPCB prices the board in its next size band. |

## Decisions recorded in the design

- **The switch channels follow the RP's pins** (2026-12-07): A0-A19, D0-D7, the strobes, -CARD SLCTD, ALE, RESET,
  READY, IRQ west to east, the order the lines leave the RP2354B round its south-east corner. The first assignment
  (by function: D on one switch, the strobes with A16-A19) forced about 30 crossings at the RP and never routed.
  The D lines cross the A lines on the PCjr side instead, on B.Cu. `bus_logic.py` and `check_nets.py` pass on it.
- **No SWD pads** (2026-12-08, the user's choice): SWDIO and SWCLK sit at 0.4 mm pitch between the strobes and the
  crystal with room for one via, which RUN takes. The S3 flashes the RP (README "The RP's SWD"); the ISA card keeps
  its SWD pads.
- **Hand-routed escapes** (README "Layout"): the RP's north side, RUN, and A0-A9 at U_SWL, locked; the router
  joined the rest.
- **The CP2102N's USB pair skew** (38 mm, 0.26 ns): its D+ goes round the microSD lines; full speed tolerates it
  (`layout_checks.py` 6 states the limit for this pair).
- **DVDD 32's capacitor sits by TP_DVDD**, as on the ISA card (`layout_checks.py` 2).
- **The expansion RAM's taps** (2026-12-08): the SRAM's pins in the order the taps arrive, the side LED 11 mm south
  out of their way, D7 joined at its switch pad (112 mm from the connector, the longest; `layout_checks.py` 7 caps
  the path at 115 mm, the 45 pF copper budget binds). README "Layout".
