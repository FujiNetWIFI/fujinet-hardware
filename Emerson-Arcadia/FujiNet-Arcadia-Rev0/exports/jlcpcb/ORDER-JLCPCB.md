> **DO NOT ORDER YET.** The edge and the outline are PROVISIONAL (`tools/edge_geom.py`,
> `VERIFIED = False`): which end pin 1 is at, the finger size and the shell have not been measured on
> a real Arcadia cartridge. A mirrored edge puts the console's +5 V on an address line. Enter the
> measurements (README, "Questions for fozztexx"), re-run `LAYOUT=1 tools/build_all.sh`, and set
> `VERIFIED = True` only then; `tools/audit/check_fab.py` fails until you do.

# Ordering at JLCPCB

Files in this folder, all from `tools/export.py`, checked by `tools/audit/check_fab.py` and
`tools/audit/check_gerbers.py`:

- `FujiNet-Arcadia-Rev0-gerbers.zip`: gerbers + Excellon drill. Its top silkscreen carries the order-number text
  `JLCJLCJLCJLC` in a clear spot: choose **"Specify a location"** for the order number.
- `BOM-JLCPCB.csv`: Comment, Designator, Footprint, LCSC Part #.
- `CPL-JLCPCB.csv`: positions and rotations corrected to each LCSC part's EasyEDA footprint
  (`tools/audit/jlc/`, measured pad by pad).

## Before ordering (VERIFY)

1. **The edge.** Every number in `tools/edge_geom.py` against a real Emerson Arcadia cartridge:
   which end pin 1 is at (pin 2, GND, directly behind it on the label face), 15 fingers per face at
   0.100" (2.54 mm), the 40.0 mm tab, the finger length and the shell. See the README.
2. **Stock** (`python3 tools/audit/sourcing.py` re-reads it; `docs/sourcing.md`, 2026-10-28). Two lines were
   short at JLCPCB on 2026-10-28:
   - the RP2354A (C41378174): JLCPCB 0, LCSC 158 -- buy them into your JLCPCB parts inventory first
     (Parts Manager, "Order parts", from LCSC), or swap to the RP2354B (C39843328) with a re-layout;
   - the RP2350 core inductor L1, AOTA-B201610S3R3-101-T (C42411119): JLCPCB 0, LCSC 0 -- consign it, or
     decide on TDK VLS201610HBX-3R3M-1 (C695624, same 2016 size; Raspberry Pi specifies the
     polarity-marked AOTA).
3. **The thickness.** 1.6 mm is ordered: a 0.100" double-sided card-edge slot takes 1.57-1.6 mm.

## Board options

| Option | Value |
|---|---|
| Layers | 4 (stack-up JLC04161H-7628: F.Cu, In1 GND, In2 +5V with +3V3 / +3V3_RP / DVDD islands, B.Cu) |
| Size | 56.00 x 80.00 mm (a 40.0 mm tab: the insertion edge) |
| Thickness | 1.6 mm |
| Surface finish | ENIG |
| Gold fingers | **Yes**, hard gold on the 30 fingers (15 on each face), **30 degree bevel** on the insertion edge |
| Minimum track / clearance | 0.15 mm / 0.12 mm (the RP2354A's 0.4 mm pitch); smallest via 0.25 mm drill / 0.50 mm pad |
| Via in pad | the 3 x 3 vias in the RP2354A's exposed pad and the CP2102N's: epoxy filled and capped if offered for 4 layers, else plain (tented from B.Cu) |
| Solder mask / silkscreen | any colour; white silk on green or black |
| Edge rails | the board is narrower than JLC's 70 mm single-board minimum: let JLC add rails on the left and right edges only. Never on the insertion edge or the top edge (the ESP32-S3 antenna, the USB-C) |

## Assembly

Top side only (B.Cu carries only the label-face fingers and copper). 103 parts per board. Not fitted
(DNP): none. The 10 test pads are bare copper.

1. Upload the zip; set the options above.
2. **PCB Assembly: Standard** (Economic PCBA stops at 0.5 mm pitch; the RP2354A is 0.4 mm, and gold
   fingers need Standard). Assemble **top side**; 2 or 5 of the 5 boards.
3. Upload `BOM-JLCPCB.csv` and `CPL-JLCPCB.csv`. Every line should match its LCSC part; the extended
   parts (the RP2354A, the ESP32-S3 module, the regulators, the mux, the CP2102N, the crystal, the
   inductors, the USB-C, the microSD) add JLC's per-part loading fee.
4. **Placement preview, before paying:**
   - U1 (RP2354A, QFN-60), U2 (ESP32-S3-WROOM-1: the antenna at the top edge), U8 (AP2112K,
     SOT-23-5), U6 (TPS2116, SOT-583), U7 (AP63203, TSOT-23-6), U4 (CP2102N, QFN-28),
     U3 (USBLC6, SOT-23-6), U5 (UMH3N), D2 (BAT54C), J3 (USB-C), J2 (microSD: the
     card slot at the left edge), Y1 (crystal): pin 1 / orientation against the silkscreen.
   - D1 (red LED), D3 (WS2812B-2020): polarity / pin 1.
   - The regulator corner beside the RP2354A: L1 (AOTA 2016), C9, C11, C12, C13, R26, R33, R34 (0402, Raspberry Pi's
     minimal-design land pattern).
5. DFM: JLCPCB's DFM viewer flags the bevel and the gold fingers. The fingers start 0.50 mm from
   the edge and run to 8.00 mm, 1.80 mm wide, on both faces, on purpose; no part sits
   closer than 20.5 mm to that edge.
