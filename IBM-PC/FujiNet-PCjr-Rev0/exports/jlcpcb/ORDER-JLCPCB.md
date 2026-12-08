# Ordering at JLCPCB

Files in this folder, all from `tools/export.py`, checked by `tools/audit/check_fab.py` and
`tools/audit/check_gerbers.py`:

- `FujiNet-PCjr-Rev0-gerbers.zip`: gerbers + Excellon drill. No order-number text: JLCPCB stopped printing order
  numbers in May 2026, so leave **Mark on PCB** at its default, **Remove Mark**.
- `BOM-JLCPCB.csv`: Comment, Designator, Footprint, LCSC Part #.
- `CPL-JLCPCB.csv`: positions and rotations corrected to each LCSC part's EasyEDA footprint
  (`tools/audit/jlc/`, measured pad by pad).

## Before ordering (VERIFY)

1. **The I/O channel.** `tools/audit/edge_pinout.py` passes: every pin against the PCjr Technical Reference (p.2-22
   and p.3-104), the PCjr adapter Rev0's table, the rows 11.43 / 8.89 mm above the bottom edge (the adapter's,
   the jr-IDE's).
2. **Stock** (`python3 tools/audit/sourcing.py` re-reads it; `docs/sourcing.md`, 2026-12-06). The RP2350 core
   inductor L1, AOTA-B201610S3R3-101-T (C42411119), swings between in stock and none; its alternate is TDK
   VLS201610HBX-3R3M-1 (C695624). The bus switches U2, U3, U4, U5, U6, SN74CB3T3245PWR (C15298): five per card.
3. **The hooks** JP1, JP2, JP3 are solder jumpers that ship OPEN: leave them open (the firmware drives neither).

## Board options

| Option | Value |
|---|---|
| Layers | 4 (stack-up JLC04161H-7628: F.Cu, In1 GND, In2 +3V3 with +3V3_RP / +5V islands, B.Cu) |
| Size | 140.00 x 70.00 mm, rounded corners, four 3.2 mm NPTH (M3, the case) |
| Thickness | 1.6 mm |
| Surface finish | ENIG (the RP2354B's 0.4 mm-pitch QFN wants a flat finish) |
| Gold fingers | no |
| Minimum track / clearance | 0.15 mm / 0.12 mm (the RP2354B's 0.4 mm pitch); smallest via 0.25 mm drill / 0.50 mm pad (Raspberry Pi's regulator corner) |
| Via in pad | the 3 x 3 vias in the RP2354B's and the CP2102N's exposed pads: plain, tented from B.Cu (no filling needed) |
| Solder mask / silkscreen | any colour; white silk on green or black |
| Edge rails | if the fab adds them: on the bottom edge only, never on the top (the antenna) or the east / west edges |

## Not assembled: fit or buy these

| Part | What | Notes |
|---|---|---|
| J1, the I/O channel | AMP **532771-2** (receptacle, on the back: toward the PCjr) + AMP **532773-2** (pin shroud, on the front: the next sidecar), pressed together through the board | obsolete: State Electronics / connectorpeople.com stock (the jr-IDE's source); hand-solder after assembly; the receptacle's key faces the bottom edge |
| Case | `case/` (two printed halves, M3 x 8 screws) | JLC3DP / any FDM printer |

## Assembly

Top side only, SMD only. 101 parts per board. J1, the AMP pass-through pair, is fitted by hand (above). The
11 test pads and the three solder jumpers are bare copper. (No logic-analyser header: probe the bus at the
pass-through shroud.)

1. Upload the zip; set the options above.
2. **PCB Assembly: Standard** (Economic PCBA stops at 0.5 mm pitch; the RP2354B is 0.4 mm), top side. 2 or 5 of
   the 5 boards.
3. Upload `BOM-JLCPCB.csv` and `CPL-JLCPCB.csv`. Every line should match its LCSC part; the extended
   parts add JLC's per-part loading fee.
4. **Placement preview, before paying:**
   - U1 (RP2354B, QFN-80), U2, U3, U4, U5, U6 (SN74CB3T3245, TSSOP-20, pin 1 to the lower left: the A side faces the
     I/O channel), U7 (ESP32-S3-WROOM-1: the antenna at the top edge), U12 (TPS2116, SOT-583), U14
     (AP2112K, SOT-23-5), U13 (TLV62569, SOT-23-5), U8 (74AHCT1G125, SOT-23-5), U10 (CP2102N,
     QFN-28), U9 (USBLC6, SOT-23-6), U11 (UMH3N), D2 (BAT54C), J3 (USB-C, its mouth at the
     east edge), J2 (microSD: the card slot at the east edge), SW1 (5-way DIP switch: its ON mark
     east, toward pins 6-10), Y1 (crystal): pin 1 / orientation against the silkscreen.
   - D1 (red LED), D3 (SK6812SIDE-A: the lens flush with the west edge): polarity / pin 1.
   - The regulator corner beside the RP2354B: L1 (AOTA 2016), C16, C19, C23, C24, R4, R11, R12 (0402, Raspberry Pi's
     minimal-design land pattern).
5. DFM: the USB-C shell and the side LED's lens reach the board edge on purpose.
