# FujiNet-C1P Rev1

FujiNet for the Ohio Scientific Challenger 1P (Superboard II / 600 board). It plugs straight into the 600 board's J1, where
OSI's Model 610 board connects. The layout is Crawford's suggestion; the circuit and firmware are FujiNet-C1P Rev0's.
- **RP2354B:** serves the C1P's bus (`fujinet-firmware pico/osic1p`): the 610's 24K of RAM at $2000-$7FFF, its floppy
  PIA at $C000 and ACIA at $C010 (drives A and B are FujiNet slots), and the FujiBus pipe at $C200.
- **ESP32-S3:** the FujiNet (`fujiversal-osic1p`) and the RP's USB host.
- **Also on the board:** a microSD, a WS2812 status light, two DIP switches that force the card's RAM / floppy off, and a
  USB-C with a CP2102N bridge, the card's only power (J1 carries no +5V).
- **J1:** two rows of round machine pins on the card's **underside**, into the 600's J1.
- **J2:** a DIP-40 socket on top, wired pin for pin to J1: a real 610 or 620 behind the card, or the ribbon to the 600.

**New against Rev0**
- J1 is pins on the underside, not a socket. Both are fitted by the fab (two-sided assembly).
- USB-C and the microSD face the C1P's rear; on Rev0 turned to fit, USB-C would have faced the keyboard.
- 126 x 89 mm (Rev0: 126 x 76): the front edge clears the 600's upright resistors, the rear edge grew.
- Two holes lie over two of the 600's own, for the 6-32 hardware the 610 uses.
- The DIP switch reads "ON: 610 DOES RAM / FLOPPY".

- **Board:** 4 layers. 120 parts in `design.py`: 108 assembled (J1 is two strips to the fab, J1A and J1B), 11 bare test
  pads and the unfitted logic-analyser header.
- **Firmware:** the schematic implements `pico/osic1p/firmware/include/c1p_card.h` as it stands in the bring-up's dev tree
  (`~/Workspace/fn-osic1p`).
- **Case:** none; mounting holes only.
- **Schematic:** every sheet wired, in signal-flow order: c1p-bus (J1 / J2, the buffers and glue) hands the RP_A / RP_BD
  buses and five lines to rp-core (the RP2354B's GPIO units, then its core), which talks to fujinet (the S3) and usb.
  J2 meets J1 through a bus wrapped under each of J1's units. `tools/nets.lock` holds the board's net names.

## J1 and J2

Read off the SAMS Challenger 1P service manual: the 610 board's schematic (PDF p.18) and the 600 board's (p.15). J1 is numbered
as the 600 numbers its own:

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

## Fit

Positions come from Jon's KiCad 600D, a copy of OSI's layout (`tools/audit/mate_600.py` checks them). Heights are the 3D
library's, **not measured on a C1P**.

**Over the 600**
- Raise the card with plain DIP-40 sockets stacked in the 600's J1. One gives about 13 mm under the card, two about
  17 mm. The tallest parts below are the 600's disc capacitors, 10.6 mm in the library.
- Pin 1 of both is at the keyboard end. The card lies to the left of J1, with USB-C and the microSD to the rear.
- The card's front edge is 22 mm behind the key switches.

**Under the 600, like a 610**
- The 610's ribbon runs from the 600's J1 round the right edge into J2. No 610 behind the card then.
- OSI's 3/4 in spacers leave 19 mm between the boards, enough for J2 with a plug in it. J1's pins stick out 9 mm below the
  card: keep them off the case floor and off anything metal.

**Screws:** the two 3.8 mm holes lie on the 600's own 5 mm holes, either way up. From J1's pin 1 (seen from the
keyboard) they are 3.67 in left / 3.21 in to the rear and 1.75 in left / 2.11 in to the rear. No copper within 3.6 mm of
their centres. The three M3 holes are for feet.

**Antenna:** the S3's antenna end is over (or under) the 600's copper. If Wi-Fi is weak, the same footprint takes an
ESP32-S3-WROOM-1U with an external antenna.

**A 610 or 620 in J2:** its plug sits 20.5 mm from J1's centre line, on the other side of the board now, so J1 no longer
crowds it.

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
  - `tools/audit/bus_logic.py` runs every 6502 cycle through the glue.
- **IRQ* and NMI*:** the 74LVC3G07's other two gates, their inputs pulled up so they stay off through reset (the firmware
  leaves them high for now; the 600 board holds the lines).
