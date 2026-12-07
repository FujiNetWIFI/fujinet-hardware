# FujiNet-ISA Rev0

FujiNet for the IBM PC, XT and AT: an 8-bit ISA card that runs the PC ISA bring-up's firmware unchanged
(`fujinet-firmware` `fujiversal-isa`, RP board `isa_proto_260402` in `pico/fujiversal`).
- **RP2354B:** serves the bus: the option ROM (fujinet-msdos `option-rom/`) at a jumpered segment, two I/O ports
  at a jumpered base, IRQ and IOCHRDY hooks for later firmware.
- **ESP32-S3-WROOM-1U-N16R8:** the FujiNet (`fujiversal-isa`) and the RP's USB host. The antenna is outside the PC's
  steel case: an RP-SMA jack soldered at the card's rear edge passes the bracket, and a 50 mm U.FL jumper joins the
  module's U.FL to it (README "The antenna").
- **Also on the board:** a microSD, a side-lit status LED in the bracket, a 5-way DIP switch (I/O base, ROM base,
  FD4), and a USB-C with a CP2102N bridge (console, flashing, bench power).
- **The bus side:** five SN74CB3T3245 FET bus switches between the slot and every RP bus pin, so the RP's
  5 V-tolerant pins never see 5 V while its own supply is down (below).

**Status (2026-12-06): designed, not built.** Every gate passes (table below). Ready for a 5-board pilot at JLCPCB
or PCBWay once the firmware pin-map PR (below) is merged.
- **Derived from** FujiNet-C1P Rev0 (`OSI-Challenger-1P/FujiNet-C1P-Rev0`: same tools, RP core, S3 half, power
  chain), with the card outline, finger tab, screw holes and bracket of PicoGUS 2.0 (polpo/picogus, CERN-OHL-P).
- **Board:** 4 layers, 102.87 x 96.74 mm with the finger tab (a 5150 / 5160 slot takes 106.68 mm), hard-gold
  fingers with a 45 degree bevel. Top side only: 123 parts in `design.py`: 102 assembled (one through-hole, the RP-SMA
  jack), 13 bare test pads, 6 solder jumpers, the unfitted logic-analyser header and the card edge.
