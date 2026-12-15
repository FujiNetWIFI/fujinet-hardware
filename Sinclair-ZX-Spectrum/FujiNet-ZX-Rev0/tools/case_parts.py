#!/usr/bin/env python3
"""case/board-anchors.scad and case/board-parts.scad for the shell, from the board.

board-anchors.scad: the board's outline, holes, J1 / J2 and the ports, buttons and LEDs the shell opens onto.
board-parts.scad: every top-side part as one box (its F.Fab body outline, else its courtyard, and its datasheet height
above F.Cu), plus J1's tails above the board, so the shell's `check` view can prove no part touches the shell.

Coordinates: the shell's frame (case/FujiNet-ZX-Shell.scad): X east of J1's center line, Y north of the board's south
edge (tools/board_geom.py's x / s), mm; heights above F.Cu.

Run after the board changes: python3 tools/case_parts.py   (needs KiCad's pcbnew module)
"""
import os, sys
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import design as design  # noqa: E402
import board_geom as board_geom  # noqa: E402
import placement as placement  # noqa: E402

# maximum height above F.Cu per footprint (datasheet nominal + tolerance)
HEIGHT = {
    'C_0603_1608Metric': 0.95,            # CL10 0.8 +/- 0.1
    'C_0805_2012Metric': 1.45,            # CL21A226MAQNNNE 1.25 +/- 0.2
    'RPI_C0402': 0.6, 'RPI_C0402_wide': 0.6,
    'R_0603_1608Metric': 0.55, 'RPI_R0402': 0.4, 'R_Array_Convex_4x0603': 0.6,
    'LED_0603_1608Metric': 0.7,           # KT-0603R 0.6 +/- 0.1
    'LED_WS2812B-2020_PLCC4_2.0x2.0mm': 0.9,
    'SOT-23': 1.2, 'SOT-23-5': 1.45, 'SOT-23-6': 1.45, 'SOT-363_SC-70-6': 1.1,
    'TSSOP-20_4.4x6.5mm_P0.65mm': 1.2, 'TSSOP-16_4.4x5mm_P0.65mm': 1.2,
    'QFN-28-1EP_5x5mm_P0.5mm_EP3.35x3.35mm': 0.9, 'QFN-80-1EP_10x10mm_P0.4mm_EP3.4x3.4mm': 0.9,
    'ESP32-S3-WROOM-1': 3.3,              # 3.1 +/- 0.15
    'Crystal_SMD_3225-4Pin_3.2x2.5mm': 1.0,
    'L_Sunlord_SWPA4030S': 3.1, 'RPI_L_AOTA-B201610S3R3': 1.0,
    'Fuse_1206_3216Metric': 1.0,
    'USB_C_Receptacle_HRO_TYPE-C-31-M-12': 3.31,
    'TF-SMD_TF-015': 2.0,
    'SW_SPST_TS-1187A': 1.5,              # TS-1187A-B-A-B: 5.1 x 5.1 x 1.5
    'SW_DIP_SPSTx03_SMD_P2.54mm_HX': 2.5, # SHOU HAN 2.54-3P TPGT (the EasyEDA model's height)
    'DE9_Male_RA_CONNFLY_DS1037': 12.55,  # the flange (the EasyEDA model: 12.52)
    'AudioJack3_PJ-307C': 5.5,            # the EasyEDA model: 5.5
    'PinHeader_2x10_P2.54mm_Vertical_SMD': 8.6,   # not fitted; if a user fits one, the shell clears it
    'TestPoint_Pad_D1.5mm': 0.05,
}
SKIP = ('MountingHole', 'Fiducial', 'ZX_Edge_28_North')   # flat copper or a hole
J1_TAILS = 3.4                            # J1's tails above F.Cu (the EasyEDA model: 5.0 below the seat, 1.6 board)


def rel(xpos, ypos):
    return round(xpos - placement.X_CENTER, 3), round(placement.Y_SOUTH - ypos, 3)


def body_box(footprint):
    """bbox of the F.Fab outline (the body), else of the courtyard, in board mm."""
    xvals, yvals = [], []
    for item in footprint.GraphicalItems():
        if item.GetLayer() == pcbnew.F_Fab and item.GetClass() in ('PCB_SHAPE', 'FP_SHAPE'):
            second = item.GetBoundingBox()
            xvals += [second.GetLeft(), second.GetRight()]
            yvals += [second.GetTop(), second.GetBottom()]
    if not xvals:
        second = footprint.GetCourtyard(pcbnew.F_CrtYd).BBox()
        xvals, yvals = [second.GetLeft(), second.GetRight()], [second.GetTop(), second.GetBottom()]
    return min(xvals) / 1e6, min(yvals) / 1e6, max(xvals) / 1e6, max(yvals) / 1e6


