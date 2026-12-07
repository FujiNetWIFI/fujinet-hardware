# Ordering at JLCPCB

Files in this folder, all from `tools/export.py`, checked by `tools/audit/check_fab.py` and
`tools/audit/check_gerbers.py`:

- `FujiNet-ISA-Rev0-gerbers.zip`: gerbers + Excellon drill. No order-number text: JLCPCB stopped printing order
  numbers in May 2026, so leave **Mark on PCB** at its default, **Remove Mark**.
- `BOM-JLCPCB.csv`: Comment, Designator, Footprint, LCSC Part #.
- `CPL-JLCPCB.csv`: positions and rotations corrected to each LCSC part's EasyEDA footprint
  (`tools/audit/jlc/`, measured pad by pad).

## Before ordering (VERIFY)

1. **The card edge.** `tools/audit/edge_pinout.py` passes: every finger against the 8-bit ISA pinout from the IBM
   Technical Reference, KiCad's Bus_ISA_8bit, the bring-up's Universal-proto-v1 and PicoGUS 2.0, the A row on the
   component side, finger 1 at the bracket end.
2. **Stock** (`python3 tools/audit/sourcing.py` re-reads it; `docs/sourcing.md`, 2026-12-06). The RP2350
   core inductor L1, AOTA-B201610S3R3-101-T (C42411119), swings between in stock and none; its
   alternate is TDK VLS201610HBX-3R3M-1 (C695624).  The bus switches U2, U3, U4, U5, U6, SN74CB3T3245PWR (C15298), are an
   extended part with a few thousand in stock: five per card.
3. **The hooks** JP1, JP2, JP3, JP4, JP5, JP6 are solder jumpers that ship OPEN: leave them open (the firmware drives neither).

## Board options

| Option | Value |
|---|---|
| Layers | 4 (stack-up JLC04161H-7628: F.Cu, In1 GND, In2 +3V3 with +3V3_RP / +5V islands, B.Cu) |
| Size | 102.87 x 96.74 mm (the card with its finger tab), two 3.2 mm NPTH (the bracket's screws) |
| Thickness | 1.6 mm (the ISA slot's) |
| Surface finish | ENIG (the RP2354B's 0.4 mm-pitch QFN wants a flat finish) |
| Gold fingers | **Yes**: hard gold, **45 degree bevel** on the finger tab's insertion edge only (the 81.28 mm bottom edge of the tab, 7.78 mm deep) |
| Minimum track / clearance | 0.15 mm / 0.12 mm (the RP2354B's 0.4 mm pitch); smallest via 0.25 mm drill / 0.50 mm pad (Raspberry Pi's regulator corner) |
| Via in pad | the 3 x 3 vias in the RP2354B's and the CP2102N's exposed pads: plain, tented from B.Cu (no filling needed) |
| Solder mask / silkscreen | any colour; white silk on green or black |
| Edge rails | if the fab adds them: on the top edge only, never on the tab or the bracket (rear) edge |

## Not on the board: buy these with it

| Part | What | Notes |
|---|---|---|
| Bracket | the card's slot bracket, `bracket/` (sheet-metal STEP + DXF flat pattern, or the printable STL) | JLCCNC / PCBWay sheet metal, 0.8 mm steel; the board's two NPTH holes take its screws (M3 or #4-40) |
| Antenna jumper | U.FL (IPEX MHF1) to U.FL, 1.13 mm cable, 50 mm | from the module's U.FL to J_UFL beside the RP-SMA jack |
| Antenna | 2.4 GHz, RP-SMA male, 2-5 dBi | screws onto the jack's barrel outside the bracket |
| Screws | 2 x M3 x 6 (or #4-40 x 1/4) + nuts | bracket to card |

## Assembly

Top side only. 102 parts per board, all SMD but J6, the right-angle RP-SMA jack (through-hole: JLCPCB fits it
by hand under THT assembly; or solder it yourself). Not fitted (DNP): none (J2, the logic-analyser header:
solder a 2x10 pin header there only to probe). The 13 test pads and the six solder jumpers are bare copper.

1. Upload the zip; set the options above (**Gold fingers: Yes, 45 degree bevel**).
2. **PCB Assembly: Standard** (Economic PCBA refuses gold fingers and stops at 0.5 mm pitch; the RP2354B is
   0.4 mm), top side. 2 or 5 of the 5 boards.
3. Upload `BOM-JLCPCB.csv` and `CPL-JLCPCB.csv`. Every line should match its LCSC part; the extended
   parts add JLC's per-part loading fee.
4. **Placement preview, before paying:**
   - U1 (RP2354B, QFN-80), U2, U3, U4, U5, U6 (SN74CB3T3245, TSSOP-20, pin 1 to the lower left: the A side faces the
     fingers), U7 (ESP32-S3-WROOM-1U: the U.FL at its top right), U12 (TPS2116, SOT-583), U14
     (AP2112K, SOT-23-5), U13 (TLV62569, SOT-23-5), U8 (74AHCT1G125, SOT-23-5), U10 (CP2102N,
     QFN-28), U9 (USBLC6, SOT-23-6), U11 (UMH3N), D2 (BAT54C), J4 (USB-C, its mouth at the
     bracket edge), J3 (microSD: the card slot at the bracket edge), SW1 (5-way DIP switch: its ON mark
     east, toward pins 6-10), Y1 (crystal): pin 1 / orientation against the silkscreen.
   - D1 (red LED), D3 (SK6812SIDE-A: the lens flush with the bracket edge): polarity / pin 1.
   - J5 (U.FL: its centre pad toward the jack), J6 (RP-SMA: the barrel over the bracket edge).
   - The regulator corner beside the RP2354B: L1 (AOTA 2016), C16, C19, C23, C24, R3, R10, R11 (0402, Raspberry Pi's
     minimal-design land pattern).
5. DFM: JLCPCB's DFM viewer flags the bevel and the gold fingers. Nothing but the fingers on the tab; the USB-C
   shell, the side LED's lens and the RP-SMA's barrel reach past the bracket edge on purpose.