- **Turn-round overlap** (`tools/audit/margins.py`): when DD falls the 600's 8T28s stop driving BD (about 25 ns) while the
  card's '245 turns on (the 1G11 and the '245's enable, about 9 ns after DD): up to 16 ns of overlap, 41 mA at worst
  through the 75R, inside the '245's 50 mA absolute maximum. At Phi2's fall the '245 is off by about 21 ns, before the
  8T28s can drive again (about 38 ns). Bench-check both on the first board.
- **DD against the 600's divider:** the open drain sinks 19 mA at 0.5 V (the 3G07 is rated 24 mA at 0.55 V): +4.8 mA.

## Gates

| Check (2026-12-28, KiCad 10.0.8) | Result |
|---|---|
| Drawing checks (`gen_sch.py`) | rp-core, fujinet, power: 0 crossings; usb: 1 (esptool's auto-program pair, as on the sibling carts); c1p-bus: 4, all at the gates (DRIVE is the NAND's middle input; Phi2's tap passes R/W; the AND's output crosses DIR's drop; BUF_OE_N's drop to DD crosses DRIVE's row) |
| Netlist parity: kicad-cli netlist vs `design.py`, names included | 120 / 120 nets |
| KiCad ERC, all severities | 0 errors, 0 warnings |
| `tools/audit/j1_pinout.py`: design and netlist on all 40 pins of J1 and J2 against the table; the socket footprint against its EasyEDA original | 0 failures |
| `tools/check_nets.py`: the netlist vs `c1p_card.h`, `fujiosic1p_rp2354b.h`, `fujiversal-osic1p.h` | 496 checks, 0 failed; 1 NOTE line (the pin map's card detect) |
| `tools/audit/bus_logic.py`: every 6502 cycle phase through the glue, against what `main.c` assumes | 81 checks, 0 failed |
| `tools/audit/margins.py`: levels, loads, DD, turn-round contention, the release at Phi2's fall, read timing (in step with `test_timing.c`), power | 31 margins, 0 negative (tightest: +0.18 V on Phi2 / R/W's Schmitt threshold, +4.8 mA on DD) |
| Routing | 100 % on 4 layers; 899 vias (494 of them GND stitching), 1794 tracks. 79 nets keep Rev0's copper whole, 37 in pieces ("Layout" below) |
| KiCad DRC + schematic parity on the saved zone fills | 0 errors, 0 unconnected, 0 parity issues; 5 warnings: the S3 module's outline over the flush east edge (3), a copper sliver in the F.Cu pour, a 0.6 mm end of RP_IRQ_N lying on its own net |
| `tools/check_vias.py`: no via in a foreign SMD pad | 899 vias, 0 failures |
| `tools/audit/mate_600.py`: the card on Jon's KiCad 600D | 0 failures: J1's 40 pins on the 600's J1, hole for hole and signal for signal; the two 3.8 mm holes on the 600's; 22.5 mm to the key switches; 15 parts under the card, the tallest 10.6 mm against a 12.8 mm gap |
| `tools/audit/layout_checks.py`: the layout's claims measured on the copper | 87 / 87. Covers the regulator corner, decoupling (U14's C44 included), the USB pairs, the crystal, the exposed pads, the antenna band, the buck loop, every J1 / J2 line to its buffer (52.2 mm and 3 vias at most) and J1 pin n to J2 pin n on copper |
| `tools/audit/check_gerbers.py`: the zip itself | 0 failures: outline, the three M3 and two 3.8 mm holes, J1's 0.9 mm and J2's 1.1 mm drills with pads and mask both sides, no copper in the antenna band, nothing past the outline, no plated hole in an In1 / In2 pour of another net (1015 holes) |
| `tools/audit/check_fab.py`: JLC and PCBWay BOM / CPL / centroid / drills / no order-number text / gerbers / the J1 gate | all pass (109 placements: 107 parts on top, J1A and J1B on the bottom; the JLC and PCBWay gerbers match file for file) |
| JLCPCB CPL rotations (`tools/audit/jlc/`), measured against each LCSC part's EasyEDA footprint | 47 (footprint, LCSC) pairs measured. J1A / J1B are set by hand (90): EasyEDA has no footprint for them. The DIP socket, the 1G10, 2G17 and the DIP switch are high confidence; the 3G07 and the 1G11 medium. Check J1A, J1B, U7 and U14, the AOTA and buck inductors, the BAT54C, the USB-C and the TLV62569 in JLC's preview |
| kicad-happy 2.2.1 (`tools/audit/run_sch_audit.sh`, `run_pcb_audit.sh`) | schematic 18 rule groups, nothing above a warning (CP2102N CHREN, VBUS_SNS: as the sibling carts); PCB 51 groups, the high findings accepted in `docs/design-review-rev1.md` |

