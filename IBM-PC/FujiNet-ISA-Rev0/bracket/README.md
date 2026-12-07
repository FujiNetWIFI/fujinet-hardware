# FujiNet ISA Rev0 bracket

The card's full-height slot bracket. `tools/make_bracket.py` builds it from PicoGUS 2.0's sheet-metal bracket
(polpo/picogus `hw-chipdown/bracket`, CERN-OHL-P v2; built by the thousand, it fits real PCs): PicoGUS's own
cutouts are filled and this card's are cut where `tools/placement.py` puts the parts. The card's outline, its finger
tab and its two screw holes are PicoGUS 2.0's too (`tools/board_geom.py`), so the bracket meets the card the same
way.

| File | For |
|---|---|
| `FujiNet-ISA-Bracket.step` | Sheet metal: 0.787 mm (22 ga) cold-rolled steel, zinc or nickel plated. JLCCNC / PCBWay sheet metal take the STEP directly. |
| `FujiNet-ISA-Bracket-face.dxf` | The plate's face with its cutouts, for a laser cutter or to check the openings. |
| `FujiNet-ISA-Bracket-printed.stl` | A printed stand-in, 1.6 mm thick (the extra thickness outward). PETG; fine for a test fit and for a machine that stays shut. |

## Openings

Each centred on its part's axis (h above the card's component face). Card y is the KiCad board frame's.

| Opening | Size | Where | Notes |
|---|---|---|---|
| USB-C | 12.8 mm notch, from 3.65 mm below the axis to the plate's edge | card y 86.0, h 1.63 | The receptacle's mouth sits 2.9 mm inside the plate's outer face; the plug's overmold (12.35 x 6.5 mm max, the USB-C spec) goes into the notch. |
| microSD | 12.6 x 2.8 mm slot, rounded | card y 102.0, h 0.93 | The socket's face is 3.7 mm inside the plate's outer face: push the card home with a fingernail or a pen tip (push-push). |
| Status LED | 3.0 mm hole | card y 76.0, h 1.0 | Over the SK6812SIDE-A's lens. |
| Antenna | 6.6 mm hole | card y 58.0, h 6.6 | Round the shank of J_ANT, the RP-SMA jack soldered at the card's rear edge (HJ-SMA858): its 3.1 mm of 1/4-36 thread stands outside the plate for the antenna. No nut, no pigtail: a 50 mm U.FL jumper on the card joins the module to the jack's feed. |

## Checks

`tools/audit/bracket_fit.py` (a Python with CadQuery) moves the board's STEP (kicad-cli, the parts within 25 mm of
the rear edge) into the bracket's frame and checks:
1. nothing of the board or its parts inside the steel or the printed bracket;
2. a USB-C plug's largest overmold, centred on the receptacle, passes the notch with 0.2 mm all round;
3. the microSD card passes its slot with 0.4 mm all round;
4. the LED's lens sits within 0.6 mm of its hole's centre;
5. the RP-SMA jack's axis sits on the hole's centre and its thread stands wholly outside the plate.

**Nothing here was measured on a real slot.** The bracket is PicoGUS's, proven; the openings are this card's own
numbers. Fit one bracket in a 5150 / 5160 / AT before ordering more.

Fasteners: 2x M3 x 6 (or #4-40 x 1/4) pan head + nuts through the bracket's tabs and the card's two holes.