def main():
    board = pcbnew.LoadBoard(os.path.join(PRJ, design.PROJECT + '.kicad_pcb'))
    rows, missing, pos = [], [], {}
    for footprint in sorted(board.GetFootprints(), key=lambda fobj: fobj.GetReference()):
        name = footprint.GetFPIDAsString().split(':')[-1]
        pnt = footprint.GetPosition()
        pos[footprint.GetReference()] = rel(pnt.x / 1e6, pnt.y / 1e6)
        if footprint.IsFlipped():
            if footprint.GetReference() != design.KEY['J_ZX']:
                missing.append('%s is on the bottom side' % footprint.GetReference())
            continue
        if name.startswith(SKIP):
            continue
        if name not in HEIGHT:
            missing.append('%s %s has no height' % (footprint.GetReference(), name))
            continue
        x_start, y_start, x_end, y_end = body_box(footprint)
        (first, second), (cval, dval) = rel(x_start, y_end), rel(x_end, y_start)
        if footprint.GetReference() == design.KEY['J_EAR']:
            first = max(first,
                        -board_geom.W_WEST)   # the barrel's 5 mm nose goes through the wall's 8 mm hole; the box is the body
        rows.append('    [%.3f, %.3f, %.3f, %.3f, %.2f, "%s"]' % (first, second, cval, dval, HEIGHT[name],
                                                                  footprint.GetReference()))
    if missing:
        sys.exit('case_parts: ' + '; '.join(missing))
    # J1's tails over its two rows (|x| to the spare positions' pads), 0.85 mm round each pad
    x_tab = abs(board_geom.pos_x(0)) + 0.85
    rows.append('    [%.3f, %.3f, %.3f, %.3f, %.2f, "%s"]' % (-x_tab, board_geom.J1_ROW_FRONT - 0.85, x_tab,
                                                              board_geom.J1_ROW_BACK + 0.85,
                                                           J1_TAILS, design.KEY['J_ZX'] + ' tails'))
    out = ['// GENERATED by tools/case_parts.py from the routed board -- do not edit.',
           '// Top-side parts: [x0, y0, x1, y1, height above F.Cu, ref]: X east of J1\'s center, Y north of the south',
           '// edge (body outline, else courtyard).  The shell\'s "check" view intersects these with both halves.',
           'board_parts = [', ',\n'.join(rows), '];', '']
    open(os.path.join(PRJ, 'case', 'board-parts.scad'), 'w').write('\n'.join(out))

    ref_of = design.KEY
    pin = lambda kval: '[%g, %g]' % pos[ref_of[kval]]
    holes = ', '.join('[%g, %g]' % (xpos, sval) for xpos, sval in board_geom.HOLES_REL)
    anchors = [
        '// GENERATED by tools/case_parts.py from tools/board_geom.py and the board -- do not edit.',
        '// X east of J1\'s center line, Y north of the board\'s south edge (mm).',
        'pcb_w_west = %g;  pcb_w_east = %g;  pcb_depth = %g;  pcb_r = %g;  pcb_t = %g;'
        % (board_geom.W_WEST, board_geom.W_EAST, board_geom.DEPTH, board_geom.CORNER_R, board_geom.THICKNESS),
        'tab_w = %g;  tab_depth = %g;  key_x = %g;  key_w = %g;  key_depth = %g;'
        % (board_geom.TAB_W, board_geom.TAB_DEPTH, board_geom.pos_x(5), board_geom.KEY_W, board_geom.KEY_DEPTH),
        'pcb_holes = [%s];   // M3 NPTH' % holes,
        'j1_row_front = %g;  j1_row_back = %g;   // J1 tail rows north of the south edge' % (board_geom.J1_ROW_FRONT, board_geom.J1_ROW_BACK),
        'pitch = %g;' % board_geom.PITCH,
        'sw_nmi    = %s;   // %s NMI (FujiNet menu): plunger' % (pin('SW_NMI'), ref_of['SW_NMI']),
        'sw_zxrst  = %s;   // %s Spectrum RESET: plunger' % (pin('SW_ZXRST'), ref_of['SW_ZXRST']),
        'sw_reset  = %s;   // %s RP2354B + ESP32-S3 RESET: pin-hole' % (pin('SW_RESET'), ref_of['SW_RESET']),
        'sw_bootsel = %s;  // %s RP2354B BOOTSEL: pin-hole' % (pin('SW_BOOTSEL'), ref_of['SW_BOOTSEL']),
        'sw_s3en   = %s;   // %s ESP32-S3 EN: pin-hole' % (pin('SW_S3EN'), ref_of['SW_S3EN']),
        'sw_s3boot = %s;   // %s ESP32-S3 BOOT (IO0): pin-hole' % (pin('SW_S3BOOT'), ref_of['SW_S3BOOT']),
        'sw_dip    = %s;   // %s DIP switch: window' % (pin('SW_DIP'), ref_of['SW_DIP']),
        'led_ws    = %s;   // %s WS2812B status LED' % (pin('D_WS'), ref_of['D_WS']),
        'led_rp    = %s;   // %s RP activity LED' % (pin('D_LED'), ref_of['D_LED']),
        'usb_c     = %s;   // %s USB-C, mouth west' % (pin('J_USB'), ref_of['J_USB']),
        'ear_jack  = %s;   // %s EAR jack, nose west' % (pin('J_EAR'), ref_of['J_EAR']),
        'de9       = %s;   // %s DE9 (Kempston), flange on the west edge' % (pin('J_JOY'), ref_of['J_JOY']),
        'microsd   = %s;   // %s microSD, slot east' % (pin('J_SD'), ref_of['J_SD']),
        'esp32     = %s;   // %s center: its antenna over the east edge' % (pin('U_S3'), ref_of['U_S3']),
        '']
    open(os.path.join(PRJ, 'case', 'board-anchors.scad'), 'w').write('\n'.join(anchors))
    print('case_parts: %d parts -> case/board-parts.scad, anchors -> case/board-anchors.scad' % len(rows))


if __name__ == '__main__':
    main()
