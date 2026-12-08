// FujiNet PCjr sidecar shell (parametric, two halves)
// ---------------------------------------------------------------------------
// The sidecar hangs on the PCjr's right side by its I/O channel connector: the board's B.Cu face (the AMP
// receptacle) toward the PCjr, the F.Cu face (every part, the pin shroud) toward the next sidecar, the bottom
// edge on the desk, the PCjr's front to the west.  The shell covers both faces and leaves the connector's two
// halves in windows, USB-C and the microSD in the east wall (the PCjr's back), the status LED's lens in the west
// wall (the user's side), the DIP switch in a window in the front plate and the four buttons under poke holes.
// case/case-spec.md has every number and its source; VERIFY marks the ones nobody has measured.
// (The PCjr adapter Rev0's shell, fujiversal-pcb-prototype PCjr-adapter/case, grown to this board.)
//
// Coordinate frame = the KiCad board frame, so the generated anchors drop in:
//   X = board x (mm), Y = -(board y) (+Y = up, away from the desk), Z = 0 at the outside of the BACK half,
//   growing toward the front half.
// BACK  = the PCjr side: the plate, the walls up to the board's F.Cu face, the bosses and the rib the board
//         rests on, the receptacle window.
// FRONT = the next-sidecar side: the plate and the walls from F.Cu up, the bosses and the rib that press the
//         board down, the shroud window, the DIP window, the poke holes.
// Four M3 screws go in from the back, through its bosses and the board's corner holes, into the front's bosses.
//
// Print: both halves plate-down, no supports, 0.2 mm layers, PETG or PLA.  The S3's antenna sits under the top
// wall: print in plastic only (no metal paint, no foil label over it).

include <board-anchors.scad>

// ------------------------------------------------------------ parameters --
wall     = 2.0;     // walls and both plates
under    = 2.0;     // back plate to B.Cu: nothing on B.Cu but the receptacle (in its window) and tented vias
top_clr  = 4.0;     // F.Cu to the front plate's inner face: the tallest part is 3.26 mm (USB-C; the S3 3.25)
side_clr = 0.6;     // board edge to the inner wall faces
r_out    = 3.0;     // outer corner radius (plan view)
lip      = 1.0;     // the back half's alignment lip, into a rebate in the front half's wall
boss_d   = 7.0;     // bosses at the board's holes
screw_d  = 3.4;     // M3 clearance through the back boss and the board
pilot_d  = 2.5;     // front boss pilot for an M3 self-tapping screw
insert_d = 0;       // 4.0 for an M3 heat-set insert (0: the self-tapping pilot)
head_d   = 6.0;     // pan-head counterbore in the back plate
head_h   = 1.2;
win_clr  = 0.5;     // round the AMP body outline, both windows (VERIFY the body against a delivered part)
rib_w    = 3.6;     // the ribs that clamp the board's bottom edge, under / over the strip below the connector
usb_open = [13.0, 7.2];   // east wall: a USB-C plug's overmold (up to 12.35 x 6.5, the USB-C spec)
sd_open  = [12.6, 2.8];   // east wall: the microSD card (11 x 0.7), a fingernail's room either side
led_open = [5.0, 2.4];    // west wall: the SK6812SIDE-A (4.0 long, 2.0 tall, its lens overhangs the board 0.75)
dip_clr  = 0.4;     // round the DIP switch's courtyard, its window in the front plate
poke_d   = 2.4;     // over each button: a paper clip or a pen tip
label    = ["FujiNet", "PCjr"];

$fn = 48;
eps = 0.01;

// ---------------------------------------------------------- derived frame --
z_b    = wall + under;           // board B.Cu face
z_f    = z_b + pcb_t;            // board F.Cu face: the parting plane
z_lin  = z_f + top_clr;          // the front plate's inner face
case_h = z_lin + wall;
cx0 = pcb_x0 - side_clr - wall;  cx1 = pcb_x1 + side_clr + wall;
cy0 = pcb_y0 - side_clr - wall;  cy1 = pcb_y1 + side_clr + wall;
case_w = cx1 - cx0;  case_d = cy1 - cy0;
rib_y  = pcb_y1 - rib_w;         // the ribs run along the board's bottom edge
pilot_top = case_h - 1.4;

