# FujiNet-Arcadia Rev0

FujiNet for the Emerson Arcadia 2001, on one cartridge.
- **RP2354A:** serves the Signetics 2650's cartridge bus straight off the 5 V edge (`fujinet-firmware/pico/arcadia`).
- **ESP32-S3:** the FujiNet (`fujiversal-arcadia`) and the RP2354A's USB host, on the same board.
- **Also on the board:** a microSD, a WS2812 status light, and a USB-C with a CP2102N bridge for flashing and powering it.

> **PROVISIONAL — DO NOT ORDER YET.** The circuit, the routing and the fab package are complete. The
> edge and the outline are not yet measured on a real Arcadia cartridge:
> - which end of the rows pin 1 is at;
> - the finger size;
> - the board outline, the shell and the insertion depth.
>
> A mirrored edge would put the console's +5 V on an address line. `tools/edge_geom.py` holds every
> such number with its source, and `VERIFIED = False` there makes `tools/audit/check_fab.py` fail.
> See **Questions for fozztexx**.

**Status (2026-10-28): board routed on 4 layers, JLCPCB package generated, edge PROVISIONAL.**
- **Board:** 4 layers, 56 x 80 mm (provisional), a 40 mm tab carrying 2 x 15 gold fingers. Fully assembled by JLCPCB on the top side.
- **Firmware:** the schematic implements `pico/arcadia/firmware/include/arcadia_cart.h` as it stands on fujinet-firmware master. The changes the RP2354A and the S3 still need are under *Firmware changes this board needs*.
- **Nothing has been built yet.**

