# Ordering at JLCPCB

Files in this folder, all from `tools/export.py`, checked by `tools/audit/check_fab.py` and
`tools/audit/check_gerbers.py`:

- `FujiNet-ZX-Rev0-gerbers.zip`: gerbers (6 copper layers) + Excellon drill. No order-number text: JLCPCB stopped printing
  order numbers in May 2026, so leave **Mark on PCB** at its default, **Remove Mark**.
- `BOM-JLCPCB.csv`: Comment, Designator, Footprint, LCSC Part #.
- `CPL-JLCPCB.csv`: positions and rotations corrected to each LCSC part's EasyEDA footprint
  (`tools/audit/jlc/`, measured pad by pad); J1 on the Bottom layer.

## Before ordering (VERIFY)

1. **The edge.** `tools/audit/edge_pinout.py` passes: J1's tails and J2's fingers against the Spectrum's edge
   (MAME's exp.h, the +3 manual ch. 10, the k1 table), per model; J1 on the underside, pin 1 west, upper row (B)
   on top once flipped.
2. **The fit.** Print `case/FujiNet-ZX-Shell-gauge.stl` (any FDM printer) and push it onto the Spectrum's edge
   (switched off). It must seat fully, with its key in the edge's notch, before the shell's face meets the case,
   and clear the desk under J1. Order the shell only after the gauge fits (`case/case-spec.md`).
3. **Stock** (`python3 tools/audit/sourcing.py` re-reads it; `docs/sourcing.md`, 2026-12-15). Short at JLCPCB
   for 5 boards: Diodes Incorporated AP2112K-3.3TRG1 (C51118, U23): JLC 0, LCSC 3700, need 5 for 5 boards. A short line: buy it into your JLC parts inventory from LCSC's stock (JLC's parts
   library orders it), consign it, or let JLC Global Sourcing buy it. The RP2350 core inductor L1,
   AOTA-B201610S3R3-101-T (C42411119), swings between in stock and none (JLC 8, LCSC 0 on
   2026-12-15). TDK VLS201610HBX-3R3M-1 (C695624) is the same 2016 size, but the RP2350 datasheet (6.3) asks for a
   polarity-marked inductor and names only the AOTA: a swap is the owner's call. J1, WingTAT ER60BGFBK
   (C5173348): JLC 62.

## Board options

