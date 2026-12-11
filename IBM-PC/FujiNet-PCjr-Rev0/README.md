# FujiNet-PCjr Rev0

FujiNet for the IBM PCjr: a sidecar on the PCjr's 60-pin I/O channel, with the channel passed through for the next
sidecar. It runs the PC ISA bring-up's firmware unchanged (`fujinet-firmware` `fujiversal-isa`, RP board
`isa_proto_260402`): the same image as FujiNet-ISA Rev0 picks PCjr mode itself from a stopped CLK.
- **RP2354B:** serves the I/O channel: the option ROM (fujinet-msdos `option-rom/`) at a jumpered segment, two I/O
  ports at a jumpered base, -CARD SLCTD on its own answers; IRQ and READY hooks for later firmware.
- **ESP32-S3-WROOM-1-N16R8:** the FujiNet (`fujiversal-isa`) and the RP's USB host; its PCB antenna at the board's
  top edge, under the case's plastic.
- **Also on the board:** a microSD and USB-C at the PCjr's back, a side-lit status LED toward the user, a 6-way DIP
  switch (I/O base, ROM base, FD4, RAM) under a window in the case, and a CP2102N bridge (console, flashing, power).
- **The bus side:** five SN74CB3T3245 FET bus switches between the channel and every RP bus pin, as on the ISA card.
- **512K of expansion RAM:** a 128K PCjr becomes a 640K one, as with jr-IDE or BackBit's 512K sidecar (below).

