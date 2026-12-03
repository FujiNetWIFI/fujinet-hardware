# FujiNet-C1P Rev0: design review

Reviewed 2026-11-29 against the routed board (729 vias, 1691 tracks), with:
- this project's own gates (`tools/build_all.sh`);
- kicad-happy 2.2.1 (`tools/audit/run_sch_audit.sh`, `run_pcb_audit.sh`);
- KiCad's ERC and DRC through kicad-cli.

## 1. What the board has to get right, and how it is checked

| Claim | Check | Result |
|---|---|---|
| J1 / J2 carry the Challenger 1P's J1 as OSI numbers it; J2 repeats J1 pin for pin | `tools/audit/j1_pinout.py`: `design.J1_PINS` and the netlist on all 80 pads against the table read off the SAMS 600 / 610 schematics; the socket footprint against its EasyEDA original | 0 failures |
| Every line reaches the RP through exactly its buffer, on the firmware's GPIO | `tools/check_nets.py` against `c1p_card.h`, `fujiosic1p_rp2354b.h`, `fujiversal-osic1p.h` in the dev tree (sha256 printed) | 491 checks, 0 failed, 2 NOTEs |
| Every bus input defined with J1 unplugged | `check_nets.py`: a 100k pull-up to +3V3_RP on each of the 26 inputs; none on IRQ* / NMI* / DD (open-drain outputs) | ok |
| The card drives BD0-7 and DD only in Phi2 of its own reads | `check_nets.py`: /OE = DD's input = 74LVC1G10(DRIVE, the BUFFERED R/W, the BUFFERED Phi2); DIR = DRIVE with 4.7k down | ok |
| DD can be pulled low against the 600 board's divider | `margins.py`: 220R to +5V, 390R to GND = 19 mA at 0.5 V; the 3G07 is rated 24 mA at 0.55 V | +4.8 mA |
| The 8T28 turn-round overlap is survivable | `margins.py`: about 20 ns, at most 41 mA through the 75R, the '245's absolute maximum is 50 mA | +8.8 mA, bench-check |
| Read timing | `margins.py`, the model of `host_test/test_timing.c` (which passes): 917 ns budget vs 630 ns data at a stock 0.98 MHz 6502; 458 ns vs 376 ns typical at 1.97 MHz | +287 / +82 ns |
| Levels, loads, power | `margins.py` | 30 margins, 0 negative |
| Layout claims on the copper | `tools/audit/layout_checks.py` | 86 checks, 0 failures; includes the 29 signal lines J1 to J2 on copper |

Margin highlights:
- **Phi2 / R/W high level:** a 6502's VOH 2.4 V against the 2G17's VT+ max 2.22 V at 3.6 V: +0.18 V. The tightest input.
- **DD:** the 600 board holds it at 3.19 V through 141R, so the open drain sinks 19 mA, close to the 74LVC3G07's 24 mA rating.
- **Contention:** an 8T28 high output (3.6 V typ.) against the card's low through 75R, about 41 mA for 20 ns. An 8T28 sources
  less than the model's worst case.
- **Back-feed:** with the C1P on and the card unpowered, the 26 pull-ups carry about 1 mA into +3V3_RP.

## 2. kicad-happy findings (schematic run 61 findings; PCB run 206 findings in 50 rule groups, 2026-11-29)

**High**
- **TS-001: the AP2112K (U13) at Tj 142 C.** The analyzer assumes 275 mA out of it. Its loads are the RP2354B (~60 mA at
  200 MHz) and the six bus buffers (~10 mA): (5.25 - 3.3) V x 70 mA = 0.14 W, +26 C at 184 C/W. Not a defect.
- **GP-001 (3): RST_BTN (60 % over 11.8 mm), RP_A4 and RP_A6 (75-79 % over 31 mm).** RST_BTN is a button net. The address
  lines are the card's RP-side runs on a 1 MHz bus with 2-6 ns edges, past the socket holes' antipads. Accepted.
- **RP-001: USB_DM / USB_DP layer changes without a GND via within 1 mm.** 12 Mb/s full speed (edges 4-20 ns), as on the sibling carts.
- **PM-002: J4 (microSD) at the board edge.** By design (its slot is in the south edge).
- **KO-001 (7): FID1-3 and the holes "inside" their keep-outs.** Bounding boxes of their own clear circles; KiCad DRC passes.
- **DC-002: no decoupling near U11.** The UMH3N is a pre-biased transistor pair with no supply pin.

