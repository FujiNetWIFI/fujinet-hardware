# FujiNet-ChannelF cartridge shell: dimension dossier

A Fairchild Videocart is a closed box, 101 x 140 x 18.7 mm. A hinged door covers its front end.
The board's contact edge sits just behind the door, with the contacts on the board's underside.

The door hangs on a rod that crosses the cart above the board. Its two arms have tails that hang
down through slots in the floor. As the cart goes into the console, the door swings front-down and
the tails swing back along the slots. Two torsion springs close the door again, against a lip on
the top half.

`FujiNet-ChannelF-Shell.scad` is the shell. `part` selects the output:

| `part` | What it gives |
|---|---|
| `bottom` | The bottom half |
| `top` | The top half, turned roof-down for printing by a rotation, never a mirror |
| `door` | The door, with its rod |
| `plunger` | The RESET plunger |
| `assembled` | The assembly; `open` sets the door's angle |
| `check` | Renders **empty** only when nothing touches what it must not, door closed |
| `check_open` | The same for the door and the springs' forward legs, every 5 degrees from 5 to 80 open |

`check` covers:
- the board, against both halves;
- 98 top-side part boxes, against both halves;
- the plunger, against the roof and every part;
- the closed door, against both halves, the board and the parts;
- the springs, against both halves, the closed door, the board and the parts.

`check_open` covers the door and the springs' forward legs, swinging open, against both halves,
the board and the parts.

`tools/build_all.sh` runs both, after it regenerates:
- `board-anchors.scad` (buttons, LEDs, ports, holes and the board outline), with
  `tools/gen_pcb.case_anchors()`;