function Y(y) = -y;

assert(top_clr >= parts_max_h + 0.6, "parts too tall for the front half");
assert(rib_y > j1_body[3] + 0.5, "the bottom ribs meet the AMP connector");
assert(case_d <= 76.0, "taller than the IBM sidecars (76 mm)");
assert(len([for (h = pcb_holes) if (h[0] + boss_d / 2 > ant_keep[0] && h[0] - boss_d / 2 < ant_keep[2] &&
                                    h[1] - boss_d / 2 < ant_keep[3]) 1]) == 0, "a boss over the S3's antenna");
echo(str("shell: ", case_w, " x ", case_d, " x ", case_h, " mm (W x H x thickness); B.Cu at z ", z_b,
         ", F.Cu at z ", z_f, " (the parting plane); the shroud stands ", j1_shroud_h - top_clr - wall,
         " mm proud of the front, the receptacle ", j1_recept_h - under - wall, " mm proud of the back"));

// ---------------------------------------------------------------- outline --
module rrect(x0, y0, x1, y1, r) { translate([x0 + r, y0 + r]) offset(r = r) square([x1 - x0 - 2 * r, y1 - y0 - 2 * r]); }
module outer2d() { rrect(cx0, Y(cy1), cx1, Y(cy0), r_out); }
module inner2d() { offset(delta = -wall) outer2d(); }
module lip2d()   { difference() { offset(delta = wall / 2) inner2d(); inner2d(); } }
module board2d() { rrect(pcb_x0, Y(pcb_y1), pcb_x1, Y(pcb_y0), pcb_r); }
module at(p)     { translate([p[0], Y(p[1])]) children(); }
module bosses()  { for (h = pcb_holes) at(h) children(); }
module rect(b, m = 0) { translate([b[0] - m, Y(b[3]) - m]) square([b[2] - b[0] + 2 * m, b[3] - b[1] + 2 * m]); }
module ribs2d()  { translate([pcb_x0 + 1, Y(pcb_y1) - side_clr]) square([pcb_x1 - pcb_x0 - 2, rib_w + side_clr]); }

// ------------------------------------------------------------ openings ---
// east: USB-C and the microSD; west: the LED's lens.  Each cut through both halves where it crosses the
// parting plane.
module wall_openings() {
    translate([pcb_x1 - 1, Y(usb_c[1]) - usb_open[0] / 2, z_f + 1.63 - usb_open[1] / 2])
        cube([cx1 - pcb_x1 + 1 + eps, usb_open[0], usb_open[1]]);
    translate([pcb_x1 - 1, Y(sd_slot[1]) - sd_open[0] / 2, z_f + 0.93 - sd_open[1] / 2])
        cube([cx1 - pcb_x1 + 1 + eps, sd_open[0], sd_open[1]]);
    translate([cx0 - eps, Y(led_side[1]) - led_open[0] / 2, z_f + 1.0 - led_open[1] / 2])
        cube([led_side[0] - cx0 + 0.5, led_open[0], led_open[1]]);
}
module back_window()  { translate([0, 0, -eps]) linear_extrude(z_b + eps) rect(j1_body, win_clr); }
module front_window() { translate([0, 0, z_f - eps]) linear_extrude(case_h - z_f + 2 * eps) rect(j1_body, win_clr); }
module dip_window()   { translate([0, 0, z_lin - 1]) linear_extrude(wall + 1 + eps) rect(dip_box, dip_clr); }
module poke_holes()   { for (b = buttons) at(b) translate([0, 0, z_lin - 1]) cylinder(d = poke_d, h = wall + 1 + eps); }
module poke_tubes()   { for (b = buttons) at(b) translate([0, 0, z_f + 1.5 + 0.4]) cylinder(d = poke_d + 1.6, h = z_lin - z_f - 1.9 + eps); }
module label_cut() {
    translate([(pcb_x0 + j1_body[0]) / 2 + 30, Y(pcb_y0 + 32), case_h - 0.6])
        linear_extrude(0.6 + eps) for (i = [0 : len(label) - 1]) translate([0, -i * 7]) text(label[i], size = 5, halign = "center");
}
module lip_seat() { translate([0, 0, z_f - eps]) linear_extrude(lip + 0.2) offset(delta = 0.15) lip2d(); }

