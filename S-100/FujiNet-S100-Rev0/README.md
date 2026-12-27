# FujiNet-S100 Rev0

A FujiNet on one full-size S-100 card: an RP2354B answers the bus, an ESP32-S3 on the same card runs FujiNet. It is
the card fujinet-firmware's `pico/s100` describes, with that firmware's pin map unchanged. First machines: MITS Altair
8800 and IMSAI 8080.

Status: **Rev0, routed, not built.** The firmware has run in emulation only, so this is its first hardware.

| | |
|---|---|
| Machines | Altair 8800, IMSAI 8080 (8080 at 2 MHz); Z80 cards at 4 and 6 MHz by the timing gate; IEEE 696 machines |
| What it answers | the FujiBus pipe (4 I/O ports), an 88-2SIO (4 ports), the 88-DCDD / FDC+ disk controller (08h-0Bh), a 256-byte boot page |
| Bus side | 3 x 74AHCT541 (A0-A15, status), 3 x 74LVC245A (into the RP), 74LVC2G17 Schmitts (pSYNC, pDBIN, RESET*, POC*), 74ACT541 onto DI0-DI7, 74LVC07A open drain (PRDY, PHANTOM*, INT*) |
| Glue | 4 x 74HC688 comparators, 74AHCT00 / 08 / 32, 2 x 74ACT74 (wait state, boot flags), 3 x 74HCT165 (the switches, read back) |
| FujiNet | ESP32-S3-WROOM-1U-N16R8 (external antenna), microSD, USB-C (CP2102N to the S3), WiFi / bus LEDs, buttons A (BOOT) and B, WS2812B |
| Power | the bus's +8 V through a fuse into an AP63205 5 V buck, or USB-C; a TPS2116 picks the bus first and neither feeds the other |
| Board | 254 x 127 mm plus the finger tab, **2 layers**, 1.6 mm, 100 gold fingers at 0.125 in, beveled; every part surface mount, on top |

## Set it up

**Switches** (ON = 1; each is labeled on the board). A new card may arrive with every switch off, so set these first:

| Switch | Sets | Firmware's default |
|---|---|---|
| PIPE PORT (6) | A2-A7 of the pipe's four ports | A0h: A5 and A7 on |
| 2SIO PORT (6) | A2-A7 of the 2SIO's four ports | 14h: A2 and A4 on |
| BOOT PAGE (8) | A8-A15 of the boot page | FF00h: all on. Move it if a monitor ROM already sits there |
| OPTIONS (8) | FDC, SIO, ROM (the boot page), PHA (drive PHANTOM*), POJ (power-on jump), C0 / C1 (console type), spare | |

Console type (C1 C0): 00 = 2SIO at 10h, 01 = 88-SIO at 00h, 10 = IMSAI SIO-2 at 02h.

**Leave FDC off if the machine has its own controller at 08h**, and keep the card's 2SIO off the machine's own ports.

**Solder jumpers, all open as shipped.** IEEE 696 makes pins 20, 53 and 70 ground. On an Altair or an IMSAI they are
signals, so **leave G20, G53 and G70 open there**:
- 20 is UNPROTECT: the IMSAI pulls it up.
- 53 is SSW DSB*: grounded, an IMSAI's CPU card would ignore the data bus.
- 70 is PROTECT: grounded at the IMSAI's front panel.

Close them only in an IEEE 696 machine. INT connects the RP to INT*, which the firmware does not use yet.

**Antenna.** Run a U.FL to RP-SMA lead from the ESP32-S3 module to a hole in the rear panel. The cabinet is metal, so
the card needs it.

**On the bench.** USB-C alone powers the card. With the machine off, or no machine at all, the bus drivers stay off.

## How a cycle works

pSYNC's rising edge arms a flip-flop in every bus cycle. When the switches' decode matches, that pulls PRDY and tells
the RP which block was hit (WAITQ, BLK0 / BLK1). The RP answers, drives DI0-DI7 through the 74ACT541 if it is a read,
and pulses /WAIT_CLR to let the CPU go, so it has no deadline to miss. The one race is pulling PRDY low before the CPU
samples it, and that is gates only (`tools/audit/margins.py`):

| CPU | Allowed | This card | Spare |
|---|---|---|---|
| 8080, 2 MHz | 400 ns | 152 ns | 248 ns |
| Z80, 4 MHz | 180 ns | 112 ns | 68 ns |
| Z80, 6 MHz | 120 ns | 112 ns | 8 ns |

## Layout

Two layers were enough. The solder side is ground, broken under the RP2354B, its bus lanes, the USB pair and the two
bucks only by the RP's own short supply links and one hop of a slow line (PINTE); the glue's crossings share it elsewhere. The supplies are pours on the component side, over a locked 2 mm track
from the 5 V buck to the power mux.

The RP2354B leaves on the component side alone (`tools/rp_fan.py`): its GPIO order matches the three 74LVC245As', so
DO0-7, A0-7 and the status lines run pad to pad with no via and no crossing, and DI0-7 run the same way to their driver.
Its core-regulator corner is Raspberry Pi's own minimal design, moved over as copper.

`bash tools/build_all.sh` regenerates and checks everything. `LAYOUT=1` places and routes the board again, and routing
varies run to run. `tools/design.py` holds every part and net, `tools/placement.py` the floorplan; the KiCad files are
their output.

## Gates

| Gate | Result |
|---|---|
| ERC, DRC with schematic parity, unconnected | 0 / 0 / 0 |
| `audit/edge_pinout.py`: every finger against IEEE 696, the Altair 8800b and the IMSAI 8080 | 439 checks, 0 failed |
| `check_nets.py`: the netlist against the firmware's `s100_card.h` | 140 checks, 0 failed |
| `audit/bus_logic.py`: the drawn gates against the firmware's own model of them, every decode | 168,946 cases, 0 failed |
| `audit/bus_logic_mutants.py`: the same gate on 26 broken netlists | 26 caught |
| `audit/margins.py`: wait-state timing, levels, power, heat | 38 margins, 0 negative |
| `audit/layout_checks.py`: decoupling, regulators, USB, bus lines, ground, measured on the copper | 0 failed |
| `audit/check_gerbers.py`, `audit/check_fab.py`: the files each fab gets | 0 failed |

What the gates do not cover: no board exists, so nothing here has been measured. The IMSAI pinout was read from
published redraws, not IMSAI's own sheets.

## Ordering

`exports/jlcpcb/ORDER-JLCPCB.md` and `exports/pcbway/ORDER-PCBWay.md` hold the files, options and placement checks.

## Firmware

`docs/s100_card.h` and `docs/s100_glue.h` are copies of `pico/s100`'s (the second with longer parameter names). Rev0 wires these ESP32-S3 pins that
`include/pinmap/fujiversal-s100.h` still leaves unconnected:

| Signal | GPIO | | Signal | GPIO |
|---|---|---|---|---|
| RP RUN | 4 | | button A (BOOT) | 0 |
| RP BOOTSEL | 5 | | button B | 14 |
| microSD card detect | 42 | | LED WiFi / LED bus | 2 / 1 |

Until RUN and BOOTSEL are in that file, the S3 cannot reflash the RP: use the SWD test pads.
`test_timing` takes the 74HC688 at 45 ns; the part fitted here is 53 ns, which the table above uses.

License: CERN-OHL-W-2.0. The RP2350 regulator corner is Raspberry Pi's (MIT, `tools/RPI-MINIMAL-LICENSE.txt`).
