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

**Status (2026-12-03): pre-pilot audit done (`docs/design-review-rev0.md` Part 4).** As merged in hw #74 the data buffer
never listened, so the card could not see a single write. One added gate (U14, 74LVC1G11) fixes it, and the board is
re-routed around it with every other net's copper kept. Every gate passes. Ready for a 5-board pilot at JLCPCB. Not
built yet.
- **Derived from** FujiNet-TRS80M1 Rev0 (`TRS-80-Model-I/FujiNet-TRS80M1-Rev0`, same tools, same power chain, same S3 half).
- **Board:** 4 layers, 126 x 76 mm, an M3 hole in each corner. Top side only: 120 parts in `design.py`, of which 108 are
  assembled (the two DIP sockets among them), 11 are bare test pads and 1 is the unfitted logic-analyser header.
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
| 3 | DD | 74LVC3G07 (open drain) <- BUF_OE_N (the NAND) | 31 | Phi2 | 74LVC2G17 -> GP25 |
| 4-7 | BD0-BD3 | 75R, '245 <-> GP16-19 | 32 | R/W | 74LVC2G17 -> GP24 |
| 8 9 10 | GND | GND | 33-36 | BD7 BD6 BD5 BD4 | 75R, '245 <-> GP23 22 21 20 |
| 11 | NC | open | 37-40 | GND | GND |
| 12 13 14 | A2 A1 A0 | '245 -> GP2 1 0 | 15-20 | A3-A8 | '245 -> GP3-8 |

- No +5V and no RESET on J1: the firmware spots a reset from the $FFFC / $FFFD vector fetch.
- **The 600 board's DD:** U6 / U7 (8T28 line transceivers) direction pins, held at 3.19 V by R9 220R to +5V and R74 390R to
  GND. The card pulls it low only while it is read; it needs no pull-up of its own.
- J2's 40 pins join J1's by copper (`tools/audit/layout_checks.py` checks it). Nothing on the card loads J2 beyond J1's own
  buffers.

## The cable

The card meets the C1P through a 40-wire ribbon with a DIP-40 plug at each end, straight through (pin n to pin n): the
610's own cable, or any DIP-40 plug-to-plug jumper.
- **Orientation:** pin 1 is at the notch end of each socket. On the card both notches face north (the USB-C edge), and pin 1
  is the north end of the west row.
- **J2:** a second ribbon of the same kind takes a real 610 or 620 behind the card.
- **Two plugs side by side:** J1 and J2 sit 20.5 mm apart (centre to centre). A DIP plug wider than that, cover included,
  can't sit next to the other one: check with your cables before you chain a 610.

## The bus side

- **Address:** two 74LVC245A, A -> B, always on, 100k pull-ups to +3V3_RP on every input.
- **Phi2 and R/W:** one 74LVC2G17 (Schmitt), 100k pull-ups.
- **BD0-BD7:** 75R each, then a 74LVC245A turned round: DIR = DRIVE (GP26, 4.7k pull-down), /OE = DB_OE_N below.
- **DD:** one 74LVC1G10 gives BUF_OE_N = NAND(DRIVE, Phi2, R/W), on the BUFFERED Phi2 / R/W. Through the 74LVC3G07's third
  open-drain gate it pulls DD low.
- **The data buffer's /OE:** one 74LVC1G11 (U14) gives DB_OE_N = DRIVE . BUF_OE_N (its third input tied high).
  - DRIVE low (the firmware listening, and through reset by the 4.7k): the '245 is on, bus to RP, in every cycle. The
    RP samples BD in Phi2 of a write.
  - DRIVE high: the '245 drives only while BUF_OE_N is low. So the card drives BD0-7 and DD only during Phi2 of its own
    reads, and lets go at Phi2's fall in hardware, whatever core1 is doing.
  - hw #74 as merged wired the '245's /OE to BUF_OE_N alone, which left the '245 off whenever the card listened
    (design review Part 4, finding 1). `tools/audit/bus_logic.py` now runs every 6502 cycle through the glue.
- **IRQ* and NMI*:** the 74LVC3G07's other two gates, their inputs pulled up so they stay off through reset (the firmware
  leaves them high for now; the 600 board holds the lines).
- **Turn-round overlap** (`tools/audit/margins.py`): when DD falls the 600's 8T28s stop driving BD (about 25 ns) while the
  card's '245 turns on (the 1G11 and the '245's enable, about 9 ns after DD): up to 16 ns of overlap, 41 mA at worst
  through the 75R, inside the '245's 50 mA absolute maximum. At Phi2's fall the '245 is off by about 21 ns, before the
  8T28s can drive again (about 38 ns). Bench-check both on the first board.
- **DD against the 600's divider:** the open drain sinks 19 mA at 0.5 V (the 3G07 is rated 24 mA at 0.55 V): +4.8 mA.

## Gates

