# FujiNet-PCjr Rev0

FujiNet for the IBM PCjr: a sidecar on the PCjr's 60-pin I/O channel, with the channel passed through for the next
sidecar. It runs the PC ISA bring-up's firmware unchanged (`fujinet-firmware` `fujiversal-isa`, RP board
`isa_proto_260402`): the same image as FujiNet-ISA Rev0 picks PCjr mode itself from a stopped CLK.
- **RP2354B:** serves the I/O channel: the option ROM (fujinet-msdos `option-rom/`) at a jumpered segment, two I/O
  ports at a jumpered base, -CARD SLCTD on its own answers; IRQ and READY hooks for later firmware.
- **ESP32-S3-WROOM-1-N16R8:** the FujiNet (`fujiversal-isa`) and the RP's USB host; its PCB antenna at the board's
  top edge, under the case's plastic.
- **Also on the board:** a microSD and USB-C at the PCjr's back, a side-lit status LED toward the user, a 5-way DIP
  switch (I/O base, ROM base, FD4) under a window in the case, and a CP2102N bridge (console, flashing, power).
- **The bus side:** five SN74CB3T3245 FET bus switches between the channel and every RP bus pin, as on the ISA card.

**Status (2026-12-08): designed, not built.** Every gate passes (table below). Ready for a 5-board pilot once the
firmware pin-map PR is merged and an AMP 532771-2 / 532773-2 pair is in hand.
- **Derived from** FujiNet-ISA Rev0 (same tools, schematic blocks and parts) and the PCjr adapter Rev0
  (fujiversal-pcb-prototype `PCjr-adapter`: the connector footprint, its position on the board, the printed case).
- **Board:** 4 layers, 140 x 70 mm, an M3 hole in each corner. Parts on the front only, the AMP receptacle on the
  back: 116 parts in `design.py`: 101 assembled, 11 bare test pads, 3 solder jumpers and the hand-fitted I/O channel
  connector. No logic-analyser header and no SWD pads (the ISA card has both): test pads carry RUN, the debug UART,
  the select line, DVDD, the spare GP46 / 47 and GND.
- **Case:** `case/` (two printed halves, 145.2 x 75.2 x 11.6 mm, 0.8 mm under the IBM sidecars' 76 mm). `case/case-spec.md`
  has every number.
- **Schematic:** every sheet wired, in signal-flow order: pcjr-bus (the connector, the switches, the hooks) hands
  the RP_A / RP_D buses and the control lines to rp-core, which talks to fujinet (the S3) and usb; power carries the
  USB / PCjr mux and the rails.

## The I/O channel

The PCjr Technical Reference's I/O channel (p.2-22 and p.3-104): the board's B.Cu face carries the AMP 532771-2
receptacle that meets the PCjr, the F.Cu face the 532773-2 pin shroud for the next sidecar, both on the same 60
pins. The A row sits 11.43 mm and the B row 8.89 mm above the bottom edge, pin 1 toward the PCjr's front (the
adapter's and the jr-IDE's position). `tools/audit/edge_pinout.py` checks every pin against three sources.

| Lines | Pins | Card |
|---|---|---|
| D0-D7 | A1 B1 B2 A3 B3 A4 A5 B5 | U_SWH (D0-3), U_SWD (D4-7) -> GP20-27 |
| A0-A19 | B6 A7 B7 A8 A9 B9 B10 A11 B11 A12 A13 B13 B14 A15 A16 B16 A17 B18 A19 B19 | U_SWL (A0-7), U_SWM (A8-15), U_SWH (A16-19) -> GP0-19 |
| -MEMR -MEMW -IOR -IOW | B21 B22 A20 A21 | U_SWD -> GP28 29 30 31 |
| ALE, RESET | B23, A25 | U_SWC -> GP34, GP35 |
| -CARD SLCTD | B27 | U_SWC <-> GP32 (the firmware drives it low in its own answers) |
| READY | B26 | JP_RDY (open) <- U_SWC <- GP36 |
| IRQ2, IRQ7 | A29, B29 | JP_IRQ2 / JP_IRQ7 (open) <- U_SWC <- GP38 |
| +5V | A6, A26 | F_ISA (0.5 A) -> the mux's VIN2 |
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

As the ISA card's: IO1 / IO0 pick 2C0h, 2A0h, 280h or 300h; ROM1 / ROM0 pick CC00h, C800h, D000h or D800h (from
D000h up a PCjr checks the cartridge CRC, which the card writes); FD4 lets FujiNet have four BIOS floppy units with
a hard disk present. The silkscreen on the back carries the table.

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
- **Rails, LED, RUN / BOOTSEL:** as the ISA card.