**Warnings**
- **RP-001 (19), GP-001 (29), CC-002 (15):** bus lines change layer past GND vias, partial plane gaps, 0.15 mm necks where
  the 0.65 / 0.4 mm pins need them. Logic edges of 2-6 ns at 1 MHz; JLCPCB's minimum is 0.09 mm.
- **CK-001 / CK-003:** SD_SCK on an outer layer near the microSD: its own clock on the way to its socket.
- **PS-002, PU-001, RS-001, SW-001, TE-001, GR-004:** as on FujiNet-TRS80M1 Rev0 (the +3V3_RP split is an island plus the RP's
  rings, CP2102N CHREN left open, VBUS_SNS is a divider node, buck harmonics, the logic-analyser header stands for test pads).

**Info:** IO-001 (no EMC filtering near J2: J2 is the C1P's own bus on a ribbon, like J1), EP-AUD (no ESD parts on J1 / J2; the
600 board has none either, the LVC inputs are 2 kV HBM with Ioff), DFM-001 (126 x 76 mm is over the 100 x 100 pricing tier).

## 3. Layout notes

- J2 sits half a pitch (1.27 mm) lower than J1. With both at the same height every J1-to-J2 line would meet the other row's
  pad at its own height; the offset lets the lines pass between pads. The first routing at equal heights left 27 nets open
  after Freerouting; at 1.27 mm, 19, and the finisher closed the last 3 (`tools/route_board.sh`).
- Freerouting's pass count changes nothing here (20 and 40 gave the same board); the placement does.

## Part 4 (2026-12-03): the pre-pilot audit

**Scope.** One top-down audit of the whole board before the first build of 5 assembled boards at JLCPCB (no case). It
runs from the system down: what the firmware assumes of the bus glue, the gates, sheets, parts, board, fab package,
stock and firmware.

**Baseline.** Master `058fdad`, the board as merged in hw #74 (`43c9c95`). **Tools.** KiCad 10.0.8 (hw #74 used 10.0.7),
kicad-happy 2.2.1.

### Gates on the unchanged board

| Gate | Result |
|---|---|
| `tools/build_all.sh` (LAYOUT=0) | The same numbers as 2026-11-29: ERC 0, parity 119 / 119, `nets.lock` unchanged, `j1_pinout` 0 failures, `check_nets` 491 / 0, `margins` 30 / 0, DRC 0 / 0 / 0 with schematic parity, `check_vias` 729 / 0, `layout_checks` 86 / 86, `check_gerbers` 0, `check_fab` all pass |
| Re-export under 10.0.8 | The board, schematic, BOMs and CPL byte-identical; all gerber and drill files identical apart from their headers |

Every gate passed, and the board could not have worked: none of them asks whether the glue logic does what the firmware
assumes. `check_nets` checks each wire against the design's intent, and the intent was wrong (finding 1).

### Finding 1 (blocker): the data buffer never listened

- **What:** the data '245's /OE was BUF_OE_N = NAND(DRIVE, Phi2, R/W). With DRIVE low, the firmware's listening state,
  the NAND is high, so the '245 was off in both directions in every cycle.
- **Effect:** `main.c` samples BD0-BD7 in Phi2 of a write with DRIVE low (`write_sample()`), and saw the floating RP side
  of the '245 instead of the 6502's byte. Every card RAM, PIA, ACIA and pipe write was lost. The card could not have
  booted OS-65D, or held a byte at $2000.
- **How it got past:** MAME (`c1pfn`) and the host tests run the card's C model, not its glue. `check_nets.py` asserted
  the wiring as built. `design.py` itself said "the data buffer listens through reset", which it didn't. The FujiNet-TRS80M1
  Rev0 card this was derived from has it right: OE* = DRIVE . RD* . IN*, an AND, so DRIVE low keeps the '245 on. The
  port to the 6502's Phi2 / R/W dropped the DRIVE term.
- **Found by:** reading the glue against `main.c` while planning this audit; an independent review (a Plan agent not told
  the finding) found the same and nothing else in the glue, the power chain, the CP2102N, the RP's regulator corner or the
  S3 straps.

