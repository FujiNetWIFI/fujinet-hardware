# FujiNet-Astrocade cartridge shell: dimension dossier

The Bally Astrocade "Videocade" is a **closed cassette-style box**, not an exposed-finger cart.
The console's connector is a **blade**: a single-row wafer of 26 spring contacts. It enters a slot
in the cart's leading face, under the board, and its springs press **up** against gold lands on
the board's **underside**. The cart lies flat, label up, in an open-top well. Only its leading
section goes under the console's mouth. Two fingers at the console's EJECT button snap into two
pockets in the cart's trailing face and hold it down against the blade's springs. EJECT pulls them
back, and the springs pop the cart out.

`FujiNet-Astrocade-Shell.scad` is the shell. `part` selects the output:

| `part` | What it gives |
|---|---|
| `bottom` | The bottom half |
| `top` | The top half, turned roof-down for printing by a rotation, never a mirror |
| `plunger` | The RESET plunger |
| `assembled` | The assembly |
| `check` | Renders **empty** only when nothing touches what it must not |

The `check` view covers:
- the board, against both halves;
- 93 top-side part boxes, against both halves;
- the plunger, against the roof and against every part;
- the blade's room, against both halves;
- the two latch pockets, against both halves, the board and every part.

`tools/build_all.sh` runs it, after it regenerates:
- `board-anchors.scad` (buttons, LEDs, ports, holes and the board frame), with `tools/gen_pcb.case_anchors()`;
- `board-parts.scad` (every top-side part's body box and datasheet height), with `tools/case_parts.py`.

## Sources

| Source | What it gives |
|---|---|
| Lance F. Squire (Komb), *Cart shell for the Bally/Astrocade video game system*, Thingiverse thing:173532, 2013, **CC BY 3.0** ("Working cart shell for home brew Bally/Astrocade games") | The stock envelope, slot, blade-stop rib and board plane. These were measured from its two STLs, the latch pockets included (2026-12-16). No code was taken. |
| *The Bally/Astrocade FAQ* (Lance F. Squire; ballyalley `bally-astrocade_faq.txt`) | The carts are audio-cassette sized. "Where the write-protect tabs for an audio cassette would be are two openings for the Eject button to hold on to." You slide the open end in, "then press down until the Eject spikes latch into the holes". The cart-repair section: the eject spring is strong, and two little fingers in notches in the end of the cart are all that hold it down. |
| AtariAge topic 278465, discgolfer72, 2018-05 | An original cart calipers **12.27 mm** thick, and the printed Komb shell 11.98. The poster refined the shell and fitted it to an UltiMulti cart. |
| Jay Tilton pinout (ballyalley `bally_technical_info_(cartridge_port).htm`); MCM Design DWG 1 | 1x26 contacts at 0.100", pin 1 on the left (top view, inserting away from you). Pin 1 GND, 2-9 A7..A0, 10-12 D0-D2, 13 GND, 14-18 D3-D7, 19 A11, 20 A10, 21 /CCS, 22 A12, 23 A9, 24 A8, 25 +5V, 26 GND. |
| sakman55 cart-reader adapter (26 pads, 2.500" span, centred) | The land span is 63.5 mm, centred on the cart's width. |

## Komb's shell, measured

Komb's shell is two 6.0 mm halves, 100 x 63 mm, with 1.29 mm walls. The heights below are given
above the assembled cart's bottom face.

| Feature | Measured | Used here |
|---|---|---|
| Width | 100.0 | `cart_w` 100.0 |
| Thickness | 12.0 (2 x 6.0) | `lead_h` 12.0, the leading 18 mm |
| Blade slot | 74.7 wide, from the floor (1.32) to 7.77 | `slot_w` 74.7, `floor_t` 1.3 to `slot_z1` 7.77 |
| Blade-channel side guides | \|x\| 37.35 .. 38.65, from the leading wall to the rib | the same |
| Blade-stop rib, under the board | front face 12.86 from the leading face, 1.29 thick, top at 7.1 | `stop_y` 12.86. Its top is the board's underside, 7.65. |
| Clamp shelf, over the board | from the leading wall to 18.27 in, underside at 9.25 | a solid section from the leading wall to `lead_d` 18, down to the board's top, 9.25 |
| Board pocket | 7.1 .. 9.25 (2.15) | The 1.6 mm board is clamped with its top at 9.25 (`z_b` 7.65). That is where the blade's springs push a floating 1.6 mm board in Komb's shell. |
| Leading wall | 1.29 | `lead_wall` 1.3. The board's leading edge is 0.3 behind it, 1.6 mm from the face. |
| Depth | 63.0 | `cart_d` 63.0. The latch fingers reach for a face 63 mm from the leading one. |
| Latch pockets | Two, in the trailing face, the same in both halves: \|x\| 37 .. 43 (6.0 wide; the SCAD declares `latch_opening = 6.3`), 6.5 deep from the face to a 1.0 mm back wall, 1.0 mm side walls at \|x\| 36 .. 37 and 43 .. 44. Each runs from its half's inner floor (1.29 above its outside) to the parting plane: 1.29 .. 10.71 above the bottom when assembled. An original cart's openings, in a photo (2026-12-16), sit at the same place: about 7 mm in from each side, low in the face. | `latch_x` board x 60 / 140 (X +/-40), `latch_w` 6.3, `latch_d` 6.5, `latch_z` 1.3 .. 10.7, `latch_wall` 1.2 (JLC3DP). They are generated into `board-anchors.scad` from `gen_pcb.LATCH_*`, which also notches the board. |

The lands run from 2.6 to 16.6 mm in from the leading face. The blade can reach at most 12.86 mm,
the rib. The lands' plated escapes are 19.0 mm in, behind the rib, so the blade cannot touch them.

## The FujiNet shell

| Item | Value | Why |
|---|---|---|
| Leading section | 100 x 12.0, 0 .. 18 mm deep | Komb. No top-side part is within 19.3 mm of the face. |
| Lead-in | A 1 mm, 45-degree chamfer on the leading face's top edge | It eases the cart under the console's mouth. The bottom edge has none: under the blade slot the floor is only 1.3 mm thick. |
| Chamfer | 45 degrees, 18 .. 21.5 mm | SW3 and D7 (SMA, 2.45 mm) start about 20 mm in. |
| Rear body | 15.5 mm tall, 1.6 mm roof (1.2 under the label recess) | The USB-C (3.31) and the ESP32-S3 module (3.3) stand on the board top at 9.25. |
| Trailing face | 63.0 mm from the leading face: the whole cart's depth, Komb's | The board edge is 61.4 mm in; 0.3 mm clearance and a 1.3 mm wall follow. Nothing stands past this face. Rev0's shell ended at 61.2, short of where the latch fingers reach. |
| Latch pockets | 6.3 wide, 6.5 deep, 1.3 .. 10.7 above the bottom, centred 40 mm either side of the centre line, inside 1.2 mm walls that stand from the floor to the roof | Komb's. The ceiling, 4.8 mm thick, is in the top half and takes the fingers' hold-down force. The floor (1.3) is in the bottom half. Neither prints with an overhang. The walls reach through the board plane, so the board's trailing corners are notched 6.4 mm deep (`pcb_notches`), 0.3 mm clear of them. Rev0's shell had no pockets (found on a console 2026-12-16). |
| USB-C | A 12.8 mm wide opening from the parting plane to 3.25 mm above the receptacle's centre | A plug's overmold enters the 1.3 mm wall. The receptacle's face is 0.5 mm past the board edge. |
| microSD | A 14 mm open-top notch through the trailing wall, with the roof cut back 3.5 mm over the card's end | A finger pushes the push-push card home. |
| ESP32-S3 antenna | Inside the cart, its end 0.35 mm behind the trailing wall | Rev1 moved the module in, so its antenna ends on the board's trailing edge, over the left notch, and 5.7 mm right, so the module clears the left latch pocket's wall by 0.35 mm. Rev0's antenna overhung that edge under a hood out to 67.85 mm, and a real console's cassette well would not take it (2026-12-16). |
| Side walls | 1.5 mm, inner cavity square | The 96 mm board has 0.5 mm per side. |
| Screws | **4x M3x12 countersunk** (ISO 7046 / DIN 965), self-tapping, from the bottom: a 90-degree countersink 6.4 mm across, through 8.8 mm bosses and the board, into 2.6 mm pilots in the top half | The heads sit flush with the bottom (dk 5.5-6.0 in a 6.4 countersink). A countersunk screw's length includes its head, so every tip stops 12 mm up, with about 2.6 mm of thread in the top half. At the front holes the pilots go through the 12 mm section, and the tip ends level with the face. At the rear the pilots stop 2 mm under the 15.5 mm face; those two screws sit 12.4 mm in front of the trailing face, clear of the latch pockets. The bosses merge into the side walls (0.4 mm) and the leading wall (0.1 mm), and stop 0.3 mm short of the latch walls. Rev1's rear holes at board x 55.5 / 144.5 left 8 mm bosses tangent to the side walls, a non-manifold edge in the STL; an assert in the SCAD now rejects a boss that just touches a wall. The first draft had pan heads in 1.2 mm counterbores: a pan head is 1.8-2.4 mm tall, so they stood 0.6-1.2 mm proud of the bottom. That is the fault that kept the FujiNet-5200 shell v1 from seating (2026-12-01). |
| RESET | A printed plunger (1.0 mm flange) in a 1.2 mm-walled guide, cap 0.6 mm proud | At rest the stem is 0.15 mm above the SKQGABE010's stem, and the switch travels 0.25 mm. |
| BOOTSEL, S3 EN, S3 BOOT | 2.2 mm pinholes | They take a paperclip. The switch stems are 4.75 mm below the face. S3 BOOT's hole sits 0.3 mm behind its stem, leaving a 1.0 mm lip at the chamfer's top edge (over the stem it would be 0.7, under JLC3DP's 0.8). |
| LEDs | 3.0 mm window over D3 (WS2812B), 2.0 mm window over D1 | |
| Label recess | 35 x 32 x 0.4 mm, left of centre | It clears the buttons, the LED windows and the microSD dish. |

Print the bottom half floor-down, the top half roof-down and the plunger cap-down. Resin (JLC3DP)
or FDM works, with no supports. The three exports are committed next to the source as
`FujiNet-Astrocade-Shell-bottom.stl`, `-top.stl` and `-plunger.stl`, each 2-manifold. To remake one:
`openscad -D 'part="bottom"' -o FujiNet-Astrocade-Shell-bottom.stl FujiNet-Astrocade-Shell.scad`.

JLC3DP asks for walls of at least 1.2 mm, and no part thinner than 0.8 mm. Its "thin walls" flag hit
the first draft: blind-pilot skins of 0.5 mm, a 0.5 mm USB counterbore frame, a 0.45 mm bar over the
microSD slot, and a 0.8 mm plunger guide. All are gone. `tools/audit/shell_walls.py` casts a ray
inward from four points of every facet. On the 2026-12-17 exports it gives these minimums:
- bottom 1.14 mm and top 1.14 mm, at the rounded outer corners only;
- plunger 1.0 mm, its flange.

The countersinks and the lead-in add no wall under 1.2 mm.

## Still to VERIFY on a console

1. **Mouth depth.** The shell is 12.0 mm thick only for its leading 18 mm, and the chamfer rises
   behind that. If the console's mouth covers more than 18 mm of the cart, the chamfer meets it.
   Komb's whole shell is 12 mm thick, so it never tested this.
2. **Well length.** The cart is 63.0 mm deep, as Komb's is. Rev0's antenna hood, at 67.85 mm,
   kept that cart out of the well on a real console (2026-12-16); Rev1 has no hood.
3. **EJECT latch.** Press the rear down: both fingers must snap into the pockets and hold the cart
   down. EJECT must pop it out. The pockets are Komb's, and his shell works in a console; this one
   was not tried in one.
4. **Well rim.** The 15.5 mm rear body and the trailing-face USB-C / microSD must clear the
   well's rim and side clearance.
5. **Contact force.** The board is clamped 0.55 mm higher than the floor of Komb's board pocket.
   That is where the blade lifts a floating board. Check that the springs wipe the lands with
   real force, and look at the lands after a few insertions.
6. **Width.** 100.0 mm is Komb's value. An original was estimated at 102 +/- 2 from photos. Komb's
   shell works in a console.
