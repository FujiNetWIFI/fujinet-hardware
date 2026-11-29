# FujiNet-C1P Rev0: design review

Reviewed 2026-11-29 against the routed board (729 vias, 1691 tracks), with:
- this project's own gates (`tools/build_all.sh`);
- kicad-happy 2.2.1 (`tools/audit/run_sch_audit.sh`, `run_pcb_audit.sh`);
- KiCad's ERC and DRC through kicad-cli.

## 1. What the board has to get right, and how it is checked

| Claim | Check | Result |
|---|---|---|
| J1 / J2 carry the Challenger 1P's J1 as OSI numbers it; J2 repeats J1 pin for pin | `tools/audit/j1_pinout.py`: `design.J1_PINS` and the netlist on all 80 pads against the table read off the SAMS 600 / 610 schematics; the socket footprint against its EasyEDA original | 0 failures |
| Every line reaches the RP through exactly its buffer, on the firmware's GPIO | `tools/check_nets.py` against `c1p_card.h`, `fujiosic1p_rp2354b.h`, `fujiversal-osic1p.h` in the dev tree (sha256 printed) | 491 checks, 0 failed, 2 NOTEs |
| Every bus input defined with J1 unplugged | `check_nets.py`: a 100k pull-up to +3V3_RP on each of the 26 inputs; none on IRQ* / NMI* / DD (open-drain outputs) | ok |
| The card drives BD0-7 and DD only in Phi2 of its own reads | `check_nets.py`: /OE = DD's input = 74LVC1G10(DRIVE, the BUFFERED R/W, the BUFFERED Phi2); DIR = DRIVE with 4.7k down | ok |
| DD can be pulled low against the 600 board's divider | `margins.py`: 220R to +5V, 390R to GND = 19 mA at 0.5 V; the 3G07 is rated 24 mA at 0.55 V | +4.8 mA |
| The 8T28 turn-round overlap is survivable | `margins.py`: about 20 ns, at most 41 mA through the 75R, the '245's absolute maximum is 50 mA | +8.8 mA, bench-check |
| Read timing | `margins.py`, the model of `host_test/test_timing.c` (which passes): 917 ns budget vs 630 ns data at a stock 0.98 MHz 6502; 458 ns vs 376 ns typical at 1.97 MHz | +287 / +82 ns |
| Levels, loads, power | `margins.py` | 30 margins, 0 negative |
| Layout claims on the copper | `tools/audit/layout_checks.py` | 86 checks, 0 failures; includes the 29 signal lines J1 to J2 on copper |

Margin highlights:
- **Phi2 / R/W high level:** a 6502's VOH 2.4 V against the 2G17's VT+ max 2.22 V at 3.6 V: +0.18 V. The tightest input.
- **DD:** the 600 board holds it at 3.19 V through 141R, so the open drain sinks 19 mA, close to the 74LVC3G07's 24 mA rating.
- **Contention:** an 8T28 high output (3.6 V typ.) against the card's low through 75R, about 41 mA for 20 ns. An 8T28 sources
  less than the model's worst case.
- **Back-feed:** with the C1P on and the card unpowered, the 26 pull-ups carry about 1 mA into +3V3_RP.

## 2. kicad-happy findings (schematic run 61 findings; PCB run 206 findings in 50 rule groups, 2026-11-29)

**High**
- **TS-001: the AP2112K (U13) at Tj 142 C.** The analyzer assumes 275 mA out of it. Its loads are the RP2354B (~60 mA at
  200 MHz) and the six bus buffers (~10 mA): (5.25 - 3.3) V x 70 mA = 0.14 W, +26 C at 184 C/W. Not a defect.
- **GP-001 (3): RST_BTN (60 % over 11.8 mm), RP_A4 and RP_A6 (75-79 % over 31 mm).** RST_BTN is a button net. The address
  lines are the card's RP-side runs on a 1 MHz bus with 2-6 ns edges, past the socket holes' antipads. Accepted.
- **RP-001: USB_DM / USB_DP layer changes without a GND via within 1 mm.** 12 Mb/s full speed (edges 4-20 ns), as on the sibling carts.
- **PM-002: J4 (microSD) at the board edge.** By design (its slot is in the south edge).
- **KO-001 (7): FID1-3 and the holes "inside" their keep-outs.** Bounding boxes of their own clear circles; KiCad DRC passes.
- **DC-002: no decoupling near U11.** The UMH3N is a pre-biased transistor pair with no supply pin.

**Warnings**
- **RP-001 (19), GP-001 (29), CC-002 (15):** bus lines change layer past GND vias, partial plane gaps, 0.15 mm necks where
  the 0.65 / 0.4 mm pins need them. Logic edges of 2-6 ns at 1 MHz; JLCPCB's minimum is 0.09 mm.
- **CK-001 / CK-003:** SD_SCK on an outer layer near the microSD: its own clock on the way to its socket.
- **PS-002, PU-001, RS-001, SW-001, TE-001, GR-004:** as on FujiNet-TRS80M1 Rev0 (the +3V3_RP split is an island plus the RP's
  rings, CP2102N CHREN left open, VBUS_SNS is a divider node, buck harmonics, the logic-analyser header stands for test pads).

**Info:** IO-001 (no EMC filtering near J2: J2 is the C1P's own bus on a ribbon, like J1), EP-AUD (no ESD parts on J1 / J2; the
600 board has none either, the LVC inputs are 2 kV HBM with Ioff), DFM-001 (126 x 76 mm is over the 100 x 100 pricing tier).

## 3. Layout notes

- J2 sits half a pitch (1.27 mm) lower than J1. With both at the same height every J1-to-J2 line would meet the other row's
  pad at its own height; the offset lets the lines pass between pads. The first routing at equal heights left 27 nets open
  after Freerouting; at 1.27 mm, 19, and the finisher closed the last 3 (`tools/route_board.sh`).
- Freerouting's pass count changes nothing here (20 and 40 gave the same board); the placement does.
