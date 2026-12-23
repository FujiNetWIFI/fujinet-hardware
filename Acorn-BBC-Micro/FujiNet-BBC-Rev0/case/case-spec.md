# FujiNet-BBC Rev0 shell

A two-piece printed box round the board, 89 x 105 x 18.3 mm, for the desk at the end of the BBC's 1MHz bus ribbon.
`FujiNet-BBC-Shell.scad` is the model; `tools/case_parts.py` writes its anchors (`board-anchors.scad`) and the board's
top-side parts (`board-parts.scad`) from the routed board, so a placement change moves the openings with it.

| Part | File | Print |
|---|---|---|
| Bottom half (the tray) | `FujiNet-BBC-Shell-bottom.stl` | floor down |
| Top half (walls and roof) | `FujiNet-BBC-Shell-top.stl` | roof down (exported turned over, a rotation) |
| Plunger x 2 (buttons A and B) | `FujiNet-BBC-Shell-plunger.stl` | cap down |
| Screws | 4 x M3 x 16 countersunk (ISO 7046 / DIN 965), self-tapping into the top half | from the bottom |

JLC3DP resin (e.g. 9600 / 8001) or any FDM printer; no supports. Every wall is at least 1.2 mm
(`tools/audit/shell_walls.py`: bottom 1.41, top 1.20 under the label recess, plunger 1.21).

## What opens where

- **Roof windows** over J1, J2 (the 2 x 17 box headers, 9.0 mm tall) and the aux header (JST XH, 7.0 mm), each 0.4 mm
  round the part's body: the ribbons' IDC sockets and the aux lead's plug go in from above. The headers' tops sit
  2.0 mm under the roof's top face. J1 and J2 are pin for pin the same, so either takes the BBC's ribbon.
- **East wall:** USB-C (12.8 mm wide for a plug's overmold, from the parting plane to 3.25 mm above the receptacle's
  centre) and the microSD's slot (14 mm wide, 4 mm high), the roof cut back 3.5 mm over the card's end for a fingertip.
- **Roof, along the north edge**, west to east: RESET (pin-hole), BOOTSEL (pin-hole), button B (plunger), the S3's EN
  (pin-hole), button A (plunger). Pin-holes are 2.2 mm (a paper clip); plungers ride in 7.0 mm guides, their caps
  0.6 mm proud, their stems 0.15 mm over the switches (TS-1187A, 1.5 mm tall).
- **LED holes**: the WiFi and bus LEDs (2.0 mm), the RP's activity LED (2.0 mm), the WS2812 (3.0 mm).
- A 36 x 14 mm label recess, 0.4 mm deep. No engraved text: its strokes fall under JLC3DP's 1.2 mm wall.
- The ESP32-S3's antenna sits under the roof at the north-east corner: plastic only.

## Numbers

- Walls 2.0 mm, 0.5 mm from the board's edges; corners R2.5 outside.
- Bottom: 5.5 mm under the board (2.0 floor + 3.5 under the through-hole tails, 3.0-3.4 mm long); 6.4 mm bosses
  under the four holes (no part within 3.4 mm of a hole's centre, `tools/board_geom.HOLE_KEEP`).
- Top: the roof 9.6 mm over the board (clear of the logic-analyser header, 8.6 mm, if anyone fits it), 1.6 mm thick;
  6.4 mm bosses with 2.6 mm pilot holes, 8.9 mm of thread for an M3 x 16 countersunk screw.
- `part = "check"` intersects the board, every top-side part (its body box and datasheet height), the headers and the
  plungers with the shell: all empty (`tools/build_all.sh` fails otherwise).

Not test-printed or test-fitted yet.