## Firmware: what this board needs

The same as FujiNet-ISA Rev0: the RUN / BOOTSEL pin-map change (branch `fujiversal-isa-run-bootsel`), card detect
on IO42 left NC, the hooks unused. PCjr mode comes from GP33 (CLK) held low by R_CLK.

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
- **Placement fixes found while routing:** C_IOV50 north of DVDD 51 (out of the control lines' corridor); the RESET
  steering diode and the S3's RUN control beside the RUN pad; the select line's pad at the control switch.
- **The CP2102N's USB pair:** D+ reaches B.Cu only south of the bridge, where the microSD lines fence it, and goes
  round them: 68.5 mm against D-'s 30.2 mm, 0.26 ns of skew at full speed (edges 4-20 ns).

## Gates

| Check (2026-12-08, KiCad 10.0.8) | Result |
|---|---|
| Netlist parity: kicad-cli netlist vs `design.py`, names included | 138 / 138 nets |
| KiCad ERC, all severities | 0 errors, 0 warnings |
| `tools/audit/edge_pinout.py`: every I/O channel pin against the Technical Reference's two tables (p.2-22, p.3-104) and the PCjr adapter's (itself checked against the jr-IDE and BackBit's sidecar); the netlist; the rows on the board | 248 checks, 0 failures |
| `tools/check_nets.py`: the netlist vs `boards/isa_proto_260402.pio`, `ISACard.cpp` and `fujiversal-isa.h` | 151 checks, 0 failures |
| `tools/audit/bus_logic.py`: every PCjr cycle through the switches at switch level | 1082 checks, 0 failures; 3 of 3 broken netlists caught |
| `tools/audit/margins.py`: levels, read timing, the mux, the LED level, power | 28 margins, 0 negative |
| Routing | 100 % on 4 layers; 661 vias (326 GND stitching) |
| KiCad DRC + schematic parity on the saved zone fills | 0 errors, 0 unconnected, 0 parity issues; 2 silkscreen warnings (reference text at the edge) |
| `tools/check_vias.py`: no via in a foreign SMD pad | 661 vias, 0 failures |
| `tools/audit/layout_checks.py`: the layout's claims measured on the copper | 81 / 81: decoupling, the USB pairs, the crystal, the exposed pads, every channel line to its switch (45 mm, 55 for D0-D7, 4 vias at most), the GND and +5V pins, the antenna band, the edges |
| `tools/audit/check_gerbers.py` | 0 failures (742 plated holes, none in a foreign In1 / In2 pour) |
| `tools/audit/check_fab.py`: JLC and PCBWay BOM / CPL / centroid / drills / no order-number text / gerbers | all pass (101 assembled parts; 747 drill hits) |
| `tools/audit/jlc/pad_shapes.py`: EasyEDA-derived lands against EasyEDA's | 40 footprints, 0 failures |
| `tools/case.sh`: the board only touches the shell; every part's box clears it (and the control check fails) | pass |
| kicad-happy 2.2.1 (`tools/audit/run_sch_audit.sh`, `run_pcb_audit.sh`) | SPICE 15 / 15 pass; findings triaged in `docs/design-review-rev0.md` |

## Parts

Every assembled part is JLCPCB-assemblable. `docs/sourcing.md` (2026-12-08: 48 lines, none short at JLCPCB for 5
boards, about USD 22.91 of parts per board).
- **The I/O channel pair, AMP 532771-2 + 532773-2,** is obsolete: State Electronics / connectorpeople.com stock (the
  jr-IDE's source). Hand-solder it after assembly, the receptacle on the back.
- **Against the ISA card:** ESP32-S3-WROOM-1-N16R8 (C2913202) for the 1U, a 0.5 A PTC (C269115) on the PCjr's +5V.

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
- **The microSD** sits about 3 mm inside the case's east wall.

## Bring-up

1. **Power on USB-C, off the PCjr:** TP VBUS and TP 5V about 5 V; TP 3V3S3 and TP 3V3 3.3 V.
2. **Flash** the S3 over USB-C from fujinet-firmware `fujiversal-isa`; its updater then puts the RP in BOOTSEL and
   writes the RP's image (README "The RP's SWD").
3. **On the PCjr,** power off: set the DIP switch, slide the sidecar onto the I/O channel, power on. The option ROM's
   banner appears at boot.
