// FujiNet-5200 Rev0 cartridge shell (parametric, two-piece clamshell)
// ---------------------------------------------------------------------------
// A stock 5200 cartridge's envelope -- 114 mm wide, 19.8 mm deep, the board centred between the
// faces, the console's dust-door prongs taken in two pockets beside the board -- holding the
// 84 x 98 mm T-shaped FujiNet board.  The width, the prong pockets and the corner screws are
// measured from Brek Brixius's (SiO2) 3D-printed 5200 shell, v9D (AtariAge topic 343124: OpenSCAD
// source and STLs; "Fits Atari PCB or Pixels Past PCB").  No code is taken from it.  His 20.6 mm
// depth dragged on the faces in a real 5200 (2026-12-01), so the depth follows a stock cartridge's
// ~20 mm instead.  case/case-spec.md has every number and its source.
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
// Print: both halves outside-down, no supports (FDM, 0.2 mm layers, PETG or PLA; resin also works).
// Print part="gauge" first: the bottom 30 mm of both halves, to try in the console's slot.
// Screws: 7x M3x16 countersunk (ISO 7046 / DIN 965), flush with the back face, self-tapping into
// the 2.6 mm pilots.

include <board-anchors.scad>

// ------------------------------------------------------------ parameters --
shell_w  = 114.0;   // outside width (SiO2 v9D: 112 + 2 x 1 rounding); no side drag in a real 5200
shell_d  = 19.8;    // outside depth: a stock cartridge is ~20 (SiO2's 20.6 dragged on the faces)
edge_in  = 3.0;     // the contact edge this far up inside the open bottom.  Shallower than SiO2's
                    // 5.17 on purpose: the fingers bottom in the connector before the shell can
                    // bottom on the console, and the prong pockets stay taller than his (pkt_top)
wall     = 1.5;     // side walls (SiO2 1.5)
plate_f  = 1.6;     // label plate
plate_b  = 1.6;     // back plate
top_wall = 2.0;     // top wall (SiO2 2.0)
clr      = 0.5;     // board-to-top clearance
r_out    = 1.0;     // outer corner radius (SiO2 1.0)
lip      = 1.0;     // back half's alignment lip (inset rim up into the label half)
lip_clr  = 0.25;    // clearance round the lip in the label half's seat (FDM)
lead     = 1.0;     // 45-degree lead-in chamfer round the bottom end's outside edges
// the dust-door prong pockets: |x| from the board centre line, heights above the shell bottom
pkt_x0   = 30.75;   // inner side of each pocket (the board's 60.96 lower body is |x| <= 30.48)
div_x0   = 44.75;   // divider wall between the pocket and the outer bay
div_x1   = 46.25;
div_top  = 42.0;    // the divider walls stand this high (SiO2: to the top of his ceiling bar)
pkt_top  = 40.5;    // SiO2's pocket ceiling: each pocket must stay at least this tall
// screws: M3 countersunk, heads flush with the back face
boss_l_d = 5.6;     // label-half bosses at the board holes
boss_b_d = 6.0;     // back-half bosses (no parts on B.Cu)
corner_d = 8.0;     // corner bosses (the halves only)
corner_x = 51.0;    // |x| of the corner bosses (SiO2 51)
corner_bot = 5.0;   // above the bottom (SiO2 5)
corner_top = 7.0;   // below the top (SiO2 7)
screw_d  = 3.4;     // clearance through the back half and the board
pilot_d  = 2.6;     // label-half pilot (self-tap)
csk_d    = 6.4;     // 90-degree countersink at the back face (M3 flat head: dk 5.5-6.0)
screw_l  = 16;      // M3 x 16 (a countersunk screw's length includes its head)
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
gauge_h  = 30;      // part="gauge": this much of each half, from the bottom

$fn = 48;
eps = 0.01;

