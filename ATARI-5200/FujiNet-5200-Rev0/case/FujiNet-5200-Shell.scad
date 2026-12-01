// FujiNet-5200 Rev0 cartridge shell (parametric, two-piece clamshell)
// ---------------------------------------------------------------------------
// A stock 5200 cartridge's envelope -- 114 mm wide, 20.6 mm deep, the board in the same plane, the
// contact edge the same distance inside the open bottom, the console's dust-door prongs taken in two
// pockets beside the board -- grown 1.7 mm taller to hold the 84 x 98 mm T-shaped FujiNet board.
// The stock numbers are measured from Brek Brixius's (SiO2) 3D-printed 5200 shell, v9D (AtariAge
// topic 343124: OpenSCAD source and STLs; "Fits Atari PCB or Pixels Past PCB").  No code is taken
// from it.  case/case-spec.md has every number and its source; the ones marked VERIFY there were
// not measured on a real 5200 cartridge or console.
//
// Coordinate frame = the KiCad board frame, so the generated anchors drop in:
//   X = board x (mm),  Y = -(board y)  (+Y up, away from the console),
//   Z = 0 at the outside of the BACK half, Z grows toward the label face.
// LABEL half = over the component side (F.Cu: every part, pins 1-18), the label face of a 5200
//              cartridge (tools/edge_geom.py).  Buttons, LED windows and the label recess are here.
// BACK  half = over B.Cu (no parts).
// The halves meet at the board's B.Cu face.  Three M3 screws go in from the back half through the
// board's holes into the label half's bosses; four more join the halves at the corners.
//
// Print: both halves outside-down, no supports (resin or FDM; 0.2 mm layers, PETG or PLA).
// Screws: 7x M3x16 pan head (self-tapping into the 2.6 mm pilots).

include <board-anchors.scad>

// ------------------------------------------------------------ parameters --
shell_w  = 114.0;   // outside width (SiO2 v9D: 112 + 2 x 1 rounding)
shell_d  = 20.6;    // outside depth (SiO2 v9D: front half 12.0 + back half 8.6)
z_b      = 9.8;     // board B.Cu face above the back outside (SiO2: the back ribs stop 9.8 in)
edge_in  = 5.17;    // the contact edge this far up inside the open bottom (SiO2: board screw boss
                    // 61.1 below the 105 mm top, 38.735 above the edge)
wall     = 1.5;     // side walls (SiO2 1.5)
plate_f  = 1.75;    // label plate (SiO2 front skin 1.75)
plate_b  = 1.55;    // back plate (SiO2 back skin 1.55): 17.3 mm between the plates, as stock
top_wall = 2.0;     // top wall (SiO2 2.0)
clr      = 0.5;     // board-to-top clearance
r_out    = 1.0;     // outer corner radius (SiO2 1.0)
lip      = 1.0;     // back half's alignment lip (inset rim up into the label half)
// the dust-door prong pockets: |x| from the board centre line, heights above the shell bottom
pkt_x0   = 30.75;   // inner side of each pocket (the board's 60.96 lower body is |x| <= 30.48)
div_x0   = 44.75;   // divider wall between the pocket and the outer bay
div_x1   = 46.25;
pkt_top  = 40.5;    // the pocket's ceiling bar runs 40.5 .. 42.0 above the bottom
bar_t    = 1.5;
// screws
boss_l_d = 5.6;     // label-half bosses at the board holes
boss_b_d = 6.0;     // back-half bosses (no parts on B.Cu)
corner_d = 8.0;     // corner bosses (the halves only)
corner_x = 51.0;    // |x| of the corner bosses (SiO2 51)
corner_bot = 5.0;   // above the bottom (SiO2 5)
corner_top = 7.0;   // below the top (SiO2 7)
screw_d  = 3.4;     // clearance through the back half and the board
pilot_d  = 2.6;     // label-half pilot (self-tap)
head_d   = 6.2;     // pan-head counterbore in the back plate
head_h   = 1.2;
// label recess on the label face, clear of buttons, LEDs and the microSD notch
label    = [66, 34];
label_c  = [110, 73];
label_t  = 0.4;
part_h   = 3.3;     // tallest part above F.Cu (USB-C 3.2, ESP32-S3 module 3.1, SWPA4030 3.0)
// RESET plunger and its guide (the 7800 shell's): the buttons stand 8.0 / 6.4 mm apart
sw_h      = 1.5;    // TS-1187A above F.Cu
proud     = 0.6;    // the cap above the label face at rest
press_gap = 0.15;   // the stem above the switch at rest
cap_d = 5.0;  cap_hole = 5.4;  fl_d = 6.6;  stem_d = 3.0;
guide_od = 8.6;  guide_id = 7.0;  guide_h = 3.4;

$fn = 48;
eps = 0.01;