- `board-parts.scad` (every top-side part's body box and datasheet height), with
  `tools/case_parts.py`.

## Sources

| Source | What it gives |
|---|---|
| Startracer (Frederic), *Fairchild Channel F cartridge case*, printables.com model 1507542, 2025-12-07, **CC BY-NC-SA 4.0** ("A cartridge case for the Fairchild Channel F console") | The envelope, the door, its rod and bearings, the floor slots, the side and bottom grooves, the posts and the lip. Its five STLs were measured on 2026-12-18. **Only numbers were taken, no file or code**, and the inside of this shell is its own. Frederic's case works in a console. |
| Frederic, 2026-12-18 | An original Videocart board is **1.6 mm** thick, the same as Rev0. The board's underside is **7.3 mm** "from inside of an original shell". His own case puts the board's underside 7.3 mm above the cart's *outside* bottom (5.6 above its 1.7 mm floor), and its door rod clears the board's top by only 0.45 mm. This shell follows his case. |
| Lee Spring, LTL018C 04 S / LTR018C 04 S product pages (2026-12-18) | The springs: 180-degree free position, stainless, OD 5.51, ID 4.60, wire 0.46, body 2.77, legs 19.05, 5 coils, 15.8 N-mm at 180 degrees, over a 3.56 mandrel. |
| E-Switch TL3342 data sheet | RESET's stem: 2.0 across, 1.54 above F.Cu. |

His frame has its bottom face at Z -1.2. Every height below is in this shell's frame: Z = 0 at the
outside bottom, which is his value + 1.2. Y = 0 at the rear (grip) face, 140 at the front (door)
face.

## Startracer's case, measured

| Feature | Measured |
|---|---|
| Envelope | 101.0 x 140.0 x 18.7. Long edges 45-degree chamfers 1.7; front vertical corners r 3.5; front top edge 1.7, front bottom edge 2.0 x 1.7 |
| Floor | 1.7 thick (inner floor Z 1.7). A 0.5 recess in the bottom face, X 12..89, Y 46..81 |
| Groove across the bottom | Y 38..43, from the bottom face to Z 3.2, through the side walls too. The floor humps over it, to Z 4.8 |
| Side walls | 3.2: an outer skin 1.6 and an inner tongue to Z 11.1. A groove along each side, skin deep, Z 8.9..10.35, Y 30..135.8 (closed at both ends) |
| Rear wall | Y 2.0..4.33, behind a 2.0 deep end-label recess (X 2.5..98.5, Z 2.1..16.6, r 1.5) |
| Roof | 2.2 (underside Z 16.5); his label recess 0.5 deep; his ridged tops put grooves 1.5 wide at a 2.75 pitch over Y 2..28 |
| Front | Corner posts X 0..7.2 (below Z 5.2, to 6.17), Y 136.8..140. Between them the door's opening, from the bottom to the top half's lip at Z 15.05. No floor for Y > 123 |
| Floor slots (the door's tails) | X 7.2..10.7 for Y 89..120.5, widening to X 14.75 for Y 120.5..123; mirrored |
| Door rod | 4.74 across, axis Y 115.0, Z 11.72, X 3.5..97.5. It turns in split bearings at X 12.5..14.5 and 86.5..88.5, Y 109.5..120.5: a cradle in the bottom half, a cap in the top |
| Door | Arms 2.0 wide at X 8.25..10.25 / 90.75..92.75, top Z 14.1. Tails 4.8 wide down to Z 0.11. Collars 7.12 across, 0.35 from the bearings. Panel Y 137.9..140.1. Plate X 14.75..86.25, 1.7 thick, with a sloped rear edge. Corner blocks X 10.25..12.45 |
| Door travel | It closes against the lip, 2.2 degrees past his assembled pose. It opens front-down. Past about 82 degrees its plate's rear edge meets the floor under the board, so his door opens less than that. |
| Board | His bosses: X 17.2 / 83.8, Y 20.5 / 100.0 (66.6 x 79.5 apart); his board rest Z 7.3. His rib at Y 75.3..76.5 rises to Z 7.7, through a full-length board: an original board is short |

## The FujiNet shell

| Item | Value | Why |
|---|---|---|
| Envelope, grooves, slots, posts, lip, rear wall, door, rod, bearings | Startracer's, above | The console only meets the outside and the door |
| Board | Underside Z 7.3, contact edge at Y 137.3, 0.6 behind the door's panel. The grip edge is 1.5 in front of the rear wall | 7.3 is Startracer's (Frederic's). Rev0's holes, from aotta's PicoVideocart, are 67.0 x 78.575 apart, and Startracer's bosses 66.6 x 79.5: the edge sits between the two references (137.06 and 137.53) |
| Bottom bosses | 8.0 across, floor to Z 7.3, at Rev0's four holes; 3.4 screw holes, 90-degree countersinks 6.4 across | |
| Top bosses | 8.0 across from the roof down to the board's top (Z 8.9), each with a 5.2 spigot 1.2 long down into the board's 5.6 hole; a 2.6 pilot | The spigots locate the board. They sit in the top half, where their wall round the pilot is 1.3. A spigot round the 3.4 screw hole would be 0.9 |
| Screws | **4x M3x12 countersunk** (ISO 7046), self-tapping, from the bottom: heads flush, 4.3 of thread in the top half | Startracer uses M3x12 too |
| Ribs | One cross rib under the tab, Y 114..116, X 14.75..86.25, to Z 6.7 (0.6 under the board). Startracer's rib at Y 76 is left out | His Y 76 rib would cut through Rev0's board |
| Springs | **Lee Spring LTL018C 04 S** on the left rod end and **LTR018C 04 S** on the right (left = small X: the label up, the door away from you). Cut each one's forward leg to **8.5 mm** | Both legs leave the top of the coil. The forward leg lifts a 1.5 pin on the arm, which closes the door. The rear leg (19.05, uncut) is held 35 degrees below level by a post in the top half. That gives 35 degrees of preload, about 3.1 N-mm per spring closed, and 115 degrees (10 N-mm) at 80 degrees open, inside the rated 180. A 19 mm forward leg would hit the floor past about 38 degrees open, so it is cut. The rod is 3.5 under the springs (Lee's mandrel 3.56), and the coils float between the side wall and the arm |
| Door | Startracer's shape, with the 1.5 spring pins on its arms. 2 mm chamfers fill the arm's inside corners, where his has fillets. A 1.2 square land runs under the plate's sloped rear edge | The land keeps the plate's edge from printing as a knife edge; its corner still passes 0.45 under the floor's front edge as the door opens |
| Parting | Z 9.45 for the rear wall, the posts and the skin where it has no groove; the bottom half's tongue rises to Z 11.1 inside the side walls. The top half stands 0.1 off the bottom half everywhere | The board, clamped between the bosses, seats first |
| USB-C | A 12.8 x 7.0 opening through the rear wall, centered 1.63 above F.Cu | The receptacle's face is 5.3 in from the rear face. A plug's overmold reaches in through the opening |
| microSD | A 14 mm open-top notch through the rear wall from 0.1 above F.Cu, the roof cut back to Y 10.25 | The card's end is 6.2 in from the rear face; a fingertip pushes the push-push card home |
| ESP32-S3 antenna | Inside the cart, its end 1.7 in front of the rear wall | The board fits the stock length, so nothing stands outside the envelope |
| RESET | A printed plunger in a 1.2-walled guide, its cap 0.6 proud | At rest the stem is 0.15 above the TL3342's stem |
| BOOTSEL, S3 EN, S3 BOOT | 2.2 pinholes, each with a guide tube down to 0.6 above its switch's stem | A paperclip finds the stem |
| LEDs | 3.0 window over the WS2812B, 2.0 over the RP's LED | |
| Top label recess | X 9..92, Y 44..125, 0.5 deep | Startracer's starts at Y 30; this one stops short of the pinholes at Y 39.7 |
| Grip grooves | 1.5 wide at Startracer's 2.75 pitch, Y 2..11.75, 0.5 deep | Clear of the RESET cap and the LED windows |

## Assembly

1. Cut each spring's forward leg to 8.5 mm from the coil.
2. Slide LTL018C 04 S onto the door's left rod end and LTR018C 04 S onto the right one, both legs up
   off the top of the coil. Each cut leg goes forward under its arm's pin; each long leg points to
   the rear.
3. Lay the rod in the bottom half's cradles, the tails down through the floor slots.
4. Lay the board on the bottom bosses, parts up, the contact edge toward the door.
5. Drop the plunger, cap first, into the top half's RESET guide.
6. Close the top half. Its posts press the long legs down and load the springs, and its lip stops
   the door.
7. Drive the four M3x12 countersunk screws in from the bottom.

Print the bottom half floor-down and the top half roof-down. Resin (JLC3DP) or FDM works. The four
exports are committed next to the source as `FujiNet-ChannelF-Shell-bottom.stl`, `-top.stl`,
`-door.stl` and `-plunger.stl`, each 2-manifold. To remake one:
`openscad -D 'part="bottom"' -o FujiNet-ChannelF-Shell-bottom.stl FujiNet-ChannelF-Shell.scad`.

JLC3DP asks for walls of at least 1.2 mm, and no part thinner than 0.8 mm.
`tools/audit/shell_walls.py` casts a ray inward from four points of every facet. On the 2026-12-18
exports it gives these minimums:
- bottom 1.20 and top 1.20;
- door 1.31;
- plunger 1.01, its flange.

## Still to VERIFY on a console

1. **Fit.** The envelope, door and grooves are Startracer's, and his case works. This shell has
   not been in a console.
2. **Door.** Its spring pins and the springs are new. The door must snap shut on its own, open as
   the cart goes in, and not need more than 80 degrees. Check that the forward legs stay under
   their pins through the whole swing.
3. **Contacts.** The board's edge is 0.6 behind the door's panel, between the two references
   (Rev0's holes from aotta, Startracer's bosses). Check that the console's contacts reach the
   fingers.
4. **Board height.** 7.3 mm above the outside bottom, as in Startracer's case. Frederic gave 7.3
   from the inside of an original shell. If an original measures 7.3 above its inner floor, the
   board here sits about 1.7 low; his case works anyway.
5. **USB-C.** A plug's overmold must reach 5.3 mm into the 12.8 x 7.0 opening. Bulky overmolds
   will not.
