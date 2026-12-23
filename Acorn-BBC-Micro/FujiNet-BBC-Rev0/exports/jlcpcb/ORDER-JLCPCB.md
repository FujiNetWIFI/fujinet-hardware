# Ordering at JLCPCB

Files in this folder, all from `tools/export.py`, checked by `tools/audit/check_fab.py` and
`tools/audit/check_gerbers.py`:

- `FujiNet-BBC-Rev0-gerbers.zip`: gerbers (4 copper layers) + Excellon drill. No order-number text: JLCPCB stopped printing
  order numbers in May 2026, so leave **Mark on PCB** at its default, **Remove Mark**.
- `BOM-JLCPCB.csv`: Comment, Designator, Footprint, LCSC Part #.
- `CPL-JLCPCB.csv`: positions and rotations corrected to each LCSC part's EasyEDA footprint
  (`tools/audit/jlc/`, measured pad by pad).

## Before ordering (VERIFY)

1. **The bus.** `tools/audit/bus_pinout.py` passes: J1 and J2 against the 1MHz bus (Acorn AN003, the Master Service
   Manual's PL5 table, MAME's 1mhzbus.h), J2 pin for pin J1, both headers keyed the same way.
2. **Stock** (`python3 tools/audit/sourcing.py` re-reads it; `docs/sourcing.md`, 2026-12-23). Short at JLCPCB
   for 5 boards: none. A short line: buy it into your JLC parts inventory from LCSC's stock (JLC's parts
   library orders it), consign it, or let JLC Global Sourcing buy it. The RP2350 core inductor L1,
   AOTA-B201610S3R3-101-T (C42411119), swings between in stock and none (JLC 6285, LCSC 3440 on
   2026-12-23). TDK VLS201610HBX-3R3M-1 (C695624) is the same 2016 size, but the RP2350 datasheet (6.3) asks for a
   polarity-marked inductor and names only the AOTA: a swap is the owner's call.

## Board options

| Option | Value |
|---|---|
| Layers | 4 (stack-up JLC04161H-7628: F.Cu, In1 GND, In2 +3V3 with +3V3_RP and +5V islands, B.Cu) |
| Size | 84.00 x 100.00 mm, four 3.2 mm NPTH (stand-offs) |
| Thickness | 1.6 mm |
| Surface finish | ENIG (the RP2354B's 0.4 mm-pitch QFN and the TPS2116's 0.5 mm SOT-583 want a flat finish) |
| Minimum track / clearance | 0.15 mm / 0.12 mm (the RP2354B's 0.4 mm pitch); smallest via 0.30 mm drill / 0.60 mm pad |
| Via in pad | vias sit in the exposed pads of U1, U13, and 0 vias in small pads of their own net: epoxy filled and capped if offered. JLCPCB had epoxy filling unavailable on 4-layer boards in December 2026 and copper-paste filling cost about $340 for 5, so its 2026-12-23 quote used Plugged, the default |
| Solder mask / silkscreen | any color; white silk on green or black |
| Edge rails | none needed: the board is a plain rectangle. JLCPCB's Standard PCBA adds two 5 mm rails on the 100 mm sides (94 x 100 on its 2026-12-23 quote), and the east one would meet the USB-C and the microSD, which overhang that edge: ask in the PCB remark for rails on the north and south edges instead, and check the DFM report |

## Not on the board: order or make these with it

| Part | What | Notes |
|---|---|---|
| Bus cable | a 34-way ribbon, up to 600 mm (Acorn AN003), an IDC socket at each end crimped the same way round | the BBC's 1MHz bus header to J1; a straight cable joins pin 1 to pin 1 |
| Aux power lead (optional) | an AMP 6-way plug (housing 1-350234-9, pins 350664-1, as the BBC Service Manual's Fig. 10 names them) to a JST XH 2-pin housing (XHP-2 + SXH-001T-P0.6) | the BBC's auxiliary power output to J_AUX: +5V to pin 1, 0V to pin 2 (README, Power); USB-C alone is enough |
| Shell | `case/FujiNet-BBC-Shell-bottom.stl`, `-top.stl`, 2 x `-plunger.stl` | JLC3DP (resin, e.g. 9600 / 8001), or any FDM printer; `case/case-spec.md` |
| Screws | 4 x M3 x 16 countersunk (ISO 7046 / DIN 965), self-tapping into the top half | from the bottom |

## Assembly

128 parts per board, all on the top side: SMD plus three through-hole parts, J1, J2, J6. Not fitted (DNP): none
(J3, the logic-analyser header: solder a 2 x 10 SMD header there only to probe). The solder jumpers JP1, JP2, JP3 are
bare pads that ship OPEN; the 12 test pads are bare copper.

1. Upload the zip; set the options above (**4 layers**).
2. **PCB Assembly: Standard** (0.4 mm pitch), SMD top side plus **THT assembly** for J1, J2, J6. 2 or 5 of the 5 boards.
3. Upload `BOM-JLCPCB.csv` and `CPL-JLCPCB.csv`. Every line should match its LCSC part; the extended parts add
   JLC's per-part loading fee.
4. **Placement preview, before paying:**
   - U1 (RP2354B, QFN-80), U2, U3 (74LVC245A, TSSOP-20), U6, U7, U8 (74LVC2G17, SOT-23-6), U4, U5, U9, U11
     (SOT-23-5 / SC-70-6), U15 (TPS2116, SOT-583), U10 (ESP32-S3-WROOM-1: its antenna on the north edge),
     U17 (AP2112K), U16 (TLV62569), U13 (CP2102N, QFN-28), U12 (USBLC6, SOT-23-6),
     U14 (UMH3N), D2 (BAT54C), J5 (USB-C, its mouth on the east edge), J4 (microSD: its slot
     on the east edge), Y1 (crystal): pin 1 / orientation against the silkscreen.
   - D1, D3, D4 (LEDs), D5 (WS2812B-2020): polarity / pin 1.
   - The regulator corner beside the RP2354B: L1 (AOTA 2016), C22, C25, C29, C30, R9, R16, R17 (0402, Raspberry Pi's
     minimal-design land pattern).
   - Through-hole, all on the top side: J1 and J2 (2 x 17 box headers: their key slots facing NORTH, toward
     the chips, pin 1's square pad at the EAST end), J6 (JST XH: its latch side as the silkscreen shows).
5. DFM: the USB-C shell and the microSD reach past the east edge on purpose (0.6-1.2 mm); the ESP32-S3's antenna
   sits on the north edge.