**Status (2026-12-08): designed, not built.** Every gate passes (table below). Ready for a 5-board pilot once an AMP
532771-2 / 532773-2 pair is in hand (the firmware's RUN / BOOTSEL pin map is merged, fujinet-firmware #2630).
- **Derived from** FujiNet-ISA Rev0 (same tools, schematic blocks and parts) and the PCjr adapter Rev0
  (fujiversal-pcb-prototype `PCjr-adapter`: the connector footprint, its position on the board, the printed case).
- **Board:** 4 layers, 140 x 70 mm, an M3 hole in each corner. Parts on the front only, the AMP receptacle on the
  back: 122 parts in `design.py`: 107 assembled, 11 bare test pads, 3 solder jumpers and the hand-fitted I/O channel
  connector. No logic-analyser header and no SWD pads (the ISA card has both): test pads carry RUN, the debug UART,
  the select line, DVDD, the spare GP46 / 47 and GND.
- **Case:** `case/` (two printed halves, 145.2 x 75.2 x 11.6 mm, 0.8 mm under the IBM sidecars' 76 mm). `case/case-spec.md`
  has every number.
- **Schematic:** every sheet wired, in signal-flow order: pcjr-bus (the connector, the switches, the hooks) hands
  the RP_A / RP_D buses and the control lines to rp-core, which talks to fujinet (the S3) and usb; pcjr-bus also
  feeds memory (the expansion RAM, enabled from rp-core's DIP switch); power carries the USB / PCjr mux and the rails.

## The I/O channel

The PCjr Technical Reference's I/O channel (p.2-22 and p.3-104): the board's B.Cu face carries the AMP 532771-2
receptacle that meets the PCjr, the F.Cu face the 532773-2 pin shroud for the next sidecar, both on the same 60
pins. The A row sits 11.43 mm and the B row 8.89 mm above the bottom edge, pin 1 toward the PCjr's front (the
adapter's and the jr-IDE's position). `tools/audit/edge_pinout.py` checks every pin against three sources.

| Lines | Pins | Card |
|---|---|---|
| D0-D7 | A1 B1 B2 A3 B3 A4 A5 B5 | U_SWH (D0-3), U_SWD (D4-7) -> GP20-27; U_RAM I/O0-7 |
| A0-A19 | B6 A7 B7 A8 A9 B9 B10 A11 B11 A12 A13 B13 B14 A15 A16 B16 A17 B18 A19 B19 | U_SWL (A0-7), U_SWM (A8-15), U_SWH (A16-19) -> GP0-19; U_RAM A0-A18, U_RAMDEC S0-S2 (A17-A19) |
| -MEMR -MEMW -IOR -IOW | B21 B22 A20 A21 | U_SWD -> GP28 29 30 31; -MEMR / -MEMW to U_RAM OE# / WE# |
| ALE, RESET | B23, A25 | U_SWC -> GP34, GP35 |
| -CARD SLCTD | B27 | U_SWC <-> GP32 (the firmware drives it low in its own answers) |
| READY | B26 | JP_RDY (open) <- U_SWC <- GP36 |
| IRQ2, IRQ7 | A29, B29 | JP_IRQ2 / JP_IRQ7 (open) <- U_SWC <- GP38 |
| +5V | A6, A26 | F_ISA (0.5 A) -> the mux's VIN2; ahead of the fuse, A6 -> In2 island -> the expansion RAM |
| GND | A10 A18 A22 B4 B8 B15 B17 B20 B24 B28 | GND |

Not connected: CLK (A24: GP33 sits on 1k to GND, so the firmware runs in PCjr mode), IO/-M, AUDIO IN, +12V, DRQ0,
-DACK0, HLDA, -HRQ, IRQ1.

## The bus side

As FujiNet-ISA Rev0 (`../FujiNet-ISA-Rev0/README.md`): the switches keep the RP's pins off 5 V while its rail is
down, OE* to GND, VCC = +3V3_RP; 100k pull-ups on the strobes.
- **Channels in the RP's pin order:** west to east the five switches take A0-A19, D0-D7, the strobes, -CARD SLCTD,
  ALE, RESET, READY and IRQ, the order the lines leave the RP round its south-east corner, so no RP-side line crosses
  another. The D lines cross the A lines on the PCjr side instead, on B.Cu under the switches, to D0-D7 at the
  connector's front end. The control switch's spare channel sits between READY and IRQ: the select line (GP37, idle
  on a PCjr) runs between them to its test pad there.
- **Checked:** `tools/audit/bus_logic.py` runs the PCjr's cycles through them: -CARD SLCTD pulled low only in the
  card's own answers, left to the PCjr's pull-up otherwise, every line isolated with the card's rails down, the hooks
  off the bus with their jumpers open.

## The DIP switch

Positions 1-5 as the ISA card's: IO1 / IO0 pick 2C0h, 2A0h, 280h or 300h; ROM1 / ROM0 pick CC00h, C800h, D000h or
D800h (from D000h up a PCjr checks the cartridge CRC, which the card writes); FD4 lets FujiNet have four BIOS floppy
units with a hard disk present. Position 6, RAM, turns the expansion RAM on. The silkscreen on the back carries the
table.

## Expansion RAM

512K at 20000h-9FFFFh (128K-640K), on the PCjr side of the switches: the RP never sees it. The circuit is BackBit's
IBM-PCjr-512KB (Dave's Dev Lab's pcjr-sram decodes the same window with gates).
- **Parts:** a CY62148ELL-45ZSXI (512K x 8, 45 ns, TSOP-II-32) and a 74HCT151 as a lookup table: A19-A17 select one
  of its inputs, I1-I4 tied high (20000h-9FFFFh), the rest low, its Y* to the SRAM's CE#. A0-A18 and D0-D7 go to
  the SRAM's pins in the order the taps arrive from the connector, not by name (an SRAM doesn't care;
  `design.SRAM_ADDR`), so 80000h-9FFFFh takes the cells 00000h-1FFFFh would, which the '151 never selects. OE# is
  -MEMR, WE# -MEMW. Like every PCjr memory sidecar it leaves READY and -CARD SLCTD alone and runs with no wait states (the
  PCjr's own RAM waits for the video).
- **The DIP's RAM switch:** ON grounds the '151's strobe (RAM on); OFF leaves it on a 10k pull-up and the SRAM
  deselected. Turn it off when another sidecar already answers in 20000h-9FFFFh (jr-IDE, a memory sidecar).
- **Power:** the PCjr's +5V straight from pin A6, ahead of the card's fuse, on an In2 island under the block: the
  SRAM needs 4.5 V and F_ISA's 0.7 ohm would take 0.36 V of a WiFi burst. The RAM lives only while the PCjr is on and
  draws about 22 mA from its sidecar budget, USB-C or not.
- **Timing** (`tools/audit/margins.py`, the 8088 in minimum mode at 4.77 MHz): data due 188 ns after -MEMR against
  the SRAM's 22 ns tDOE, 446 ns after the address against 83 ns through the '151; writes clear tPWE / tSD by over 250 ns,
  and tHD is 0.
- **Software:** POST finds the RAM, tests it (a longer cold boot) and counts it in TRUE_MEM (40:15h = 640), but
  leaves the BIOS memory size (40:13h) at 112K and the video buffer at 112K. DOS uses it only through a PCjr memory
  manager (jrConfig `DEVICE=JRCONFIG.SYS`, or IBM's PCJRMEM). A 64K PCjr (no memory card) keeps a hole at
  10000h-1FFFFh.

## The RP's SWD

Not brought out: SWDIO and SWCLK are left open. On this board RUN, SWDIO and SWCLK leave the RP2354B at 0.4 mm pitch
between the strobes and the crystal, with room for one via; the PCjr keeps RUN. The RP is flashed by the S3: the
firmware's PICOBOOT USB host over the RP's own USB, with RUN_CTL (IO4) and BOOTSEL_CTL (IO5) putting the RP in BOOTSEL
(`fujiversal-isa` RUN / BOOTSEL change); the buttons do the same by hand (hold BOOTSEL, press RESET), and the image
still comes from the S3: the RP's USB reaches only the S3. FujiNet-ISA Rev0 keeps its SWD pads for debugging the
shared firmware.

## Power

- **Two inputs:** USB-C's VBUS through F_VBUS (1.1 A hold) and the PCjr's +5V through F_ISA (0.5 A hold), into a
  TPS2116 in priority mode: USB wins whenever it is above ~4.3 V, so a plugged-in USB-C takes the card off the
  PCjr's sidecar budget (about 400 mA for all sidecars; `tools/audit/margins.py`: about 0.21 A average here).
- **The expansion RAM** takes the PCjr's +5V ahead of F_ISA and the mux (Expansion RAM above).
- **Rails, LED, RUN / BOOTSEL:** as the ISA card.

## Firmware: what this board needs

The same as FujiNet-ISA Rev0: the RUN / BOOTSEL pin map (fujinet-firmware #2630), card detect on IO42 left NC, the
hooks unused. PCjr mode comes from GP33 (CLK) held low by R_CLK. The expansion RAM needs nothing: core1 answers
memory reads only in its ROM window and drops every MEMW sample.

## Layout

- **Floorplan:** the RP2354B mid-board, the five switches in a row under it and over the connector, the S3 at the
  top-right corner (its antenna end at the top edge), the CP2102N, USB-C and microSD at the east edge, the power
  section between them. The board grew from the adapter's 124 x 66 mm to 140 x 70 mm for routing room.
- **Hand-routed and locked:** Freerouting and the finisher left three knots around the RP2354B, closed by hand
  (locked 0.15 mm tracks at the rule's 0.12 mm clearance, then the router joined the rest):
  - the north escape: DBG_TX, LED, IRQ, SEL, READY, RESET and ALE straight up from their pins at the pin pitch, one
    45 degree turn together, the control lines east between and above C_IOV41's pads;
  - RUN: one via beside its pin (the only one that fits there), then B.Cu north under the strobes to its pad;
  - A0-A9: A0-A3 into U_SWL's pads from vias just north of them, A4-A7 in from the north-east in pin order, A8 and A9
    off A7's pin.
- **The expansion RAM** (added after the first routing): the SRAM and the '151 west of the RP, under the DIP switch,
  where FID1 used to sit; the board's other copper was copied from the first layout (`tools/reuse_copper.py`). Its
  supply is an In2 island from pin A6's plated hole. D0-D7 leave the connector's west end north-east under every
  switch and the PCJR_5V feed runs on B.Cu under the switch row, so the 30 taps go down under the connector, west,
  and up the channel between its west peg and pin 1. The side LED and its buffer moved 11 mm south out of the
  SRAM's fan-in, their +5V and data line along the bottom edge. The SRAM's pins are taken in the order the taps
  arrive, not by name (`design.SRAM_ADDR`, `SRAM_DATA`). Freerouting, fenced off the switch row and the west edge
  (`tools/reroute_region.py --keepout`), joined 24 taps; the finisher three; the last three (A9, A17, D7) were
  routed one at a time on a 0.025 mm grid and locked. A17 and D7 run along the free lane under the switch bodies,
  D7 from its switch pad: 112 mm from the connector, the longest tap.
- **Placement fixes found while routing:** C_IOV50 north of DVDD 51 (out of the control lines' corridor); the RESET
  steering diode and the S3's RUN control beside the RUN pad; the select line's pad at the control switch.
- **The CP2102N's USB pair:** D+ reaches B.Cu only south of the bridge, where the microSD lines fence it, and goes
  round them: 68.5 mm against D-'s 30.2 mm, 0.26 ns of skew at full speed (edges 4-20 ns).

## Gates

| Check (2026-12-08, KiCad 10.0.8) | Result |
|---|---|
| Netlist parity: kicad-cli netlist vs `design.py`, names included | 140 / 140 nets |
| KiCad ERC, all severities | 0 errors, 0 warnings |
| `tools/audit/edge_pinout.py`: every I/O channel pin against the Technical Reference's two tables (p.2-22, p.3-104) and the PCjr adapter's (itself checked against the jr-IDE and BackBit's sidecar); the netlist; the rows on the board | 248 checks, 0 failures |
| `tools/check_nets.py`: the netlist vs `boards/isa_proto_260402.pio`, `ISACard.cpp` and `fujiversal-isa.h`; the expansion RAM's decode, supply and switch | 162 checks, 0 failures |
| `tools/audit/bus_logic.py`: every PCjr cycle through the switches at switch level, the expansion RAM's included | 3166 checks, 0 failures; 7 of 7 broken netlists caught |
| `tools/audit/margins.py`: levels, read timing, the mux, the LED level, the expansion RAM, power | 43 margins, 0 negative |
| Routing | 100 % on 4 layers; 776 vias (352 GND stitching) |
| KiCad DRC + schematic parity on the saved zone fills | 0 errors, 0 unconnected, 0 parity issues; 2 silkscreen warnings (reference text at the edge) |
| `tools/check_vias.py`: no via in a foreign SMD pad | 776 vias, 0 failures |
| `tools/audit/layout_checks.py`: the layout's claims measured on the copper | 85 / 85: decoupling, the USB pairs, the crystal, the exposed pads, every channel line to its switch (45 mm, 55 for D0-D7, 4 vias at most), every RAM pin to its channel pin (115 mm, 6 vias at most) and each RAM line's copper against 45 pF, the GND and +5V pins, the antenna band, the edges |
| `tools/audit/check_gerbers.py` | 0 failures (852 plated holes, none in a foreign In1 / In2 pour) |
| `tools/audit/check_fab.py`: JLC and PCBWay BOM / CPL / centroid / drills / no order-number text / gerbers | all pass (107 assembled parts; 862 drill hits) |
| `tools/audit/jlc/pad_shapes.py`: EasyEDA-derived lands against EasyEDA's | 42 footprints, 0 failures |
| `tools/case.sh`: the board only touches the shell; every part's box clears it (and the control check fails) | pass |
| kicad-happy 2.2.1 (`tools/audit/run_sch_audit.sh`, `run_pcb_audit.sh`) | SPICE 16 / 16 pass; findings triaged in `docs/design-review-rev0.md` |

## Parts

Every assembled part is JLCPCB-assemblable. `docs/sourcing.md` (2026-12-08: 50 lines, none short at JLCPCB for 5
boards, about USD 30.17 of parts per board).
- **The I/O channel pair, AMP 532771-2 + 532773-2,** is obsolete: State Electronics / connectorpeople.com stock (the
  jr-IDE's source). JLCPCB fits it as consigned parts, two rows in its BOM / CPL (J1A, the receptacle on the
  bottom; J1B, the shroud on the top; `exports/jlcpcb/ORDER-JLCPCB.md`); at PCBWay or by hand it goes on after
  assembly, the receptacle on the back.
- **Against the ISA card:** ESP32-S3-WROOM-1-N16R8 (C2913202) for the 1U, a 0.5 A PTC (C269115) on the PCjr's +5V.
- **The expansion RAM:** CY62148ELL-45ZSXI (C2947424) and 74HCT151D (C547364); the DIP switch is the 6-way sibling
  of the ISA card's 5-way (C6331172). The SRAM is thin at JLC (15 on 2026-12-08): C2952831 is the same part on tape
  (25 more); AS6C4008-55ZIN (C1350078, 2.7-5.5 V) fits the same land and is out of stock.

## Rebuild

```sh
cd IBM-PC/FujiNet-PCjr-Rev0
bash tools/build_all.sh               # footprints, schematic, ERC, the pinout / firmware / bus-logic / margin audits,
                                      # the routed board's net names + DRC, exports, fab gates, the case's checks
LAYOUT=1 bash tools/build_all.sh      # also the board (routing varies run to run)
```

Needs KiCad 10, Python 3 (+ numpy), Java + Freerouting 2.4.1, OpenSCAD for the case. `edge_pinout.py` reads the PCjr
adapter's `gen.py` (`$PCJR_ADAPTER`) and, if present, the Technical Reference scan (`$PCJR_TECHREF`).

## Known limits and open questions

- **Nothing was built or measured:** no PCjr, AMP pair or printed case. The AMP heights in the case are stand-ins
  (VERIFY on a delivered pair); the sidecar latches are not modelled.
- **The PCjr's sidecar budget** is shared: with other sidecars fitted, plug in USB-C (WiFi bursts peak near 0.5 A).
- **The option ROM on an expanded PCjr:** its 2K block follows 40:13h, so it still sits at 110K-112K, inside the
  video window and below what jrConfig rearranges; fujinet-msdos `option-rom/` needs a test under jrConfig and likely
  a move into the expansion RAM.
- **The microSD** sits about 3 mm inside the case's east wall.

## Bring-up

1. **Power on USB-C, off the PCjr:** TP VBUS and TP 5V about 5 V; TP 3V3S3 and TP 3V3 3.3 V.
2. **Flash** the S3 over USB-C from fujinet-firmware `fujiversal-isa`; its updater then puts the RP in BOOTSEL and
   writes the RP's image (README "The RP's SWD").
3. **On the PCjr,** power off: set the DIP switch, slide the sidecar onto the I/O channel, power on. The option ROM's
   banner appears at boot.
4. **The RAM:** with its switch on, POST counts 640K (a longer memory test); jrConfig or PCJRMEM then gives DOS the
   memory. Off, the PCjr is back to 128K.