**Fix (no firmware change):** U14, a 74LVC1G11 (C22046, the TRS-80 card's OE gate), gives DB_OE_N = DRIVE . BUF_OE_N
(its third input tied high) to the '245's /OE. BUF_OE_N still drives DD.
- DRIVE low: the '245 is on, bus to RP, in every cycle.
- DRIVE high: it drives only in Phi2 of the card's own reads and lets go at Phi2's fall in hardware.
- `drive()` already raises DIR before it turns the RP's data pins on, and `release()` turns them off before it drops DIR,
  so the RP and the '245 never drive the same pins.
- Timing (`margins.py`): the turn-on overlap with the 8T28s drops from about 20 ns to 16 ns (still at most 41 mA through
  the 75R). At Phi2's fall the '245 is off about 21 ns after J1, before the 8T28s can drive again (about 38 ns). A runt
  about one gate delay wide is possible on /OE as DIR flips: README "Bring-up" item 6.

**New gate `tools/audit/bus_logic.py`** (in `build_all.sh`): it exports the netlist and simulates the bus side in three
states from the parts' datasheet functions, not from `design.py`: the '245s, the 1G10 / 1G11, the 2G17, the 3G07's open
drains, the 75R as wires, pulls as weak drivers. It models the 600 board (the 6502 on A / R/W / Phi2, the 8T28s on BD
while DD is high, DD's divider) and the RP as `main.c` drives it. It runs 12 cycle phases (own read, foreign read, a
claimed write, core1 late after a read and in a write, RP in reset, C1P off, unplugged) and DD's truth table, and checks:
the RP reads the 6502's byte in a write's Phi2, the card drives BD and pulls DD low only in Phi2 of its own reads, no net
has drivers that disagree, and nothing is driven on J1 in reset, with the C1P off or unplugged.
- On hw #74's netlist: **81 checks, 4 failed.** The RP reads nothing on BD in either phase of a claimed write, in the
  decode phase of a read and in a foreign read. Everything else held: the drive window, the release at Phi2's fall, DD's
  truth table, reset, C1P off and unplugged.
- On the fixed netlist: **81 checks, 0 failed.**

**Copper.** U14 and C44 sit east of U5 in the clear GND pour there. `tools/reuse_copper.py` (ported from the TRS-80 card)
copied hw #74's tracks and vias, locked:
- every net whose pads are unchanged (112 nets);
- DRIVE, which only gained U14's pin;
- the piece of BUF_OE_N that still reaches U4 pin 19 and the logic-analyser header, which became DB_OE_N. The header's
  OE* probe moved from BUF_OE_N to DB_OE_N, the data buffer's own /OE.

It also dropped the one fan-out via of `gen_pcb.py` (+3V3_RP, for U14) that had landed on RP_BD7's copied B.Cu track,
and its stub. Freerouting and the finisher routed the rest: BUF_OE_N (U5 to U14, 3 mm; U5 to U7, 33 mm in all), DB_OE_N's
branch (U14 to U4 pin 19, about 25 mm, 2 vias), DRIVE's branch to U14 (7 mm) and 4 plane links. Against hw #74:
- every other signal net's copper lies within 0.009 mm of where it was (the tidy pass re-collapsed tiny segments) and
  keeps every via;
- plane-net copper differs by 47 old and 54 new items (fan-out, stitching).

### Top-down review

| Item | Method | Result |
|---|---|---|
| The glue logic against the firmware | `bus_logic.py` (new), and a read of `main.c` core1 | Finding 1, fixed |
| J1 pinout, DD divider | `j1_pinout.py` (unchanged) | 0 failures. The SAMS scans were not re-read (osiweb.org refuses automated fetches) |
| IRQ* / NMI* pull-ups (open item from Part 1) | A C1P runs with nothing on J1, so the 600 board holds both lines | Closed: the card adds open-drain drivers only, off through reset |
| Phi2 / R/W 100k pull-ups (open item) | `main.c`: a dead bus is caught stuck high (`wait_phi1`) or stuck low (`last_cycle`); the TRS-80 review chose pull-ups | Closed, kept |
| Blocks shared with FujiNet-5200 Rev0 (in a real console since 2026-11-30) | `design.py` by part key | 64 parts identical in value, footprint, MPN, LCSC and pin map: the S3 and its straps, EN RC, UMH3N auto-program, CP2102N + VBUS sense, USB-C, CC, ESD, AP2112K, the crystal, RUN / BOOTSEL / RESET, WS2812, microSD. Different: the buck (TLV62569 + 2.2 uH, not on any built board yet), the RP corner's 0402 parts (same values), the CP2102N /RST pull-up (1k, the datasheet's value; 10k on the 5200) |
| RP2354B QFN-80 | All 81 pins against KiCad's stock RP2350B symbol | Every GPIO, the eight IOVDD and three DVDD, the VREG corner, USB, QSPI_SS (the in-package flash's other QSPI pins NC), SWD, RUN and the crystal match |
| Power | The independent review | TLV62569 pins and 100k / 22k = 3.33 V, AP2112K pins, CC1 / CC2 on separate 5.1k, USBLC6 pinout match |
| Bus parts' pin numbers | TI pinouts | '245 (TSSOP-20), 1G10 / 1G11 / 2G17 (DBV), 3G07 (DCT): match |
| Two ribbon plugs in J1 and J2 | J1 and J2 are 20.5 mm apart centre to centre | Not settled: no DIP-plug drawing could be read. README "The cable": check with the user's cables before chaining a 610 |
| LCSC brands, stock | `sourcing.py`, 2026-12-03 | 51 lines, none short at JLCPCB for 5 boards; U14 is TI (29k); USD 14.14 of parts per board |
| JLC CPL | `measure_rotations.py` | 47 pairs; U14 (C22046) 180, medium, as on the TRS-80 card |
| Firmware | fujinet-firmware master `3e3f51b85` | Finding 3 |
| Docs | README, ORDER files | README status and part count were stale; the ORDER files pointed at a README "The cable" section that did not exist. Both fixed |

