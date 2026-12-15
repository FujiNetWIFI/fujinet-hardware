# FujiNet-ZX shell: dimension dossier

The card hangs off the ZX Spectrum's rear edge. J1 is a right-angle 0.1" socket on the board's underside, a WingTAT
ER60BGFBK with its end walls sawn off. It slides onto the Spectrum's own edge fingers, so the board lies flat behind
the machine. J2, the through-port, is the board's north tab: gold fingers with a key slot at position 5, so a device
behind plugs onto it as it would onto a Spectrum.

The shell is a two-piece box round the board:
- it stops at the board's south edge, so J1's sawn front stands 10.6 mm out of it;
- the tab leaves through a notch in its north face;
- the USB-C, the EAR jack and the DE9 leave through its west wall, the microSD through its east wall;
- the ESP32-S3's antenna sits behind the east wall, which is plastic.

`FujiNet-ZX-Shell.scad` is the shell. `part` selects the output:

| `part` | What it gives | Print |
|---|---|---|
| `bottom` | The bottom half: a tray with bosses under the board, open under J1 | floor down |
| `top` | The top half, turned roof-down by a rotation (never a mirror) | roof down |
| `plunger` | A button plunger; print two (NMI, Spectrum RESET) | cap down |
| `key` | J1's key: a 1.2 x 1.6 x 6.5 mm web | flat |
| `gauge` | The fit gauge: J1's sawn front, its slot and key, and a strip of the shell's south face | north face down |
| `assembled` | The assembly | - |
| `check` | Renders **empty** only when nothing touches what it must not | - |

