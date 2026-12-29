# Ordering at JLCPCB

Files in this folder, all from `tools/export.py`, checked by `tools/audit/check_fab.py` and
`tools/audit/check_gerbers.py`:

- `FujiNet-C1P-Rev1-gerbers.zip`: gerbers + Excellon drill. No order-number text: JLCPCB stopped printing order
  numbers in May 2026, so leave **Mark on PCB** at its default, **Remove Mark**.
- `BOM-JLCPCB.csv`: Comment, Designator, Footprint, LCSC Part #.
- `CPL-JLCPCB.csv`: positions and rotations corrected to each LCSC part's EasyEDA footprint
  (`tools/audit/jlc/`, measured pad by pad).

## Before ordering (VERIFY)

1. **J1 / J2.** `tools/audit/j1_pinout.py` passes: every pin against the Challenger 1P's J1 as the SAMS
   600 / 610 schematics show it. `tools/audit/mate_600.py` passes: J1 lies on the 600's own J1, pin for pin.
2. **Stock** (`python3 tools/audit/sourcing.py` re-reads it; `docs/sourcing.md`, 2026-12-28). The RP2350
   core inductor L1, AOTA-B201610S3R3-101-T (C42411119), swings between in stock and none; its
   alternate is TDK VLS201610HBX-3R3M-1 (C695624; Raspberry Pi specifies the polarity-marked AOTA).
   J1 is two HCTL PZ254-1-20-Z-C strips (C5156447) a board. Only a ROUND machine-pin strip will do
   there: square 0.64 mm pins strain the 600's DIP socket. The DIP socket J2 is BOOMELE IC-40P (C2332).
3. **No case.** The board has three M3 holes and two 3.8 mm holes over the 600's own.

## Board options

| Option | Value |
|---|---|
| Layers | 4 (stack-up JLC04161H-7628: F.Cu, In1 GND, In2 +5V with +3V3 / +3V3_RP islands, B.Cu) |
| Size | 126.00 x 89.00 mm, rounded corners, three 3.2 mm (M3) and two 3.8 mm (6-32) NPTH |
| Thickness | 1.6 mm |
| Surface finish | ENIG (the RP2354B's 0.4 mm-pitch QFN wants a flat finish) |
| Gold fingers | no |
| Minimum track / clearance | 0.15 mm / 0.12 mm (the RP2354B's 0.4 mm pitch); smallest via 0.25 mm drill / 0.50 mm pad (Raspberry Pi's regulator corner) |
| Via in pad | the 3 x 3 vias in the RP2354B's and the CP2102N's exposed pads: plain, tented from B.Cu (no filling needed) |
| Solder mask / silkscreen | any colour; white silk on green or black |
| Edge rails | none needed (126 x 89 mm); if the fab adds them, any edge is clear |

## Assembly

**Both sides**: 109 parts per board, all on top but J1A and J1B, the pin strips on the bottom.
Three are through-hole: those two and the DIP socket J2. Not fitted
(DNP): none (J3, the logic-analyser header: solder a 2x10 pin header there only to
probe). The 11 test pads are bare copper.

1. Upload the zip; set the options above.
2. **PCB Assembly: Standard** (Economic PCBA stops at 0.5 mm pitch; the RP2354B is 0.4 mm), **both sides**,
   **through-hole parts included** (J1A, J1B, J2: hand / selective soldering, a small extra fee). 2 or 5 of the 5 boards.
3. Upload `BOM-JLCPCB.csv` and `CPL-JLCPCB.csv`. Every line should match its LCSC part; the extended
   parts add JLC's per-part loading fee.
4. **Placement preview, before paying:**
   - U1 (RP2354B, QFN-80), U2, U3, U4 (74LVC245A, TSSOP-20), U6 (74LVC2G17, SOT-23-6),
     U7 (74LVC3G07, SSOP-8 / DCT), U5 (74LVC1G10, SOT-23-6), U14 (74LVC1G11, SOT-23-6, east of
     U5), U8 (ESP32-S3-WROOM-1: the antenna at the
     east edge), U13 (AP2112K, SOT-23-5), U12 (TLV62569, SOT-23-5), U10 (CP2102N, QFN-28),
     U9 (USBLC6, SOT-23-6), U11 (UMH3N), D2 (BAT54C), J5 (USB-C, south edge), J4
     (microSD: the card slot in the south edge), SW1 (DIP switch: ON toward the RP), Y1 (crystal): pin 1 /
     orientation against the silkscreen. U7 and U14 are the two medium-confidence rotations
     (`tools/audit/jlc/jlc_rotations.json`): look at them first.
   - J2, the DIP-40 socket (through-hole, top): the notch at the north end, pin 1 (the square
     pad) at the north end of the west row.
   - J1A and J1B, the two pin strips (through-hole, BOTTOM): each on its own row of 20 holes, along the
     west edge. The strips have no pin 1; only the row matters. JLCPCB publishes no footprint for this part, so
     the rotation is by hand: look at them first.
   - D1 (red LED), D3 (WS2812B-2020): polarity / pin 1.
   - The regulator corner beside the RP2354B: L1 (AOTA 2016), C17, C20, C24, C25, R5, R12, R13 (0402, Raspberry Pi's
     minimal-design land pattern).
5. DFM: nothing past the board edge.