### Findings

| # | Severity | Finding | Fix | Status |
|---|---|---|---|---|
| 1 | **blocker** | The data '245's /OE was NAND(DRIVE, Phi2, R/W): off whenever the card listened, so the RP never saw a write | U14 (74LVC1G11): /OE = DRIVE . NAND; `bus_logic.py` gate | **done** |
| 2 | warning | A C1P switched off during one of the card's reads leaves Phi2 high on its pull-up; `wait_phi1()` then holds DRIVE up for 300 ms, driving BD and DD into the unpowered 600 board | Firmware: bound the wait inside a read to a few microseconds | firmware PR |
| 3 | warning | fujinet-firmware master has no `pico/osic1p` or `fujiversal-osic1p`: they live on `osic1p-dev` (`ee1087604`) | Flash the pilot boards from that branch; the upstream PRs follow, one at a time | follow-up |
| 4 | info | `c1p_card.h:31` describes the old gating ("OE* and DD = NAND(...)") | Comment fix in the card's firmware PR | firmware PR |
| 5 | info | The TLV62569 buck has run on no built board | README "Bring-up" item 1 | bench |
| 6 | info | Two DIP plugs side by side in J1 and J2 not confirmed | README "The cable" | bench |
| 7 | warning | The JLC zip's bottom silkscreen carried the `JLCJLCJLCJLC` order-number placeholder. JLCPCB stopped printing order numbers in May 2026 and asks for no placeholder (jlcpcb.com/help/article/how-to-mark-on-pcb), so it would have been printed as text. Found on the order page: "Specify a location" is gone and "Remove Mark" is the default | `placement.JLC_ORDER = None`: the JLC zip is now the PCBWay zip, file for file (`check_fab` 6) | **done** |

The TRS-80 card's glue (OE* = DRIVE . RD* . IN*) reads correct by eye; `bus_logic.py` models a 6502 bus, so it was not
run there.

### Gates after the fix

`build_all.sh`: ERC 0; parity 120 / 120; `nets.lock` + DB_OE_N; c1p-bus 4 crossings (budget 4, all at the gates);
`j1_pinout` 0; `check_nets` 496 / 0; `bus_logic` 81 / 0; `margins` 31 / 0; DRC 0 / 0 / 0 with parity (all severities: the
same 3 silk-over-edge warnings); `check_vias` 736 / 0; `layout_checks` 87 / 87; `check_gerbers` 0; `check_fab` all pass
(the JLC and PCBWay gerbers match file for file: no order-number text, finding 7).
kicad-happy run `2026-12-03_1043`: schematic 18 rule groups (nothing above a warning, as before), PCB 49 groups with the same
high findings as Part 2. The fix's nets appear only in the accepted RP-001 / GP-001 warning classes.

### Verdict (Part 4)

**Ready for the pilot run** of 5 assembled boards (4-layer, ENIG, Standard PCBA) once this branch's files are the ones
ordered. README "Bring-up" is the first-board checklist; item 4 (`POKE 8192,85`) is the test hw #74's board would have
failed.
