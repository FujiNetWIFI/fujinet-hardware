"""Draft drawing: every unit of a sheet placed on a grid, every pin on a short stub with its net's
label (a local label for a net that stays on the sheet, a hierarchical label for one that leaves
it, a power symbol for a rail, a no-connect flag for an NC pin), and a root whose blocks carry
exactly the hierarchical labels.  Electrically it is the final schematic -- same sheets, same
units on each sheet, same local / hierarchical split, same root labels -- so the net names KiCad
gives it (/cart-bus/A0, /USB_DP, GND) are the ones the hand-drawn sheets keep (gen_sch checks
nets.lock).  The board can be built and routed from it while sch_layout.py's drawing is made.
"""
import design as design
from sch_draw import Sheet, Pt, snap, units_of, lib_pins, lib_body, xform

STUB = 2.54


def _label_w(net):
    return 0.9 * 1.27 * len(net) + 4.0


def unit_box(sheet, pnt, unit):
    """Extent of a unit at the origin, rotation 0, pin stubs and labels included."""
    sym = sheet.syms[pnt.lib_id]
    bx0, by0, bx1, by1 = lib_body(sym, unit)
    x_start, x_end, y_start, y_end = bx0, bx1, -by1, -by0
    fobj = xform(0, None)
    for (unit_no, num, pnt_x, pnt_y, ang) in lib_pins(sym):
        if unit_no not in (0, unit):
            continue
        off_x, off_y = fobj(pnt_x, pnt_y)
        net = pnt.pins.get(num) or ''
        width = STUB + _label_w(net)
        x_start, x_end = min(x_start, off_x - (width if ang == 0 else 0)), max(x_end,
                                                                               off_x + (width if ang == 180 else 0))
        y_start, y_end = min(y_start, off_y - (width if ang == 270 else 0) - 1), max(y_end,
                                                                                     off_y + (width if ang == 90 else 0) + 1)
    return x_start, y_start, x_end, y_end


def draft(sheet, cross):
    """Place and label every unit of this sheet's parts.  cross: nets that leave the sheet."""
    grid_w, grid_h = sheet.size
    xpos, ypos, row_h = 20.0, 20.0, 0.0
    for ref in sorted(sheet.parts, key=lambda rval: (design.BY_REF[rval].prefix != 'U', design.BY_REF[rval].prefix, int(rval[len(design.BY_REF[rval].prefix):]))):
        pnt = sheet.parts[ref]
        for unit in units_of(sheet.syms[pnt.lib_id]):
            if pnt.unit_sheets and pnt.unit_sheets.get(unit, pnt.sheet) != sheet.stem:
                continue
            x_start, y_start, x_end, y_end = unit_box(sheet, pnt, unit)
            if xpos + (x_end - x_start) > grid_w - 20:
                xpos, ypos, row_h = 20.0, ypos + row_h + 5.08, 0.0
            sheet.place(ref, snap(xpos - x_start), snap(ypos - y_start), unit=unit, fields='above')
            xpos += (x_end - x_start) + 7.62
            row_h = max(row_h, y_end - y_start)
    where = design.sheet_nets()
    flag = set()                 # the hand-drawn power and rp-core sheets carry every PWR_FLAG
    for (ref, unit), val in sheet.placed.items():
        for num, pin in val['pins'].items():
            net = val['part'].pins.get(num)
            if net is None:
                sheet.nc(pin)
                continue
            elem = sheet.stub(pin, STUB)
            if net in flag:              # PWR_FLAG once per passive-driven net, on its first sheet
                flag.discard(net)
                sheet.flag(elem, net)
            dirn = {(-1, 0): 'L', (1, 0): 'R', (0, -1): 'U', (0, 1): 'D'}[(pin.dx, pin.dy)]
            if net in design.RAIL_NETS:
                rot = {'U': 0, 'L': 90, 'D': 180, 'R': 270}[dirn] if net != 'GND' else \
                      {'D': 0, 'R': 90, 'U': 180, 'L': 270}[dirn]
                sheet.rail(elem, net, rot)
            elif net in cross:
                sheet.hlabel(elem, net, dirn, 'bidirectional')
            else:
                sheet.label(elem, net, dirn)
    sheet.lint = False          # a draft: connectivity is checked, the geometry is not
    return sheet


def draft_root(syms, sheets):
    """Root: one block per sheet in a row, its pins the sheet's hierarchical labels; each net
    runs in its own channel under the blocks, every pin dropping into it (KiCad names the net
    by the channel's local label: /NET)."""
    sheet = Sheet('root', syms, [], 'A3')
    xpos, drops, deepest = 30.48, {}, 0.0
    nets = []
    for stem, title, page in design.SHEETS:
        hier = sorted({label[1] for label in sheets[stem].labels if label[0] == 'hierarchical_label'})
        height = max(25.4, snap(5.08 + 2.54 * len(hier) + 5.08))
        pins = sheet.block(stem, xpos, 50.8, 50.8, height, right=[(num, 'bidirectional') for num in hier])
        for idx, net in enumerate(hier):
            drops.setdefault(net, []).append((pins[net], snap(xpos + 50.8 + 2.54 * (len(hier) - idx))))
            if net not in nets:
                nets.append(net)
        xpos += snap(50.8 + 2.54 * (len(hier) + 6))
        deepest = max(deepest, 50.8 + height)
    for kval, net in enumerate(nets):
        ypos = snap(deepest + 5.08 + 2.54 * kval)
        xvals = []
        for point, xval in drops[net]:
            sheet.wire(point, (xval, point[1]), (xval, ypos))
            xvals.append(xval)
        sheet.wire((min(xvals), ypos), (max(xvals), ypos))
        for xval in xvals[1:-1]:
            pass                     # interior drops end on the channel's run: a T, joined by check()
        sheet.label((min(xvals) + 1.27, ypos), net)
    sheet.lint = False
    return sheet