// ---------------------------------------------------------- derived frame --
z_f   = z_b + pcb_t;                // board F.Cu face
z_fin = shell_d - plate_f;          // label plate's inner face
xc    = (pcb_x0 + pcb_x1) / 2;      // board centre line (the tab's)
sx0   = xc - shell_w / 2;  sx1 = xc + shell_w / 2;
y_bot = pcb_y1 + edge_in;           // shell bottom (board y)
y_top = pcb_y0 - clr - lip - top_wall;   // shell top (board y): the lip runs under the top wall
shell_h = y_bot - y_top;
y_pkt = y_bot - pkt_top;            // underside of the pocket ceiling (board y)

function Y(y) = -y;                 // board y -> shell Y

// the numbers the slot and the board need, checked
assert(abs(xc - (pcb_tab_x0 + pcb_tab_x1) / 2) < 0.01, "the board is not centred on its tab");
assert(sx0 + wall + lip + clr <= pcb_x0 && pcb_x1 <= sx1 - wall - lip - clr, "board wider than the cavity");
assert(pkt_x0 > (pcb_tab_x1 - pcb_tab_x0) / 2 && xc + pkt_x0 > max([for (p = pcb_outline) if (p[1] >= y_pkt - bar_t) p[0]]),
       "the board's lower body reaches into a prong pocket");
assert(z_fin - z_f >= part_h + 0.8, "parts too tall for the label-side gap");
assert(z_b - plate_b >= 2.0, "no room behind the board");
assert(len([for (p = [sw_bootsel, sw_s3_en, sw_s3_boot])
            if (norm([p[0] - sw_reset[0], p[1] - sw_reset[1]]) < guide_od / 2 + 2.2 / 2 + 0.4) 1]) == 0,
       "the RESET guide meets a pin-hole");
assert(z_fin - guide_h >= z_f + part_h + 0.3, "the RESET guide would sit on parts");
echo(str("shell: ", shell_w, " x ", shell_h, " x ", shell_d, " mm; label-side gap ", z_fin - z_f,
         " mm, back gap ", z_b - plate_b, " mm; edge ", edge_in, " mm inside the bottom; M3 x 16 screws engage ",
         head_h + 16 - z_f, " mm"));

// ---------------------------------------------------------------- outline --
module outer2d() {
    translate([sx0 + r_out, Y(y_bot) + r_out]) offset(r = r_out)
        square([shell_w - 2 * r_out, shell_h - 2 * r_out]);
}
// the cavity: walls at the sides and the top, open at the bottom
module inner2d() {
    translate([sx0 + wall, Y(y_bot) - eps]) square([shell_w - 2 * wall, shell_h - top_wall + eps]);
}
module walls2d() { difference() { outer2d(); inner2d(); } }
// the back half's alignment lip: an inset rim against the side and top walls
module lip2d() {
    difference() {
        translate([sx0 + wall, Y(y_bot)]) square([shell_w - 2 * wall, shell_h - top_wall]);
        translate([sx0 + wall + lip, Y(y_bot) - eps]) square([shell_w - 2 * wall - 2 * lip, shell_h - top_wall - lip + eps]);
    }
}
// the prong pockets' frame: the ceiling bar over each pocket and outer bay, the divider wall below it
module pockets2d() {
    for (s = [-1, 1]) {
        translate([xc + s * (pkt_x0 + (sx1 - wall - xc - pkt_x0) / 2) - (sx1 - wall - xc - pkt_x0) / 2, Y(y_pkt)])
            square([sx1 - wall - xc - pkt_x0 + eps, bar_t]);
        translate([xc + s * (div_x0 + div_x1) / 2 - (div_x1 - div_x0) / 2, Y(y_bot)])
            square([div_x1 - div_x0, pkt_top]);
    }
}

module screws()  { for (h = pcb_holes) translate([h[0], Y(h[1])]) children(); }
module corners() {
    for (s = [-1, 1], y = [y_bot - corner_bot, y_top + corner_top]) translate([xc + s * corner_x, Y(y)]) children();
}

// ------------------------------------------------------------ openings ---
// USB-C and microSD leave through the top wall; the S3 antenna (top-left) has only plastic over it.
module top_openings() {
    // USB-C: receptacle 8.9 x 3.2, centre ~1.6 mm above F.Cu; opening for a plug overmold
    translate([usb_c[0] - 6.5, Y(pcb_y0) - eps, z_f + 1.6 - 3.6]) cube([13, clr + lip + top_wall + 2 * eps, 7.2]);
    // microSD: card 11 x 0.8, ~1.0 mm above F.Cu; slot, and a finger notch in the label face
    // to push the push-push card home
    translate([microsd[0] - 7, Y(pcb_y0) - eps, z_f + 0.2]) cube([14, clr + lip + top_wall + 2 * eps, 2.4]);
    translate([microsd[0], Y(y_top) - 1.5, shell_d]) scale([1, 0.6, 1]) sphere(d = 12);
}
// label face: RESET (with a plunger), the other three buttons as pin-holes, LED windows
module face_holes() {
    for (p = [[sw_reset, cap_hole], [sw_bootsel, 2.2], [sw_s3_en, 2.2], [sw_s3_boot, 2.2],
              [led_ws, 3.0], [led_rp, 2.0]])
        translate([p[0][0], Y(p[0][1]), z_fin - eps]) cylinder(d = p[1], h = plate_f + 2 * eps);
}

