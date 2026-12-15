# FujiNet-ZX Rev0

A FujiNet for the Sinclair ZX Spectrum. The card plugs onto the Spectrum's rear expansion edge:
- an RP2354B serves the Z80 bus (ROM paging, I/O ports, the Kempston joystick);
- an ESP32-S3 runs FujiNet: Wi-Fi, the microSD and the virtual drives;
- J2, a through-port, passes every line on to a device plugged in behind.

Status: **Rev0, routed, not yet built.** Every gate below passes on the routed board. The board needs a test fit of
the printed gauge on a 48K / 48K+ (`case/case-spec.md`) before its shell is ordered. Firmware:
`pico/zxspectrum` in fujinet-firmware (`zx_card.h` / `main.c`), which `tools/check_nets.py` checks this netlist
against.

| | |
|---|---|
| Edge | J1: WingTAT ER60BGFBK (2 x 30, 0.1", right angle) on the **underside**, sawn and keyed after delivery; J2: 2 x 27 gold fingers on a 73 mm tab, key slot at position 5 |
| Bus side | 3 x 74LVC245A (A0-A15 in, D0-D7 both ways, 33R series on D), 5 x 74LVC2G17 Schmitt receivers (MREQ, IORQ, RD, WR, CLK, M1, INT, RESET, +5V sense), 3 x 74LVC1G126 (ROMCS, ROM1OE, ROM2OE), 74LVC2G07 (RESET / NMI pulls), 74LVC1G08 (data OE = DRIVE AND RD), 74AHCT1G32 (the through-port's A15, on the Spectrum's +5V) |
| Ports | DE9 Kempston joystick (74LVC165A, with the NMI button and a 3-way DIP: +3 / OFF / KEMP), EAR out (3.5 mm), microSD, USB-C (CP2102N to the S3), WS2812B status LED |
| Power | the Spectrum's +5V never powers the card: USB-C VBUS -> TLV62569 buck (+3V3, the S3) and AP2112K LDO (+3V3_RP, the RP2354B and the bus side) |
| Board | 110 x 108 mm with the tab, 6 layers, 1.6 mm, ENIG + hard gold fingers with a 45 degree bevel |
| Shell | two printed halves (JLC3DP), 115 x 101 x 21 mm, J1's front out of the south face (`case/`) |

## The edge

Seen from above with the Spectrum to the south, position 1 is at the west end and the upper row (B) is on top. Both
are Sinclair's numbering, right to left as you look into the machine's rear. J1 sits on the underside, so its front
tail row (the socket's lower contacts) meets the Spectrum's upper fingers. Position n of the edge is socket position
n + 1: pads 2n + 1 (upper) and 2n + 2 (lower). The socket's spare positions 0 and 29 are sawn off, and position 5
is the key.

| Pos | Upper (B) | Lower (A) | Pos | Upper (B) | Lower (A) |
|---|---|---|---|---|---|
| 1 | A15 (J2: A15 OR A15_DENY) | A14 | 15 | /HALT | VIDEO, +2A/+3 /ROM2OE |
| 2 | A13 | A12 | 16 | /MREQ | /Y, +3 /DRD |
| 3 | D7 | +5V | 17 | /IORQ | V, +3 /DWR |
| 4 | /ROM1OE (+2A/+3; 48K NC) | +9V | 18 | /RD | U, +3 /MTR |
| 5 | key | key | 19 | /WR | /BUSRQ |
| 6 | D0 | GND | 20 | -5V | /RESET |
| 7 | D1 | GND | 21 | /WAIT | A7 |
| 8 | D2 | CLK | 22 | +12V | A6 |
| 9 | D6 | A0 | 23 | 12V AC (+3: -12V) | A5 |
| 10 | D5 | A1 | 24 | /M1 | A4 |
| 11 | D3 | A2 | 25 | /RFSH | /ROMCS |
| 12 | D4 | A3 | 26 | A8 | /BUSACK |
| 13 | /INT | IORQGE | 27 | A10 | A9 |
| 14 | /NMI | GND | 28 | RESET (+2A/+3; passed through only) | A11 |

`tools/audit/edge_pinout.py` checks every J1 tail and J2 finger against three sources, per model (48K, 128K, +2,
+2A/+3): MAME's `exp.h`, the +3 manual's chapter 10, and the k1 table (`datasheets/zx-*.txt`). It also checks J1 on
the underside, pin 1 west, J2's sides and key slot, and the board's south edge 4.8 mm from J1's front row. Two
findings from that audit shaped the design:
- Upper 28 on the +2A/+3 is RESET without a bar: likely the FDC's active-high reset. It passes straight through,
  never joined to lower 20 (/RESET).
- The k1 table writes it /RESET; MAME and the +3 manual write RESET.

**The through-bus.** Every edge line runs from J1 to J2 on In2: two locked lanes per position, 0.6 mm apart. A via
fits the 1.74 mm gap at each position boundary anywhere within +-0.42 mm of its center (`tools/gen_pcb.lanes()`).
The edge's supplies run 1.0-1.5 mm wide in their own gaps: +5V at 1.4 mm and +9V at 1.5 mm (about 1 A for a 10 C rise on
0.5 oz inner copper), -5V, +12V and 12V AC at 1.0 mm. Only A15 differs: J2's A15 is A15 OR A15_DENY, a 74AHCT1G32
on the Spectrum's own +5V, so a device behind sees the card's paged-in window as upper memory even when the card is
unpowered.

## Gates

`bash tools/build_all.sh` (LAYOUT=1 once to place and route, then plain) runs them all:

| Gate | Result |
|---|---|
| Schematic drawing checks, netlist parity (`tools/gen_sch.py`) | 0 / 0, 173 nets |
| KiCad ERC | 0 errors, 0 warnings |
| `audit/edge_pinout.py`: J1 / J2 against MAME, the +3 manual, k1, per model, and on the board | 598 checks, 0 failed |
| `check_nets.py`: the netlist against the firmware (`zx_card.h`, `main.c` from ~/Workspace/fn-zx) | 159 checks, 0 failed |
| `audit/bus_logic.py`: every Z80 cycle through the buffers and gates, both power-off cases | 265 checks, 0 failed |
| `audit/bus_logic_mutants.py`: seven broken netlists | 7 of 7 caught |
| `audit/jlc/pad_shapes.py`: EasyEDA-derived lands | 45 footprints, 0 failures |
| `audit/margins.py`: levels, loads, read timing, ROM overrides, EAR, LED level, power | 38 margins, 0 negative |
| KiCad DRC with schematic parity (routed board) | 0 errors, 0 unconnected, 0 parity issues |
| `check_vias.py`: no via in another net's SMD pad | 932 vias, 0 failures |
| `audit/layout_checks.py`: the layout's claims measured on the copper | 87 checks, 0 failures |
| Shell `check` view, `audit/shell_walls.py` | empty; every wall at least 1.2 mm |
| `audit/check_gerbers.py`, `audit/check_fab.py` (JLCPCB and PCBWay packages) | 0 failures; all pass |
| `audit/sourcing.py` (2026-12-15) | 58 lines; U23 (AP2112K) short at JLCPCB (LCSC has 3,700); parts USD 17.04 per board |

`docs/design-review-rev0.md` has the details, the kicad-happy reports and their triage, and the cost.

## Building

- **Board:** `exports/jlcpcb/ORDER-JLCPCB.md` (or `exports/pcbway/ORDER-PCBWay.md`) walks through the order: 6
  layers, ENIG, hard gold fingers with a 45 degree bevel on the tab, every via epoxy filled and capped, Standard
  PCBA, and THT assembly for J1 on the bottom, the DE9 and the EAR jack. Five boards landed: about USD 485 (97 a
  board), USD 548 with white printed shells (`docs/design-review-rev0.md`, Cost).
- **J1 after delivery:**
  1. Saw the socket's two end walls off its front overhang at |x| 35.56 mm. The overhang is off the board, so the
     saw never touches it.
  2. Clear the swarf.
  3. Push the key (`case/FujiNet-ZX-Shell-key.stl`, or a 1.2 x 1.5 mm styrene strip 6.5 mm long) to the back of
     position 5's slot.

  **Never plug the card in or out with the Spectrum on, and never without the key.**
- **Shell:** print `case/FujiNet-ZX-Shell-gauge.stl` at home first and push it onto the Spectrum's edge
  (`case/case-spec.md`). Then order the halves and two plungers from JLC3DP, plus 4 x M3 x 16 countersunk screws.

## Firmware notes (not board changes)

- `zx_power_lost()` should drop ROMCS_EN, ROM2OE_EN and A15_DENY. Otherwise, with the Spectrum off, the card drives
  its /ROMCS through R33 (680R) and the +2A/+3's ROM OE through R7 / R8 (1k).
- The Investronica 128 has no CLK on the edge: the watchdog must not rely on CLK alone.
- The pin map leaves PIN_CARD_DETECT unconnected. The board's microSD detect is on the S3's IO42.

## Layout

Generated, not drawn:
- `tools/placement.py` places every part.
- `tools/gen_pcb.py` writes the outline, Raspberry Pi's RP2350 regulator corner (`tools/rpi_core_graft.sexpr`),
  the In2 lanes, the plane fan-out and the rules.
- `tools/rp_escape.py --draw` gives every RP2354B signal pin a locked escape fan: an F.Cu stub out of the 0.4 mm
  pitch, then a 45 degree spread to 0.8 mm and a via in one of two staggered rows. Freerouting walled itself in
  between those pins; with the fans drawn first, no RP pin is left open.
- `tools/route_board.sh` routes with Freerouting 2.4.1 and the grid finisher, then:
  - prunes dead-end vias (`tools/prune_dangling.py`);
  - adds GND vias beside the USB pair's and the clocks' layer changes (`tools/return_vias.py`);
  - stitches GND, fills the zones and checks DRC.
- Routing varies run to run.
- Vias are 0.6 / 0.3 mm. A drill under 0.3 mm makes JLCPCB add its Kelvin test and Tg155 material: USD 58.70 ->
  97.15 for five PCBs.

The stack:
- In1 is the GND plane, with GND pours on F and B stitched to it.
- In2 carries the through-bus lanes and their taps.
- In3 carries signals, east-west across the lanes.
- In4 is +3V3 (the S3's rail) with a +3V3_RP island under the RP2354B, the bus side and the 165.

Two GND planes (In1 and In4, power on In3) left 30 connections that neither Freerouting nor the grid finisher
could close: in the lane band only F and B could cross. The S3's antenna overhangs the east edge inside
Espressif's keep-out, which its footprint carries and which holds on every layer.

## License

CERN-OHL-W-2.0, as the rest of fujinet-hardware. The RP2350 regulator corner is Raspberry Pi's minimal design (MIT).