// ---------------------------------------------------------- derived frame --
z_b   = (shell_d - pcb_t) / 2;      // board B.Cu face: the board centred between the faces
z_f   = z_b + pcb_t;                // board F.Cu face
z_fin = shell_d - plate_f;          // label plate's inner face
xc    = (pcb_x0 + pcb_x1) / 2;      // board centre line (the tab's)
sx0   = xc - shell_w / 2;  sx1 = xc + shell_w / 2;
y_bot = pcb_y1 + edge_in;           // shell bottom (board y)
y_top = pcb_y0 - clr - lip - top_wall;   // shell top (board y): the lip runs under the top wall
shell_h = y_bot - y_top;

function Y(y) = -y;                 // board y -> shell Y

// board y where the outline crosses x (no vertex exactly on x)
function cross_y(x) = [for (i = [0 : len(pcb_outline) - 1])
    let(a = pcb_outline[i], b = pcb_outline[(i + 1) % len(pcb_outline)])
    if ((a[0] - x) * (b[0] - x) < 0) a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0])];
// the pockets' free height at their inner side, where the board's 45-degree shoulder comes lowest
pkt_free = y_bot - max(concat(cross_y(xc + pkt_x0), cross_y(xc - pkt_x0)));

// the numbers the slot and the board need, checked
assert(abs(xc - (pcb_tab_x0 + pcb_tab_x1) / 2) < 0.01, "the board is not centred on its tab");
assert(sx0 + wall + lip + clr <= pcb_x0 && pcb_x1 <= sx1 - wall - lip - clr, "board wider than the cavity");
assert(pkt_x0 > (pcb_tab_x1 - pcb_tab_x0) / 2 && pkt_free >= pkt_top + 0.5,
       "the board's shoulder comes down into a prong pocket");
assert(z_fin - z_f >= part_h + 0.8, "parts too tall for the label-side gap");
assert(z_b - plate_b >= 2.0, "no room behind the board");
assert(screw_l <= z_fin - 0.4 && screw_l - z_f >= 4.0, "the screws would pierce the label face or barely bite");
assert((csk_d - screw_d) / 2 < plate_b, "the countersink is deeper than the back plate");
assert(len([for (p = [sw_bootsel, sw_s3_en, sw_s3_boot])
            if (norm([p[0] - sw_reset[0], p[1] - sw_reset[1]]) < guide_od / 2 + 2.2 / 2 + 0.4) 1]) == 0,
       "the RESET guide meets a pin-hole");
assert(z_fin - guide_h >= z_f + part_h + 0.3, "the RESET guide would sit on parts");
echo(str("shell: ", shell_w, " x ", shell_h, " x ", shell_d, " mm; label-side gap ", z_fin - z_f,
         " mm, back gap ", z_b - plate_b, " mm; edge ", edge_in, " mm inside the bottom; prong pockets ",
         pkt_free, " mm tall; M3 x ", screw_l, " countersunk screws engage ", screw_l - z_f,
         " mm (board) / ", screw_l - z_b, " mm (corners)"));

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
// the walls between each prong pocket and its outer bay.  SiO2's ceiling bar over the pocket is
// gone: the board's shoulder now passes where it was (edge_in).
module dividers2d() {
    for (s = [-1, 1])
        translate([xc + s * (div_x0 + div_x1) / 2 - (div_x1 - div_x0) / 2, Y(y_bot)])
            square([div_x1 - div_x0, div_top]);
}
// the prong pockets' keep-out, for part="check"
module prongs() {
    for (s = [-1, 1]) translate([s > 0 ? xc + pkt_x0 : xc - div_x0, Y(y_bot), plate_b])
        cube([div_x0 - pkt_x0, pkt_top, z_fin - plate_b]);
}

module screws()  { for (h = pcb_holes) translate([h[0], Y(h[1])]) children(); }
module corners() {
    for (s = [-1, 1], y = [y_bot - corner_bot, y_top + corner_top]) translate([xc + s * corner_x, Y(y)]) children();
}

