# FujiNet-ISA Rev0: design review (2026-12-06)

kicad-happy 2.2.1 on the schematic and the routed board (`tools/audit/run_sch_audit.sh`, `run_pcb_audit.sh`;
output in `analysis/`, not committed), plus this board's own gates (README "Gates"). Every finding group is triaged
below. Nothing is open.

## What was checked beyond kicad-happy

- **The card edge** against four pinout sources, the firmware's GPIO map against the netlist, every ISA bus cycle
  through the bus switches (with three broken netlists to prove the gate fails), electrical margins, the layout's
  claims on the copper, the bracket against the board's STEP, the gerbers and both fab packages (README "Gates").
- **SPICE** (kicad-happy `spice`, ngspice): 15 / 15 subcircuits pass: three dividers (the TPS2116's PR1, 33k / 10k:
  VIN1 valid above 4.3 V; the buck's feedback; VBUS_SNS), the buck's feedback loop, the S3's EN RC, the crystal, and
  the rails' decoupling and inrush.

## Schematic stage

| Rule | Finding | Triage |
|---|---|---|
| VM-001 | LED_STRIP: a 5.0 V / 3.3 V domain crossing | Intended: the 74AHCT1G125 is the level shifter. Its TTL input (VIH 2.0 V) takes the S3's 3.3 V; its 5 V output meets the SK6812's 0.7 VDD input threshold (`margins.py`). |
| PU-001 | CP2102N CHREN / CHR0 / CHR1 without pull-ups | Battery-charger detection outputs, unused (no battery): open, as on every sibling cart. |
| RS-001 | VBUS_SNS has no declared source | It is the VBUS divider's midpoint (22k / 47k) into the CP2102N's VBUS sense pin, as on the sibling carts. |
| LB-001 | Hierarchical label + sheet pin of one net on two sheets | KiCad joins them by design (the root block diagram's wiring). |
| EP-AUD, CG-AUD, IO-001, IO-002 | The ISA edge: no ESD parts, 3 grounds among 62 fingers, no EMC filter | The edge is a backplane, as IBM defined it; every line meets an SN74CB3T3245 (Ioff, clamped outputs). The card's In1 plane is solid GND under every line. |
| VD-004 | R18 (47k) package over-designed | 0603 is the board's standard passive. |
| PS-001 | TLV62569 PG unknown | The DBV package has no PG pin; the S3's EN RC holds it in reset through the ramp. |
| DO-DET, DC-DET, LS-DET, SJ-DET, PD-DET, VD-DET, PR-DET, AL-DET, RC-DET, XL-DET, LA-AUD, CERT-001, WL-001, LC-007 | Detections | Information only (decoupling per rail, the five switches, the six open hook jumpers, the fuses, the dividers, the regulators, the LED chain, the crystal). WROOM-1U: Espressif's modular certification covers it with an approved antenna (a 2-3 dBi RP-SMA dipole). |

## PCB stage

| Rule | Finding | Triage |
|---|---|---|
| KO-001 | Fiducials, bracket holes and the edge inside keep-out zones | Deliberate: each fiducial and hole sits in its own clear circle, the fingers in the tab's keep-out. KiCad DRC checks those areas and passes; the analyzer tests their bounding boxes. |
| PM-002 | D3 (SK6812SIDE) 0.7 mm, J4 (USB-C) 0.95 mm past the rear edge, J3 (microSD) at it, J1 (the fingers) at the tab's edge | Deliberate: the lens, the USB-C's face and the microSD's slot meet the bracket's openings (`bracket_fit.py`); the fingers are the edge. |
| DC-002 | No decoupling near U11 | U11 is the UMH3N (auto-program): two pre-biased transistors, no supply pin. |
| TS-001, TP-001 | AP2112K (U14) estimated Tj 141 C | The estimate assumes 168 mA. Its real load is the RP2354B (~60 mA), the five switches (~0.1 mA) and pull-ups: ~70 mA, so (5.25 - 3.3) V x 70 mA = 137 mW, +25 C at the datasheet's 184 C/W. The S3, CP2102N and microSD run from the buck. |
| GP-001 | Signals over In2 plane splits | In2 carries +3V3 with +3V3_RP and +5V islands; B.Cu tracks that cross an island edge keep In1 (solid GND) one layer further. Bus edges are a few ns at 4.77 MHz; the USB pairs are full speed. Same class as the sibling carts. |
| RP-001 | Layer changes without a GND via beside them | 377 GND stitching vias cover the board on a 4 mm grid; the via-adjacency rule is for fast edges. Accepted as on the sibling carts. |
| PS-002 | +3V3_RP island split into 10 pieces | The island under the RP is crossed by the bus's vias; every piece connects (DRC: 0 unconnected) and the RP's own ring and four corner vias carry its supply. |
| CK-001, CK-002, CK-003 | RP_CLK on an outer layer, long; SD_SCK near the microSD | The ISA CLK is 4.77 MHz (14.3 MHz at most on a turbo XT), read only to tell PC from PCjr. SD_SCK ends at the microSD by design. |
| CC-002 | 0.15 mm necks (RP_D0 and others) | Only where the RP2354B's 0.4 mm pitch and the regulator corner need them; logic currents. JLCPCB's minimum is 0.09 mm. |
| XT-001 | USB_DP / USB_DM close; RP_IRQ / RP_RDY close | A differential pair is meant to be close. The hook lines are idle (their jumpers ship open, no firmware drives them). |
| SW-001, SW-003, EE-001, EE-002, TS-005 | The buck's harmonics, hot loop, cavity resonance | The TLV62569 at 1.5 MHz with its input caps within 5 mm (`layout_checks.py` 9); Tj 68 C. FCC class B pre-scan on the first board. |
| BE-002, CP-002 | Incomplete edge pour; no opposite-layer copper under H1, H2, J1, J2, JP5, JP6, TPs | The holes, the fingers and the tab keep copper off by design; the jumpers and test pads need none. |
| ES-002 | One GND via near the USBLC6 | The USBLC6's GND pad has its plane via and the F.Cu pour. |
| GR-002, GR-004, OR-001, SK-001, TE-001, DFM-001 | Gerber alignment (the tab), paste ratio, passive orientation, silk over a pad, 4 % test-point coverage, 102.87 x 96.74 mm over 100 x 100 | Information: the tab makes the outline taller than the body; paste is per pad; test pads sit on the bring-up nets; JLCPCB prices the card in its next size band. |

## Decisions recorded in the design

- **The antenna jack is soldered to the card** (2026-12-07, the user's choice): an HJ-SMA858 right-angle RP-SMA at the
  rear edge, its shank through the bracket and its thread outside, fed by a 5 mm, 0.35 mm microstrip on F.Cu over
  the solid In1 ground (50 ohm on 0.21 mm of 7628, er 4.4) from a U.FL socket; a 50 mm U.FL jumper joins the
  WROOM-1U's own U.FL (the module has no RF pin). The F.Cu pour is kept 0.6 mm off the feed by a rule area; no via
  on it (`layout_checks.py` 8, `bracket_fit.py` 5).

- **No level translator but FET switches:** the firmware drives D0-D7 and its select line directly with PIO; a
  CB3T switch is transparent both ways, needs no DIR / OE timing, and keeps the RP's pins off 5 V while the RP's rail
  is down (README "The bus side").
- **The hooks ship open:** IOCHRDY and the IRQ lines reach the RP only through solder jumpers and an idle switch
  channel; `bus_logic.py` proves an open jumper keeps the line off the bus.
- **DVDD 32's capacitor sits by TP_DVDD:** the east side's lanes north of the crystal leave pin 32 no way out once
  the north band is clear for GP33-47; the capacitor joins the regulator corner's DVDD node, 3 mm of copper from the
  DVDD test pad (`layout_checks.py` 2). DVDD 51 keeps its 0402 in line, 0.3 mm from the pin.