- **Bracket:** `bracket/` (sheet-metal STEP, face DXF, printable STL). `bracket/README.md` has the openings.
- **Schematic:** every sheet wired, in signal-flow order: isa-bus (the edge, the switches, the hooks) hands the
  RP_A / RP_D buses and the control lines to rp-core (the RP2354B's GPIO units, the DIP switch, then its core), which
  talks to fujinet (the S3) and usb. The power sheet carries the slot / USB mux and the rails.

## The card edge

The 8-bit ISA connector (IBM 5150 / 5160 Technical Reference), the A row on the component side, A1 / B1 at the
bracket end. `tools/audit/edge_pinout.py` checks every finger against four sources.

| Lines | Fingers | Card |
|---|---|---|
| D0-D7 | A9..A2 | U_SWD -> GP20-27 |
| A0-A19 | A31..A12 | U_SWL (A0-3), U_SWM (A4-11), U_SWH (A12-19) -> GP0-19 |
| /MEMW /MEMR /IOW /IOR, AEN, RESET DRV | B11 B12 B13 B14, A11, B2 | U_SWC -> GP29 28 31 30, GP32, GP35 |
| CLK, ALE | B20, B28 | U_SWL -> GP33, GP34 |
| I/O CH RDY | A10 | JP_RDY (open) <- U_SWC <- GP36 |
| IRQ2 IRQ3 IRQ4 IRQ5 IRQ7 | B4 B25 B24 B23 B21 | JP_IRQn (all open) <- U_SWC <- GP38 |
| +5V | B3, B29 | F_ISA (1.1 A) -> the mux's VIN1 |
| GND | B1, B10, B31 | GND |

Not connected: +12V, -12V, -5V, B8 (/CARD SLCTD on an XT), DRQ1-3, /DACK0-3, T/C, I/O CH CK.

## The bus side

- **Why the switches:** the RP2350's 5 V-tolerant pins take 5.5 V only while IOVDD is 3.3 V, and 3.63 V while it is
  off (RP2354B datasheet, VPIN_FT). The slot's lines are at 5 V while the card's own rails ramp, so the bring-up's
  direct wiring breaks that rule at every power-on. An SN74CB3T3245 is a FET switch: 0.25 ns through, its outputs
  clamped near its own VCC, and off (Ioff) with VCC down.
- **Wiring:** OE* to GND, VCC = +3V3_RP (the RP's own LDO), so the switches open only while the RP is powered. No
  direction pin: the firmware drives D0-D7 and its select line through them as it drives them on the proto.
- **Strobes:** 100k pull-ups to +3V3_RP on the RP side of /MEMR /MEMW /IOR /IOW: on USB power with no slot, the RP
  sees an idle bus.
- **Levels and timing** (`tools/audit/margins.py`): LS TTL's VOH through the switch against the RP's VIH, the RP's
  VOH through the switch against TTL VIH, and the 4.77 MHz read budget against the firmware's answer.
- **The hooks:** GP36 -> a spare switch channel -> JP_RDY -> I/O CH RDY; GP38 -> a switch channel -> one solder
  jumper per IRQ line. All ship open; the firmware drives neither pin. `tools/audit/bus_logic.py` runs every cycle
  type through the switches with the jumpers open and closed.

## The DIP switch

ON = fitted (to GND), read once at reset: the switch's ON side is east (pins 6-10; "1" marks switch 1, "ON" the
ON side on the silkscreen, as the part's own marking). The silkscreen carries the table.

| IO1 | IO0 | I/O base | ROM1 | ROM0 | ROM segment |
|---|---|---|---|---|---|
| off | off | 2C0h | off | off | CC00h |
| off | ON | 2A0h | off | ON | C800h |
| ON | off | 280h | ON | off | D000h |
| ON | ON | 300h | ON | ON | D800h |

FD4 ON lets the option ROM give FujiNet four BIOS floppy units with a hard disk present (fujinet-msdos
`option-rom/README.md`).

## The antenna

- **The path:** the WROOM-1U's U.FL -> a 50 mm U.FL-to-U.FL jumper (1.13 mm cable, not assembled) -> J_UFL (Hirose
  U.FL-R-SMT-1) -> a 5 mm, 0.35 mm wide microstrip on F.Cu over the solid In1 ground (50 ohm on JLC's 0.21 mm 7628
  prepreg, er 4.4; no via; the F.Cu pour kept 0.6 mm off it) -> J_ANT, an HJ-SMA858 right-angle RP-SMA jack, through-hole,
  soldered at the rear edge.
- **At the bracket:** the jack's body face sits 0.8 mm inside the card edge; its 5.35 mm shank passes the bracket's
  6.6 mm hole and its 3.1 mm of 1/4-36 thread stands wholly outside the plate, where the antenna's coupling nut takes
  it. No nut: the jack is held by its four soldered legs (`tools/audit/bracket_fit.py` 5).
- **Why a jumper at all:** the module has no RF pin among its pads; its only RF port is its own U.FL.
- **Certification:** Espressif's modular approval covers the WROOM-1U with an external antenna of the approved type
  and gain; the jumper, the jack and 5 mm of trace add a little loss, not gain. Use a 2-3 dBi 2.4 GHz dipole.

## Power

- **Two inputs:** the slot's +5V through F_ISA and USB-C's VBUS through F_VBUS (both 1.1 A hold), into a TPS2116 in
  priority mode: the slot wins whenever it is above ~4.3 V (PR1 from 33k / 10k), USB runs the card on the bench.
  Neither back-feeds the other.
- **Rails:** a TLV62569 buck makes +3V3 (the S3, the CP2102N, the microSD); an AP2112K makes +3V3_RP (the RP and the
  bus switches).
- **Status LED:** the S3's IO48 through a 74AHCT1G125 at 5 V into the SK6812SIDE-A (its data input needs 0.7 VDD).
  The RP's GP39 lights the red LED.

## Firmware: what this board needs

- **RUN / BOOTSEL** (S3 IO4 -> 1k -> RP RUN, IO5 -> 1k -> RP QSPI_SS, 10k pull-ups, RESET / BOOTSEL buttons):
  `include/pinmap/fujiversal-isa.h` has neither line on master. Branch `fujiversal-isa-run-bootsel` (builds) adds
  `PIN_RP2040_RUN GPIO_NUM_4` and `PIN_RP2040_BOOTSEL GPIO_NUM_5` (harmless on the proto, where IO4 / IO5 are the
  camera's SCCB pins). Merge it before ordering: without it the RP is updated only by the BOOTSEL button.
- **Card detect:** wired to IO42 (10k pull-up, low = card in); the pin map keeps `PIN_CARD_DETECT` NC, as the proto
  has none.
- **The RP image** builds for `PICO_BOARD pimoroni_pga2350` (RP2350B, 16 MB flash); the RP2354B has 2 MB in its
  package and the image is about 90 KB.
- **The hooks** (GP36, GP38) are unused by the firmware; their jumpers ship open.

## Gates

| Check (2026-12-06, KiCad 10.0.8) | Result |
|---|---|
| Netlist parity: kicad-cli netlist vs `design.py`, names included | 145 / 145 nets |
| KiCad ERC, all severities | 0 errors, 0 warnings |
| `tools/audit/edge_pinout.py`: every finger against the IBM Technical Reference table, KiCad's `Bus_ISA_8bit`, the bring-up's Universal-proto-v1 and PicoGUS 2.0; the netlist; the fingers' sides and order | 446 checks, 0 failures |
| `tools/check_nets.py`: the netlist vs `boards/isa_proto_260402.pio`, `ISACard.cpp` and `fujiversal-isa.h` (firmware origin/master, `pico/fujiversal` at its pinned commit) | 151 checks, 0 failures; NOTE: RUN / BOOTSEL not in the pin map yet (above) |
| `tools/audit/bus_logic.py`: every ISA cycle (memory / I/O, ours or not, DMA with AEN high, PC off, card off, RP in reset, hooks open / closed) through the switches at switch level | 1433 checks, 0 failures; 3 of 3 broken netlists caught (OE* high, switches on the S3's rail, the IOCHRDY hook bridged) |
| `tools/audit/margins.py`: levels through the switches, read timing at 4.77 MHz, the mux threshold, the LED's data level, regulators, fuses | 26 margins, 0 negative |
| Routing | 100 % on 4 layers; 688 vias (368 GND stitching); the antenna feed a locked 50-ohm microstrip |
| KiCad DRC + schematic parity on the saved zone fills | 0 errors, 0 unconnected, 0 parity issues; 16 silkscreen warnings (reference text over copper / the edge) |
| `tools/check_vias.py`: no via in a foreign SMD pad | 688 vias, 0 failures |
| `tools/audit/layout_checks.py`: the layout's claims measured on the copper | 80 / 80: the regulator corner, decoupling, the USB pairs, the crystal, the exposed pads, every slot line to its switch (45 mm and 4 vias at most), the GND and +5V fingers, a bare tab, the bracket edge, the antenna (the jumper's span 23 mm, the 5 mm 50-ohm feed with nothing else within 0.6 mm) |
| `tools/audit/bracket_fit.py`: the board's STEP in the bracket's frame | 0 failures: no overlap with the steel or the printed bracket (the RP-SMA's shank through its hole included); the USB-C overmold, the microSD and the LED clear their openings; the RP-SMA's axis on its hole, its thread 1.1-4.4 mm outside the plate |
| `tools/audit/check_gerbers.py`: the zip itself | 0 failures: outline 102.87 x 96.74, the two bracket holes, 2 x 31 gold fingers with mask and no paste, finger 1 24.13 mm from the rear edge, no inner copper or drill on the tab, nothing past the outline, no plated hole in a foreign In1 / In2 pour (732 holes) |
| `tools/audit/check_fab.py`: JLC and PCBWay BOM / CPL / centroid / drills / no order-number text / gerbers / the edge gate | all pass (102 assembled parts) |
| `tools/audit/jlc/pad_shapes.py`: every EasyEDA-derived footprint's lands against EasyEDA's (size and turn) | 39 footprints, 0 failures (it fails the first DIP footprint, whose lands were drawn across the legs) |
| JLCPCB CPL rotations (`tools/audit/jlc/`), measured against each LCSC part's EasyEDA footprint | 46 (footprint, LCSC) pairs; J5 / J6 (U.FL, RP-SMA) are EasyEDA's own footprints, so 0 degrees by construction (check J6's barrel points off the rear edge in the preview); every new part high confidence but the WROOM-1U (its EasyEDA symbol numbers the pads its own way; the pads and the pin-1 mark match ours at 0 degrees). Check U7 and the medium ones (AOTA and buck inductors, BAT54C, USB-C, the SOT-23-5s) in JLC's preview |
| kicad-happy 2.2.1 (`tools/audit/run_sch_audit.sh`, `run_pcb_audit.sh`) | SPICE 15 / 15 pass; nothing new against the sibling carts' accepted classes (`docs/design-review-rev0.md`) |

## Parts

Every assembled part is JLCPCB-assemblable. `python3 tools/audit/sourcing.py` on order day (`docs/sourcing.md`,
2026-12-06: 47 lines, none short at JLCPCB for 5 boards, about USD 22.61 of parts per board; the five bus switches
are USD 10.51 of that).
- **New against the C1P card:** TI SN74CB3T3245PWR x5 (C15298), TPS2116DRLR (C3235557), SN74AHCT1G125DBVR (C7484),
  OPSCO SK6812SIDE-A-RVS (C2890037), SHOU HAN 2.54-5P TPGT DIP switch (C6331175), Espressif
  ESP32-S3-WROOM-1U-N16R8 (C3013946).
- **The antenna parts:** Hirose U.FL-R-SMT-1(80) (C88374) and the HJ-SMA858 right-angle RP-SMA jack (C2874825, 72 in
  stock on 2026-12-07: enough for a pilot; SMA-KWE901, C914553, is the fallback with 4 mm of thread outside the bracket).
- **Not assembled:** the 50 mm U.FL-to-U.FL jumper and the antenna, the bracket, two M3 screws (`ORDER-*.md`).

## Rebuild

```sh
cd IBM-PC/FujiNet-ISA-Rev0
bash tools/build_all.sh               # footprints, schematic, ERC, the edge / firmware / bus-logic / margin audits,
                                      # the routed board's net names + DRC, exports, fab gates, the bracket's fit
LAYOUT=1 bash tools/build_all.sh      # also the board: placement, Freerouting, finisher, fills, DRC (routing varies run to run)
```

Needs KiCad 10, Python 3 (+ numpy), Java + Freerouting 2.4.1; a Python with CadQuery (`CQ_PYTHON`) for the bracket
and the 3D stand-ins. `check_nets.py` reads `~/Workspace/fujinet-firmware` (`$FUJINET_FIRMWARE`) at origin/master.

## Layout

- **The board was routed from scratch** (`LAYOUT=1`): Freerouting (12 passes) left 7 nets open, the grid finisher
  closed 4. Then, in place:
  - `tools/move_parts.py C_DV32`: DVDD 32's capacitor moved beside TP_DVDD (the east side's lanes left its pin no
    way out), `placement.py` updated to match;
  - `tools/reroute_region.py` on RP_A4-RP_A11, RUN, SWCLK, SWDIO, then again on RUN, SWCLK, SWDIO and the four
    strobes + AEN: their copper dropped and Freerouting given those nets alone against the rest, then the finisher,
    the stitching, the fills (DRC 0 / 0 / 0).
- **The soldered antenna jack** (2026-12-07): the board re-placed with J_ANT / J_UFL and `gen_pcb.rf_copper`, then
  `tools/reuse_copper.py` copied every signal net's copper from the routed board (139 nets, all unchanged), the router
  and finisher joined the rest, and four GND vias joined pour islands the DIP lines' re-route had left (DRC 0 / 0 / 0).
- **Placement lessons** carried into `placement.py` / `gen_pcb.py`: the RP's north side carries GP33-47, so its band
  stays clear (DVDD 51's 0402 in line, the corner pins' capacitors at the corners, IOVDD 50 and ADC_AVDD 59 through
  the plane); R_XOUT is an 0402 in XOUT's own pin lane so RUN / SWD / the strobes leave east; the TPS2116's MODE
  joins VIN1 under its SOT-583 in locked copper (`mux_copper`).

## Known limits and open questions

- **Nothing was built or measured:** no slot, bracket or antenna has been fitted. The outline, holes and bracket
  are PicoGUS 2.0's; the openings are this card's numbers.
- **The microSD** sits 3.7 mm inside the bracket's face: push the card home with a fingernail or a pen tip.
- **Turbo XTs:** the read answer fits 4.77 MHz with margin; faster machines may need IOCHRDY (JP_RDY and firmware).
- **8-bit only:** in a 16-bit AT slot the card uses the 62-pin half, as any 8-bit card.

## Bring-up

1. **Power, no slot:** USB-C only. TP VBUS and TP 5V about 5 V; TP 3V3S3 (+3V3, the buck) and TP 3V3 (+3V3_RP, the
   LDO) 3.3 V.
2. **Flash** the S3 over USB-C (CP2102N) from fujinet-firmware `fujiversal-isa`; it loads the RP's image over RUN /
   BOOTSEL (with the pin-map PR) or press BOOTSEL + RESET.
3. **In a PC**, power off: set the DIP switch, fit the card, power on. The option ROM's banner appears at boot.
4. **Logic analyser** on J_LA (fit a 2x10 header): the strobes, AEN, ALE, the select line (TP SEL).