// everything but a 45-degree lead-in round the bottom end's outside edges (faces and sides)
module lead_keep() {
    hull() {
        translate([sx0 - eps, Y(y_bot) + lead, -eps]) cube([shell_w + 2 * eps, shell_h, shell_d + 2 * eps]);
        translate([sx0 + lead, Y(y_bot) - eps, lead]) cube([shell_w - 2 * lead, shell_h, shell_d - 2 * lead]);
    }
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
    intersection() {
        difference() {
            union() {
                translate([0, 0, z_fin]) linear_extrude(plate_f) outer2d();                       // label plate
                translate([0, 0, z_b]) linear_extrude(shell_d - z_b) walls2d();
                translate([0, 0, z_b]) linear_extrude(z_fin - z_b + eps) dividers2d();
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
        lead_keep();
    }
}
module lip_seat() { translate([0, 0, z_b - eps]) linear_extrude(lip + 0.2) offset(delta = lip_clr) lip2d(); }

module back_half() {
    intersection() {
        difference() {
            union() {
                linear_extrude(plate_b) outer2d();                                               // back plate
                linear_extrude(z_b) walls2d();                                                    // walls to the parting plane
                linear_extrude(z_b) dividers2d();
                translate([0, 0, z_b - eps]) linear_extrude(lip) lip2d();                        // alignment lip
                screws() cylinder(d = boss_b_d, h = z_b);                                        // board rests on these
                corners() cylinder(d = corner_d, h = z_b);
            }
            screws() translate([0, 0, -eps]) cylinder(d = screw_d, h = z_b + 2 * eps);
            corners() translate([0, 0, -eps]) cylinder(d = screw_d, h = z_b + 2 * eps);
            // countersinks: the flat heads sit flush with the back face
            screws() translate([0, 0, -eps]) cylinder(d1 = csk_d + 2 * eps, d2 = screw_d, h = (csk_d - screw_d) / 2 + eps);
            corners() translate([0, 0, -eps]) cylinder(d1 = csk_d + 2 * eps, d2 = screw_d, h = (csk_d - screw_d) / 2 + eps);
            top_openings();
        }
        lead_keep();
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

// the bottom gauge_h of the shell, for the fit gauge
module gauge_cut() {
    translate([sx0 - 1, Y(y_bot) - 1, -1]) cube([shell_w + 2, gauge_h + 1, shell_d + 2]);
}

// ---------------------------------------------------------------- output --
part = "both";   // "label", "back", "plunger", "gauge", "both" (print layout), "assembled", "check"
// print orientation: turned over by a rotation (a mirror would export the half's mirror image)
module flip() { translate([0, Y(y_top) + Y(y_bot), shell_d]) rotate([180, 0, 0]) children(); }
module label_print() { flip() label_half(); }
if (part == "label") label_print();
else if (part == "back") back_half();
else if (part == "plunger") plunger();
else if (part == "gauge") {      // both halves' bottom ends, outside-down, one above the other (114 x 70
                                 // on the bed); join them with the two corner screws
    flip() intersection() { label_half(); gauge_cut(); }
    translate([0, Y(y_top) - Y(y_bot) - 2 * gauge_h - 10, 0]) intersection() { back_half(); gauge_cut(); }
}
else if (part == "assembled") { label_half(); back_half(); color("green") board(); color("red") plunger_fitted(); }
else if (part == "check") { intersection() { board(0.05); label_half(); }   // must be empty: the board
                            intersection() { board(0.05); back_half(); }    // only touches the bosses,
                            intersection() { board(0.05); prongs(); }       // stays out of the prong pockets,
                            intersection() { plunger_fitted(0.05); label_half(); }   // the plunger the hole's edge
                            intersection() { translate([0, 0, 0.05]) label_half(); back_half(); } }  // the halves only touch
else {
    label_print();
    translate([shell_w + 10, 0, 0]) back_half();
}