The `check` view covers the board, every top-side part's box, J1's body and the key against both halves, and the
plungers against the roof and every part. `tools/build_all.sh` runs it, then `tools/audit/shell_walls.py` (every
wall of the halves and the plunger at least 1.2 mm, JLC3DP's minimum). Before that it regenerates:
- `board-anchors.scad` (outline, holes, ports, buttons, LEDs), from `tools/case_parts.py`;
- `board-parts.scad` (every top-side part's body box and datasheet height, plus J1's tails), from the same script.

## Frame

X runs east of J1's center line and Y north of the board's south edge (`tools/board_geom.py`'s x and s). Z = 0 is the
board's underside. The bottom half is everything below Z = 0, the top half everything above. Four M3 x 16 countersunk
screws go in from the bottom, through the board's holes, into pilot holes in the top half's bosses.

## Sources

| Item | Value | Source |
|---|---|---|
| J1 body | 82.5 wide, 9.25 below the board, front 10.6 past the south edge | WingTAT's STEP via LCSC / EasyEDA (C5173348), `3d/ZX_Socket_ER60BGFBK.step` |
| J1 card slot | center 4.62 below the board's underside, 9.0 deep from the mouth | the same STEP, sliced (`tools/make_fp_zx.py`) |
| J1 sawn width | \|X\| 35.56: the boundary of positions 0 / 1 and 28 / 29 | the 28 Spectrum positions at 2.54 mm |
| The Spectrum's key notch | 2.54 wide x 6.99 deep, at position 5 | iansbremner/ZX-Spectrum-Issue-4B-KiCAD (the 48K board's edge) |
| DE9 | flange 30.8 x 12.55 tall on the board's west edge, D through the wall | CONNFLY DS1037 STEP (C75750), `3d/DE9_Male_RA_CONNFLY_DS1037.step` |
| EAR jack | barrel axis 2.6 above F.Cu, body 5.5 tall | BOOMELE PJ-307C STEP (C16684) |
| USB-C | center 1.63 above F.Cu; plug overmold 12.8 x 6.5 | HRO TYPE-C-31-M-12 (as the Astrocade shell) |
| Buttons | TS-1187A, stem 1.5 above F.Cu | the datasheet; plungers from the 5200 / 7800 / Astrocade shells |
| The 48K's rear | EAR at X -92, MIC at -77.5, 9 V DC at +55.2 | the Issue 4B recreation's board |

## Numbers

| Item | Value | Why |
|---|---|---|
| Outside | 115.0 x 101.1 x 21.2 mm (25.45 to J1's underside) | the board, 0.5 mm clearance, 2.0 mm walls |
| West face | X -68.5 | 9 mm clear of the 48K's MIC plug (a 7 mm body at X -77.5) |
| East face | X +46.5 | 8.7 mm clear of the 48K's 9 V plug (X +55.2) |
| South face | Y -0.6, just past J1's rear section | J1's whole sawn front stands in front of it, free to enter the case's rear opening |
| North notch | \|X\| < 41 | a closed 2 x 28 socket's body (about 80 mm) slides onto the tab up to the board's shoulder |
| Under the board | 5.0 mm: 2.0 floor + 3.0 over the THT tails (the DE9's: 2.4) | |
| Over the board | 13.0 mm to the roof (the DE9 flange 12.55) + 1.6 roof | |
| Screws | 4 x M3 x 16 countersunk, 9.4 mm of thread in the top half | the 5200 v1 lesson: pan heads stood proud |
| Plungers | 2, cap 0.6 mm proud, 0.15 mm over the switch at rest, 1.2 mm flange | the 5200 / 7800 / Astrocade pattern |
| Pin-holes | 2.2 mm over RESET, BOOTSEL, S3 EN, S3 BOOT | a paper clip |
| DIP window | 9.6 x 7.6 mm over the 3-way switch | a pen tip sets +3 / OFF / KEMP |
| LED windows | 3.0 mm (the WS2812B status LED), 2.0 mm (the RP's LED) | |

## VERIFY on a Spectrum

Three things are not measured on a machine:
1. **How far the Spectrum's edge stands out of its case.** J1 needs the edge to reach 9.0 mm into its slot. The
   whole sawn front (10.6 mm) can go into the case's rear opening, as far as that opening allows.
2. **The gap between the desk and J1's underside.** This is the card's lowest point, 9.25 mm below the board and
   4.63 mm below the edge's mid-plane.
3. **The rear opening's width.** The sawn socket is 71.1 mm wide.

The fit gauge answers all three. Print `FujiNet-ZX-Shell-gauge.stl` on any FDM printer (0.2 mm layers, no supports,
north face down). With the Spectrum **switched off**, push it onto the edge, upper side up:
- **It seats**: the edge goes fully into the slot, the key into the edge's notch, before the gauge's strip meets
  the case. The card will seat too.
- **It stops short**: note roughly by how much. The shell's south face can move north, or J1's saw line can move.
- **It sits on the desk** instead of hanging clear: the card needs the Spectrum raised (feet), or a lower J1.

The shell goes to JLC3DP only after the gauge fits. The board does not wait for it: the board's geometry does not
depend on these three numbers.

## J1's key

The key is a 1.2 x 1.6 x 6.5 mm web: `FujiNet-ZX-Shell-key.stl`, or a 1.2 x 1.5 mm styrene strip cut to 6.5 mm.
Push it with a pin to the back of position 5's slot: the fifth contact pair from the west end, seen from the front
with the board on top. Position 5's two contacts grip it.

The key sits at the back because of the edge's notch. The notch is 6.99 mm deep from the edge, so with the edge
home (9.0 mm in), the notch spans 2.0 to 9.0 mm from the mouth. The key fills 2.5 to 9.0 mm and leaves the mouth
clear for the edge's full width. A key reaching the mouth would stop the edge 2 mm short.

## Printing

JLC3DP resin (9600 or 8001) or any FDM printer, no supports:
- the bottom half floor down;
- the top half roof down (`part = "top"` exports it turned by a rotation);
- the plungers cap down.

Every exported STL is watertight (trimesh), and every wall of the halves and the plunger is at least 1.2 mm
(`tools/audit/shell_walls.py`). The key is 1.2 mm wide by design; JLC3DP may flag it. The styrene strip is the
fallback.

## Quote (JLC3DP, 2026-12-14, signed out)

For 5 cards: 5 tops, 5 bottoms, 10 plungers, 5 keys, SLA, general sanding, standard build (3 days). JLC3DP
accepted every file as uploaded (the key included).

| Material | Tops | Bottoms | Plungers | Keys | Parts | Shipping (Global Standard, 0.65 kg) |
|---|---|---|---|---|---|---|
| 9600 resin, white | $11.00 | $8.90 | $3.20 | $1.60 | **$24.70** | $18.74 |
| Imagine Black (tops and bottoms; 40 % off that day) | $25.45 | $20.67 | $3.20 (9600) | $1.60 (9600) | **$50.92** | $18.74 |

Black Resin refuses the key (its minimum is 2 x 2 x 10 mm). The order page also asks for a product description;
its list was empty in batch edit, so set it part by part.
