# FujiNet-Astrocade Rev0 Design Review

**Project:** FujiNet-Astrocade-Rev0 (KiCad 10, generated from `tools/design.py` + `tools/sch_layout.py`; since Part 3 a root board map + 5 wired sheets)
**Date:** 2026-10-02 (Parts 1, 2); 2026-10-09 (Part 3: the wired redraw and a re-audit); 2026-12-03 (Part 4: the pre-pilot audit); 2026-12-16 (Part 5: Rev1, at the end)
**Baseline:** commit `12ffcc1` (the first Rev0: RP2354A + ESP32-S3, 6-layer, autorouted, never audited against datasheets)
**Analyzers:** kicad-happy 2.2.1:
- `analyze_schematic.py`
- `simulate_subcircuits.py` (ngspice, 16/16 pass)
- the Deep Review pass: `analysis/deep_review.json`, 19 findings, evidence gate 19/19 verified
- the PCB / cross-domain / EMC / thermal / gerber analyzers (Part 2)

Project checks:
- `tools/check_nets.py`: 182 netlist-vs-firmware checks
- `tools/check_sch_layout.py`: 373 pins, drawn netlist == design.py (replaced in Part 3 by `gen_sch.py`'s netlist parity + `tools/nets.lock`)
- KiCad ERC (`--severity-all`)

## Overview

All-in-one Astrocade cassette cartridge:
- An **RP2354A** (RP2350A + 2 MB flash, QFN-60) sits directly on the console's 5 V bus and serves the 8K cart window and the FujiNet mailbox.
- An **ESP32-S3-WROOM-1-N16R8** runs FujiNet and is the RP's USB host.
- **USB-C** (CP2102N) and **microSD** are the external ports.
- Power is the console's +5V, diode-ORed with USB VBUS. An AP63203 buck makes +3V3; an AP2112K LDO makes the RP's own +3V3_RP.

## Previous Review Delta (baseline -> this revision)

| Status | Item |
|---|---|
| **Fixed** | **RP pads unpowered while the console drives 5 V on them.** IOVDD came from the buck: 4 ms soft-start after UVLO, while the RP2350 FT pads take 5.5 V only "provided IOVDD is powered to 3.3 V" (DS p.1332). Every RP supply pin is now on +3V3_RP from an AP2112K. In dropout it tracks the console rail as that rail rises. |
| **Fixed** | **WS2812B-2020-V6 on +3V3**, against a datasheet VDD of 3.7-5.3 V (the "3.3 V-rated V6" claim was wrong). Now on +5V; VIH 2.7 V still takes the 3.3 V data. |
| **Fixed** | **No VBUS decoupling** at the USB-C (kicad-happy UC-001): 1 uF + 100 nF added. |
| **Fixed** | **RP activity LED at ~0.45 mA** (1k from 3.3 V into a 2.85 V green LED): 330R. |
| **Fixed** | **CP2102N exposed pad had 4 of the 9 recommended thermal vias** (TV-001): `fanout.py` plans a 3x3 array (Part 2). |
| **Fixed** | **No fiducials** (FD-001, high): FID1-3. |
| **Fixed** | **microSD card-detect polarity** was an open bring-up item. The TF-015 drawing has the CD switch closing to the shell with a card in: SD_CD low = card present. |
| **Fixed** | **Schematic unreadable**: shelf-packed symbols, a global label on every pin, no wires. It is redrawn: block-diagram root with hierarchical pins, power symbols, wired clusters, design notes. |
| **New** | **Test pads**: TP6 RUN, TP7 BOOTSEL, and the three rails (TP8 +5V, TP9 +3V3, TP10 +3V3_RP). |
| **New** | The tooling checks `design.py` pin numbers against the symbols on every build (RP2354A, ESP32-S3). It also checks the drawn netlist against `design.py`, pin for pin. |
| Kept | Topology: RP directly on the bus, no level shifters, firmware-gated by /CCS and VSENSE (user decision, re-justified below). |
| Kept | SS34 diode-OR. There is no 5 V logic, so the ~0.38 V drop is harmless (headroom below); no P-FET. |
| Open | **Read timing:** the console decoder's /CCS delay is unpublished; the ~590 ns M1 budget assumes 100 ns (bring-up scope item). |

## Critical Findings

None open. Every finding that needed a design change was fixed (above). The remaining items need a bench: console power-up ramp, /CCS timing, blade reach. They are on the README bring-up checklist.

## Component Summary

93 components:
- 6 ICs: RP2354A, ESP32-S3, CP2102N, UMH3N, AP63203, AP2112K
- 37 capacitors, 21 resistors + 1 array
- 8 diodes/LEDs, 2 inductors, 1 crystal
- 3 connectors: Astrocade edge, microSD, USB-C
- 4 switches, 10 test pads

There are 40 unique BOM lines, 74 design nets and 52 no-connects. MPN and LCSC coverage is 100 % on placed parts. JLCPCB stock was checked 2026-10-02 for every LCSC code; all are in stock:
- RP2354A C41378174: 6,980
- ESP32-S3-WROOM-1-N16R8 C2913202: 28,205
- AP2112K-3.3TRG1 C51118: 38,648
- AOTA-B201610S3R3 C42411119: 3,308
- TL3342F160QG C2886898: 1,892

## Power Tree

```
edge 25 CONS_5V --[D7 SS34]--+
                             +--> +5V --> U5 AP63203 buck 3.3 V/2 A (6.8 uH, 3x22 uF in, 2x22 uF out) --> +3V3: ESP32-S3, CP2102N, microSD
USB-C VBUS ----[D8 SS34]-----+        |
 (1 uF + 100 nF, ESD5Z)               +--> U6 AP2112K-3.3 --> +3V3_RP: RP IOVDD x6, QSPI_IOVDD, USB_OTP_VDD, ADC_AVDD,
                                      |                                 VREG_VIN, VREG_AVDD (33R/4.7 uF) --> RP core SMPS --> DVDD 1.1 V
                                      +--> D3 WS2812B-2020
VSENSE = 0.6 x CONS_5V (sensed before the OR diode) -> RP GP26: the firmware serves the bus only with the console powered
```

Headroom (`tools/audit/por_window.py`): at a 4.75 V console rail, +5V is 4.37 V. The margins are 0.57 V to the buck's 3.8 V VIN minimum, 0.82 V to the LDO's 3.55 V, and 0.67 V to the WS2812's 3.7 V.

LDO start-up: +3V3_RP carries 21.3 uF, and the AP2112K's short-current limit is 50 mA (fold-back, at VOUT = 0). So a hot-plug step would take up to 1.4 ms. On a normal console power-up the rail ramps on a millisecond scale: following 1 V/ms needs 21 mA, so +3V3_RP tracks CONS_5V minus the diode drop. That is the property the FT pads need. It is a bring-up scope item (checklist 2).

## Analyzer Verification

- **Netlist.** `check_sch_layout.py` exports the netlist with kicad-cli. All 373 `design.py` pins sit on the named net (52 NC pins unconnected).
- **ERC.** 0 violations with `--severity-all`.
- **Firmware.** `check_nets.py`: 182/182 against `astrocade_cart.h`, `fujicade_rp2354.h` and `fujiversal-astrocade.h` (fujinet-firmware branch `astrocade-rp2354-board`), plus the Tilton edge map. It also checks the RP rail, the LDO, the OR diodes, the buck and the WS2812 supply.

### Component Pinout Verification (manufacturer PDFs)

| Ref | Part | Verified against | Status |
|---|---|---|---|
| U1 | RP2354A QFN-60 | RP2350 datasheet pin tables; `gen_sch.verify_pin_tables()` on every build | Verified |
| U2 | ESP32-S3-WROOM-1 | Espressif pin definitions p.11-12 | Verified |
| U3 | CP2102N QFN28 | Silicon Labs pin definitions p.28 (VREGIN = VDD = +3V3, VBUS = sense) | Verified |
| U4 | UMH3N | JCET p.1 (two DTC143T), inner-circuit figure | Verified, medium (figure, not text) |
| U5 | AP63203WU | Diodes pin descriptions p.2 | Verified |
| U6 | AP2112K-3.3 | Diodes pin descriptions p.4 | Verified |
| D2 | BAT54C | SOT-23 diagram p.1 (common cathode pin 3) | Verified, medium |
| D3 | WS2812B-2020-V6 | Worldsemi p.3 (1 DO 2 GND 3 DI 4 VDD; VDD 3.7-5.3 V) | Verified |
| J2 | TF-015 | SOFNG drawing p.1 (pins 1-8, CD switch table) | Verified |
| J1 | Astrocade 26-contact edge | Tilton table (ballyalley) + `tools/audit/edge_orientation.py` on the generated board | Verified |
| Y1, passives | ABM8-272-T3 (CL 10 pF), KT-0603G (VF), SS34, ESD5Z5.0 | LCSC datasheets | Verified where it matters |

## Deep Review (19 findings, all evidence-verified)

- **Power:** the LDO rail and its ramp behaviour; supply order (VREG_VIN with VREG_AVDD, p.402); diode-OR headroom.
- **I/O:**
  - WS2812 supply.
  - VSENSE: 2.85-3.30 V for a 4.75-5.5 V console rail on the plain ADC pad GP26; reads high down to 3.6 V.
  - /CCS pull-up: about 0.3 mA into a dead console; the firmware gate keeps D0-D7 off it.
  - Card-detect polarity.
- **Timing:** Z80 at 1.79 MHz. The RP must drive D0-D7 within about 588 ns of /CCS for an M1 fetch, 867 ns for a read (about 88 RP clocks at 150 MHz). The console decoder delay is assumed (`tools/audit/timing_margins.py`).
- **Pinouts and mechanics:** as in the table above; land 1 east on B.Cu.

## Signal Analysis Review

- **Regulators:**
  - U5 AP63203: switching, +5V to +3V3, fixed.
  - U6 AP2112K: LDO, +5V to +3V3_RP, fixed.
  - The RP2350 core SMPS (3.3 uH) makes DVDD.
- **Dividers** (SPICE):
  - R9/R10 VSENSE: 0.600.
  - R19/R20 VBUS_SNS: 0.681 (3.41 V at 5 V into the CP2102N VBUS pin).
- **RC:** R14/C21, S3 EN delay, 15.9 Hz (SPICE 15.88 Hz).
- **Crystal:** 12 MHz ABM8-272-T3, 2 x 15 pF, 1k series on XOUT; CL 10.5 pF against 10 pF rated.
- **Protection:**
  - ESD5Z5.0 on D+, D- and VBUS at the USB-C; CC 5.1k x2 (UFP).
  - No ESD on the console edge: no Videocade has any, and the RP2350 FT pads carry enhanced ESD protection (DS p.1332).
  - The microSD sits inside the shell.
- **SPICE:** 16/16 pass:
  - 2 dividers, 1 RC, the crystal load, 3 protection devices
  - 7 decoupling networks: +3V3_RP z_min 4.4 mOhm, DVDD 5.4 mOhm
  - 2 inrush models

### Decoupling

| Rail | Caps |
|---|---|
| +3V3_RP | 9 x 100 nF (one per supply pin) + 4.7 uF VREG_VIN + 10 uF bulk + 1 uF LDO out |
| DVDD | 3 x 100 nF + 4.7 uF (regulator corner, Raspberry Pi layout) |
| VREG_AVDD | 33R + 4.7 uF |
| +3V3 | 2 x 22 uF buck out, 22 uF + 100 nF S3, 10 uF microSD, 4.7 uF + 100 nF CP2102N |
| +5V | 3 x 22 uF + 100 nF buck in, 1 uF LDO in, 100 nF WS2812 |
| VBUS / CONS_5V | 1 uF + 100 nF / 100 nF |

## False Positives / Reviewer Overrides (`.kicad-happy.json`)

| Finding | Disposition |
|---|---|
| VM-001 5 V / 3.3 V crossing | Intentional. The RP2350 FT pads take 5.5 V with IOVDD powered, and IOVDD is the tracking LDO rail. The console only reads the cart; the RP's 3.3 V outputs meet the Z80's TTL VIH. |
| RS-001 VBUS_SNS "no source" | A divider node into the CP2102N VBUS sense pin |
| PU-001 U3 CHREN | Charger-detect output, left open as in the DevKitC-1 |
| LB-001 x9 "multiple labels" | A hierarchical label and its sheet pin: how the root block diagram wires the sheets (x8 since Part 3; the analyzer names those nets by sheet uuid, `/2207b269-.../S3_EN`, where KiCad's netlist says `/S3_EN`) |
| CG-AUD J1, EP-AUD J1/J2 | Console-defined pinout (3 GND); no ESD on a console bus; microSD inside the shell |

## Not Performed / Review Limits

- **Lifecycle audit:** no distributor API keys. JLC stock was queried directly.
- **Impedance control:** none. USB is Full-Speed on every endpoint (RP2350, ESP32-S3, CP2102N: 12 Mb/s), and the bus runs at 1.79 MHz.
- **Bench-only items** (README checklist):
  - console power-up ramp vs +3V3_RP
  - /CCS-to-data timing with the real decoder
  - blade reach vs the escape holes
  - console 5 V headroom under WiFi bursts

## PCB Layout, Cross-Domain, EMC, Thermal, Gerbers (Part 2)

**Board.** `FujiNet-Astrocade-Rev0.kicad_pcb` is generated by `tools/gen_pcb.py` + `tools/placement.py` and routed by `tools/build_all.sh`:
- crystal + VBUS pre-routed and locked
- Freerouting 2.4.1, 25 passes x 2 rounds
- `drc_fix`, then the A* finisher with rip-up
- DRC-gated tidy, GND stitching, return vias at USB/crystal/SWCLK layer changes where DRC allows
- `check_vias.py`

It has 833 track segments (2.14 m) and 379 vias:
- 365 at 0.6/0.3
- 8 at 0.45/0.25: the USB-C pad ties and some router vias
- 3 at 0.5/0.25: under the RP
- 3 at 0.8/0.4: power

**Gates.**
- KiCad DRC (`--schematic-parity`, on the saved zone fills): **0 errors, 0 unconnected, 0 parity**. 76 warnings remain: silkscreen cosmetics plus 1 copper sliver.
- `check_vias.py`: 0 vias touching a pad or a track of another net.
- `check_nets.py`: 182/182.

### Stack-up: 4 layers tried first (user request), 6 layers used

The 4-layer board was F.Cu / In1 GND / In2 power (+3V3 with the +3V3_RP and DVDD islands) / B.Cu. B.Cu is forbidden over the south 16.5 mm, where the console blade wipes.

| Attempt | Freerouting result (KiCad unconnected) | After the A* finisher |
|---|---|---|
| 4 L, bus pre-routed with A* | 13 | 12, not converging |
| 4 L, Freerouting only | 7 | 12 after 55 min of rip-up, stopped |
| 6 L, Freerouting only | 6 | 4 (RP2354A pins CA7/CA8/CD1/CD4) |
| 6 L, +3V3_RP moved out of the PWR net class, USB-C ties locked | **1** | **0** |

Two findings along the way changed the tooling. Neither was a placement problem.

- **Pre-routing the bus pin by pin walls in the 0.4 mm QFN.** A* tracks laid one pin at a time left every other bus net with no path, on 4 and on 6 layers alike. The bus is now left to Freerouting.
- **A net-class clearance on a supply that touches a 0.4 mm-pitch IC is a routing hazard.**
  - Putting `+3V3_RP` in the PWR class (0.2 mm clearance, 0.5 mm track) made every IOVDD pin and its fan-out stub demand 0.2 mm from the neighbouring signal pins. Four bus pins were boxed in.
  - The RP rail carries about 60 mA, so it is back in Default.

### Analyzer runs (kicad-happy 2.2.1)

| Analyzer | Result |
|---|---|
| `analyze_pcb.py --full --proximity` | dispositioned below |
| `cross_analysis.py` | 2 findings (PS-002 info) |
| `analyze_emc.py` | 37 findings (8 error-class, all dispositioned below) |
| `analyze_thermal.py` | score 97/100, board dissipation 0.28 W; 1 warning (TS-003, below) |
| `simulate_subcircuits.py` | 16/16 pass |
| `analyze_gerbers.py` (exported zip) | 0 errors; GR-002, GR-004 (below) |
| lifecycle audit | not run (no distributor API keys) |

### Layout findings and dispositions

| Finding | Disposition |
|---|---|
| FD-001 no fiducials (baseline, high) | **Fixed.** FID1-3 sit in three corners, each with a 1.6 mm copper/track keep-out ring so the mask opening never meets the GND pour. |
| TV-001 CP2102N EP 4/9 vias (baseline) | **Fixed.** 3x3 thermal array (`fanout.EP_ARRAYS`). Via-in-pad is acceptable because JLC 6-layer boards are epoxy-filled and capped. |
| VP-001 via in pad (C13, C7, R4, SW2-4, R18, D6, C19, R10, C9, C4) | **Fixed, and the cause is in the tooling.** `stitch_gnd` dropped GND grid vias into pads, because KiCad's DRC accepts a same-net via in a pad. Worse, on load KiCad *re-nets* a via that sits inside a pad of another net: a GND via in a +3V3_RP pad becomes a +3V3_RP via and passes DRC. `stitch_gnd` now keeps 0.5 mm off every SMD pad, and the new `tools/check_vias.py` gates the board-file nets. |
| UBRG_DP / UBRG_DM unroutable at the USB-C | **Fixed.** The receptacle's interleaved pads (B6 A7 A6 B7, 0.5 mm) are joined by locked copper (`gen_pcb.usb_c_ties`): D+ loops on F.Cu, D- drops through two staggered 0.45/0.25 vias to B.Cu. |
| Starved thermal on J1 GND land 13 (DRC) | **Fixed.** The blade rule area clips the B.Cu pour around the escape hole; `.kicad_dru` `j1_gnd_spokes` accepts one spoke there (the lands are fed through their plated holes). |
| RP-001 missing GND via within 1.0 mm of a layer change (USB_DP/DM, UBRG_DP/DM, XOUT, SWCLK; plus about 20 slow nets) | **Partly mitigated, accepted.** `tools/stitch_transitions.py` adds GND return vias where DRC allows. Of the 18 signal vias on those nets, 7 have a GND via within 1.0 mm, 13 within 2.0 mm, and the worst is 4.3 mm away; the dense USB-C and QFN areas leave no legal spot closer. Every USB link here is Full-Speed (RP2350, ESP32-S3 host, CP2102N: 12 Mb/s), XOUT is a 12 MHz crystal drive, SWCLK is debug-only, and the bus runs at 1.79 MHz. Worth an EMC pre-scan if the cart is ever certified. |
| GP-001 XIN 94 % reference coverage over 14.7 mm | Accepted. The XIN run joins the RP pin, the crystal and its load cap on F.Cu over the In1 GND plane; the 6 % is the crystal pad / via area. The regulator-corner copper is Raspberry Pi's. |
| DC-002 no decoupling near U4 (high) | False positive: UMH3N is a transistor pair with no supply pin. |
| KO-001 FID1-3 inside a keep-out (high) | False positive: the keep-out rings exist *for* the fiducials (pads allowed, pour and tracks not). |
| PM-002 J2 courtyard 0.25 mm over the edge (high) | By design: the microSD slot exits the trailing edge, and the shell has the opening (`case/board-anchors.scad`). J3's courtyard also crosses the edge since the Post-layout change of 2026-10-13: its face stands 0.45 mm past it, per HRO. |
| DFM-001/002 0.1 mm annular ring | Accepted. The 0.45/0.25 vias are within JLCPCB's multilayer minimum (0.25 mm via / 0.15 mm drill). The rest of the board uses 0.6/0.3 (0.15 mm ring). |
| CC-002 0.15 mm neck-downs (CA0 etc.) | Freerouting neck-downs at the QFN-60 / QFN-28 pins; JLC multilayer minimum is 0.09 mm. |
| CK-001 XIN/XOUT on an outer layer, CK-003 SD_SCK near J2 | The crystal is a few mm from its pins over the GND plane; SD_SCK ends at the slot it clocks. |
| DC-001 S3 decoupling "moderately far" | C19/C20 sit beside the module's 3V3 pad column; the module carries its own decoupling. |
| TS-003 U6 AP2112K "Tj 96 C", TP-001 MLCCs near it | Analyzer's assumed load. With about 60 mA x (4.62 - 3.3) V = 79 mW at ~250 C/W, the rise is about +20 C (`tools/audit/por_window.py`). |
| SW-001 buck harmonics, CERT-001, WL-001 | Informational (AP63203 at 1.1 MHz; pre-certified ESP32-S3 module). |
| GR-002 "height varies 18 mm" across copper layers | The inner signal layers simply carry less copper than the outlined layers. Not a registration problem: all layers share one origin. |
| GR-004 paste 46 % of copper flashes | Copper flashes include 379 vias and the unpasted lands / test pads. |
| PS-002 +3V3_RP / VBUS "2 islands" | Fill fragments around vias, joined through vias; DRC reports 0 unconnected. |
| TE-001 test points 6 % of nets | By design: SWD, SELFTEST, DBG_TX, RUN, BOOTSEL and the three rails. |

### Gerbers and fab package

`exports/jlcpcb/FujiNet-Astrocade-Rev0-gerbers.zip` contains:
- F/In1/In2/In3/In4/B copper
- mask, paste and silk
- Edge.Cuts
- PTH and NPTH Excellon files with maps

`BOM-JLCPCB.csv` and `CPL-JLCPCB.csv` cover the 82 placed parts. Each carries an LCSC code, all in stock on 2026-10-02. The JLC rotation and origin corrections are measured against each part's EasyEDA footprint (`tools/audit/jlc/`, since 2026-10-13) and must still be checked in JLC's placement preview (README bring-up item 7).

### Mechanical

- **Outline and holes:** unchanged (96 x 58 mm, 4x M3).
- **Contact lands:** checked by `tools/audit/edge_orientation.py`.
- **Shell:** `case/FujiNet-Astrocade-Shell.scad` compiles in OpenSCAD with the regenerated `case/board-anchors.scad`; its existing non-manifold warning remains.

## Verdict

**Ready to order as a Rev0 prototype from JLCPCB** (6-layer, 1.6 mm, ENIG), with these gates:
- ERC 0
- DRC 0 / 0 / 0
- the 373-pin drawn-netlist check
- 182 firmware-contract checks
- the via-in-pad gate
- 19/19 evidence-verified datasheet findings

What CAD cannot settle is the README bring-up checklist:
- the console power-up ramp vs +3V3_RP
- /CCS-to-data timing with the real decoder
- blade reach vs the land escape holes
- 5 V headroom under WiFi bursts
- the JLC CPL rotation preview


## Part 3 (2026-10-09): the schematic redrawn wired, and a re-audit

**Scope.** The Part 1 schematic was readable but disconnected:
- every edge land and every RP2354A GPIO ended in a local label (65 on the cart sheet, each bus net labelled twice);
- the 15 RP decoupling capacitors stood in a row 84 mm above U1, each on its own power symbol;
- the root was a plain block diagram.

The later carts (2600 Rev1, 7800, SMS, 5200) are drawn by the SMS-lineage tools, and the schematic is now drawn the same way:
- `tools/sch_draw.py`, `sch_draft.py`, `sch_place.py` and `netlist.py` are ported from FujiNet-5200 Rev0;
- `tools/sch_layout.py` hand-draws each sheet.

**Unchanged:** the routed board, its copper and every part.
**Baseline:** master `1de56c1`.

### What changed

| | Part 1 / 2 | Part 3 |
|---|---|---|
| Sheets | `cart` (edge + the whole RP), `esp32`, `usb`, `power` | `cart-bus`, `rp-core`, `fujinet`, `usb`, `power`, one per board region, console side first; the RESET button and its BAT54C moved from `esp32` to `rp-core`, beside the RP's BOOTSEL as on the board |
| RP2354A | the stock symbol | `RP2354A_Split`: unit A = the 30 GPIOs (cart-bus), unit B = supplies / regulator / crystal / SWD / RUN / USB / QSPI (rp-core); pin names checked against the stock symbol on every build |
| The cart bus | labels on both ends | 22 straight wires, edge land -> GPIO, in the edge symbol's order (/CCS, A0-A12, D0-D7); not one crossing |
| Decoupling | a row of caps on power symbols | every supply pin wired out to its rail with its own cap beside it (the cap's role as `design.py` and `placement.py` record it) |
| Root | block diagram | the board outline turned edge-left at 2:1, each sheet's block over its region, the nine inter-sheet signals wired without a crossing |
| Every sheet | | the board turned edge-left (south -> left, north -> right, west -> top, east -> bottom); signals left to right from the console to the USB-C |
| References | declaration order | `tools/refs.lock` (key -> reference), seeded from the routed board: silk, BOM and CPL are unchanged |

Sheet-local nets now carry the new sheet names, and nets joined on the root are `/NET`:
- `/cart/CA0` became `/cart-bus/CA0`;
- `/cart/XIN` became `/rp-core/XIN`;
- `/esp32/S3_EN` became `/S3_EN`.

On the routed board, the renames were made by these tools:
- `tools/sync_pcb_nets.py` (new) renames the nets on the board itself. It maps every name by its last path element and refuses unless the map is one-to-one. Its self-check: with names cut to that element, the board text is unchanged.
- `tools/sync_pcb_sheets.py` re-points the footprint sheet links.
- `gen_pcb.configure_project()` rewrites the net-class patterns and the `.kicad_dru` rules.

`build_all.sh` now leaves the routed board in place by default (`LAYOUT=0`, as on the 5200). Before, a plain run re-placed and re-routed the board.

### Gates (all pass)

| Gate | Result |
|---|---|
| `gen_sch.py`: `Sheet.check` on every sheet | every connection a wire, each net one wired piece, no 4-way junctions, nothing overlapping; crossings: 0 on cart-bus, rp-core, fujinet and power; 1 on usb (the esptool auto-program pair: RTS and DTR leave the bridge side by side, as on the 5200) |
| board-mirror (`sch_place.py`) | Kendall tau 1.00 across and down on all five sheets |
| netlist parity | 74 / 74 nets, pin for pin, against `design.py` (kicad-cli netlist); the names frozen in `tools/nets.lock` (178) |
| `design.py` vs the Part 2 file | every reference: the same value, footprint, MPN, LCSC code, description and pin -> net map |
| KiCad ERC `--severity-all` | 0 |
| `check_nets.py` (firmware branch `astrocade-rp2354-board`, worktree `~/Workspace/fn-astrocade`) | 182 / 182 |
| the board after the re-link vs before | identical, apart from net names and the footprints' sheet links (`sync_pcb_nets` self-check, and a separate normalised diff) |
| KiCad DRC `--schematic-parity --severity-all --refill-zones` | 0 errors, 0 unconnected, 0 parity; 77 warnings, the same list at the same coordinates as the unchanged board gives under KiCad 10.0.7 (Part 2 counted 76 under 10.0.6): silkscreen, 1 copper sliver, 1 dangling via |
| `check_vias.py`, `edge_orientation.py` | 0 failures; land 1 east on B.Cu |
| fab package | `BOM-JLCPCB.csv`, `CPL-JLCPCB.csv` and the project BOM byte-identical; the 18 gerber / drill files identical but for KiCad 10.0.7's header, the date and the net-name attributes |

### Re-audit (kicad-happy 2.2.1, runs `analysis/2026-10-09_0752`, and `2026-10-09_0805-2` after the R9 / R10 change)

| Analyzer | Result |
|---|---|
| `analyze_schematic.py` | 53 findings, 0 error / 2 warning (PU-001 U3 CHREN, RS-001 VBUS_SNS: as Part 1) |
| `analyze_pcb.py --full --proximity` | 47 findings: the Part 2 set, same dispositions |
| `cross_analysis.py`, `cross_verify.py` | PS-002 x2 (info); cross_verify's 7 "orphans" are FID1-3 and H1-4 (board-only), its diff-pair / decoupling misses are naming artifacts (it looks for the short name on the board) |
| `analyze_emc.py` | 37 findings, risk score 35.5: identical to Part 2 (the copper did not change) |
| `analyze_thermal.py` | 97 / 100, 0.28 W; TS-003 U6 as Part 2 |
| `simulate_subcircuits.py` (ngspice) | 16 / 16 pass (VSENSE and VBUS_SNS dividers, EN RC, crystal, decoupling, inrush) |
| `analyze_gerbers.py` | GR-002, GR-004 as Part 2 |
| `fab_release_gate.py --strict` | 5 fails, all known: advanced DFM tier (0.1 mm via ring, JLC multilayer accepts it), no revision on the silkscreen (the board text reads "FujiNet Astrocade Rev0"; the gate wants a title-block rev), 93 vs 100 parts (FID1-3, H1-4), gerber layer extents (GR-002), the TS-003 thermal warning |
| lifecycle (`lifecycle_audit.py --only lcsc`) | no lifecycle status from LCSC (by construction); stock checked instead (`tools/audit/stock_check.py`) |
| Deep review (`tools/audit/make_deep_review.py` + `deep_review_gate.py`) | **25 / 25 verified**, 0 quarantined: the 19 Part 1 findings (citation pages updated to the current RP2350 datasheet revision) and 6 new ones |

**Datasheets.** `datasheets/` now holds all 36 MPNs (manifest.json), copied from the sibling carts. The PDFs are gitignored. The RP2354A's file is the 1380-page RP2350 datasheet. Two gaps remain:
- the Samsung MLCC files (CL05/CL10/CL21) are RoHS declarations, not datasheets, so capacitor DC-bias derating is not datasheet-backed;
- the Sunlord SWPA4030 PDF is a scan.

### New findings (Part 3)

The later carts' audits were compared with this board, item by item. Five new findings follow; the sixth new deep-review entry records the redraw's gates (above). None of the five is a short or a wrong pin. The first two deviate from the RP2350 datasheet.

| # | Severity | Finding | Evidence | Fix | Board impact |
|---|---|---|---|---|---|
| 1 | **warning** (if the RP2354A is A2 silicon); **fixed 2026-10-09** | **RP2350-E9 can hold VSENSE high in a switched-off console.** The serve gate is /CCS low AND VSENSE (GPIO26) high. The firmware configures VSENSE as a plain input, input enabled and no pulls (`main.c`). On an A2 die, a pad between VIL and VIH sources ~120 uA and holds near 2.2 V; only a pull of 8.2 k or less overcomes it. The 100k / 150k divider is a 60 k pull, so a USB-powered cart in a console being switched off can leave the gate open and drive D0-D7 into the dead bus whenever /CCS reads low. | RP2350 DS p.1367-1369 (E9; "Fixed by RP2350 A3"); `tools/audit/e9_vsense.py`: 60 k holds ~2.2 V > VIH 2.15 V; 10k / 15k = 6 k holds ~0.7 V | **Done (user decision):** R9 / R10 are 10k / 15k, the same 0.6 ratio, drawing 0.2 mA from CONS_5V. Before the LDO starts, GP26 can take up to ~0.1 mA through its clamp (`e9_vsense.py`), and +3V3_RP tracks the ramp. | value change only (R9, R10: same 0603 lands): the BOM changes, the CPL and copper do not |
| 2 | **warning** | **DVDD has no capacitor close to any pin.** The datasheet wants 100 nF at the two DVDD pins nearest the core regulator and 4.7 uF at the furthest. Here all three DVDD 100 nF sit by the regulator and reach the pins through the In4 DVDD island; the furthest pin (23) is 9.1 mm from the nearest DVDD cap. The 2600 Rev1 (same QFN-60) has 4.7 uF at pin 23. | RP2350 DS p.441 ("The DVDD pin furthest from the regulator should be decoupled with a 4.7uF capacitor close to the pin"); `tools/audit/dvdd_far_pin.py` | 4.7 uF (C13 -> CL10A475KO8NNNC) beside pin 23, 100 nF beside pins 6 and 39 | re-placement on the QFN's crowded south side + re-route |
| 3 | info | **USB OR diode leakage can fake a USB attach.** With the console powering the cart and no cable, the SS34's reverse leakage lifts VBUS, which is held only by the CP2102N's 22k / 47k divider. 57 uA reaches the CP2102N's VBUS threshold (VIO - 0.6 V), plausible only on a hot board. No gate rides on VBUS here, so the symptom is the CP2102N's D+ pull-up switching on with no host. | SS34 DS p.2 (0.5 mA at 25 C / 20 mA at 100 C, at 40 V); CP2102N DS p.8; `tools/audit/vbus_leakage.py` | 4.7k VBUS pull-down, as on the 2600 Rev1 / SMS / 7800 / 5200 | new 0603 + re-route (Rev1) |
| 4 | info | **The activity LED can be dim.** KT-0603G VF is 2.6-3.1 V at 5 mA, so 330R from 3.3 V gives 0.6-2.1 mA. The later carts use a red KT-0603R at 680R-1k. | KT-0603G DS p.3; `por_window.py` | red KT-0603R + 680R | value / part change only |
| 5 | info | **Stock.** The AOTA 3.3 uH core-regulator inductor (the Raspberry Pi minimal design's part) is down to 291 at JLC and 5 at LCSC, from 3,308 on 2026-10-02. Every other line is in stock: TL3342 1,650 (4 per board), RP2354A 15,866, WS2812B-2020-V6 1,011,237. | `tools/audit/stock_check.py`, `analysis/sourcing/2026-10-09.json` | order soon, or name a pin-compatible 2016 3.3 uH alternate | none now |

Compared with the later carts, items checked and **not** applicable:
- **The P-FET on the console 5V** (siblings): there is no 5 V logic here, and the SS34 drop leaves 4.37 V at a 4.75 V console rail.
- **The siblings' 4.7k E9 pull-downs:** they guard glue and SRAM enables this board does not have; the bus pads' pulls are off in firmware.
- **WS2812C:** the 5200 went back to the WS2812B-2020-V6 on 2026-10-08, and the V6 is the stocked part.
- **TS-1187A switches:** the TL3342 is still in stock.

One sibling item stays a bring-up check rather than a change: **the console 5V has only 100 nF at the edge**; every sibling has 10 uF + 100 nF. The +5V side already carries 66 uF behind the OR diode; README bring-up item 5 (console 5 V headroom under WiFi bursts) measures what the console rail sees.

### Verdict (Part 3)

**The redraw is complete and electrically neutral.** It is the same netlist pin for pin, the same copper and the same fab package. The board is as orderable as Part 2 said.

The user's decisions on the new findings (2026-10-09):

| # | Decision | Applied |
|---|---|---|
| 1 VSENSE vs E9 | change R9 / R10 to 10k / 15k | yes. `design.py` value change. `sync_pcb_sheets.py` gave R9 / R10 the new Value / MPN / LCSC fields, and the copper is unchanged. Checks: DRC parity 0, `check_nets` 182 / 182, SPICE divider pass. JLC BOM: R9 joins the 10k line (C25804); R10 is a new 15k line (0603WAF1502T5E, C22809, JLC basic) |
| 2 DVDD decoupling | Rev1, plus a bring-up check (README item 10) | no board change |
| 3 VBUS pull-down, 4 LED, 5 inductor stock | Rev1 / ordering notes (README) | no board change |

## Post-review change (2026-10-11): the fab zip re-plotted from refilled zones

The gerbers are plotted from the zone fills saved in the board file. `stitch_gnd.py` adds its GND vias to
the file after the last fill, so the saved inner pours still covered them. The committed zip put
**161 plated holes inside an inner-layer pour of another net**, mostly GND vias inside the power planes.
Two were worse: GND stitching vias that sat on a USB_DP and a CD7 track, inside the In1 GND pour. A third sat on a
+3V3 track. KiCad re-nets such a via to the track on load, so DRC never saw them. A board made from it would
have had GND shorted to the planes, and USB_DP and CD7 shorted to GND. The DRC gate checked fresh fills in memory
(`--refill-zones`), so it passed. Found on FujiNet-StudioII Rev0.

- `tools/fill_zones.py` refills and saves the board; the DRC gate now runs on the saved fills
  (identical results to before; the via_dangling warning is gone).
- `tools/export.py` plots with `--check-zones`.
- `tools/audit/check_plane_shorts.py` checks each zip: every plated hole takes its net from the copper flashed
  at it (KiCad's X2 attributes), and no inner pour of another net may contain it. Now: 0.
- Re-exported: only the copper layers' pours changed (all six; the drill file loses the three stray vias). Outside the zone fills the board is unchanged but for those three vias, now removed (379 vias); `check_vias.py` also tests tracks now.

## Post-layout change (2026-10-13): microSD / USB-C alignment

The same defect as FujiNet-NES Rev0 (found there 2026-10-11 from a reviewer's note; every cart copies the same two footprints and `set_models.py` rows). The 3D render showed the microSD (J2) and USB-C (J3) bodies off their copper.

- **J3 sat too far inside the board (a physical fault).** HRO's recommended PCB layout puts the board edge 5.79 mm in front of the locating pegs, i.e. at footprint y +3.19, with the shell face (+3.65) 0.46 mm past it. At (124, 35) the face sat 1.35 mm inside the trailing edge, where a plug's overmold meets the PCB edge before the plug mates. J3 now sits at (124, 33.2).
- **The board edit (`tools/usbc_to_edge.py`, no re-route):**
  - J3 moved 1.8 mm north with its private ties between the pad row and the pegs, including the CC2 via (its In2.Cu segment stretches to it).
  - Eight straight 1.8 mm F.Cu stubs join the new pad centres to the old ones, where the routing ends: GND x2, VBUS x2, D+ x2, D- x2. D+ / D- grew by 1.8 mm, irrelevant at Full Speed.
  - The CC1 run west to R17 would have met R17 pad 2 once stretched. It now drops at x 118.15, between R17 and a strip of pour that keeps the rear shield slot's west F.Cu thermal spoke.
  - No via had to go.
  - The footprint's front silk (now past the edge) is gone; a dashed Dwgs.User line marks HRO's PCB edge.
- **J3's 3D model sat 2.47 mm behind its footprint:** KiCad applies the model offset after the 180 degree rotation and the LCSC model's origin is the front shield legs -> offset (0, -1.045, 0), not (0, +1.42, 0).
- **J2's 3D model sat 5.5 mm behind and 0.9 mm beside its footprint** (`make_tf015_fp.py` dropped easyeda2kicad's offset; the model's origin is the card centre on the peg line) -> offset (-0.9, -5.5, 0). J2's copper and position were right and are unchanged.
- **Every other bundled 3D model** sits on its pads (STEP vertices vs pads, all footprints).
- **Result:**
  - KiCad DRC at every severity with schematic parity on the saved fills: 0 errors, 0 unconnected, 0 parity. The 75 warnings are the earlier 76 less one: J3's dropped silk no longer overlaps R18's reference.
  - `check_vias.py` and `check_plane_shorts.py` are clean.
  - Drill changes: J3's slots and pegs and the moved CC2 via. The CPL changes only J3's Y.
  - `placement.py`, `set_models.py`, `make_tf015_fp.py` and both library footprints carry the fix for a `LAYOUT=1` rebuild. The CC1 patch lives in `usbc_to_edge.py`; a re-route would redo it.
  - The shell is unchanged: `case/board-anchors.scad` takes the USB-C's x and the edge.

## Post-layout change (2026-10-13): JLC CPL from measured EasyEDA corrections

The ESP32-S3 (U2) showed up off its pads in JLC's placement preview. JLC places every part by the EasyEDA footprint of its LCSC code, and EasyEDA can put the origin and the zero orientation somewhere else than our KiCad footprint does. `tools/export.py` still used a generic regex rotation table (kicad-jlcpcb-tools style) and applied no origin offsets. The other carts had already moved to a measured table.

- **Measured:** `tools/audit/jlc/measure_rotations.py` (the Studio II / ChannelF tool) compares every (footprint, LCSC) pair in `design.py` with its EasyEDA footprint, pad by pad, with diodes and LEDs matched cathode to cathode. It wrote `jlc_rotations.json`: 36 pairs, 32 high confidence, 4 medium with the reasons explained, and none low. The 35 pairs other boards share agree exactly with their tables; RP2354A C41378174 gives 0 and (0, 0), the same as on Fujiversal-Atari2600 Rev1.
- **`export.py`** looks the correction up by (footprint, LCSC), moves the position to EasyEDA's origin, and refuses bottom-side parts (the table holds top-side corrections).
- **9 of the 82 CPL rows were wrong:**

| Ref | Part | Was | Now | At JLC it would have been |
|---|---|---|---|---|
| U2 | ESP32-S3-WROOM-1 | KiCad origin (body centre) | EasyEDA origin, 3.62 mm toward pins 15-26 | 3.62 mm off |
| U1 | RP2354A QFN-60 | 270 | 0 | turned 90 degrees |
| U3 | CP2102N QFN-28 | 180 | 270 | turned 90 degrees |
| U5 | AP63203WU TSOT-23-6 | 180 | 270 | turned 90 degrees |
| U6 | AP2112K SOT-23-5 | 180 | 270 | turned 90 degrees |
| D7, D8 | SS34 SMA | KiCad + 180 | KiCad + 0 | reversed |
| D3 | WS2812B-2020 | 180 | 0 | turned 180 degrees |
| J3 | USB-C HRO | 0, KiCad origin | 180, origin 1.414 mm along the part | turned 180 degrees and 1.4 mm off |

- **The other 73 rows are unchanged**, apart from the number format (`%.4fmm`, as on the other carts).
- **Checked independently of the table:**
  - The check places each cached EasyEDA footprint at its CPL position and rotation, the way JLC's preview does, and compares it with the board's own pads (pcbnew). Split pads such as EPs are compared by group centre, and diodes and LEDs cathode on cathode.
  - New CPL: all 82 parts match. The worst pad is 0.30 mm off, on L1 and D2, where the EasyEDA land pattern is wider but symmetric. J3's pegs line up.
  - Old CPL: exactly the 9 rows above fail.
  - Every footprint embedded in the board matches its `.pretty` copy, so the measurements apply to the board.
- **Unchanged:** board, BOMs (byte-identical), gerbers, drill and renders. JLC's placement preview is still the final check before paying.

## Part 4 (2026-12-03): the pre-pilot audit

**Scope.** This is one top-down audit of the whole board before the first build: 5 assembled boards and 5 printed shells from JLCPCB. It runs from the system down: gates, sheets, parts, board, fab package, shell, firmware and stock.

**Baseline.** Master `058fdad`, the board as merged in hw #71. Its fab files are the ones saved at JLC on 2026-11-21.

**Tools.** KiCad 10.0.8 (Part 3 used 10.0.7) and kicad-happy 2.2.1.

### Gates on the unchanged board

| Gate | Result |
|---|---|
| `tools/build_all.sh` (LAYOUT=0) | ERC 0. Every sheet is wired, tau 1.00, parity 74 / 74, and `nets.lock` is unchanged. `check_nets` 182 / 182 (firmware branch `astrocade-rp2354-board`). 0 nets renamed. `check_vias` finds 379 vias with 0 failures, and land 1 is east. DRC on the saved fills: 0 / 0 / 0 with schematic parity. `check_plane_shorts` 0, `check_fab` all pass, and the shell `check` view is empty. |
| DRC, every severity | 75 warnings: 50 silk_over_copper, 18 silk_overlap, 6 silk_edge_clearance and 1 copper_sliver. That is the count after the 2026-10-13 alignment change. |
| Re-export under 10.0.8 | The board, the BOM and the CPL are byte-identical. All 17 gerber and drill files are identical apart from their headers; the job file differs only in its dates. `.kicad_pro` picks up 10.0.8's teardrop defaults. |
| kicad-happy (run `2026-12-03_0829`) | Against Part 3 (`2026-10-09_0805-2`), every analyzer gives the same rule groups and counts, apart from EMC. There, GP-001 (XIN reference coverage) drops from error to "return-path data not available". RP-001 now names `/USB_DM`, which the Part 2 RP-001 disposition already covers (USB_DP / DM, Full Speed). Deep review: 25 / 25 verified. `fab_release_gate --strict`: the same 5 known fails. |

### Top-down review

| Item | Method | Result |
|---|---|---|
| Edge, power tree, budget | `check_nets` (Tilton map), `por_window.py`, `timing_margins.py` | unchanged from Part 3 |
| Blocks shared with FujiNet-5200 Rev0 | Compare `design.py` by part key. The 5200 Rev0 has run in a real console since 2026-11-30. | Identical in value, footprint, MPN, LCSC code and pin -> net map: the ESP32-S3 pin map, EN RC, UMH3N auto-program, CP2102N with its VBUS sense, USB-C CC / ESD, AP63203 with its inductor and caps, AP2112K, the SS34 VBUS OR, the crystal with its 15 pF and 1k, RUN / BOOTSEL / RESET (BAT54C), WS2812 and microSD. What differs is this board's own: the RP2354A, the edge and console 5 V path, Raspberry Pi's 0402 regulator corner, the VSENSE divider, and the deferred items below. |
| RP2354A QFN-60 | RP2350 DS p.16 (Figure 2) | Every supply, regulator-corner, USB, QSPI_SS, RUN, SWD, crystal and GPIO pin matches `design.py` |
| AP63203 | DS p.2 (pins), p.13 (Table 2, §10) | Pins 1 FB, 2 EN, 3 VIN, 4 GND, 5 SW, 6 BST match. Table 2 suggests 3.9 uH, 10 uF in, 2 x 22 uF out and 100 nF BST. The board has 6.8 uH, 3 x 22 uF + 100 nF in, 2 x 22 uF out and 100 nF. §10 allows 2.2-10 uH, and 6.8 uH gives about 0.13 A of ripple from a 4.6 V input. See finding 4. |
| ESP32-S3 straps | module pin map | IO0 goes to the BOOT button and the auto-program pair. IO3, IO45 and IO46 are unconnected (their defaults: JTAG over USB, 3.3 V flash and PSRAM, normal boot). IO35-37 stay free for the octal PSRAM. |
| LCSC brands | LCSC product API, every code | Every code resolves to its MPN and the expected maker. SWPA4030S6R8MT is no longer listed at LCSC (finding 5). |
| Stock | JLC parts API, 2026-12-03 | Every line is in stock except U5 AP63203WU-7, which JLC and LCSC have none of. U5 comes from the pre-order in My Parts Lib. The AOTA core inductor is back to 2,694. |
| 3D models, CPL | | The board is unchanged since the 2026-10-13 checks. `jlc_rotations.json` was re-measured (37 pairs). |
| Shell | `case/FujiNet-Astrocade-Shell.scad` against the FujiNet-5200 shell lessons | See finding 1 |
| Firmware | fujinet-firmware master `3e3f51b85` | See finding 2 |

### Findings

| # | Severity | Finding | Evidence | Fix | Status |
|---|---|---|---|---|---|
| 1 | **warning** | **The shell's screw heads stood proud of the bottom.** The draft took M3 pan heads in 1.2 mm counterbores. A pan head is 1.8-2.4 mm tall, so it stood 0.6-1.2 mm proud, under a cart that lies on its bottom face. That is the fault that kept the FujiNet-5200 shell v1 from seating in a real console (hw #76). | `head_h = 1.2` | 4x M3x12 countersunk (ISO 7046), flush, in a 90-degree countersink 6.4 mm across, as on the 5200 v2. Every tip stops 12 mm up, with about 2.6 mm of thread in the top half. The front holes lose the 0.8 mm gap under the face (the pilots go through there), and the rear ones keep 1.5 mm. A 1 mm lead-in goes on the leading face's top edge; the 1.3 mm floor under the blade slot leaves no room for one at the bottom. | **done** |
| 2 | **warning** | **Firmware master can't run this board.** `fujicade_rp2354` (the RP2354A board, the VSENSE serve gate, bus pulls off for E9) lives only on fw branch `astrocade-rp2354-board`, 536 commits behind master. Master's `fujiversal-astrocade` doesn't embed the cart image, enable the PICOBOOT host, declare RUN / BOOTSEL (IO4 / IO5) or set `platform_name`. A new cart from master would stay blank. | fw #2534's table; `git diff 27dc625ae origin/master` | Two fw PRs, one at a time: the `fujicade_rp2354` board on the current cart code, then the embed and RUN / BOOTSEL as #2535 did for the 5200 | follow-up (fw) |
| 3 | info | The activity LED (Part 3 finding 4) | KT-0603R DS p.3 | Red KT-0603R (C2286, JLC basic) + 680R (C23228, basic): 1.3-2.2 mA | **done** (user, 2026-12-03) |
| 4 | info | The buck inductor is 6.8 uH where Table 2 suggests 3.9 uH | AP63203 DS p.13 | None. It is inside the 2.2-10 uH range, and the FujiNet-5200 runs the same part. | kept |
| 5 | info | SWPA4030S6R8MT (L2) is gone from LCSC's listings; JLC had 17,571 | LCSC product API | Name an alternate at Rev1 if JLC runs out | README Rev1 note |

**Still deferred:** Part 3 finding 2 (DVDD pin 23 decoupling) and finding 3 (the VBUS pull-down). On 2026-12-03 the user kept the routed copper for the pilot run. They remain README bring-up item 10 and Rev1 changes.

### Changes

**The activity LED.**
- **Parts:** `design.py` D1 is now a red KT-0603R and R13 a 680R. `sync_pcb_sheets` re-fielded the two footprints: their Value, MPN, LCSC code and the R13 description, and nothing else on the board.
- **Fab files:**
  - In the BOMs, only the D1 and R13 rows changed: R13 left the 330R line, and R16 keeps it.
  - The CPL is byte-identical.
  - The gerbers are identical apart from their dates, so the files saved at JLC stay valid.
- **CPL rotation:** EasyEDA numbers the C2286 cathode pad 2 (ours is pad 1), but the cathode sits on the same side as ours. Three things agree on that: the symbol's pin names, the chamfered silk bracket (where the green C12624 also marks its cathode), and the pad geometry. So the measured correction is 0, as before.
- **Docs:** `datasheets/manifest.json` gained the two parts. It also dropped the 100k / 150k entries that R9 / R10 left behind in Part 3.

**The shell.**
- Countersunk screws and the lead-in (finding 1).
- The three STLs are committed.
- `tools/audit/shell_walls.py` (new) casts a ray inward from four points of every facet. Its minimums: bottom 1.14 mm and top 1.14 mm at the rounded outer corners, and plunger 1.0 mm at its flange. Those match the 2026-11-21 exports; the change adds no wall under JLC3DP's 1.2 mm.

**Gates after the changes.** `build_all.sh` reports the same numbers as above, with `check_fab` passing. The board diff against master is the two footprints' fields. kicad-happy run `2026-12-03_0840-2` gives the same findings as `2026-12-03_0829`, apart from one more lifecycle line (the 680R). The LED's deep-review entries now cite the KT-0603R, and the deep review verifies 25 / 25.

### Verdict (Part 4)

**Ready for the pilot run**: 5 assembled boards (6-layer, ENIG, Standard PCBA, U5 from the parts pre-order) and 5 JLC3DP shells. The README bring-up checklist stands as written. Item 1 (console fit) is now the first real test of the shell's envelope, and items 2-10 of the electronics.

## Part 5 (2026-12-16): Rev1, a cart that fits the console

**Why.** The user seated a pilot-run cart (Part 4) in a real console on 2026-12-16. Two faults showed:

1. **It would not go into the cassette slot.** U2's antenna overhung the trailing edge by 6.45 mm, and the shell's hood over it made the cart 67.85 mm deep. A stock Videocade is 63, like an audio cassette. That is `case/case-spec.md` VERIFY 2 (well length), failed.
2. **The shell had no EJECT latch pockets.** On a real cart the console's two EJECT fingers drop into two openings in the trailing face, where a cassette's write-protect tabs would be. They hold the cart down against the blade and EJECT springs, and EJECT lifts them out (Bally/Astrocade FAQ). Komb's shell, the reference for every other dimension here, has them. The Rev0 shell left them out.

No shell saves the 5 Rev0 boards: the soldered module reaches 66.05 mm from the leading face, and the left pocket lands on its antenna.

**Revision.** `Astrocade/rev0` was renamed to `rev1` in place, in a rename-only commit. Rev0 as built is master `72d71da` (hw #78).

### The latch pockets, from Komb's STLs

Both halves of Komb's STLs (Thingiverse 173532, the Wayback copy of its zip) were ray-cast, and his `BallyBankCart.scad` read:

| | Komb | Rev1 shell |
|---|---|---|
| Position | centres at X ±40, the outer ends of the trailing face | the same |
| Width | 6.0 (his SCAD declares `latch_opening = 6.3`) | 6.3 |
| Depth from the trailing face | 6.5, to a 1.0 mm back wall | 6.5, 1.2 mm back wall |
| Height, assembled | Z 1.29-10.71 (inner floor to inner roof; the halves are identical) | Z 1.3-10.7 |
| Side walls | 1.0 | 1.2 (JLC3DP's minimum) |
| Cart depth | 63.0 | 63.0 |

Each pocket and its walls reach 7.7 mm into the cart at a rear corner. The board gets two corner notches, 6.4 mm deep, 0.3 mm clear of the walls. The left notch is where the antenna went.

### What changed

| Item | Rev0 | Rev1 |
|---|---|---|
| Outline | 96 x 58.0 (y 30-88); U2 overhangs the trailing edge by 6.45 mm | 96 x 59.8 (y 28.2-88), two 6.4 mm corner notches, nothing past the trailing edge |
| Shell | 67.85 deep with an antenna hood; no latch pockets | 63.0 deep, no hood, two latch pockets |
| U2 (ESP32-S3) | (68, 36.35) | (73.7, 41.0). The antenna ends on the trailing edge over the left notch, and the module's edge is 0.35 mm from the pocket wall. |
| U2 footprint | a 48 x 21 mm keep-out, off the board | narrowed to the module's width (±9.75 mm); on the board the old one covered J2 and H1 |
| Rear holes (H1, H2) | y 33 | y 39, clear of the pockets: the rear screws are 12.4 mm in front of the trailing face |
| Moved for U2 and the notches | | the C19-C21 / R14 column (x 62); J2 (microSD) 4.3 mm right; RN1; C11 below U2; the LED group (D3, C23, R16); J3 onto the new edge; SW4 3.5 mm and SW1 2 mm down (SW4's plunger guide clears H2's boss); the U5 buck block 2.5 mm down; SW2 / SW3; R9 / R10; TP8; FID1 |
| DVDD (Part 3 finding 2) | the nearest cap to pin 23 is 9.1 mm away | C13, 4.7 uF, 3.8 mm from pin 23, fed from the pin's via by a locked B.Cu link (`gen_pcb.dvdd_far_link`) |
| VBUS (Part 3 finding 3) | | R22, 4.7k VBUS-GND (0603WAF4701T5E, C23162, JLC basic) |
| Escapes from the RP2354A | routed by Freerouting | Rev0's, locked: each signal pin's copper to its first via when that is within 5 mm, else its first 3 mm (`tools/rp_escapes.sexpr`, 28 pins, 25 vias), with RUN on F.Cu to R3 (`gen_pcb.run_link`) and CD3 down In2 to its land (`gen_pcb.cd3_link`) on Rev0's whole paths. Left to Freerouting, the fan-out under the 0.4 mm QFN walled in one pin per run: RUN (C13's via sits south of pins 23-26), then CD3 with RUN locked, then CA9 / CA8 with both locked. U1 did not move, so Rev0's escapes still fit. |
| Shell bosses and pinholes | 8 mm bottom bosses; pinholes over their stems | 8.8 mm bottom bosses: at the rear holes' new x (55.5 / 144.5) an 8 mm boss was tangent to the side wall, a non-manifold STL. S3 BOOT's pinhole is 0.3 mm behind its stem: over it, the lip at the chamfer's top edge was 0.7 mm. Both are asserted in the SCAD. |

**Departures from Part 3's fixes:**
- **C13 is an 0402**, the regulator corner's CL05A475MP5NRNC (C15's part, one BOM line), not the suggested 0603 CL10A475KO8NNNC. It sits south of the crystal escape: XIN and XOUT leave pins 21-22 south, and a cap straight under pin 23 left them no path.
- **C12 and C14** (100 nF, the DVDD pins 6 and 39) stay in the regulator corner. The QFN's 0.4 mm pitch has no room for a cap beside a pin: one beside pin 23 already walled in RUN. Pin 39 is 3.4 mm from VREG_LX, and pin 6 is 6.1 mm.

### Gates

All run on 2026-12-17 under KiCad 10.0.9 (`tools/build_all.sh` with `LAYOUT=1`, then with `LAYOUT=0` on the routed board):

| Gate | Result |
|---|---|
| ERC | 0 violations |
| `gen_sch.py` | 5 sheets wired, each mirroring the board (tau 1.00); netlist parity 74 / 74 with `design.py`; `nets.lock` 178 names unchanged |
| `check_nets.py` | 182 / 182 |
| Routing | Freerouting, 2 rounds: KiCad 2 unconnected after each, CA0 and CA5. Their locked escapes ended 0.1 mm short of Rev0's vias, under the QFN, because the 3 mm reach cut them there. `rp_escapes.py` now keeps an escape to its via when the via is within 5 mm. The new escapes were swapped into the routed board: 82 locked items out and 90 in. RP_LED's cut stub was left as it was, because `tidy_tracks` had merged it into the router's run. CA2's router run passed 0.099 mm from CA0's restored via, so it was ripped up. The finisher then routed CA0 and CA2. CA5's stub ends on its own 0.45 mm via, where the finisher's 0.6 mm via would not fit, so `finish_route.py` now starts a stub from its via, on every layer, and then routed CA5. Then `tidy_tracks`. The GND stitching is the build's own: re-running it would reuse its deterministic UUIDs. A full `LAYOUT=1` run with the fixed tools was not repeated (about 1.5 h). The routed board in git is this one. |
| DRC (`--refill-zones --schematic-parity`) | **0 errors, 0 unconnected, 0 parity**; 81 warnings, all silkscreen (51 silk clipped by mask, 26 silk overlaps, 4 silk past the edge at the notch and the trailing edge) |
| `check_vias.py` | 368 vias, 0 inside another net's pad or track |
| `edge_orientation.py` | land 1 east on B.Cu (x 131.75), Tilton pin 1 |
| `check_plane_shorts.py` | 0 plated holes in another net's inner pour |
| `check_fab.py` | all pass: 83 assembled parts in BOM = CPL = board, LCSC codes, measured rotations (R22's C23162: 0 degrees, high confidence), 427 drill hits = 368 vias + 51 plated pads + 8 unplated, 26 lands in B.Mask, empty B.Paste |
| `audit/dvdd_far_pin.py` | pin 23 (7.2 mm from VREG_LX): C13 4.7 uF at 3.8 mm; pin 39: C15 at 5.5 mm; pin 6: C15 at 6.8 mm |
| Shell | `check` view empty: the board, 93 part boxes, the plunger, the blade room, and the latch pockets (open, with no board or part in them), against both halves. STLs re-exported: simple, 2-manifold. `shell_walls.py`: 1.14 / 1.14 / 1.0 mm, Rev0's (outer corners, the plunger's flange) |
| Stock (`stock_check.py`) | every line at JLC except U5 AP63203WU-7 (C780769): 0 at JLC and LCSC, as on 2026-12-03 |
| kicad-happy | not re-run on Rev1 |

### Verdict (Part 5)

Rev1 passes every CAD gate. The cart is 63.0 mm deep, with nothing past the trailing face, and its shell has Komb's two latch pockets.

Order nothing until the shell has been tried in a console. Print the empty Rev1 shell (bottom, top, plunger) and close it with 4x M3x12 countersunk screws. Seat it label-up and check VERIFY 1-4 in `case/case-spec.md`: the mouth depth, the well length, the rim, and the latch. Press the rear down: both EJECT fingers must snap into the pockets, and EJECT must pop the cart out. Then order. U5 needs a JLC parts pre-order again (stock 0), unless the pilot run's pre-order left spares in My Parts Lib.

At bring-up, check WiFi RSSI with the cart in the console: the antenna now sits inside the shell, over the notch at the trailing edge.