// ------------------------------------------------------------------ halves --
module front() {
    difference() {
        union() {
            translate([0, 0, z_lin]) linear_extrude(wall) outer2d();                             // plate
            translate([0, 0, z_f]) linear_extrude(case_h - z_f) difference() { outer2d(); inner2d(); }
            bosses() translate([0, 0, z_f]) cylinder(d = boss_d, h = z_lin - z_f + eps);         // press on F.Cu
            translate([0, 0, z_f]) linear_extrude(z_lin - z_f + eps) ribs2d();                   // press the bottom edge
            poke_tubes();
        }
        bosses() translate([0, 0, z_f - eps]) cylinder(d = insert_d > 0 ? insert_d : pilot_d, h = pilot_top - z_f + eps);
        front_window();
        dip_window();
        poke_holes();
        lip_seat();
        wall_openings();
        label_cut();
    }
}

module back() {
    difference() {
        union() {
            linear_extrude(wall) outer2d();                                                     // plate
            linear_extrude(z_f) difference() { outer2d(); inner2d(); }                         // walls to the parting plane
            bosses() cylinder(d = boss_d, h = z_b);                                            // B.Cu rests on them
            linear_extrude(z_b) ribs2d();                                                      // ... and on the bottom rib
            translate([0, 0, z_f - eps]) linear_extrude(lip + eps) lip2d();                    // alignment lip
        }
        bosses() {
            translate([0, 0, -eps]) cylinder(d = screw_d, h = z_b + 2 * eps);
            translate([0, 0, -eps]) cylinder(d = head_d, h = head_h + eps);
        }
        back_window();
        wall_openings();
    }
}

// the board, its parts and the stand-ins, for the "assembled" / "section" / "check" views
module board(shrink = 0) { translate([0, 0, z_b + shrink]) linear_extrude(pcb_t - 2 * shrink) offset(delta = -shrink) board2d(); }
module part_boxes(lift = 0) {
    for (p = parts) translate([p[0], Y(p[3]), z_f + 0.01 + lift]) cube([p[2] - p[0], p[3] - p[1], p[4]]);
}
module dip_box3() { translate([0, 0, z_f + 0.01]) linear_extrude(4.0) rect(dip_box); }
module amp_boxes() {
    translate([0, 0, z_f + 0.01]) linear_extrude(j1_shroud_h) rect(j1_body);
    translate([0, 0, z_b - j1_recept_h - 0.01]) linear_extrude(j1_recept_h) rect(j1_body);
}
module assembled() {
    color("khaki") back();
    color("khaki", 0.6) front();
    color("green") board();
    color("gray") { part_boxes(); dip_box3(); }
    color("dimgray") amp_boxes();
}
// print orientation: the front half turned over about its own middle (a rotation, never a mirror)
module front_print() { translate([0, Y(cy0) + Y(cy1), case_h]) rotate([180, 0, 0]) front(); }

// ---------------------------------------------------------------- output --
part = "both";   // "front", "back", "both" (print layout), "assembled", "section", "check", "parts_check",
                 // "parts_control"
if (part == "front") front_print();
else if (part == "back") back();
else if (part == "assembled") assembled();
else if (part == "section")      // cut across the connector, the LED and the microSD, seen from below
    difference() { assembled(); translate([cx0 - 1, Y(sd_slot[1]), -20]) cube([case_w + 2, case_d, case_h + 40]); }
else if (part == "check") {      // must be empty: the board only touches the shell
    intersection() { board(0.05); front(); }
    intersection() { board(0.05); back(); }
}
else if (part == "parts_check") {    // must be empty: every part's box, to its height, clears the shell
    intersection() { union() { part_boxes(); dip_box3(); amp_boxes(); } front(); }
    intersection() { union() { part_boxes(); dip_box3(); amp_boxes(); } back(); }
}
else if (part == "parts_control")    // must NOT be empty: the same boxes raised to the plate meet it
    intersection() { part_boxes(top_clr - 1.0); front(); }
else {
    back();
    translate([case_w + 10, 0, 0]) front_print();
}