| Check (2026-10-28) | Result |
|---|---|
| Drawing checks (`gen_sch.py`) | every sheet wired; 0 crossings on `cart-bus`, `rp-core`, `fujinet`, `power`; 1 on `usb` (esptool's auto-program pair, as on Studio II) |
| Netlist parity: kicad-cli netlist vs `design.py`, names included | 97 / 97 nets |
| KiCad ERC, all severities (kicad-cli, and again through the KiCad MCP) | 0 errors, 0 warnings |
| `tools/check_nets.py`: the netlist vs `arcadia_cart.h`, `fujiarcadia.{cmake,h}`, `fujiversal-arcadia.h` (fujinet-firmware `origin/master`) | 388 checks, 0 failed; 3 NOTE lines (the firmware changes below) |
| `tools/audit/edge_orientation.py`: footprint and netlist vs the Digitpress and Tilton pinouts | all pass; **pin-1 end UNVERIFIED** |
| `tools/audit/margins.py`: levels both ways through the 330R, VSENSE, the mux threshold, the cart's draw | 0 negative margins (worst +0.25 V); the cart adds 25-64 % to the console's supply without USB |
| Routing | 100 % on 4 layers: Freerouting, then the A* finisher; 390 vias, 927 tracks |
| KiCad DRC + schematic parity on the saved zone fills (kicad-cli, and again through the KiCad MCP) | 0 errors, 0 unconnected, 0 parity issues; 3 silk-over-edge warnings (the S3 module's outline at the flush top edge) |
| `tools/check_vias.py`: no via in a foreign SMD pad | 390 vias, 0 failures |
| `tools/audit/layout_checks.py`: the layout's claims measured on the copper | 0 failures (regulator corner, decoupling, USB pairs and skew, crystal, exposed pads, every finger to its 330R, the CONS_5V island, the S3 antenna keep-out, the buck loop) |
| `tools/audit/check_gerbers.py`: the zip itself | 0 failures, including check 8: no plated hole inside an In1 / In2 pour of another net (415 holes) |
| `tools/audit/check_fab.py`: BOM / CPL / drills / order-number text / gerbers | 10 / 10 pass; **check 0 (`edge_geom.VERIFIED`) FAILS by design until a real cart is measured** |
| JLCPCB CPL rotations (`tools/audit/jlc/`), measured against each LCSC part's EasyEDA footprint | 38 (footprint, LCSC) pairs; 4 medium-confidence (AOTA inductor, TS-1187A, BAT54C, USB-C), as on the sister carts: check them in JLC's preview |
| kicad-happy 2.2.1 (`tools/audit/run_pcb_audit.sh`), triaged in `docs/design-review-rev0.md` | 4 high-rule groups: 2 false positives (NC finger neck pads, UMH3N decoupling), 1 minor (a USB_DM layer change without a GND return via), 1 accepted (B.Cu bus over In2 island edges at 0.9 MHz) |


## Sheets

Drawn the way FujiNet-StudioII Rev0 is (its drawing toolkit and its fujinet / usb / power sheets):
- **Wires only:** every connection on a sheet is a wire.
- **Rails:** rails are power symbols (`GND`, `CONS_5V`, `VBUS`, `+5V`, `+3V3`, `+3V3_RP`, `DVDD`).
- **Between sheets:** the sheets join only through hierarchical labels, wired on the root's block diagram.

KiCad names the nets:
- `/cart-bus/CA0` for a net that lives on one sheet;
- `/USB_DP` for a net joined on the root;
- `GND` for a rail.

The tools compare the last path element. `tools/gen_sch.py` checks each sheet's connectivity as it draws it, checks the hierarchy against `design.py`, and checks the written netlist against `design.py` pin for pin.

| Page | Sheet | Contents |
|---|---|---|
| 1 | root | the block diagram: rp-core <-> fujinet (USB_DP / USB_DM, RUN_CTL, BOOTSEL_CTL, S3_EN), fujinet <-> usb (S3_TXD / S3_RXD, S3_EN, S3_IO0); notes |
| 2 | `cart-bus` | the 30-finger edge and the RP2354A's GPIO unit row for row: A0-A13 and D0-D7, each one straight wire through its 330R; the console-5V sense divider (GP26), activity LED (GP25), self-test (GP22) and debug TX (GP27) pads |
| 3 | `rp-core` | the RP2354A's core unit: a capacitor at every supply pin, Raspberry Pi's regulator corner, crystal, SWD, RUN / BOOTSEL / RESET (the BAT54C to S3 EN), the USB 27R pair out to the S3 |
| 4 | `fujinet` | ESP32-S3-WROOM-1-N16R8, its EN RC and buttons, microSD, WS2812 |
| 5 | `usb` | USB-C, USBLC6-2SC6, CP2102N, esptool's auto-program pair |
| 6 | `power` | TPS2116 power mux (USB first, console 5 V second), the S3's AP63203 buck, the RP's AP2112K LDO, rail test pads |

## Edge connector

The Emerson cartridge port carries **A0-A13, D0-D7, +5V and GND only**: no R/W, clock, OPREQ or reset.
- **A12 (pin 30)** is the 2650's A12, wired as the ROM's active-low chip select.
- **A13 (pin 1)** is the 2650's A13, wired as the ROM's A12: it picks the 4K block.
- A14 is not on the connector, so `$4000` / `$6000` alias the two blocks.

| Pin | Signal | Face | Board net | Pin | Signal | Face | Board net |
|---|---|---|---|---|---|---|---|
| 1 | A13 | parts (TV) | 330R -> GP13 | 2 | GND | label | GND |
| 3 | D3 | parts | 330R -> GP17 | 4 | +5V | label | CONS_5V -> TPS2116 VIN2 |
| 5 | D4 | parts | 330R -> GP18 | 6 | A0 | label | 330R -> GP0 |
| 7 | D5 | parts | 330R -> GP19 | 8 | A1 | label | 330R -> GP1 |
| 9 | D6 | parts | 330R -> GP20 | 10 | A2 | label | 330R -> GP2 |
| 11 | D7 | parts | 330R -> GP21 | 12 | A3 | label | 330R -> GP3 |
| 13 | D0 | parts | 330R -> GP14 | 14 | A4 | label | 330R -> GP4 |
| 15 | D2 | parts | 330R -> GP16 | 16 | A5 | label | 330R -> GP5 |
| 17 | D1 | parts | 330R -> GP15 | 18 | A6 | label | 330R -> GP6 |
| 19 | NC | parts | -- | 20 | A7 | label | 330R -> GP7 |
| 21 | NC | parts | -- | 22 | A8 | label | 330R -> GP8 |
| 23 | NC | parts | -- | 24 | A9 | label | 330R -> GP9 |
| 25 | GND | parts | GND | 26 | A10 | label | 330R -> GP10 |
| 27 | GND | parts | GND | 28 | A11 | label | 330R -> GP11 |
| 29 | NC / GND | parts | -- (unconnected) | 30 | A12 (/CE) | label | 330R -> GP12 |

**Sources:**
- **Contact count and pitch:** the Emerson ADV-1 service manual (Service Publication #66-82) p.11: E1 "Edge Connector 15 Pcs. x 2 (2.54 Pitch), gold plating".
- **Pinout and faces:** the Digitpress Arcadia 2001 FAQ v2.7 (Ward Shrake). Its odd row is "Component side ... (This side faces the TV.)" and its even row "Solder side ... front label side. (This side faces the player.)".
- **Second pinout:** Jay Tilton's 1998 "arcacart" page (Deathskull archive). It agrees on every signal pin. Tilton uses the ROM's names, so his pin 1 "A12" is the CPU's A13 and his pin 30 "/Enable" is the CPU's A12.
- **Pin 29:** NC in Digitpress, GND in Tilton. It is left unconnected here, which is safe either way.

`tools/audit/edge_orientation.py` checks the footprint and the netlist against both tables.

**Geometry (`tools/edge_geom.py`, PROVISIONAL):**
- the odd pins on F.Cu (the parts face, toward the TV) and the even pins on B.Cu (the label face), pin 2 directly behind pin 1;
- 2.54 mm pitch, 1.8 x 7.5 mm fingers starting 0.5 mm from the edge;
- a 40 mm tab ("four centimeters", Digitpress) with 45-degree shoulders;
- no part closer than 20.5 mm to the edge;
- **pin 1 at the left seen from the parts face.** Both sources draw it there, but neither says whether its drawing has the edge up or down.

## RP2354A pin map

Exactly `arcadia_cart.h`. `tools/check_nets.py` reads it from fujinet-firmware `origin/master` and checks every pin.

| GPIO | Net | Goes to |
|---|---|---|
| 0-13 | RP_A0-13 | 330R -> edge A0-A13 (GP12 = A12, the chip select: `A12_PIN`) |
| 14-21 | RP_D0-7 | 330R -> edge D0-D7 (`D0_PIN 14`) |
| 22 | SELFTEST | test pad (the header's "future self-test trigger") |
| 25 | RP_LED | 680R, red LED (`PICO_DEFAULT_LED_PIN`) |
| 26 | VSENSE | console 5 V through 10k / 15k (3.0 V at 5 V), 100 nF; ADC0, not 5 V tolerant |
| 27 | DBG_TX | test pad (the header's "future debug UART TX"), 3.3 V |
| 23, 24, 28, 29 | -- | not connected |
| USB | RP_USB_DP / DM | 27R -> the ESP32-S3's USB host (IO20 / IO19), on the board |
| RUN, QSPI_SS | | 10k pull-ups; RESET / BOOTSEL buttons; 1k from S3 IO4 / IO5 |

**The bus pins:**
- GPIO0-25 on the QFN-60 are FT (5.5 V tolerant while IOVDD is 3.3 V: RP2350 datasheet Table 1683).
- IOVDD comes from its own fast LDO off the cart's +5V, so it rises with the console's rail.
- There is no buffer. The firmware drives D0-D7 while A12 is low and releases them otherwise, exactly as it does on a plain Pico today.
- The 330R bounds the current:
  - into a pad while IOVDD rises;
  - in the overlap after A12 rises;
  - into a console that is off (`tools/audit/margins.py`).

## ESP32-S3 pin map

`include/pinmap/fujiversal-arcadia.h` (SD 38-41, UART0 43/44, LED strip 48), plus what every on-cart S3 board adds:

| S3 pin | Net | Goes to |
|---|---|---|
| IO19 / IO20 | USB_DM / USB_DP | the RP2354A's USB through its 27R (the S3 is the host) |
| IO38 / 39 / 40 / 41 | SD_MOSI / SCK / MISO / CS | microSD (SPI), 10k pull-ups on CS, DO, DAT1, DAT2 |
| IO42 | SD_CD | card detect, 10k pull-up (low = card in) |
| IO48 | LED_STRIP | 330R -> WS2812B-2020 (on +5V; VIH 2.7 V takes 3.3 V data) |
| TXD0 / RXD0 | S3_TXD / S3_RXD | CP2102N |
| IO4 / IO5 | RUN_CTL / BOOTSEL_CTL | 1k -> RP RUN / QSPI_SS: the S3 can reset the RP into its USB boot ROM |
| EN / IO0 | S3_EN / S3_IO0 | EN RC (10k / 1 uF), the buttons, RESET (through the BAT54C), the auto-program pair |

## Power

| Rail | Source | Feeds |
|---|---|---|
| `CONS_5V` | edge pin 4 (the console's 7805) | TPS2116 VIN2, the VSENSE divider |
| `VBUS` | USB-C (USBLC6, 1 uF + 100 nF) | TPS2116 VIN1 (priority), CP2102N VBUS sense |
| `+5V` | **TPS2116 mux**: VBUS above 3.96-4.64 V first (MODE on VIN1, PR1 33k / 10k), else the console | the buck, the RP LDO, the WS2812 |
| `+3V3` | AP63203 3.3 V / 2 A buck | ESP32-S3, CP2102N, microSD |
| `+3V3_RP` | AP2112K-3.3 LDO | every RP2354A supply pin (IOVDD x6, QSPI_IOVDD, USB_OTP_VDD, ADC_AVDD, VREG_VIN, VREG_AVDD through 33R) |
| `DVDD` | RP2350 core SMPS (3.3 uH) | RP core, 1.1 V; a capacitor at each of its three pins |

**Mux behaviour:**
- **No back-feed:** the mux blocks reverse current both ways. A cart on USB never powers a console that is off.
- **Switchover:** break-before-make (~8 us); +5V's bulk carries the cart through it.

**Load:**
- **Console without USB: ~145 mA average, ~370 mA peak** at 5 V (`margins.py`).
- The ADV-1 runs from a 12 V / 0.5 A adapter, with the console rated 580 mA max (service manual p.1), so the cart adds 25-64 %.
- **Prefer USB-C power during play.** Bring-up step 3 checks the 7805 and the adapter with the cart drawing from the console.

## Layout

- **Stack (4 layers, JLC04161H-7628):**
  - F.Cu: signals and GND pour;
  - In1: GND plane;
  - In2: +5V plane with a +3V3 island (the S3 band along the top, and a strip down the right edge to the buck), a +3V3_RP island under the RP and its LDO, and a DVDD island under its core;
  - B.Cu: signals and GND pour.
  - Inner planes stop above the finger field. The finger field is a rule area on both faces (fingers only).
- **Placement:** Fujiversal-Atari2600 Rev1's, mirrored left to right, because the Arcadia's +5V, A13 and data fingers sit at the pin-1 end.
  - **Top-left:** the USB-C on the top edge, with the microSD on the left edge under it (both behind shell notches).
  - **Top-middle:** the CP2102N.
  - **Top-right:** the ESP32-S3, its antenna flush with the top edge over a copper-free band.
  - **Left column:** the four buttons.
  - **Bottom-left:** the TPS2116 by the +5V finger.
  - **Centre:** the RP2354A at 90 degrees, its address side facing the address fingers.
  - **Series resistors:** the address 330Rs in two staggered rows under the RP, the data 330Rs in a column east of it.
  - **Bottom-right:** the buck.
  - **Band above the fingers:** a parts-free band between the shell bottom and the fingers carries the buses.
- **RP2350 regulator corner:** Raspberry Pi's own RP2350A minimal-design layout (MIT, `tools/RPI-MINIMAL-LICENSE.txt`), grafted at the RP and turned with it.
- **Deterministic copper:** two pieces are drawn rather than left to the router.
  - The +5V finger's neck has a via straight into In2's CONS_5V island under the mux.
  - The TPS2116 (0.5 mm pitch, turned 270 degrees) gets its under-body joins drawn (`gen_pcb.mux_link`, Studio II's): VOUT 2 to VOUT 7, MODE to VIN1 for priority mode, and VOUT's stub to its +5V via just above the island.
- **Rev0 compromises, measured by `layout_checks`:**
  - The RP's DVDD 23 / 39 and IOVDD 20 capacitors sit in the south-west column, 11-14 mm from their pins. They reach the pins through the In2 DVDD / +3V3_RP islands, with a via at every pin (as on 2600 Rev1). At the pins they walled in the east side's escapes (RUN, SWCLK, D3).
  - The CP2102N's 100 nF is 6.2 mm from VDD, through the +3V3 island.

## Parts

Every part is JLCPCB-assemblable. `FujiNet-Arcadia-Rev0-BOM.csv` has every line with its MPN, manufacturer and LCSC code. Run `python3 tools/audit/sourcing.py` on order day.

**Stock warning (2026-10-28, `docs/sourcing.md`; triage in `docs/design-review-rev0.md`):** two lines are short at JLCPCB.
- **U1 RP2354A (C41378174):** JLCPCB 0, LCSC 158.
  - Buy them into the JLCPCB parts inventory first (Parts Manager, "Order parts", from LCSC).
  - Or use the RP2354B (C39843328, JLCPCB 62), which is a re-layout (QFN-80).
- **L1 AOTA-B201610S3R3-101-T (C42411119), the RP2350 core inductor:** JLCPCB 0 and LCSC 0.
  - The alternate is TDK VLS201610HBX-3R3M-1 (C695624, JLCPCB 377, same 2016 size).
  - Raspberry Pi's minimal design specifies the polarity-marked AOTA, so substituting is a decision to make deliberately.
  - Otherwise consign it.

## Ordering

`exports/jlcpcb/ORDER-JLCPCB.md`, generated with the board's own numbers:
- 4 layers, 1.6 mm, ENIG, gold fingers with a 30-degree bevel;
- Standard PCBA, top side;
- `BOM-JLCPCB.csv` and `CPL-JLCPCB.csv`, whose rotations and origins are measured against each LCSC part's EasyEDA footprint (`tools/audit/jlc/`).

**Not before the edge is verified.**

## Firmware changes this board needs (not made here)

The board needs these changes in a fujinet-firmware PR off master:
1. `pico/arcadia/firmware/boards/fujiarcadia_rp2354.{cmake,h}`: `PICO_PLATFORM rp2350`, 2 MB stacked flash, an RP2350 clock. Model it on `fujicade_rp2354` (branch `astrocade-rp2354-board`).
2. A VSENSE (GP26) serve gate in `arcadia_cart.c`: never drive D0-D7 while the console is off (the cart on USB). Astrocade's `SERVE_MASK` does this.
3. Turn the bus pins' pulls off (RP2350-E9), and pick the D0-D7 drive strength.
4. `include/pinmap/fujiversal-arcadia.h`: `PIN_RP2040_RUN` 4, `PIN_RP2040_BOOTSEL` 5, `PIN_CARD_DETECT` 42. Also add the `pico_*` keys in `platformio-fujiversal-arcadia.ini`, so the S3 embeds the RP image and flashes it over PICOBOOT.
5. Optional: on VSENSE falling (console off with the cart on USB), go back to CONFIG. Today only RESET or a power cycle does.

`tools/check_nets.py` prints a NOTE line for 1 and 4 until they are done.

## Questions for fozztexx

Photos next to a ruler, taken square-on, answer most of these:
1. **Pin 1 (critical).** Hold the cart with the label toward you and the contacts down. Counting from the left on the label face, which finger connects to the ROM's VCC pin, and which to its GND pin? A continuity beep or a clear photo of both PCB faces is enough. Also: the ROM's part number.
2. **Fingers.** The count per face, the pitch, each finger's width and length, the distance from the board edge to where each finger starts, and whether the edge is bevelled. The board thickness at the fingers.
3. **PCB outline.** Overall width x height, the width at the contact tab, and the tab depth if the board steps in. Corner shapes and notches. Each hole's diameter and position, measured from the contact edge and from the left side.
4. **Shell, short or long (which one is his?):**
   - the inside cavity's width x height x depth;
   - how the board is held (posts, ribs, screws) and where;
   - the free height above the board on each side;
   - the wall thickness at the top and side edges, for the USB-C and microSD notches.
5. **Insertion depth:** how far the board goes into the console slot, from the contact edge to where the shell stops.
6. **Optional:** a photo of a cart seated in the console, from the front.

When the numbers arrive:
1. Enter them in `tools/edge_geom.py`, and the hole positions in `HOLES`.
2. Run `LAYOUT=1 tools/build_all.sh`.
3. Set `VERIFIED = True` only once pin 1's end is confirmed.

## Bring-up checklist

1. **The pin-1 check above, on paper, before any board goes into a console.**
2. **Rails, with no console:** USB-C only. Check +5V, +3V3 and +3V3_RP at the test pads, and DVDD at C_VOUT. The RP enumerates to the S3, and the WS2812 lights.
3. **The console's supply:** the cart in a console, no USB. Measure CONS_5V under WiFi load and feel the 7805; then add USB and check the mux hands over (TP_5V).
4. **First flash of the RP:** SWD pads (SWCLK, SWDIO, GND) with a Raspberry Pi Debug Probe. After that the S3 re-flashes it over PICOBOOT.
5. **The bus:** burn nothing. The `fujitest` client served by the RP shows the FujiNet's SSID / IP on the TV (M1 in `pico/arcadia/README.md`).
6. **Console off with USB on:** confirm D0-D7 stay released once firmware change 2 is in. Probe a data finger.

## Regenerating

You need KiCad 10 and Python 3 with numpy. For `LAYOUT=1` you also need Java and Freerouting 2.4.1 (`~/.local/share/freerouting/freerouting-2.4.1.jar`). `check_nets.py` reads fujinet-firmware from `$FUJINET_FIRMWARE` (default `~/Workspace/fujinet-firmware`) at `$FUJINET_FIRMWARE_REF` (default `origin/master`).

```sh
tools/build_all.sh                 # schematic, ERC, check_nets, BOM / PDF (keeps the routed board)
LAYOUT=1 tools/build_all.sh        # + place, route, DRC, the JLCPCB package and the fab gates
tools/audit/run_sch_audit.sh       # kicad-happy schematic stage (analysis/, gitignored)
tools/audit/run_pcb_audit.sh       # kicad-happy PCB stage
```

Everything is generated from `tools/design.py` (the circuit), `tools/sch_layout.py` (the drawing), `tools/placement.py` (the layout) and `tools/edge_geom.py` (the edge). Edit those, never the KiCad files.

**Pipeline provenance:**
- **Fujiversal-Atari2600 Rev1:** the RP2354A graft, the board generator, the router chain.
- **FujiNet-StudioII Rev0:** the power and USB circuit, the export with the measured JLC CPL, `check_fab`, `check_gerbers` (including the plated-hole vs inner-pour check), the layout checks.