| Check (2026-12-03, KiCad 10.0.8) | Result |
|---|---|
| Drawing checks (`gen_sch.py`) | rp-core, fujinet, power: 0 crossings; usb: 1 (esptool's auto-program pair, as on the sibling carts); c1p-bus: 4, all at the gates (DRIVE is the NAND's middle input; Phi2's tap passes R/W; the AND's output crosses DIR's drop; BUF_OE_N's drop to DD crosses DRIVE's row) |
| Netlist parity: kicad-cli netlist vs `design.py`, names included | 120 / 120 nets |
| KiCad ERC, all severities | 0 errors, 0 warnings |
| `tools/audit/j1_pinout.py`: design and netlist on all 40 pins of J1 and J2 against the table; the socket footprint against its EasyEDA original | 0 failures |
| `tools/check_nets.py`: the netlist vs `c1p_card.h`, `fujiosic1p_rp2354b.h`, `fujiversal-osic1p.h` | 496 checks, 0 failed; 1 NOTE line (the pin map's card detect) |
| `tools/audit/bus_logic.py`: every 6502 cycle phase through the glue, against what `main.c` assumes | 81 checks, 0 failed (hw #74's netlist: 4 failed, the data buffer never listening) |
| `tools/audit/margins.py`: levels, loads, DD, turn-round contention, the release at Phi2's fall, read timing (in step with `test_timing.c`), power | 31 margins, 0 negative (tightest: +0.18 V on Phi2 / R/W's Schmitt threshold, +4.8 mA on DD) |
| Routing | 100 % on 4 layers; 736 vias, 1707 tracks. hw #74's copper kept on every net but BUF_OE_N / DB_OE_N / DRIVE's new branch and the plane links (README "Layout") |
| KiCad DRC + schematic parity on the saved zone fills | 0 errors, 0 unconnected, 0 parity issues; 3 silk-over-edge warnings (the S3 module's outline at the flush east edge) |
| `tools/check_vias.py`: no via in a foreign SMD pad | 736 vias, 0 failures |
| `tools/audit/layout_checks.py`: the layout's claims measured on the copper | 87 / 87. Covers the regulator corner, decoupling (U14's C44 included), the USB pairs, the crystal, the exposed pads, the antenna band, the buck loop, every J1 / J2 line to its buffer (60 mm and 4 vias at most) and J1 pin n to J2 pin n on copper |
| `tools/audit/check_gerbers.py`: the zip itself | 0 failures: outline, the four M3 holes, J1's and J2's 80 drills with pads and mask both sides, no copper in the antenna band, nothing past the outline, no plated hole in an In1 / In2 pour of another net (852 holes) |
| `tools/audit/check_fab.py`: JLC and PCBWay BOM / CPL / centroid / drills / no order-number text / gerbers / the J1 gate | all pass (108 assembled parts; the JLC and PCBWay gerbers match file for file) |
| JLCPCB CPL rotations (`tools/audit/jlc/`), measured against each LCSC part's EasyEDA footprint | 47 (footprint, LCSC) pairs. The DIP socket (270, origin offset 7.62 / 24.13), the 1G10, 2G17 and the DIP switch are high confidence; the 3G07 (180) and the 1G11 (180, as on the TRS-80 card) are medium. Check U7 and U14, the AOTA and buck inductors, the BAT54C, the USB-C and the TLV62569 in JLC's preview |
| kicad-happy 2.2.1 (`tools/audit/run_sch_audit.sh`, `run_pcb_audit.sh`) | schematic 18 rule groups, nothing above a warning (CP2102N CHREN, VBUS_SNS: as the sibling carts); PCB 49 groups, the same high findings as 2026-11-29 (AP2112K thermal estimate at 4x the real load, plane gaps on RST_BTN / RP_A4 / RP_A6, KO-001 circles, UMH3N, the microSD at the edge), all accepted in `docs/design-review-rev0.md`; the fix's nets only in the accepted warning classes |

## Parts

Every part is JLCPCB-assemblable. `FujiNet-C1P-Rev0-BOM.csv` has every line with its MPN, manufacturer and LCSC code.
`python3 tools/audit/sourcing.py` on order day (`docs/sourcing.md`, 2026-12-03: 51 lines, none short at JLCPCB for 5 boards,
about USD 14.14 of parts per board).
- **New against the TRS-80 card:** BOOMELE IC-40P DIP-40 socket x2 (C2332, 11k at JLC), TI SN74LVC1G10DBVR (C403721),
  SN74LVC2G17DBVR (C10429), SN74LVC3G07DCTR (C131914), SHOU HAN 2.54-2P TPGT DIP switch (C6331180). All brand-checked on
  LCSC (TI x4, SHOU HAN).
- **The data buffer's OE gate:** TI SN74LVC1G11DBVR (C22046, 29k at JLC), the TRS-80 card's own OE gate.
- **The buck:** TLV62569DBVR (C141836), as the TRS-80 card. **The RP2354B** (C39843328) and the AOTA core inductor
  (C42411119, 4.6k at JLC, none at LCSC on the day) in stock.

## Firmware: what this board needs beyond `c1p_card.h`

`c1p_card.h` and `fujiversal-osic1p.h` already match. Nothing is missing for the RP side. Besides:
- **S3 RUN / BOOTSEL:** `fujiversal-osic1p.h` already has `PIN_RP2040_RUN` 4 and `PIN_RP2040_BOOTSEL` 5; they are wired
  (S3 IO4 -> 1k -> RP RUN, IO5 -> 1k -> RP QSPI_SS, 10k pull-ups on both, RESET / BOOTSEL buttons).
- **SD card detect:** wired to S3 IO42 (10k pull-up, low = card in); `PIN_CARD_DETECT` is `GPIO_NUM_NC` in the pin map.
- **Spare GPIOs:** none used besides the map: GP27, GP30-32, GP35-43, GP46 are open.
- **DIP polarity:** closed = low = forced off, as `c1p_card.h` says (GP33 RAM, GP34 floppy, 10k pull-ups).
- **`c1p_card.h`'s comment on DRIVE** says "OE* and DD = NAND(DRIVE, Phi2, R/W) in gates". DD is; the '245's OE* is
  DRIVE . that NAND. No code depends on it: fix the comment in the card's firmware PR.
- **A C1P switched off mid-read:** if Phi2 then sits high on its pull-up, `wait_phi1()` keeps DRIVE up for `BUS_DEAD_US`
  (300 ms), driving BD and DD into the unpowered 600 board. Bound that wait inside a read to a few microseconds
  (`main.c`, the card's firmware PR).
- **Master can't flash it yet:** `pico/osic1p` and `fujiversal-osic1p` live on the bring-up branch (`osic1p-dev`,
  `ee1087604`), not on fujinet-firmware master. Flash the pilot boards from that branch's build.

## Rebuild

```sh
cd OSI-Challenger-1P/FujiNet-C1P-Rev0
bash tools/build_all.sh               # harvest, footprints, schematic, ERC, J1 / netlist / margin audits, the routed
                                      # board's net names in step (renet_board.py) + DRC, exports, fab gates
LAYOUT=1 bash tools/build_all.sh      # also the board: placement, Freerouting, finisher, fills, DRC (routing varies run to run)
```

## Layout

- hw #74's board was routed from scratch: Freerouting left 19 nets open, the grid finisher closed the last 3.
- The 2026-12-03 OE fix kept that copper. `LAYOUT=1 REUSE_FROM=<hw #74 board> bash tools/build_all.sh` re-placed the parts
  (only U14 and C44 are new), then `tools/reuse_copper.py` copied the old board's tracks and vias, locked:
  - every net whose pads are unchanged;
  - DRIVE, which only gained U14's pin;
  - BUF_OE_N's piece that still reaches U4 pin 19 and the logic-analyser header, now DB_OE_N;
  - not the fan-out items of `gen_pcb.py` that landed on copied copper (one +3V3_RP via, the finisher redrew it).
- Freerouting and the finisher then routed only BUF_OE_N, DB_OE_N's new branch, DRIVE's branch and the plane nets'
  links. The old board for REUSE_FROM is `git show 43c9c95:OSI-Challenger-1P/FujiNet-C1P-Rev0/FujiNet-C1P-Rev0.kicad_pcb`.
Needs KiCad 10, Python 3 (+ numpy), Java + Freerouting 2.4.1. `check_nets.py` reads `~/Workspace/fn-osic1p` (`$FUJINET_FIRMWARE`).

## Known limits and open questions

- **IRQ* / NMI* pull-ups:** none on the card. A C1P runs with nothing on J1, so the 600 board holds both lines itself
  (its pull-ups were not found on the scans). The card only adds open-drain drivers, off through reset.
- **DD is a strong divider** (141R Thevenin): the open drain's 19 mA is close to the 74LVC3G07's 24 mA rating.
- **Phi2 / R/W high level** is the tightest input: a 6502's VOH 2.4 V against the Schmitt's worst threshold 2.22 V.
- **J2 chaining** loads the bus with a 610's own buffers behind the card's: not simulated.
- **The TLV62569 buck** (the S3 side's 3.3 V) has not run on a built board yet: the FujiNet-TRS80M1 Rev0 card that shares it
  hasn't been built. The S3, CP2102N, USB-C and LDO blocks are the hardware-verified FujiNet-5200 Rev0's, part for part.
- **The case** is a follow-up.

## Bring-up

1. **Power, no ribbon:** USB-C only. TP VBUS and TP +5V about 5 V; +3V3 (the buck) and +3V3_RP (the LDO) 3.3 V.
2. **Flash** the S3 over USB-C (CP2102N) from fujinet-firmware `osic1p-dev`; it embeds the RP's image and loads it over
   RUN / BOOTSEL.
3. **On the C1P,** with both off: plug the ribbon into the C1P's J1 and the card's J1, notches matched. Power the card, then
   the C1P.
4. **First write test:** in BASIC, `POKE 8192,85` then `PRINT PEEK(8192)` gives 85 (card RAM at $2000). This is the
   test the hw #74 board would have failed.
5. **Boot OS-65D** from the card (drive A is a FujiNet slot).
6. **Logic analyser** on J3 (fit a 2x10 header): Phi2, R/W, DRIVE, the '245's /OE (DB_OE_N). Look at the turn-round on DD
   and BD (the 16 ns overlap at a read's start, the release at Phi2's fall) and at a runt on the '245's /OE as DIR flips.