// ------------------------------------------------------------------ parts --
module label_half() {
    difference() {
        union() {
            translate([0, 0, z_fin]) linear_extrude(plate_f) outer2d();                       // label plate
            translate([0, 0, z_b]) linear_extrude(shell_d - z_b) walls2d();
            translate([0, 0, z_b]) linear_extrude(z_fin - z_b + eps) pockets2d();
            screws() translate([0, 0, z_f]) cylinder(d = boss_l_d, h = z_fin - z_f + eps);  // board stops
            corners() translate([0, 0, z_b]) cylinder(d = corner_d, h = z_fin - z_b + eps);
            translate([sw_reset[0], Y(sw_reset[1]), z_fin - guide_h]) cylinder(d = guide_od, h = guide_h + eps);
        }
        screws() translate([0, 0, z_f - eps]) cylinder(d = pilot_d, h = z_fin - z_f - 0.4);
        corners() translate([0, 0, z_b - eps]) cylinder(d = pilot_d, h = z_fin - z_b - 0.4);
        translate([sw_reset[0], Y(sw_reset[1]), z_fin - guide_h - eps]) cylinder(d = guide_id, h = guide_h + eps);
        face_holes();
        top_openings();
        lip_seat();
        translate([label_c[0] - label[0] / 2, Y(label_c[1]) - label[1] / 2, shell_d - label_t])
            cube([label[0], label[1], label_t + eps]);
    }
}
module lip_seat() { translate([0, 0, z_b - eps]) linear_extrude(lip + 0.2) offset(delta = 0.15) lip2d(); }

module back_half() {
    difference() {
        union() {
            linear_extrude(plate_b) outer2d();                                               // back plate
            linear_extrude(z_b) walls2d();                                                    // walls to the parting plane
            linear_extrude(z_b) pockets2d();
            translate([0, 0, z_b - eps]) linear_extrude(lip) lip2d();                        // alignment lip
            screws() cylinder(d = boss_b_d, h = z_b);                                        // board rests on these
            corners() cylinder(d = corner_d, h = z_b);
        }
        for (c = [0, 1]) {
            if (c == 0) screws() translate([0, 0, -eps]) cylinder(d = screw_d, h = z_b + 2 * eps);
            if (c == 1) corners() translate([0, 0, -eps]) cylinder(d = screw_d, h = z_b + 2 * eps);
        }
        screws() translate([0, 0, -eps]) cylinder(d = head_d, h = head_h + eps);
        corners() translate([0, 0, -eps]) cylinder(d = head_d, h = head_h + eps);
        top_openings();
    }
}

// RESET plunger, modelled cap-down (its print orientation): the cap through the label plate, a
// 45-degree cone (no support) into a flange held in the guide, a stem onto the TS-1187A.  At rest the
// cone sits on the hole's edge, the cap `proud` above the face and the stem `press_gap` above the switch.
cap_l    = plate_f + proud - (cap_hole - cap_d) / 2;
cone_h   = (fl_d - cap_d) / 2;
stem_end = plate_f + proud + (z_fin - z_f) - sw_h - press_gap;   // from the cap's top
module plunger() {
    cylinder(d = cap_d, h = cap_l + eps);
    translate([0, 0, cap_l]) cylinder(d1 = cap_d, d2 = fl_d, h = cone_h);
    translate([0, 0, cap_l + cone_h - eps]) cylinder(d = fl_d, h = 0.7 + eps);
    translate([0, 0, cap_l + cone_h + 0.7 - eps]) cylinder(d = stem_d, h = stem_end - (cap_l + cone_h + 0.7) + eps);
}
module plunger_fitted(drop = 0) {
    translate([sw_reset[0], Y(sw_reset[1]), shell_d + proud - drop]) rotate([180, 0, 0]) plunger();
}

// the board, for the "assembled" / "check" views
module board(shrink = 0) {
    translate([0, 0, z_b + shrink]) linear_extrude(pcb_t - 2 * shrink) polygon([for (p = pcb_outline) [p[0], Y(p[1])]]);
}

// ---------------------------------------------------------------- output --
part = "both";   // "label", "back", "plunger", "both" (print layout), "assembled", "check"
// print orientation: turned over by a rotation (a mirror would export the half's mirror image)
module label_print() { translate([0, Y(y_top) + Y(y_bot), shell_d]) rotate([180, 0, 0]) label_half(); }
if (part == "label") label_print();
else if (part == "back") back_half();
else if (part == "plunger") plunger();
else if (part == "assembled") { label_half(); back_half(); color("green") board(); color("red") plunger_fitted(); }
else if (part == "check") { intersection() { board(0.05); label_half(); }   // must be empty: the board
                            intersection() { board(0.05); back_half(); }    // only touches the bosses,
                            intersection() { plunger_fitted(0.05); label_half(); }   // the plunger the hole's edge
                            intersection() { translate([0, 0, 0.05]) label_half(); back_half(); } }  // the halves only touch
else {
    label_print();
    translate([shell_w + 10, 0, 0]) back_half();
}