| Option | Value |
|---|---|
| Layers | 6 (stack-up JLC06161H-2116: F.Cu, In1 GND, In2 the through-bus lanes, In3 signals, In4 +3V3 with a +3V3_RP island, B.Cu) |
| Size | 110.00 x 108.00 mm (the card with its finger tab), four 3.2 mm NPTH (the shell's screws) |
| Thickness | 1.6 mm (the Spectrum's edge connector takes 1.6) |
| Surface finish | ENIG (the RP2354B's 0.4 mm-pitch QFN wants a flat finish) |
| Gold fingers | **Yes**: hard gold, **45 degree bevel** on the finger tab's insertion edge only (the 73.00 mm north edge of the tab, 10.00 mm deep) |
| Minimum track / clearance | 0.15 mm / 0.12 mm (the RP2354B's 0.4 mm pitch; 0.6 mm vias between the In2 lanes); smallest via 0.30 mm drill / 0.60 mm pad |
| Via in pad | **epoxy filled and capped** (JLCPCB includes it on 6-layer boards): the exposed pads of U1, U17, U20, and 16 vias in small pads of their own net (the In2 taps and supply vias of C9, C12, C13, C15, C17, C39, RN1, RN3, RN6, RN8, RN10, TP5, U10, U13, U15) |
| Solder mask / silkscreen | any color; white silk on green or black |
| Edge rails | **none**: every edge has a part or the fingers on it (the tab's beveled fingers north, J1's mouth south, the DE9 / EAR jack / USB-C west, the S3 and microSD east, 0.6 mm over). No SMD part is within 5 mm of the south edge or the tab, so the conveyor holds those two. If the fab insists: the south edge only, mouse bites over a 2 mm milled gap, never V-cut |

## Not on the board: order or make these with it

| Part | What | Notes |
|---|---|---|
| Shell | `case/FujiNet-ZX-Shell-bottom.stl`, `-top.stl`, 2 x `-plunger.stl` | JLC3DP (resin, e.g. 9600 / 8001), or any FDM printer; `case/case-spec.md` |
| J1 key | `case/FujiNet-ZX-Shell-key.stl` (1.2 x 1.6 x 6.5 mm web), or a 1.2 x 1.5 mm styrene strip 6.5 mm long | pushed to the back of J1's position-5 slot |
| Fit gauge | `case/FujiNet-ZX-Shell-gauge.stl` | print it at home first: it is J1's sawn front and the shell's south face |
| Screws | 4 x M3 x 16 countersunk (ISO 7046 / DIN 965), self-tapping into the top half | from the bottom |

## Assembly

146 parts per board. SMD on the top side; three through-hole parts, J1, J4, J5: the DE9 and the EAR jack on the top
side, **J1 on the bottom** (its tails through the board, soldered on the top). Not fitted (DNP): none (J3,
the logic-analyser header: solder a 2 x 10 SMD header there only to probe). The 11 test pads are bare copper.

1. Upload the zip; set the options above (**6 layers, Gold fingers: Yes, 45 degree bevel**).
2. **PCB Assembly: Standard** (Economic PCBA refuses gold fingers, 6 layers and 0.4 mm pitch), SMD top side plus
   **THT assembly** for J1, J4, J5. 2 or 5 of the 5 boards.
3. Upload `BOM-JLCPCB.csv` and `CPL-JLCPCB.csv`. Every line should match its LCSC part; the extended parts add
   JLC's per-part loading fee.
4. **Placement preview, before paying:**
   - U1 (RP2354B, QFN-80), U2, U3, U4 (74LVC245A, TSSOP-20), U6, U7, U8, U9, U10 (74LVC2G17, SOT-23-6), U5, U11, U12, U13, U14, U15, U18
     (SOT-23-5 / SC-70-6), U16 (74LVC165A, TSSOP-16), U17 (ESP32-S3-WROOM-1: its antenna over the east
     edge), U23 (AP2112K), U22 (TLV62569), U20 (CP2102N, QFN-28), U19 (USBLC6, SOT-23-6),
     U21 (UMH3N), D2 (BAT54C), J7 (USB-C, its mouth on the west edge), J6 (microSD: its slot
     on the east edge), SW2 (3-way DIP switch: ON toward its pin-1 mark), Y1 (crystal): pin 1 /
     orientation against the silkscreen.
   - D1 (red LED), D3 (WS2812B-2020): polarity / pin 1.
   - The regulator corner beside the RP2354B: L1 (AOTA 2016), C27, C30, C34, C35, R18, R25, R26 (0402, Raspberry Pi's
     minimal-design land pattern).
   - Through-hole: J1 (**on the BOTTOM side**: its mouth over the south edge, its square pad 1 at the WEST
     end seen from the top, the east end seen from the bottom), J5 (DE9, its D over the west edge), J4
     (EAR jack, its nose over the west edge).
5. DFM: JLCPCB's DFM viewer flags the bevel and the gold fingers. Nothing but the fingers on the tab; J1's front
   (10.2 mm), the USB-C shell, the DE9's D, the EAR jack's nose and the ESP32-S3's antenna reach past the board's
   edges on purpose.

## After delivery: J1 (before the card ever meets a Spectrum)

J1 is a stock 2 x 30 right-angle socket: the Spectrum's edge is a straight board edge 213 mm wide, so the socket's
ends must go before it can slide on, and it needs a key at position 5.

1. **Saw the two end walls off the socket's front overhang**, at the SAW lines (the board's Dwgs.User layer;
   |x| = 35.56 mm from the socket's center, the boundary of positions 0 / 1 and 28 / 29): a razor saw, the board
   held in a vice by its long edges, the cut stopping at the board's south edge (the socket's rear section stays
   whole). The overhang is off the board: the saw never touches the PCB.
2. File the cut faces flat; blow out the swarf; look into the slot with a light: no chip between contacts.
3. **Fit the key**: `FujiNet-ZX-Shell-key.stl` (or a 1.2 x 1.5 mm styrene strip 6.5 mm long), pushed with a
   pin to the back of position 5's slot (the gap between the 4th and 5th contact pairs from the west end, seen
   from the front with the board on top). The Spectrum's key notch is 6.99 mm deep: the key fills the slot's back
   6.5 mm and leaves the mouth clear.
4. Test-fit on the fit gauge's twin, a spare Spectrum edge, or the Spectrum itself **switched off**: it slides on
   only one way round, upper row (B) on top.

**Never plug the card in or out with the Spectrum switched on, and never without the key.**
