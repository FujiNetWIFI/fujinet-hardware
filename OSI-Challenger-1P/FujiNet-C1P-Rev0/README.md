# FujiNet-C1P Rev0

FujiNet for the Ohio Scientific Challenger 1P (Superboard II / 600 board), on the J1 where OSI's Model 610 board plugs in.
- **RP2354B:** serves the C1P's bus (`fujinet-firmware pico/osic1p`): the 610's 24K of RAM at $2000-$7FFF, its floppy
  PIA at $C000 and ACIA at $C010 (drives A and B are FujiNet slots), and the FujiBus pipe at $C200.
- **ESP32-S3:** the FujiNet (`fujiversal-osic1p`) and the RP's USB host.
- **Also on the board:** a microSD, a WS2812 status light, two DIP switches that force the card's RAM / floppy off, and a
  USB-C with a CP2102N bridge, the card's only power (J1 carries no +5V).
- **J1:** a 40-pin DIP socket, numbered as OSI numbers the 600 board's J1. The 610's own ribbon (DIP plugs at both ends)
  plugs into it. Every line meets a 3.3 V LVC buffer right at the socket.
- **J2:** a second DIP-40 socket wired pin for pin to J1, so a real 610 or 620 plugs in behind the card (set the DIP
  switches to force the card's RAM / floppy off).

**Status (2026-11-29): board routed on 4 layers, JLCPCB and PCBWay packages generated, every gate passing. Nothing has been built, ordered or committed.**
- **Derived from** FujiNet-TRS80M1 Rev0 (`TRS-80-Model-I/FujiNet-TRS80M1-Rev0`, same tools, same power chain, same S3 half).
- **Board:** 4 layers, 126 x 76 mm, an M3 hole in each corner. Top side only: 118 parts including the two DIP sockets.
- **Firmware:** the schematic implements `pico/osic1p/firmware/include/c1p_card.h` as it stands in the bring-up's dev tree
  (`~/Workspace/fn-osic1p`).
- **Case:** none yet (follow-up).
- **Schematic:** every sheet wired, in signal-flow order: c1p-bus (J1 / J2, the buffers and glue) hands the RP_A / RP_BD
  buses and five lines to rp-core (the RP2354B's GPIO units, then its core), which talks to fujinet (the S3) and usb.
  J2 meets J1 through a bus wrapped under each of J1's units. `tools/nets.lock` holds the board's net names.

## J1 and J2

Read off the SAMS Challenger 1P service manual: the 610 board's schematic (PDF p.18) and the 600 board's (p.15). The
card's J1 is a DIP-40 socket numbered like the 610's own:

| Pin | Signal | Card | Pin | Signal | Card |
|---|---|---|---|---|---|
| 1 | /IRQ | GP28 -> 74LVC3G07 (open drain) | 21-27 | A9-A15 | '245 -> GP9-15 |
| 2 | /NMI | GP29 -> 74LVC3G07 (open drain) | 28 29 30 | GND | GND |
| 3 | DD | 74LVC3G07 (open drain) <- the NAND output | 31 | Phi2 | 74LVC2G17 -> GP25 |
| 4-7 | BD0-BD3 | 75R, '245 <-> GP16-19 | 32 | R/W | 74LVC2G17 -> GP24 |
| 8 9 10 | GND | GND | 33-36 | BD7 BD6 BD5 BD4 | 75R, '245 <-> GP23 22 21 20 |
| 11 | NC | open | 37-40 | GND | GND |
| 12 13 14 | A2 A1 A0 | '245 -> GP2 1 0 | 15-20 | A3-A8 | '245 -> GP3-8 |

- No +5V and no RESET on J1: the firmware spots a reset from the $FFFC / $FFFD vector fetch.
- **The 600 board's DD:** U6 / U7 (8T28 line transceivers) direction pins, held at 3.19 V by R9 220R to +5V and R74 390R to
  GND. The card pulls it low only while it is read; it needs no pull-up of its own.
- J2's 40 pins join J1's by copper (`tools/audit/layout_checks.py` checks it). Nothing on the card loads J2 beyond J1's own
  buffers.

## The bus side

- **Address:** two 74LVC245A, A -> B, always on, 100k pull-ups to +3V3_RP on every input.
- **Phi2 and R/W:** one 74LVC2G17 (Schmitt), 100k pull-ups.
- **BD0-BD7:** 75R each, then a 74LVC245A turned round: DIR = DRIVE (GP26, 4.7k pull-down), /OE = the NAND below.
- **OE and DD:** one 74LVC1G10 = NAND(DRIVE, Phi2, R/W), on the BUFFERED Phi2 / R/W. Its output is the data buffer's /OE
  and, through the 74LVC3G07's third open-drain gate, pulls DD low. So the card drives BD0-7 and DD only during Phi2 of
  its own reads, and lets go at Phi2's fall in hardware, whatever core1 is doing.
- **IRQ* and NMI*:** the 74LVC3G07's other two gates, their inputs pulled up so they stay off through reset (the firmware
  leaves them high for now; the 600 board holds the lines).
- **Turn-round overlap** (`tools/audit/margins.py`): when DD falls the 600's 8T28s stop driving BD (about 25 ns) while the
  card's '245 turns on (about 5 ns after DD): up to 20 ns of overlap, 41 mA at worst through the 75R, inside the
  '245's 50 mA absolute maximum. Bench-check it on the first board.
- **DD against the 600's divider:** the open drain sinks 19 mA at 0.5 V (the 3G07 is rated 24 mA at 0.55 V): +4.8 mA.

## Gates

| Check (2026-11-29) | Result |
|---|---|
| Drawing checks (`gen_sch.py`) | rp-core, fujinet, power: 0 crossings; usb: 1 (esptool's auto-program pair, as on the sibling carts); c1p-bus: 3, all at the 1G10 (DRIVE is its middle input; Phi2's tap passes R/W) |
| Netlist parity: kicad-cli netlist vs `design.py`, names included | 119 / 119 nets |
| KiCad ERC, all severities | 0 errors, 0 warnings |
| `tools/audit/j1_pinout.py`: design and netlist on all 40 pins of J1 and J2 against the table; the socket footprint against its EasyEDA original | 0 failures |
| `tools/check_nets.py`: the netlist vs `c1p_card.h`, `fujiosic1p_rp2354b.h`, `fujiversal-osic1p.h` | 491 checks, 0 failed; 2 NOTE lines |
| `tools/audit/margins.py`: levels, loads, DD, turn-round contention, read timing (in step with `test_timing.c`), power | 30 margins, 0 negative (tightest: +0.18 V on Phi2 / R/W's Schmitt threshold, +4.8 mA on DD) |
| Routing | 100 % on 4 layers; 729 vias, 1691 tracks. Freerouting left 19 open, the grid finisher closed the last 3 (`docs/design-review-rev0.md` 3) |
| KiCad DRC + schematic parity on the saved zone fills | 0 errors, 0 unconnected, 0 parity issues; 3 silk-over-edge warnings (the S3 module's outline at the flush east edge) |
| `tools/check_vias.py`: no via in a foreign SMD pad | 729 vias, 0 failures |
| `tools/audit/layout_checks.py`: the layout's claims measured on the copper | 86 / 86. Covers the regulator corner, decoupling, the USB pairs, the crystal, the exposed pads, the antenna band, the buck loop, every J1 / J2 line to its buffer (60 mm and 4 vias at most) and J1 pin n to J2 pin n on copper |
| `tools/audit/check_gerbers.py`: the zip itself | 0 failures: outline, the four M3 holes, J1's and J2's 80 drills with pads and mask both sides, no copper in the antenna band, nothing past the outline, no plated hole in an In1 / In2 pour of another net (845 holes) |
| `tools/audit/check_fab.py`: JLC and PCBWay BOM / CPL / centroid / drills / order-number text / gerbers / the J1 gate | all pass |
| JLCPCB CPL rotations (`tools/audit/jlc/`), measured against each LCSC part's EasyEDA footprint | 46 (footprint, LCSC) pairs. The DIP socket (270, origin offset 7.62 / 24.13), the 1G10, 2G17 and the DIP switch are high confidence; the 3G07 (180) is medium. Check U7 (3G07), the AOTA and buck inductors, the BAT54C, the USB-C and the TLV62569 in JLC's preview |
| kicad-happy 2.2.1 (`tools/audit/run_sch_audit.sh`, `run_pcb_audit.sh`) | schematic 18 rule groups, nothing above a warning (CP2102N CHREN, VBUS_SNS: as the sibling carts); PCB 50 groups: 6 high (AP2112K thermal estimate at 4x the real load, 3 plane-gap, USB layer changes, KO-001 circles, UMH3N, the microSD at the edge), all accepted in `docs/design-review-rev0.md` |

## Parts

Every part is JLCPCB-assemblable. `FujiNet-C1P-Rev0-BOM.csv` has every line with its MPN, manufacturer and LCSC code.
`python3 tools/audit/sourcing.py` on order day (`docs/sourcing.md`, 2026-11-29: 50 lines, none short at JLCPCB for 5 boards,
about USD 13.86 of parts per board).
- **New against the TRS-80 card:** BOOMELE IC-40P DIP-40 socket x2 (C2332, 11k at JLC), TI SN74LVC1G10DBVR (C403721),
  SN74LVC2G17DBVR (C10429), SN74LVC3G07DCTR (C131914), SHOU HAN 2.54-2P TPGT DIP switch (C6331180). All brand-checked on
  LCSC (TI x4, SHOU HAN).
- **The buck:** TLV62569DBVR (C141836), as the TRS-80 card. **The RP2354B** (C39843328) and the AOTA core inductor
  (C42411119, 4.6k at JLC, none at LCSC on the day) in stock.

## Firmware: what this board needs beyond `c1p_card.h`

`c1p_card.h` and `fujiversal-osic1p.h` already match. Nothing is missing for the RP side. Besides:
- **S3 RUN / BOOTSEL:** `fujiversal-osic1p.h` already has `PIN_RP2040_RUN` 4 and `PIN_RP2040_BOOTSEL` 5; they are wired
  (S3 IO4 -> 1k -> RP RUN, IO5 -> 1k -> RP QSPI_SS, 10k pull-ups on both, RESET / BOOTSEL buttons).
- **SD card detect:** wired to S3 IO42 (10k pull-up, low = card in); `PIN_CARD_DETECT` is `GPIO_NUM_NC` in the pin map.
- **Spare GPIOs:** none used besides the map: GP27, GP30-32, GP35-43, GP46 are open.
- **DIP polarity:** closed = low = forced off, as `c1p_card.h` says (GP33 RAM, GP34 floppy, 10k pull-ups).

## Rebuild

```sh
cd OSI-Challenger-1P/FujiNet-C1P-Rev0
bash tools/build_all.sh               # harvest, footprints, schematic, ERC, J1 / netlist / margin audits, the routed
                                      # board's net names in step (renet_board.py) + DRC, exports, fab gates
LAYOUT=1 bash tools/build_all.sh      # also the board: placement, Freerouting, finisher, fills, DRC (routing varies run to run)
```
Needs KiCad 10, Python 3 (+ numpy), Java + Freerouting 2.4.1. `check_nets.py` reads `~/Workspace/fn-osic1p` (`$FUJINET_FIRMWARE`).

## Known limits and open questions

- **IRQ* / NMI* pull-ups:** the 600 board's own pull-ups for them were not located on the scans; the card adds none and
  leaves the lines released.
- **DD is a strong divider** (141R Thevenin): the open drain's 19 mA is close to the 74LVC3G07's 24 mA rating.
- **Phi2 / R/W high level** is the tightest input: a 6502's VOH 2.4 V against the Schmitt's worst threshold 2.22 V.
- **J2 chaining** loads the bus with a 610's own buffers behind the card's: not simulated.
- **The case and the bring-up checklist** are follow-ups.
