# Ordering at JLCPCB

Files in this folder, all from `tools/export.py`, checked by `tools/audit/check_fab.py` and
`tools/audit/check_gerbers.py`:

- `FujiNet-S100-Rev0-gerbers.zip`: gerbers (2 copper layers) + Excellon drill. No order-number text: JLCPCB stopped printing
  order numbers in May 2026, so leave **Mark on PCB** at its default, **Remove Mark**.
- `BOM-JLCPCB.csv`: Comment, Designator, Footprint, LCSC Part #.
- `CPL-JLCPCB.csv`: positions and rotations corrected to each LCSC part's EasyEDA footprint
  (`tools/audit/jlc/`, measured pad by pad).

## Before ordering (VERIFY)

1. **The card edge.** `tools/audit/edge_pinout.py` passes: every finger against IEEE 696, the Altair 8800b and the
   IMSAI 8080, pins 1-50 on the component side, pin 1 at the west end.
2. **Stock** (`python3 tools/audit/sourcing.py` re-reads it; `docs/sourcing.md`, 2026-12-27). Short at JLCPCB
   for 5 boards: none. A short line: buy it into your JLC parts inventory from LCSC's stock (JLC's parts
   library orders it), consign it, or let JLC Global Sourcing buy it. The RP2350 core inductor L1,
   AOTA-B201610S3R3-101-T (C42411119), swings between in stock and none (JLC 6088, LCSC 0 on
   2026-12-27). TDK VLS201610HBX-3R3M-1 (C695624) is the same 2016 size, but the RP2350 datasheet (6.3) asks for a
   polarity-marked inductor and names only the AOTA: a swap is the owner's call.
3. **The jumpers** JP1, JP2, JP3, JP4 ship OPEN: leave them open. On an Altair or an IMSAI pins 20, 53 and 70 are signals, not ground.

## Board options

| Option | Value |
|---|---|
| Layers | **2** |
| Size | 254.00 x 134.62 mm (the card with its finger tab), two 2.67 mm NPTH (the ejectors) |
| Thickness | 1.6 mm (the S-100 socket's) |
| Copper | 1 oz |
| Surface finish | ENIG (the RP2354B's 0.4 mm-pitch QFN and the TPS2116's 0.5 mm SOT-583 want a flat finish) |
| Gold fingers | **Yes**, hard gold if offered, **45 degree bevel** (30 will do) on the finger tab's insertion edge only: the 161.29 mm bottom edge of the tab, 7.62 mm deep |
| Minimum track / clearance | 0.15 mm / 0.12 mm (the RP2354B's 0.4 mm pitch); smallest via 0.30 mm drill / 0.55 mm pad |
| Via in pad | the vias in the exposed pads of U1, U30: plain tented or plugged will do |
| Solder mask / silkscreen | any color; white silk on green or black |
| Edge rails | if the fab adds them: on the west and east edges, or the top edge clear of the USB-C and the microSD, which overhang it; never on the tab |

## Not on the board: buy these with it

| Part | What | Notes |
|---|---|---|
| Antenna lead | U.FL (IPEX MHF1) to an RP-SMA bulkhead jack, 1.13 or 1.37 mm cable, long enough from the card to the rear panel (300-500 mm) | from the ESP32-S3 module's U.FL to a hole in the machine's rear panel |
| Antenna | 2.4 GHz, RP-SMA male, 2-5 dBi | on the jack, outside the cabinet |
| Ejectors (optional) | two S-100 card ejectors with their roll pins | the 2.67 mm holes in the top corners |

## Assembly

183 parts per board, all surface mount, all on the top side. Not fitted (DNP): none. The solder jumpers JP1, JP2, JP3, JP4 are
bare pads that ship OPEN; the 17 test pads are bare copper; J1 is the gold fingers.

1. Upload the zip; set the options above (**2 layers, Gold fingers: Yes, 45 degree bevel**).
2. **PCB Assembly: Standard** (Economic PCBA refuses gold fingers and stops at 0.5 mm pitch; the RP2354B is
   0.4 mm), top side. 2 or 5 of the 5 boards.
3. Upload `BOM-JLCPCB.csv` and `CPL-JLCPCB.csv`. Every line should match its LCSC part; the extended parts add
   JLC's per-part loading fee.
4. **Placement preview, before paying:**
   - U1 (RP2354B, QFN-80), U5, U6, U26 (74LVC245A, TSSOP-20), U2, U3, U4, U10 (74AHCT541 / 74ACT541, TSSOP-20), U12, U13, U14, U15
     (74HC688, TSSOP-20), U24, U25 (74ACT74, TSSOP-14), U11, U19, U20, U21, U22, U23 (SOIC-14), U16, U17, U18 (74HCT165, SOIC-16), U7, U8, U9, U28
     (SOT-23-5 / -6), U27 (ESP32-S3-WROOM-1U: its U.FL toward the top edge), U33 (TPS2116, SOT-583),
     U32 (AP63205, TSOT-23-6), U34 (TLV62569), U35 (AP2112K), U30 (CP2102N, QFN-28), U29 (USBLC6),
     U31 (UMH3N), D2 (BAT54C), J3 (USB-C, its mouth on the top edge), J2 (microSD: its slot on the top
     edge), Y1 (crystal): pin 1 / orientation against the silkscreen.
   - SW1, SW2, SW3, SW4 (DIP switches): switch 1 at the west end, ON as the silkscreen shows.
   - D1, D3, D4 (LEDs), D5 (WS2812B-2020), D6 (SMBJ24A): polarity / pin 1.
   - The regulator corner beside the RP2354B: L1 (AOTA 2016), C38, C41, C45, C46, R14, R21, R22 (0402, Raspberry Pi's
     minimal-design land pattern).
5. DFM: the USB-C shell and the microSD reach past the top edge on purpose. Nothing but the fingers on the tab.

