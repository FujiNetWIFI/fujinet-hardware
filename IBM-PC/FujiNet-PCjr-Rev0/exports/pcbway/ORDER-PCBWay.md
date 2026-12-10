# Ordering at PCBWay

Files in this folder, all from `tools/export.py`, checked by `tools/audit/check_fab.py`:

- `FujiNet-PCjr-Rev0-gerbers.zip`: gerbers + Excellon drill (no order-number text).
- `BOM-PCBWay.csv`: Line#, Qty, Designator, MPN, Manufacturer, Description, Package, Type,
  the LCSC code for reference, Notes.
- `Centroid-PCBWay.csv`: KiCad's own centres and rotations (PCBWay places by our footprints and
  the assembly drawing; never the JLC-corrected CPL).
- `Assembly-top.pdf`: references and pin-1 marks on the outline.

## Before ordering (VERIFY)

1. **The I/O channel.** `tools/audit/edge_pinout.py` passes: every pin against the PCjr Technical Reference (p.2-22
   and p.3-104), the PCjr adapter Rev0's table, the rows 11.43 / 8.89 mm above the bottom edge (the adapter's,
   the jr-IDE's).
2. **Stock** (`python3 tools/audit/sourcing.py` re-reads it; `docs/sourcing.md`, 2026-12-08). The RP2350 core
   inductor L1, AOTA-B201610S3R3-101-T (C42411119), swings between in stock and none; its alternate is TDK
   VLS201610HBX-3R3M-1 (C695624). The bus switches U2, U3, U4, U5, U6, SN74CB3T3245PWR (C15298): five per card.
3. **The hooks** JP1, JP2, JP3 are solder jumpers that ship OPEN: leave them open (the firmware drives neither).
4. **The AMP pair's names.** The Connector People lists 532771-2 as "box w/actn pin shroud" and 532773-2 as
   "stacking box 60 pos assy", the reverse of the receptacle / shroud roles given here: check TE's drawings, and
   fit one pair to a PCjr and the case, before buying more.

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

### PCBWay specifics

1. PCB: the options above.
2. Assembly: **turnkey**, top side, SMD only, the quantity you need. PCBWay sources every line by MPN. Leave J1
   (the AMP pair) unfitted unless PCBWay can source 532771-2 and 532773-2.
3. Upload `BOM-PCBWay.csv`, `Centroid-PCBWay.csv` and `Assembly-top.pdf`.
4. In the order notes: "Do not fit J1 (the AMP pair, fitted by hand); leave the solder jumpers (JP1, JP2, JP3) open.
   Check the orientation of the ICs and the polarity of the LEDs against Assembly-top.pdf:
   - U1 (RP2354B, QFN-80), U2, U3, U4, U5, U6 (SN74CB3T3245, TSSOP-20, pin 1 to the lower left: the A side faces the
     I/O channel), U7 (ESP32-S3-WROOM-1: the antenna at the top edge), U12 (TPS2116, SOT-583), U14
     (AP2112K, SOT-23-5), U13 (TLV62569, SOT-23-5), U8 (74AHCT1G125, SOT-23-5), U10 (CP2102N,
     QFN-28), U9 (USBLC6, SOT-23-6), U11 (UMH3N), D2 (BAT54C), J3 (USB-C, its mouth at the
     east edge), J2 (microSD: the card slot at the east edge), SW1 (6-way DIP switch: its ON mark
     east, toward pins 7-12), Y1 (crystal): pin 1 / orientation against the silkscreen.
   - D1 (red LED), D3 (SK6812SIDE-A: the lens flush with the west edge): polarity / pin 1.
   - The regulator corner beside the RP2354B: L1 (AOTA 2016), C16, C19, C23, C24, R4, R11, R12 (0402, Raspberry Pi's
     minimal-design land pattern)."
