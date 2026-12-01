# FujiNet-Arcadia Rev0: design review (2026-10-28)

**Run:** `tools/audit/run_pcb_audit.sh` (kicad-happy 2.2.1: schematic, PCB, cross-check, EMC, thermal, SPICE and gerbers) and `tools/audit/sourcing.py`.
**Output:** `analysis/` (gitignored) and `docs/sourcing.md`.
**Board status:** routed, but the edge is PROVISIONAL (`tools/edge_geom.py`). The pipeline's own gates are listed in the README.

## High-severity findings

| Rule | Count | Verdict |
|---|---|---|
| RT-001 "Unrouted net unconnected-(J1-NC-Pad19 / 21 / 23 / 29)" | 4 | **False positive.** Each finger is two pads, the gold land and its masked neck, overlapping by 0.3 mm (`make_edge_fp.py`). On the four NC fingers the analyzer sees a 2-pad net with no track. The copper is continuous, and KiCad DRC reports 0 unconnected. |
| RP-001 "Missing stitching via at layer transition: /USB_DM" | 2 | **Real, minor.** The RP <-> S3 USB pair (full speed, 12 Mbit/s) changes layer once without a GND return via beside it. Its skew is 1.6 mm / 11 ps (`layout_checks` 6). The sister carts carry the same item (SMS, 7800: no room beside the S3 pad row). |
| DC-002 "No decoupling cap found near U5" | 1 | **False positive.** U5 is the UMH3N auto-program transistor pair, with no supply pin. (kicad-happy 2.2.1 applies `.kicad-happy.json` suppressions in its EMC and thermal analyzers only.) |
| GP-001 "Signal has significant reference plane gap" | 1 (+11 warnings) | **Accepted.** In2 is split into +5V / +3V3 / +3V3_RP / DVDD / CONS_5V islands, and B.Cu bus tracks cross island edges. The bus runs at 0.9 MHz (a 3.35 us 2650 cycle), and In1 under F.Cu is solid GND. |

## Warnings worth a line

| Rule | Verdict |
|---|---|
| RP-001 x19 (bus layer changes without a GND via) | 0.9 MHz bus; `stitch_gnd` put 100+ GND vias on the board. Accepted. |
| CK-001 / CK-003 SD_SCK on an outer layer near J2 | SPI to the microSD, a few MHz, short. Accepted (as on the sister carts). |
| PM-002 FID2 0.55 mm from the edge | That is the fiducial's 2 mm mask circle at x 126.2 on a 128 mm edge. JLC adds rails on the left / right edges anyway. Move it inward on the re-layout after the cart is measured. |
| TS-003 AP2112K Tj 95 C | The analyzer assumes 168 mA. The real load is the RP2354A (~45 mA), the LED and pull-ups: (5.0 - 3.3) V x 50 mA = 85 mW, so Tj is about 41 C (`margins.py`). |
| PU-001 CP2102N CHREN | Charger-detect output, unused, left open (as on the ESP32-S3-DevKitC-1). |
| SW-001 / SW-003 U7 buck harmonics and hot loop | AP63203 at 1.1 MHz. Its input caps sit 2.3 / 3.6 mm from VIN (`layout_checks` 9). The pre-compliance item is the same as on the sister carts. |

## Sourcing (2026-10-28, `docs/sourcing.md`)

41 lines, about USD 13.59 of parts per board. Two lines are short at JLCPCB for 5 boards:
- **U1 RP2354A (C41378174):** JLCPCB 0, LCSC 158.
  - Buy them into the JLCPCB parts inventory (Parts Manager, "Order parts").
  - Or use the RP2354B (C39843328, JLCPCB 62), which needs a re-layout (QFN-80).
- **L1 AOTA-B201610S3R3-101-T (C42411119), the RP2350 core inductor:** JLCPCB 0, LCSC 0.
  - The alternate is TDK VLS201610HBX-3R3M-1 (C695624, JLCPCB 377), same 2016 size.
  - Raspberry Pi's minimal design uses the AOTA, polarity-marked, and the RP2350 datasheet asks for its orientation. Whether to substitute is the user's call.
  - Otherwise consign the AOTA (DigiKey / Mouser).

Not an order blocker yet: the edge must be measured first.