## Parts

Every part is JLCPCB-assemblable. `FujiNet-C1P-Rev1-BOM.csv` has every line with its MPN, manufacturer and LCSC code.
`python3 tools/audit/sourcing.py` on order day (`docs/sourcing.md`, 2026-12-28: 51 lines, none short at JLCPCB for 5 boards,
about USD 14.83 of parts per board).
- **New against Rev0:** J1's pins, two HCTL PZ254-1-20-Z-C 1x20 strips (C5156447, 1384 at JLC): 0.5 mm round gold-plated
  pins 4.1 mm long into the 600, 0.6 mm ends into 0.9 mm holes here.
- **New against the TRS-80 card:** BOOMELE IC-40P DIP-40 socket (C2332), TI SN74LVC1G10DBVR (C403721),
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
- **Master can't flash it yet:** `pico/osic1p` and `fujiversal-osic1p` live on the bring-up branch (`osic1p-dev`), not on fujinet-firmware master. Flash the pilot boards from that branch's build.

## Rebuild

```sh
cd OSI-Challenger-1P/FujiNet-C1P-Rev1
bash tools/build_all.sh               # footprints, schematic, ERC, the audits, DRC, exports, fab gates
LAYOUT=1 REUSE_FROM=../FujiNet-C1P-Rev0/FujiNet-C1P-Rev0.kicad_pcb bash tools/build_all.sh   # also the board
```

## Layout

- The KiCad frame is Rev0's, so J1 is at the west edge and north faces the keyboard. The silkscreen and the renders are turned
  180 degrees: they read upright on the installed card.
- The buffers, the RP2354B and the S3 are where Rev0 has them. The USB-C block turned 180 degrees to the south edge, the buck
  and the microSD moved as blocks.
- `tools/reuse_copper.py` copies Rev0's tracks: whole nets where the parts moved together, and what still fits of the
  others. `tools/rip_up.py` closes the gaps (Freerouting left 4 links open). Its result depends on the seed.
- J1's footprint is drawn from its own side, so its library view is mirrored; on the board its holes are Rev0's socket holes.

Needs KiCad 10, Python 3 (+ numpy) and a C compiler; Java + Freerouting 2.4.1 only to route from scratch. `check_nets.py` reads `~/Workspace/fn-osic1p` (`$FUJINET_FIRMWARE`).

## Known limits and open questions

- **IRQ* / NMI* pull-ups:** none on the card. A C1P runs with nothing on J1, so the 600 board holds both lines itself
  (its pull-ups were not found on the scans). The card only adds open-drain drivers, off through reset.
- **DD is a strong divider** (141R Thevenin): the open drain's 19 mA is close to the 74LVC3G07's 24 mA rating.
- **Phi2 / R/W high level** is the tightest input: a 6502's VOH 2.4 V against the Schmitt's worst threshold 2.22 V.
- **J2 chaining** loads the bus with a 610's own buffers behind the card's: not simulated.
- **The TLV62569 buck** (the S3 side's 3.3 V) has not run on a built board yet: the FujiNet-TRS80M1 Rev0 card that shares it
  hasn't been built. The S3, CP2102N, USB-C and LDO blocks are the hardware-verified FujiNet-5200 Rev0's, part for part.
- **Heights and Wi-Fi** in a real C1P are not measured: the tallest part near J1, the room under the lid, the room below
  3/4 in spacers, whether J1 is socketed, the signal with the antenna over the 600.
- **J1's pins** are round, 0.5 mm. Square 0.64 mm header pins would strain the 600's socket: don't substitute.

## Bring-up

1. **Power, off the C1P:** USB-C only. TP VBUS and TP +5V about 5 V; +3V3 (the buck) and +3V3_RP (the LDO) 3.3 V.
2. **Flash** the S3 over USB-C (CP2102N) from fujinet-firmware `osic1p-dev`; it embeds the RP's image and loads it over
   RUN / BOOTSEL.
3. **On the C1P,** with both off: plug the card into J1, all 40 pins in, pin 1 at the keyboard end. Power the card, then the
   C1P.
4. **First write test:** in BASIC, `POKE 8192,85` then `PRINT PEEK(8192)` gives 85 (card RAM at $2000).
5. **Boot OS-65D** from the card (drive A is a FujiNet slot).
6. **Logic analyser** on J3 (fit a 2x10 header): Phi2, R/W, DRIVE, the '245's /OE (DB_OE_N). Look at the turn-round on DD
   and BD (the 16 ns overlap at a read's start, the release at Phi2's fall) and at a runt on the '245's /OE as DIR flips.
