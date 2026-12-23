# FujiNet-BBC Rev0

A FujiNet for the Acorn BBC Micro, on its 1MHz bus. The card sits on the desk at the end of a 34-way ribbon:
- an RP2354B serves FRED (&FC00-&FCFF) and JIM (&FD00-&FDFF) from a PIO core;
- an ESP32-S3 runs FujiNet: Wi-Fi, the microSD and the virtual drives;
- J2, a feed-through header, passes the whole bus on to the next device (Acorn AN003 asks every 1MHz bus peripheral
  for one).

The board is laid out for **fujinet-nio first**: the RP reaches the S3 on a UART with RTS / CTS (the link NIO's
`FUJIBUS_LINK_UART` profile takes) as well as by its native USB (the classic fujiversal link: RP = CDC device, S3 =
host). So a fujinet-firmware port can come later on the same board.

Status: **Rev0, routed, not yet built.** Every gate below passes on the routed board. No firmware exists yet:
`docs/bbc_card.h` is the contract this board ships (pins, register model, bus rules), and `tools/check_nets.py`
checks the netlist against it.

| | |
|---|---|
| Machines | BBC Model B, B+, Master 128 (Acorn AN003's list); an Electron through an add-on that provides a 1MHz bus (an AP5-style interface); the Master Compact has no 1MHz bus |
| Bus | J1: 2 x 17 shrouded box header (XFCN BH254V-34P), the ribbon from the BBC; J2: the same, pin for pin, for the next device |
| Bus side | 74LVC245A (A0-A7 in), 74LVC245A (D0-D7 both ways, 33R series), 74LVC1G14 (1MHzE, inverted), 3 x 74LVC2G17 (R/W, NPGFC, NPGFD, NRST, and E_N's delayed copy), 74LVC1G08 (the data buffer's OE*), 74LVC2G07 (NIRQ / NNMI pulls, behind open solder jumpers), Analogue In from a PWM (behind an open jumper) |
| FujiNet | ESP32-S3-WROOM-1-N16R8, microSD, USB-C (CP2102N to the S3), WiFi / bus LEDs (NIO's), buttons A (BOOT) and B, WS2812B status LED |
| Power | the bus carries none: USB-C or a lead from the BBC's auxiliary power output into a TPS2116 power mux (the BBC's lead first), neither feeding the other; TLV62569 buck (+3V3, the S3), AP2112K LDO (+3V3_RP, the RP2354B and the bus side) |
| Board | 84 x 100 mm, 4 layers, 1.6 mm, ENIG |
| Shell | two printed halves (JLC3DP), 89 x 105 x 18.3 mm: J1, J2 and the aux header through roof windows, USB-C and the microSD out of the east wall, plungers for buttons A and B (`case/`) |

## The bus

Acorn's Application Note 003 "1MHz Bus" (BBC B, B+, Master 128), the Master Service Manual's PL5 table and MAME's
`1mhzbus.h` agree pin for pin (`tools/audit/bus_pinout.py` checks all three, `datasheets/`):

| Pin | Signal | Pin | Signal | Pin | Signal |
|---|---|---|---|---|---|
| 1, 3, 5, 7, 9, 11, 13, 15, 17, 26 | 0V | 10 | NPGFC (page &FC, FRED) | 18-25 | D0-D7 |
| 2 | R/W | 12 | NPGFD (page &FD, JIM) | 27-34 | A0-A7 |
| 4 | 1MHzE | 14 | NRST (an output) | | |
| 6 | NNMI (open collector, 3k3) | 16 | Analogue In (9k; Master: "audio in/out, see LK1") | | |
| 8 | NIRQ (open collector, 3k3) | | | | |

There is no power on the bus ("No power may be drawn from the BBC Microcomputer", AN003). J1 and J2 are turned 180
on the board: pin 1 (the square pad) is at their east end and the key slots face north, toward the chips. A straight
34-way ribbon with its two IDC sockets crimped the same way round joins pin n to pin n, so the BBC's header goes to
J1 and J2 goes to the next device. AN003 asks for 600 mm of ribbon at most.

**Timing** (AN003 Fig. 1, in ns): address and R/W set-up before 1MHzE rises 300, held 30 after it falls; NPGFC /
NPGFD set-up 250, held 30; write data valid within 150 of the rise, held 50 after the fall; read data wanted 200
before the fall, held 30 after it. NPGFC and NPGFD are a raw address decode and glitch. A CPU access that starts
while 1MHzE is high is addressed twice (AN003 section 5), so the firmware takes an access only if its select was low
at the rise (`docs/bbc_card.h`, rule 1).

**The data buffer.** Its DIR is DRIVE (an RP pin), its OE* = DRIVE AND E_N_DLY (a 74LVC1G08). E_N_DLY is E_N
through 1k into 56 pF, squared up by a Schmitt channel. With DRIVE low the buffer listens in every cycle. With DRIVE
high it drives only while 1MHzE is high. It lets go 36-88 ns after 1MHzE falls, in hardware, whatever the firmware
is doing. That meets AN003's 30 ns read hold, and with the BBC off there is no 1MHzE, so the card cannot drive an
unpowered machine even with DRIVE stuck high (`tools/audit/bus_logic.py`; `tools/audit/margins.py` holds the
numbers). The plan had DRIVE gated by NRST; gating by 1MHzE covers that case and also times the release.

**The hooks.** NIRQ, NNMI and Analogue In each pass through a solder jumper that ships **open**, for later firmware.
Disc and Econet systems lean on NMI, so close JP_NMI only for a reason. On a Master 128, check LK1 before closing
JP_AUD: the Master's manual calls pin 16 "audio in/out".

## Registers (firmware's choice)

The RP decodes all of A0-A7 and the page selects by table lookup, so only its own block answers. The base address is
set in firmware (no switch). The default is **&FCD8**: inside Acorn's user range &FCC0-&FCFE, clear of MAME's 1MHz
bus devices (AutoPROM at &FCD0 / &FCD1 / &FCDC, Cisco at &FCE8) and of the Electron AP5's Tube at &FCE0-&FCEF.
DATA, STATUS and CONTROL sit at +0 / +1 / +2. JIM paging through &FCFF is reserved for 256-byte sector transfers,
one DFS sector a page. fn-rom (the BBC side) already has a `BUILD_INTERFACE=1MHZ` slot and a raw `fuji_link_*`
channel layer for this.

## Power

The card draws about 0.5 A at its peaks (the S3 transmitting). Two sources go into a TPS2116 power mux in priority
mode (FujiNet-ISA Rev0's), and reverse current is blocked both ways:
- the BBC's auxiliary power output, the first choice above ~4.3 V;
- USB-C, for the bench or an Electron.

**The aux lead** (optional) is made up from:
- an AMP 6-way plug for the BBC Model B's auxiliary power output: housing 1-350234-9, male pins 350664-1, as the
  Service Manual's Fig. 10 names them. The pin-out on that 6-way plug is 1 0V, 2 0V, 3 +5V, 4 +12V, 5 NC, 6 -5V;
  **check it against Fig. 10 before wiring**;
- a JST XH 2-pin housing (XHP-2 with SXH-001T-P0.6 contacts) for J_AUX: +5V on pin 1, 0V on pin 2.

The aux output gives +5V at 1.25 A for every add-on together, so on a disc-laden machine use USB-C. The Master 128's
aux connector is not confirmed from a primary source. An Electron's expansion caps all modules together at 500 mA, so
on the Electron the card runs from USB-C.

## Layout

4 layers: F.Cu signals and GND pour, In1 GND, In2 +3V3 with +3V3_RP and +5V islands, B.Cu signals and GND pour. The
floorplan (`tools/placement.py`):
- J1 and J2 along the south edge;
- the receivers in rows between J1 and the RP2354B, whose bus pins run round its south-west corner, along its south
  side and up its south-east corner in the headers' west-to-east order (address, data, strobes);
- the S3 in the north-east corner, its antenna on the north edge (Espressif's keep-out off the board);
- the microSD, USB-C and the power block down the east edge;
- the buttons along the north edge.

Bit order inside each group runs opposite to the RP's pins, so the router absorbs one reversal per group.

`bash tools/build_all.sh` regenerates and checks everything; `LAYOUT=1` re-places and re-routes the board (routing
varies run to run). The pipeline is FujiNet-ZX Rev0's, cut down to four layers.

## Gates

| Gate | Result |
|---|---|
| ERC | 0 errors, 0 warnings |
| Netlist parity (`tools/gen_sch.py`) | 128 nets |
| `tools/audit/bus_pinout.py` | 115 checks, 0 failed |
| `tools/check_nets.py` (vs `docs/bbc_card.h`) | 68 checks, 0 failed |
| `tools/audit/bus_logic.py` | 209 checks, 0 failed |
| `tools/audit/bus_logic_mutants.py` | 7 of 7 broken netlists caught |
| `tools/audit/margins.py` | 34 margins, none negative |
| `tools/audit/jlc/pad_shapes.py` | 49 footprints against their EasyEDA originals, 0 failures |
| DRC with schematic parity | 0 errors, 0 unconnected, 0 parity issues; 3 silkscreen warnings where the S3's outline meets the north edge |
| `tools/check_vias.py` | 650 vias, none on another net's SMD pad |
| `tools/audit/layout_checks.py` | 77 checks, 0 failed |
| `tools/audit/check_gerbers.py` | 0 failures |
| `tools/audit/check_fab.py` | all checks pass (JLC + PCBWay packages, 128 placed parts) |
| Shell (`part = "check"`, `tools/audit/shell_walls.py`) | nothing touches it; walls 1.41 / 1.20 / 1.21 mm (JLC3DP: 1.2) |
| Stock (`tools/audit/sourcing.py`, 2026-12-23) | nothing short at JLCPCB for 5 boards; about USD 13.45 of parts a board |
| JLCPCB quote (2026-12-23, signed in: 5 boards + 5 shells) | USD 302.47 in one cart (PCB 25.70, Standard PCBA 214.72, JLC3DP shells 20.35, shipping 41.70) + 7.94 to bake the WS2812B; about USD 437 landed in the US with duty and tax, 87 a board |

Routing (`tools/route_board.sh`): Freerouting (10 passes) left 7 links open by KiCad's count, and the grid finisher
closed all 7; then GND stitching (275 vias) and the zone fills. The RP2354B's escapes are drawn first
(`tools/rp_escape.py`, 48 of 49 kept), and the TPS2116's corner is drawn copper (FujiNet-ISA Rev0's).

## Not done in Rev0

- No firmware: the RP bridge (and a MAME 1MHz bus device to develop it on), NIO's pin map and profile, fn-rom's 1MHZ
  channel and a classic fujinet-firmware port are separate work.
- The shell is not test-printed or test-fitted.
- Not built, not tried on a BBC.
