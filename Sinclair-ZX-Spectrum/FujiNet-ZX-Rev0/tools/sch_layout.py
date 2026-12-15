"""How each sheet is drawn: placement and wiring, one function per sheet, and the root.

design.py owns the circuit; these functions only say where each part sits and how its pins are
joined (sch_draw.Sheet).  Parts are addressed by their design.py key (U_RP, C_IOV76, ...), never
by reference.  A sheet without a drawing function would be drawn in draft form (sch_draft.py: every pin
labeled); every sheet here is drawn.  sch_draw.Sheet.check(), gen_sch.check_hierarchy() and
gen_sch.netlist_parity() prove the drawing is exactly design.py's netlist, so a wiring slip here
fails the build.

The sheets follow the signal: on zx-bus the Spectrum's edge on the left, every buffered line one wire through
its buffer to the right edge, the straight-through lines and the glue (ROM disable, /RESET, /NMI, the A15 gate)
between the edge and the through-port; on rp-core those buses into the RP2354B's GPIO units, its core on the
right; ports (EAR, Kempston, the 74LVC165) hangs off rp-core's GPIO unit 5.  The rp-core core, fujinet, usb and
power drawings are FujiNet-StudioII / C1P Rev0's (the same parts and nets).
"""
import os
import design as design
import sch_draft
from sch_draw import Sheet, Pt, snap

DRAW = {}
PAPER = {'zx-bus': 'A0', 'rp-core': 'A2', 'ports': 'A3', 'fujinet': 'A3', 'usb': 'A3', 'power': 'A3'}
GRID = 2.54

# ---- zx-bus rows (2.54 mm each).  The buffered groups (A15-A12 + A3-A0, A4-A11, D0-D7, the strobes) each on their
# own rows, every line on an even row so its pull-down / probe sits in the row beside it; J1 and J2 are drawn in
# units on these rows, J2's units in a column left of J1's, each group's two sockets joined by a bus wrapped under
# J1's unit.  The straight-through lines run J1 -> J2 across the sheet, the glue blocks below them.
_every_other = lambda items: [xpos for item in items for xpos in (item, None)][:-1]
_pads = lambda nets: [design.EDGE_PAD[net] for net in nets]
R_AW, R_AE, R_DB, R_ST = 0, 28, 56, 106
R_RN = R_ST + 32                             # the /RESET + /NMI drivers, under the strobes
STROBE_LINES = ['ZX_MREQ_N', 'ZX_IORQ_N', 'ZX_RD_N', 'ZX_WR_N', 'ZX_CLK', 'ZX_INT_N', 'ZX_M1_N']   # D.STROBES' order
THRU_NETS = ['ZX_HALT_N', 'ZX_BUSRQ_N', 'ZX_WAIT_N', 'ZX_RFSH_N', 'ZX_BUSACK_N', 'ZX_L16', 'ZX_L17', 'ZX_L18',
             'ZX_IORQGE', 'ZX_RESET_U28', 'ZX_9V', 'ZX_N5V', 'ZX_P12V', 'ZX_12VAC']
GND_PADS = ['A6', 'A7', 'A14']
STROBE_ROWS = STROBE_LINES + ['ZX_RESET_N', 'ZX_5V']     # J1 unit 4: the Schmitt group, /RESET and +5V included
GROUPS = [  # (J unit, first row, lines (J1-side nets, top first), buffer key, the J1-J2 bus)
    (1, R_AW, design.ADDR_W, 'U_AW', 'ZX_A[0..15]'), (2, R_AE, design.ADDR_E, 'U_AE', 'ZX_A[0..15]'),
    (3, R_DB, design.DATA, 'U_DB', 'ZX_D[0..7]'),
    (4, R_ST, STROBE_LINES, None, '{ZX_MREQ_N ZX_IORQ_N ZX_RD_N ZX_WR_N ZX_CLK ZX_INT_N ZX_M1_N ZX_RESET_N}')]
J1_UNITS = {1: _every_other(_pads(design.ADDR_W)), 2: _every_other(_pads(design.ADDR_E)),
            3: _every_other(_pads(design.DATA)),
            4: _every_other(_pads(STROBE_ROWS)), 5: _pads(THRU_NETS), 6: GND_PADS,
            7: ['A25'], 8: ['B4'], 9: ['A15'], 10: ['B14']}
# J2 repeats J1 except A15 and +5V: its B1 comes from the gate (unit 11, beside the gate), its A3 (+5V) is unit 12,
# on the ZX_5V rail
J2_UNITS = dict(J1_UNITS)
J2_UNITS[1] = [None, None] + _every_other(_pads(design.ADDR_W[1:]))
J2_UNITS[4] = _every_other(_pads(STROBE_ROWS[:-1]))
J2_UNITS[11] = ['B1']
J2_UNITS[12] = ['A3']
J2_FACE = lambda unit: 'R' if unit in (1, 2, 3, 4, 11) else 'L'
J1_NC_UNIT = len(J1_UNITS) + 1                 # gen_sch's extra J1 unit: the spare and key positions
# the glue blocks, top to bottom below the straight-through lines: (J1 unit, J2 unit)
R_TH = R_RN + 28                             # the straight-through lines
BLOCK_ROWS = {'romcs': R_TH + 24, 'rom1': R_TH + 46, 'rom2': R_TH + 68}

# ---- the RP's GPIO units on rp-core, in the order of their bus groups
RP_LEFT = {1: list(range(16)), 2: list(range(16, 24)) + [None, 29], 3: [24, 25, 26, 27, 28],
           4: [30, 31, 32, 33, 34, 35, 36, 37, None, 42], 5: [38, None, 39, 40, 41]}
SPARE_GPIOS = [gpio for gpio in design.RP_UNIT_GPIOS[5] if design.RP_GPIO_NET[gpio] is None]
RP_RIGHT = {5: [44, None, None, 45, None, None, 47, None, None] + SPARE_GPIOS}


def j1pad(ref, num):
    """J1's pins are the socket's pad numbers: a Sinclair pad name (A1-A28 / B1-B28) given for J1 maps through
    design.J1_PAD, so the drawing names J1's and J2's pins alike."""
    if ref in ('J_ZX', design.KEY['J_ZX']) and str(num)[:1] in 'AB':
        return design.J1_PAD[str(num)]
    return num


class KSheet(Sheet):
    """A Sheet whose parts are addressed by design.py key (references also work)."""
    def place(self, ref, *args, **kwargs):
        return Sheet.place(self, design.KEY.get(ref, ref), *args, **kwargs)

    def N(self, ref, net):
        return Sheet.N(self, design.KEY.get(ref, ref), net)

    def pin_end(self, ref, num, unit=None):
        return Sheet.pin_end(self, design.KEY.get(ref, ref), j1pad(ref, num), unit)


def sheet(stem):
    def deco(fobj):
        DRAW[stem] = fobj
        return fobj
    return deco


def draw(stem, syms, parts, cross):
    page = KSheet(stem, syms, parts, PAPER[stem])
    if stem in DRAW and not os.environ.get('SCH_ALL_DRAFT'):
        DRAW[stem](page)
    else:
        sch_draft.draft(page, cross)
    return page


def draw_root(syms, sheets):
    if os.environ.get('SCH_ALL_DRAFT') or 'root' not in DRAW:
        return sch_draft.draft_root(syms, sheets)
    return DRAW['root'](Sheet('root', syms, [], 'A3'), sheets)


# =========================================================================
# helpers
WEST, EAST, NORTH, SOUTH = (-1, 0), (1, 0), (0, -1), (0, 1)


def pin_place(page, key, unit, pad, pos, **kwargs):
    """Place a unit so that pin `pad` lands on xy (both on the grid)."""
    dval = page.place(key, 0, 0, unit=unit, **kwargs)
    pad = j1pad(key, pad)
    pnt = dval['pins'][str(pad)]
    return page.place(key, snap(pos[0] - pnt[0]), snap(pos[1] - pnt[1]), unit=unit, **kwargs)


def npin(page, key, net, unit=None):
    """The pin end of `key`'s pin on `net` (in `unit` if given)."""
    ref = design.KEY[key]
    for (rval, unit2), val in page.placed.items():
        if rval == ref and (unit is None or unit2 == unit):
            for num, point in val['pins'].items():
                if val['part'].pins.get(num) == net:
                    return point
    raise KeyError('%s: %s has no placed pin on %s' % (page.stem, key, net))


def fit(page, key, pad, pos, want, unit=1, **kwargs):
    """Place a unit with pin `pad` on xy, turned (mirrored if need be) so that every pin in
    `want` ({pad: (dx, dy)}) points out that way."""
    for mirror in (None, 'x', 'y'):
        for rot in (0, 90, 180, 270):
            dval = pin_place(page, key, unit, pad, pos, rot=rot, mirror=mirror, **kwargs)
            if all((dval['pins'][str(key)].dx, dval['pins'][str(key)].dy) == val for key, val in want.items()):
                return dval
    raise ValueError('%s: no orientation of %s fits %s' % (page.stem, key, want))


def ncs(page, key, unit=1):
    """No-connect flags on every unused pin of a placed unit."""
    ref = design.KEY[key]
    for num, val in page.placed[(ref, unit)]['pins'].items():
        if page.parts[ref].pins[num] is None:
            page.nc(val)


def ground(page, pin, num=2.54):
    """A pin to GND: a short stub, then the symbol hanging below (sideways pins turn down)."""
    if (pin.dx, pin.dy) == (0, 1):
        return page.gnd(pin, num)
    elem = page.stub(pin, num)
    page.rail(elem, 'GND', 0)
    return elem


def tee_cap(page, key, point, fields='right'):
    """A capacitor hanging from a point ON a horizontal line (the caller splits the line there),
    its ground under it."""
    fit(page, key, 1, (point[0], snap(point[1] + 2.54)), {1: NORTH}, fields=fields)
    page.wire(point, page.pin_end(key, 1))
    page.gnd(page.pin_end(key, 2))


def tee_tp(page, key, point, fields='right', upper=True):
    """A bring-up pad standing on (up) or hanging from (not up) a point of a horizontal line."""
    if upper:
        fit(page, key, 1, (point[0], snap(point[1] - 2.54)), {1: SOUTH}, fields=fields)
    else:
        fit(page, key, 1, (point[0], snap(point[1] + 2.54)), {1: NORTH}, fields=fields)
    page.wire(point, page.pin_end(key, 1))


def rail_line(page, first, xvals):
    """A horizontal line from a, split at every x in xs (so tees land on wire ends)."""
    pts = [first] + [(xval, first[1]) for xval in xvals]
    for pnt, other in zip(pts, pts[1:]):
        page.wire(pnt, other)
    return pts[-1]


def supply_pin(page, pin, net, cap=None, fields=None):
    """A supply pin wired straight out to its rail symbol, its decoupling capacitor on a tee
    beside it, hanging down from a short stub (to the right of a vertical pin, below a horizontal
    one) with its ground under it -- beside the pin it serves."""
    orient = (pin.dx, pin.dy)
    out, tee_pt = {(0, -1): (22.86, 15.24), (0, 1): (22.86, 7.62), (1, 0): (22.86, 7.62),
                   (-1, 0): (22.86, 7.62)}[orient]
    end = (snap(pin[0] + orient[0] * out), snap(pin[1] + orient[1] * out))
    page.wire(pin, end)
    if net == 'GND':
        page.rail(end, 'GND', {(0, 1): 0, (1, 0): 90, (0, -1): 180, (-1, 0): 270}[orient])
    else:
        page.rail(end, net, {(0, -1): 0, (-1, 0): 90, (0, 1): 180, (1, 0): 270}[orient])
    if not cap:
        return end
    tee = (snap(pin[0] + orient[0] * tee_pt), snap(pin[1] + orient[1] * tee_pt))
    start = (tee[0] + 5.08, tee[1]) if orient[1] != 0 else (tee[0], tee[1] + 2.54)
    page.wire(tee, start)
    pin_place(page, cap, 1, 1, start, fields=fields or ('left' if orient == (-1, 0) else 'right'))
    page.gnd(page.pin_end(cap, 2))
    return end


def gate(page, key, unit, out_xy, mirror=None, fields='above'):
    """Place one gate unit with its output pin end on out_xy; returns ({net: [input pins, top first]},
    output pin)."""
    dval = pin_place(page, key, unit, _out_pad(key, unit), out_xy, mirror=mirror, fields=fields)
    part = design.BY_KEY[key]
    ins = {}
    out = None
    for num, pnt in sorted(dval['pins'].items(), key=lambda item: item[1][1]):
        if num == _out_pad(key, unit):
            out = pnt
        else:
            ins.setdefault(part.pins[num], []).append(pnt)
    return ins, out


def _out_pad(key, unit):
    val = design.BY_KEY[key].value
    return str(design.GATE_PINS[val][unit - 1][1])


def hres(page, key, pos):
    """A horizontal resistor, pin 1 on xy facing left, its reference and value side by side above
    it (a ladder of these 2 x 2.54 apart keeps every name clear of the neighboring lines)."""
    dval = fit(page, key, 1, pos, {1: WEST})
    ctr_x = (page.pin_end(key, 1)[0] + page.pin_end(key, 2)[0]) / 2
    ypos = snap(pos[1] - 2.54)
    dval['fields'] = [(round(ctr_x - 0.635, 3), ypos, 'right'), (round(ctr_x + 0.635, 3), ypos, 'left')]
    return dval


# =========================================================================
def hres_u(page, key, unit, pos):
    """hres() for one resistor of a 4-resistor array (unit u = pins u and 9-u), pin u on xy facing left."""
    dval = fit(page, key, unit, pos, {unit: WEST}, unit=unit)
    ctr_x = (page.pin_end(key, unit, unit)[0] + page.pin_end(key, 9 - unit, unit)[0]) / 2
    ypos = snap(pos[1] - 2.54)
    dval['fields'] = [(round(ctr_x - 0.635, 3), ypos, 'right'), (round(ctr_x + 0.635, 3), ypos, 'left')]
    return dval


def side_res(page, key, unit, point, rail, upper=False, show=False):
    """A resistor of an array hanging off a horizontal line at pt, drawn horizontally in the row beside
    it (below, or above with up): a 2.54 stub from the line, the resistor running right, its far end on a
    rail symbol pointing right.  Fields hidden unless show (then right of the rail symbol)."""
    ypos = snap(point[1] + (-GRID if upper else GRID))
    page.wire(point, (point[0], ypos))
    dval = fit(page, key, unit, (point[0], ypos), {unit: WEST}, unit=unit)
    far = page.pin_end(key, 9 - unit, unit)
    page.rail(far, rail, 90 if rail == 'GND' else 270)
    if show == 'left':                   # the array's name left of its first resistor, in its row
        near = page.pin_end(key, unit, unit)
        dval['fields'] = [(snap(near[0] - 8.89), ypos, 'right'), (snap(near[0] - 1.27), ypos, 'right')]
    elif show:
        off = 8.89 if rail == 'GND' else 13.97
        dval['fields'] = [(snap(far[0] + off), ypos, 'left'), (snap(far[0] + off + 7.62), ypos, 'left')]
    else:
        dval['hide_fields'] = ('Reference', 'Value')
    return dval


def side_r(page, key, point, rail, upper=True, line_pin=2, fields='right'):
    """side_res() for a single resistor (pin `line_pin` on the line), its fields beyond the rail symbol (or, with
    fields='left', left of the tap)."""
    ypos = snap(point[1] + (-GRID if upper else GRID))
    page.wire(point, (point[0], ypos))
    dval = fit(page, key, line_pin, (point[0], ypos), {line_pin: WEST})
    far = page.pin_end(key, 3 - line_pin)
    page.rail(far, rail, 90 if rail == 'GND' else 270)
    if fields == 'left':
        dval['fields'] = [(snap(point[0] - 7.62), ypos, 'right'), (snap(point[0] - 1.27), ypos, 'right')]
    else:
        dval['fields'] = [(snap(far[0] + 13.97), ypos, 'left'), (snap(far[0] + 19.05), ypos, 'left')]
    return dval


def side_probe(page, unit, point, show=False):
    """One unit of the logic-analyser header in the row under a line, tapped at pt; its ground right."""
    ypos = snap(point[1] + GRID)
    page.wire(point, (point[0], ypos))
    dval = pin_place(page, 'J_LA', unit, 2 * unit - 1, (point[0], ypos), fields='above')
    page.rail(page.pin_end('J_LA', 2 * unit, unit), 'GND', 90)
    if show:
        second = dval['body']
        dval['fields'] = [(snap(second[2] + 10.16), ypos, 'left'), (snap(second[2] + 15.24), ypos, 'left')]
    else:
        dval['hide_fields'] = ('Reference', 'Value')
    return dval


def foot_supply(page, pin, cap, side=1):
    """A logic part's VCC pin (pointing down) to +3V3_RP: a stub down, the rail symbol beside it, its
    100 nF on a tee further along (side +1 = right)."""
    ypos = snap(pin[1] + 2 * GRID)
    x_right, xcen = snap(pin[0] + side * 2 * GRID), snap(pin[0] + side * 4 * GRID)
    page.wire(pin, (pin[0], ypos), (x_right, ypos), (xcen, ypos))
    page.wire((x_right, ypos), (x_right, snap(ypos - GRID)))
    page.rail((x_right, snap(ypos - GRID)), design.RP_RAIL, 0)
    fit(page, cap, 1, (xcen, snap(ypos + GRID)), {1: NORTH}, fields='right' if side > 0 else 'left')
    page.wire((xcen, ypos), page.pin_end(cap, 1))
    page.gnd(page.pin_end(cap, 2))



# =========================================================================
# helpers
PROBE_UNIT = {net: idx + 1 for idx, net in enumerate(design.LA_NETS)}


def j_unit(page, key, unit, pad, pos, value=False):
    """One unit of J1 / J2 with pin `pad` on xy: reference over the body, the value under unit 1 only."""
    dval = pin_place(page, key, unit, pad, pos, fields='abovebelow')
    second = dval['body']
    dval['fields'] = [(second[0], snap(second[1] - 1.27), 'left'), (second[0], snap(second[3] + 2.54), 'left')]
    if not value:
        dval['hide_fields'] = ('Value',)
    return dval


def bus_tap(page, point, net, bus_x, upper):
    """A 45 deg entry off a line at pt (a wire end) onto the vertical bus at bus_x; returns the bus point."""
    sval = 1 if bus_x > point[0] else -1
    delta_y = -GRID if upper else GRID
    page.entries.append(((snap(point[0]), snap(point[1])), (sval * GRID, delta_y)))
    return (bus_x, snap(point[1] + delta_y))


def spare_res(page, key, unit, pos, rail):
    """An unused resistor of an array in the row at xy: its line end open, its common end on the rail."""
    dval = fit(page, key, unit, pos, {unit: WEST}, unit=unit)
    dval['hide_fields'] = ('Reference', 'Value')
    page.nc(page.pin_end(key, unit, unit))
    page.rail(page.pin_end(key, 9 - unit, unit), rail, 270)


def pwr_pin(page, pin, net, num=GRID):
    """A supply / ground pin to its rail symbol on a short stub, whichever way the pin points."""
    orient = (pin.dx, pin.dy)
    elem = page.stub(pin, num) if num else pin
    if net == 'GND':
        page.rail(elem, 'GND', {(0, 1): 0, (1, 0): 90, (0, -1): 180, (-1, 0): 270}[orient])
    else:
        page.rail(elem, net, {(0, -1): 0, (-1, 0): 90, (0, 1): 180, (1, 0): 270}[orient])
    return elem


def side_probe(page, unit, point, show=False):
    """One unit of the logic-analyser header in the row under a line, tapped at pt; its ground right."""
    ypos = snap(point[1] + GRID)
    page.wire(point, (point[0], ypos))
    dval = pin_place(page, 'J_LA', unit, 2 * unit - 1, (point[0], ypos), fields='above')
    page.rail(page.pin_end('J_LA', 2 * unit, unit), 'GND', 90)
    if show:
        second = dval['body']
        dval['fields'] = [(snap(second[2] + 10.16), ypos, 'left'), (snap(second[2] + 15.24), ypos, 'left')]
    else:
        dval['hide_fields'] = ('Reference', 'Value')
    return dval


def foot_supply(page, pin, cap, side=1):
    """A logic part's VCC pin (pointing down) to +3V3_RP: a stub down, the rail symbol beside it, its
    100 nF on a tee further along (side +1 = right)."""
    ypos = snap(pin[1] + 2 * GRID)
    x_right, xcen = snap(pin[0] + side * 2 * GRID), snap(pin[0] + side * 4 * GRID)
    page.wire(pin, (pin[0], ypos), (x_right, ypos), (xcen, ypos))
    page.wire((x_right, ypos), (x_right, snap(ypos - GRID)))
    page.rail((x_right, snap(ypos - GRID)), design.RP_RAIL, 0)
    fit(page, cap, 1, (xcen, snap(ypos + GRID)), {1: NORTH}, fields='right' if side > 0 else 'left')
    page.wire((xcen, ypos), page.pin_end(cap, 1))
    page.gnd(page.pin_end(cap, 2))


def bus_buffer_bulk(page, xpos, ypos):
    """The bus buffers' 10 uF on +3V3_RP."""
    page.rail((xpos, ypos), design.RP_RAIL, 0)
    page.wire((xpos, ypos), (snap(xpos + 3 * GRID), ypos))
    fit(page, 'C_BUFBULK', 1, (snap(xpos + 3 * GRID), snap(ypos + GRID)), {1: NORTH}, fields='right')
    page.wire((snap(xpos + 3 * GRID), ypos), page.pin_end('C_BUFBULK', 1))
    page.gnd(page.pin_end('C_BUFBULK', 2))


def foot(page, key):
    """VCC / GND / DIR / OE of a placed '245 (every foot has VCC leftmost: its 100 nF goes left)."""
    if key in ('U_AW', 'U_AE'):
        page.sup(page.pin_end(key, 1), design.RP_RAIL, GRID, rot=180)       # DIR high: A -> B
        g10, pin_oe = page.pin_end(key, 10), page.pin_end(key, 19)            # /OE low: always on, tied into GND's stub
        page.gnd(g10, GRID)
        page.wire(pin_oe, (pin_oe[0], snap(g10[1] + GRID)), (g10[0], snap(g10[1] + GRID)))
        foot_supply(page, page.pin_end(key, 20), 'C_' + key[2:], side=-1)
    else:                                                  # U_DB: DIR and /OE are the glue's
        page.gnd(page.pin_end(key, 10))
        foot_supply(page, page.pin_end(key, 20), 'C_DB', side=-1)



def vcc_cap(page, pin, cap, side=1):
    """A supply pin to +3V3_RP on a short run, its decoupling capacitor on a tee beside it (hanging below / right of a
    pin that points down or sideways, standing above a tee when the pin points up; side=-1: left of it)."""
    orient = (pin.dx, pin.dy)
    elem = (snap(pin[0] + orient[0] * 4 * GRID), snap(pin[1] + orient[1] * 4 * GRID))
    page.wire(pin, elem)
    page.rail(elem, design.RP_RAIL, {(0, -1): 0, (-1, 0): 90, (0, 1): 180, (1, 0): 270}[orient])
    tee_pt = (snap(pin[0] + orient[0] * 2 * GRID), snap(pin[1] + orient[1] * 2 * GRID))
    if orient[1] == 0:
        fit(page, cap, 1, (tee_pt[0], snap(tee_pt[1] + GRID)), {1: NORTH}, fields='right')
        page.wire(tee_pt, page.pin_end(cap, 1))
        page.gnd(page.pin_end(cap, 2))
    else:
        start = (snap(tee_pt[0] + side * 3 * GRID), tee_pt[1])
        page.wire(tee_pt, start)
        fill = 'right' if side > 0 else 'left'
        if orient[1] > 0:
            fit(page, cap, 1, (start[0], snap(start[1] + GRID)), {1: NORTH}, fields=fill)
            page.wire(start, page.pin_end(cap, 1))
            page.gnd(page.pin_end(cap, 2))
        else:
            fit(page, cap, 1, (start[0], snap(start[1] - GRID)), {1: SOUTH}, fields=fill)
            page.wire(start, page.pin_end(cap, 1))
            pwr_pin(page, page.pin_end(cap, 2), 'GND')


@sheet('zx-bus')
def zx_bus(page):
    """The Spectrum's edge to the RP2354B's buses, left to right, one block per buffer group, then the through-port.
    A15-A12 + A3-A0 and A4-A11: 74LVC245A, A -> B, always on.  D0-D7: 33R, the 74LVC245A turned round (bus on its
    left), DIR = DRIVE, /OE = DRIVE . /RD (the 74LVC1G08 under it).  The strobes, CLK and /INT: 74LVC3G17 channels,
    each line its own row.  Under them the straight-through lines J1 -> J2 across the sheet, the grounds, and one block
    for every line the card touches: /ROMCS, /ROM1 OE and /ROM2 OE (a 74LVC1G126 each), /RESET (+ the Spectrum RESET
    button) and /NMI (the 74LVC2G07 between them), and +5V (the sense divider).  The through-port's A15 gate sits
    above the first group, J2's B1 beside it."""
    page.wired = True
    page.crossing_budget = 8
    J_SOCKET, J_FINGERS = 'J_ZX', 'J_TP'
    y_start = 40.64
    row = lambda rval: snap(y_start + rval * GRID)
    x_j2 = 30.48                                 # J2's units' pin ends (groups 1-4, 12)
    x_a = snap(x_j2 + 5 * GRID)                     # the J1-J2 buses, J2's side
    x_h = snap(x_a + 10 * GRID)                     # J1's units' pin ends
    x_jb = snap(x_h + 6 * GRID)                     # the J1-J2 buses, J1's side
    x_r = snap(x_jb + 3 * GRID)                     # data series resistor, pin 1
    x_pd = snap(x_r + 7 * GRID)                     # pull-down tees
    x_bi = snap(x_pd + 11 * GRID)                   # every buffer's bus-side pin ends (room for the data pull-downs' names)
    x_bo = snap(x_bi + 10 * GRID)                   # the '245s' RP-side pin ends
    x_pr = snap(x_bo + 6 * GRID)                    # probes on the address / data lines
    x_rb = snap(x_bo + 11 * GRID)                   # the RP_A / RP_D buses
    x_t2 = snap(x_h + 90 * GRID)                    # J2's through units' pin ends
    x_e = snap(x_t2 + 36 * GRID)                    # where everything leaves for rp-core
    pd_unit = {}                                 # pulled net -> (array key, unit)
    for key in ('RN_AW1', 'RN_AW2', 'RN_AE1', 'RN_AE2', 'RN_D1', 'RN_D2', 'RN_ST1', 'RN_ST2'):
        for unit2 in range(1, 5):
            line2 = design.BY_KEY[key].pins.get(str(unit2))
            if line2:
                pd_unit[line2] = (key, unit2)
    shown = set()
    jbus = {}                                    # J1-J2 bus name -> [(J1 point, J2 point)], first / last rows
    rp_pts = {'RP_A[0..15]': [], 'RP_D[0..7]': []}
    # ---- the buffered groups --------------------------------------------------------------------------------
    for unit_no, row0, lines, key, bname in GROUPS[:3]:
        y_end = row(row0)
        first = design.EDGE_PAD[lines[0]]
        j_unit(page, J_SOCKET, unit_no, first, (x_h, y_end), value=unit_no == 1)
        j2_first = design.EDGE_PAD[lines[1]] if unit_no == 1 else first       # J2's B1 is the gate's
        j_unit(page, J_FINGERS, unit_no, j2_first, (x_j2, row(row0 + (2 if unit_no == 1 else 0))), value=unit_no == 1)
        part = design.BY_KEY[key]
        bus_pin = next(num for num, val in part.pins.items() if val in (lines[0], design.ds_of(lines[0])))
        data_box = pin_place(page, key, 1, bus_pin, (x_bi, y_end), fields='abovebelow')
        bbox = data_box['body']
        data_box['fields'] = [(bbox[0], snap(bbox[1] - 1.27), 'left'), (bbox[2], snap(bbox[1] - 1.27), 'right')]
        for idx, line2 in enumerate(lines):
            ypos = row(row0 + 2 * idx)
            height = page.pin_end(J_SOCKET, design.EDGE_PAD[line2], unit_no)
            assert height[1] == ypos, (line2, height, ypos)
            end_x = snap(x_jb - GRID)
            page.wire(height, (end_x, ypos))
            page.label((snap(height[0] + 1.27), ypos), line2, 'R')
            pnt1 = bus_tap(page, (end_x, ypos), line2, x_jb, upper=False)
            if line2 != 'ZX_A15':
                net_j2 = page.N(design.KEY[J_FINGERS], line2)
                assert net_j2[1] == ypos, (line2, net_j2, ypos)
                pnt2 = page.entry(net_j2, line2, x_a, upper=False)
                jbus.setdefault((bname, unit_no), []).append((pnt1, pnt2))
            else:
                jbus.setdefault((bname, unit_no), []).append((pnt1, None))
            if key == 'U_DB':
                datasheet = design.ds_of(line2)
                res_key, ru_ = next((kval, unit) for kval in ('RS_D1', 'RS_D2') for unit in range(1, 5)
                                    if design.BY_KEY[kval].pins[str(unit)] == line2)
                hres_u(page, res_key, ru_,
                       (snap(x_r + 10 * GRID), ypos))  # right of the pull-downs hanging off ZX_D and their names
                if ru_ != 1:
                    page.placed[(design.KEY[res_key], ru_)]['hide_fields'] = ('Reference', 'Value')
                tee = (snap(x_jb + GRID), ypos)            # the pull-down sits on ZX_D, before the 33R
                page.wire((end_x, ypos), tee, page.pin_end(res_key, ru_, ru_))
                first2 = page.pin_end(res_key, 9 - ru_, ru_)
                bpin = page.N(design.KEY[key], datasheet)
                page.wire(first2, bpin)
                page.label((snap(first2[0] + 1.27), ypos), datasheet, 'R')
                pol_kicad, pu_unit = pd_unit[line2]
            else:
                tee = (x_pd, ypos)
                bpin = page.N(design.KEY[key], line2)
                page.wire((end_x, ypos), (x_pd, ypos), bpin)
                pol_kicad, pu_unit = pd_unit.get(line2, (None, None))
            assert bpin[1] == ypos, (line2, bpin, ypos)
            if pol_kicad:
                side_res(page, pol_kicad, pu_unit, tee, 'GND',
                         show=(True if key == 'U_DB' else 'left') if pol_kicad not in shown else False)
                shown.add(pol_kicad)
            rpn = design.rp_of(line2)
            orient = page.N(design.KEY[key], rpn)
            assert orient[1] == ypos, (rpn, orient, ypos)
            bus_name = 'RP_D[0..7]' if key == 'U_DB' else 'RP_A[0..15]'
            rp_pts[bus_name].append(page.entry(orient, rpn, x_rb, upper=True))
            if rpn in PROBE_UNIT:
                side_probe(page, PROBE_UNIT[rpn], (x_pr, ypos), show=rpn == 'RP_A15')
        foot(page, key)
    # ---- the data buffer's DIR and /OE: DRIVE out to the right edge, /OE from the 74LVC1G08 (DRIVE . /RD) under it
    pin_oe, dir_ = page.pin_end('U_DB', 19), page.pin_end('U_DB', 1)
    y_drop = snap(pin_oe[1] + 3 * GRID)
    y_gate = snap(y_drop + 14 * GRID)                       # the gate well under DRIVE: its VCC stub and capacitor fit between
    page.wire(dir_, (dir_[0], y_drop), (x_e, y_drop))
    page.label((snap(dir_[0] + 1.27), y_drop), 'DRIVE', 'R')
    page.hlabel(Pt(x_e, y_drop, 1, 0), 'DRIVE', 'R', 'input')
    x_right = snap(dir_[0] + 26 * GRID)                  # DRIVE's pull-down, in the row under it, past its probe
    page.wire((x_right, y_drop), (x_right, snap(y_drop + GRID)))
    dval = fit(page, 'R_DRIVE', 1, (x_right, snap(y_drop + GRID)), {1: WEST})
    page.rail(page.pin_end('R_DRIVE', 2), 'GND', 90)
    dval['fields'] = [(snap(x_right + 17.78), snap(y_drop + GRID), 'left'),
                      (snap(x_right + 22.84), snap(y_drop + GRID), 'left')]
    side_probe(page, PROBE_UNIT['DRIVE'], (snap(dir_[0] + 16 * GRID), y_drop))
    xgo = snap(pin_oe[0] + 8 * GRID)                    # the gate's output, right of /OE's drop
    ins, gout = gate(page, 'U_DOE', 1, (xgo, y_gate), mirror='y', fields='above')
    doe_gate = page.placed[(design.KEY['U_DOE'], 1)]
    body = doe_gate['body']
    doe_gate['fields'] = [(snap(body[2] + 1.27), snap(body[1] - 1.27), 'left'), (snap(body[2] + 1.27), snap(body[3] + 2.54), 'left')]
    page.wire(pin_oe, (pin_oe[0], y_gate), (xgo, y_gate))          # /OE down and right into the gate's output
    page.label((pin_oe[0], snap(pin_oe[1] + 2.54)), 'DB_OE_N', 'D')
    x_probe = snap(pin_oe[0] - 6 * GRID)                     # its probe, tapped off the gate's output row to the left
    page.wire((pin_oe[0], y_gate), (x_probe, y_gate))
    side_probe(page, PROBE_UNIT['DB_OE_N'], (x_probe, y_gate))
    pu_unit, pins2 = page.pin_end('U_DOE', 1), page.pin_end('U_DOE', 2)
    assert pu_unit[1] < pins2[1]
    page.wire(pu_unit, (pu_unit[0], y_drop))                     # DRIVE into the upper input, tapped off DRIVE's line
    rd_from = pins2                                 # wired to the /RD strobe's output once the strobes are drawn
    page.label((snap(pins2[0] + 1.27), pins2[1]), 'RP_RD_N', 'R')
    pwr_pin(page, page.pin_end('U_DOE', 3), 'GND')
    vcc_cap(page, page.pin_end('U_DOE', 5), 'C_DOE', side=-1)
    # ---- the strobes, CLK, /INT, /RESET and the +5V sense: nine Schmitt channels (five 74LVC2G17s, the fifth's second
    # channel spare in the row under the +5V sense), each line wired from J1's pin; /RESET and +5V on J1's unit 4 too.
    # The +5V row: the machine's +5V (the ZX_5V rail, named by its symbol) -> 10k -> ZX_5V_SNS (100k to GND) -> the
    # channel.  The packages' supply units in a row under the spare.
    y_end = row(R_ST)
    j_unit(page, J_SOCKET, 4, design.EDGE_PAD[STROBE_LINES[0]], (x_h, y_end))
    j_unit(page, J_FINGERS, 4, design.EDGE_PAD[STROBE_LINES[0]], (x_j2, y_end))
    x_v = snap(x_jb + 2 * GRID)                     # /RESET's drop to the 2G07 below
    for idx, (n_in, n_out) in enumerate(design.STROBES):
        ypos = row(R_ST + 2 * idx)
        pkg, chan = design.STROBE_PKGS[idx // 2][0], idx % 2
        a_pad, y_pad = design.CH2G17[chan]
        dval = pin_place(page, pkg, chan + 1, a_pad, (x_bi, ypos), fields='abovebelow')
        second = dval['body']
        ctr_x = round((second[0] + second[2]) / 2, 3)
        dval['fields'] = [(ctr_x, round(second[1] + 1.0, 3), None), (ctr_x, round(second[1] + 1.0, 3), None)]
        dval['hide_fields'] = ('Value',)
        bpin = page.pin_end(pkg, a_pad, chan + 1)
        line = STROBE_ROWS[idx]
        height = page.pin_end(J_SOCKET, design.EDGE_PAD[line], 4)
        assert height[1] == ypos, (line, height, ypos)
        end_x = snap(x_jb - GRID)
        if line != 'ZX_5V':
            page.wire(height, (end_x, ypos))
            page.label((snap(height[0] + 1.27), ypos), n_in, 'R')
            pnt1 = bus_tap(page, (end_x, ypos), n_in, x_jb, upper=False)
            net_j2 = page.N(design.KEY[J_FINGERS], n_in)
            pnt2 = page.entry(net_j2, n_in, x_a, upper=False)
            jbus.setdefault((GROUPS[3][4], 4), []).append((pnt1, pnt2))
            if line == 'ZX_RESET_N':
                page.wire((end_x, ypos), (x_v, ypos), (x_pd, ypos), bpin)
                reset_tap = (x_v, ypos)
            else:
                page.wire((end_x, ypos), (x_pd, ypos), bpin)
        else:                                    # +5V: the rail at a stub, 10k in series, 100k to GND
            page.wire(height, (end_x, ypos))
            page.wire((end_x, ypos), (end_x, snap(ypos + GRID)))
            page.rail((end_x, snap(ypos + GRID)), 'ZX_5V', 180)
            hres(page, 'R_5VSH', (x_r, ypos))
            page.wire((end_x, ypos), page.pin_end('R_5VSH', 1))
            page.wire(page.pin_end('R_5VSH', 2), (x_pd, ypos), bpin)
            page.label((snap(page.pin_end('R_5VSH', 2)[0] + 1.27), ypos), 'ZX_5V_SNS', 'R')
            side_r(page, 'R_5VSL', (x_pd, ypos), 'GND', upper=False, line_pin=1, fields='left')
        pol_kicad, pu_ = pd_unit.get(n_in, (None, None))
        if pol_kicad:
            side_res(page, pol_kicad, pu_, (x_pd, ypos), 'GND', show='left' if pol_kicad not in shown else False)
            shown.add(pol_kicad)
        orient = page.pin_end(pkg, y_pad, chan + 1)
        page.wire(orient, (x_e, ypos))
        page.label((snap(orient[0] + 1.27), ypos), n_out, 'R')
        page.hlabel(Pt(x_e, ypos, 1, 0), n_out, 'R', 'output')
        if n_out in PROBE_UNIT:
            side_probe(page, PROBE_UNIT[n_out], (snap(orient[0] + 8 * GRID), ypos))
        if n_out == 'RP_RD_N':
            rd_line = (snap(x_e - 4 * GRID), ypos)     # the data buffer's OE gate taps /RD here
    x_gate = rd_line[0]                              # the 1G08's /RD input down to the /RD strobe's output
    page.wire(rd_from, (x_gate, rd_from[1]), rd_line)
    page.text((snap(x_h + 3 * GRID), snap(row(R_ST) - 3 * GRID)),
              "Strobes, CLK, /INT, /RESET (lower 20 only) and the machine's +5V (10k / 100k: 4.5 V at 5 V) into Schmitt\n"
              "receivers (5 V-tolerant, Ioff): the card is USB-powered, the RP never sees 5 V, a powered machine cannot "
              "back-feed it.", 1.27)
    # the spare channel (U_ST5 channel 2): its input to GND, its output open
    a_pad, y_pad = design.CH2G17[1]
    yvals = row(R_ST + 2 * len(design.STROBES))
    dval = pin_place(page, 'U_ST5', 2, a_pad, (x_bi, yvals), fields='abovebelow')
    dval['hide_fields'] = ('Value',)
    second = dval['body']
    ctr_x = round((second[0] + second[2]) / 2, 3)
    dval['fields'] = [(ctr_x, round(second[1] + 1.0, 3), None), (ctr_x, round(second[1] + 1.0, 3), None)]
    page.wire(page.pin_end('U_ST5', a_pad, 2), (snap(x_bi - 2 * GRID), yvals))
    page.rail((snap(x_bi - 2 * GRID), yvals), 'GND', 270)
    page.nc(page.pin_end('U_ST5', y_pad, 2))
    for kval, (pkg,
               chans) in enumerate(design.STROBE_PKGS):      # each package's supply unit and its decoupling, in a row
        # under the strobes (VCC down to its rail and 100 nF, GND up)
        dval = fit(page, pkg, 5, (snap(x_bo + (2 + 12 * kval) * GRID), row(R_ST + 23)), {5: SOUTH}, unit=3,
                   fields='right')
        vcc = page.pin_end(pkg, 5, 3)
        pwr_pin(page, page.pin_end(pkg, 2, 3), 'GND')
        vcc_cap(page, vcc, 'C_' + pkg[2:])
    bus_buffer_bulk(page, snap(x_bo + 64 * GRID), row(R_ST + 23))
    # ---- /RESET and /NMI drivers (74LVC2G07, open drain, low only) under the strobes: 1Y up to /RESET's row (the
    # Spectrum RESET button on that drop), 2Y down to the /NMI line (upper 14, J1 -> J2 across the sheet)
    y_rs = row(R_RN)
    dval = pin_place(page, 'U_RS', 1, 6, (snap(x_bi + 2 * GRID), y_rs), fields='abovebelow')
    res_box = dval['body']
    dval['fields'] = [(res_box[0], snap(res_box[1] - 1.27), 'left'), (res_box[0], snap(res_box[1] - 3.81), 'left')]
    pin_out1, pin_out2 = page.pin_end('U_RS', 6), page.pin_end('U_RS', 4)
    pin_in1, pin_in2 = page.pin_end('U_RS', 1), page.pin_end('U_RS', 3)
    page.wire(pin_out1, (x_v, pin_out1[1]), reset_tap)
    y_b = snap(pin_out1[1] - 4 * GRID)                     # the button on a tee of the drop, to its left
    x_b = snap(x_v - 4 * GRID)
    page.wire((x_v, y_b), (x_b, y_b))
    fit(page, 'SW_ZXRST', 1, (x_b, snap(y_b + GRID)), {1: NORTH}, fields='left')
    page.wire((x_b, y_b), page.pin_end('SW_ZXRST', 1))
    page.gnd(page.pin_end('SW_ZXRST', 2))
    y_n = row(R_RN + 18)
    j_unit(page, J_SOCKET, 10, 'B14', (x_h, y_n))
    j_unit(page, J_FINGERS, 10, 'B14', (x_t2, y_n))
    page.wire(page.pin_end(J_SOCKET, 'B14', 10), page.pin_end(J_FINGERS, 'B14', 10))
    page.label((snap(x_h + 1.27), y_n), 'ZX_NMI_N', 'R')
    x_next = snap(x_v + GRID)
    page.wire(pin_out2, (x_next, pin_out2[1]), (x_next, y_n))
    for pin_in, net, res_key in ((pin_in1, 'RESET_PULL', 'R_RSTPD'), (pin_in2, 'NMI_PULL', 'R_NMIPD')):
        page.wire(pin_in, (x_e, pin_in[1]))
        page.label((snap(pin_in[0] + 1.27), pin_in[1]), net, 'R')
        page.hlabel(Pt(x_e, pin_in[1], 1, 0), net, 'R', 'input')
        side_r(page, res_key, (snap(pin_in[0] + 8 * GRID), pin_in[1]), 'GND', upper=False, line_pin=1)
    vcc_cap(page, page.pin_end('U_RS', 5), 'C_RS')
    pwr_pin(page, page.pin_end('U_RS', 2), 'GND', GRID)
    page.text((snap(x_bi + 30 * GRID), snap(y_rs + 7 * GRID)),
              '/RESET (lower 20, every model) and /NMI (upper 14): pulled low only, open drain, on the machine\'s own\n'
              'pull-ups; the button shorts /RESET to GND.  Upper 28 (RESET, active high, +2A / +3) is NOT /RESET:\n'
              'it passes straight through, untouched.', 1.27)
    # ---- the straight-through lines and the grounds: J1 -> J2 across the sheet, each line named at J1's pin
    yth = row(R_TH)
    j_unit(page, J_SOCKET, 5, J1_UNITS[5][0], (x_h, yth))
    j_unit(page, J_FINGERS, 5, J2_UNITS[5][0], (x_t2, yth))
    for pad in J1_UNITS[5]:
        first2, second = page.pin_end(J_SOCKET, pad, 5), page.pin_end(J_FINGERS, pad, 5)
        page.wire(first2, second)
        page.label((snap(first2[0] + 1.27), first2[1]), design.EDGE[pad][0], 'R')
    ygn = row(R_TH + len(J1_UNITS[5]) + 3)
    j_unit(page, J_SOCKET, 6, GND_PADS[0], (x_h, ygn))
    j_unit(page, J_FINGERS, 6, GND_PADS[0], (x_t2, ygn))
    for ref in (J_SOCKET, J_FINGERS):                         # the three grounds joined on a short bar, one symbol
        pins = [page.pin_end(ref, pad, 6) for pad in GND_PADS]
        delta_x = 2 * GRID if pins[0].dx > 0 else -2 * GRID
        x_b = snap(pins[0][0] + delta_x)
        for pin in pins:
            page.wire(pin, (x_b, pin[1]))
        ys_ = sorted(pin[1] for pin in pins)
        page.wire((x_b, ys_[0]), (x_b, snap(ys_[-1] + GRID)))
        page.rail((x_b, snap(ys_[-1] + GRID)), 'GND', 0)
    page.text((snap(x_h + 22 * GRID), snap(yth - 6 * GRID)),
              "Straight through, J1 to J2: the machine's own lines, the rails (+9V, -5V, +12V, 12VAC) included, and the\n"
              "lines the card never touches (/HALT, /BUSRQ, /WAIT, /RFSH, /BUSACK, IORQGE, the +3's disk and motor pins,\n"
              "VIDEO / Y / V / U on a 48K: lower 15-18).  The card draws nothing from them.", 1.27)
    # ---- a driver block: the line J1 -> J2, a 74LVC1G126 under it holding it HIGH while its enable is high
    x_m = snap(x_h + 45 * GRID)

    def line_block(rows, unit1, unit2, pad, net):
        ypos = row(rows + 2)
        j_unit(page, J_SOCKET, unit1, pad, (x_h, ypos))
        j_unit(page, J_FINGERS, unit2, pad, (x_t2, ypos))
        first, second = page.pin_end(J_SOCKET, pad, unit1), page.pin_end(J_FINGERS, pad, unit2)
        page.wire(first, second)
        page.label((snap(first[0] + 1.27), ypos), net, 'R')
        return ypos

    enable_seen = {}
    for blk, key, unit, pad, net, pin_en, note in (
            ('romcs', 'U_ROMCS', 7, 'A25', 'ZX_ROMCS_N', 'ROMCS_EN',
             '/ROMCS (lower 25): the ULA drives it low through R33 = 680R on a 48K, 128K, +2; the card holds it HIGH'),
            ('rom1', 'U_ROM1', 8, 'B4', 'ZX_ROM1OE_N', 'ROMCS_EN',
             '/ROM1 OE (upper 4, +2A / +3): held HIGH with /ROMCS (NC on the 48K, 128K)'),
            ('rom2', 'U_ROM2', 9, 'A15', 'ZX_ROM2OE_N', 'ROM2OE_EN',
             '/ROM2 OE (lower 15, +2A / +3 only: VIDEO on a 48K, never driven unless the firmware has identified a +2A / +3)')):
        rows = BLOCK_ROWS[blk]
        ypos = line_block(rows, unit, unit, pad, net)
        dval = fit(page, key, 4, (x_m, row(rows + 7)), {4: NORTH, 2: SOUTH, 1: EAST}, fields='left')
        page.wire((x_m, ypos), page.pin_end(key, 4))
        pwr_pin(page, page.pin_end(key, 2), design.RP_RAIL, 2 * GRID)
        pwr_pin(page, page.pin_end(key, 3), 'GND')
        vcc_cap(page, page.pin_end(key, 5), 'C_' + key[2:])
        pin_oe = page.pin_end(key, 1)
        if pin_en in enable_seen:                    # a second driver on the same enable: up to the first's line
            x_jog = snap(pin_oe[0] + 30 * GRID)
            page.wire(pin_oe, (x_jog, pin_oe[1]), (x_jog, enable_seen[pin_en][1]))
            continue
        page.wire(pin_oe, (x_e, pin_oe[1]))
        page.label((snap(pin_oe[0] + 1.27), pin_oe[1]), pin_en, 'R')
        if pin_en not in enable_seen:
            page.hlabel(Pt(x_e, pin_oe[1], 1, 0), pin_en, 'R', 'input')
            enable_seen[pin_en] = pin_oe
            if pin_en in PROBE_UNIT:
                side_probe(page, PROBE_UNIT[pin_en], (snap(pin_oe[0] + 6 * GRID), pin_oe[1]))
            if pin_en == 'ROMCS_EN':
                x_pull = snap(pin_oe[0] + 14 * GRID)
                page.wire((x_pull, pin_oe[1]), (x_pull, snap(pin_oe[1] + GRID)))
                route2 = fit(page, 'R_ROMCSEN', 1, (x_pull, snap(pin_oe[1] + GRID)), {1: WEST})
                page.rail(page.pin_end('R_ROMCSEN', 2), 'GND', 90)
                route2['fields'] = [(snap(x_pull + 17.78), snap(pin_oe[1] + GRID), 'left'), (snap(x_pull + 22.84), snap(pin_oe[1] + GRID), 'left')]
            else:
                x_pull = snap(pin_oe[0] + 14 * GRID)
                page.wire((x_pull, pin_oe[1]), (x_pull, snap(pin_oe[1] + GRID)))
                route2 = fit(page, 'R_ROM2EN', 1, (x_pull, snap(pin_oe[1] + GRID)), {1: WEST})
                page.rail(page.pin_end('R_ROM2EN', 2), 'GND', 90)
                route2['fields'] = [(snap(x_pull + 17.78), snap(pin_oe[1] + GRID), 'left'), (snap(x_pull + 22.84), snap(pin_oe[1] + GRID), 'left')]
        page.text((snap(x_h + 3 * GRID), snap(row(rows) + 0.5 * GRID)), note, 1.27)
    # ---- the J1-J2 buses, wrapped under J1's unit: J1's side, under, J2's side ----------------------------------
    for (bname, unit_no), pairs in jbus.items():
        last = max(max(pnt[1] for pnt in pair if pnt) for pair in pairs)
        top = min(min(pnt[1] for pnt in pair if pnt) for pair in pairs)
        y_wire = snap(last + 3 * GRID) if unit_no != 4 else row(R_ST + 21)     # unit 4: under its +5V row too
        page.bus((x_jb, top), (x_jb, y_wire), (x_a, y_wire), (x_a, top))
        page.label((snap(x_a + GRID), y_wire), bname, 'R')
    # ---- the RP buses out to the right ---------------------------------------------------------------------
    for bname, pts in rp_pts.items():
        top = min(pnt[1] for pnt in pts)
        bot = max(pnt[1] for pnt in pts)
        page.bus((x_rb, bot), (x_rb, top), (x_e, top))
        page.hlabel(Pt(x_e, top, 1, 0), bname, 'R', 'output' if bname.startswith('RP_A') else 'bidirectional')
    # ---- A15's tap for the through-port gate, above the first group: J1's A15 line up past the series column, left
    # into the gate's lower input; DENY into its upper input from the right edge; the gate's output into J2's B1
    a15 = page.pin_end(J_SOCKET, design.EDGE_PAD['ZX_A15'], 1)
    x_t = snap(x_r + 2 * GRID)
    g_row = row(-9)
    pin_xout = snap(x_j2 + 3 * GRID)
    ins, gout = gate(page, 'U_A15', 1, (pin_xout, g_row), mirror='y', fields='above')
    doe_gate = page.placed[(design.KEY['U_A15'], 1)]
    body = doe_gate['body']
    doe_gate['fields'] = [(snap(body[0]), snap(body[1] - 1.27), 'left'), (snap(body[0]), snap(body[3] + 2.54), 'left')]
    pu_unit, pins2 = page.pin_end('U_A15', 1), page.pin_end('U_A15', 2)           # upper: A15_DENY, lower: ZX_A15
    assert pu_unit[1] < pins2[1], (pu_unit, pins2)
    page.wire((x_t, a15[1]), (x_t, pins2[1]), pins2)
    j_unit(page, J_FINGERS, 11, 'B1', (x_j2, g_row))
    page.wire(gout, page.pin_end(J_FINGERS, 'B1', 11))
    page.label((snap(page.pin_end(J_FINGERS, 'B1', 11)[0] + 1.27), g_row), 'ZX_A15_TP', 'R')
    page.wire(pu_unit, (x_e, pu_unit[1]))
    page.label((snap(pu_unit[0] + 1.27), pu_unit[1]), 'A15_DENY', 'R')
    page.hlabel(Pt(x_e, pu_unit[1], 1, 0), 'A15_DENY', 'R', 'input')
    side_r(page, 'R_DENY', (snap(pu_unit[0] + 40 * GRID), pu_unit[1]), 'GND', upper=True,
           line_pin=1)    # 4.7k: low through reset
    side_probe(page, PROBE_UNIT['A15_DENY'], (snap(pu_unit[0] + 56 * GRID), pu_unit[1]))
    page.text((snap(pin_xout + 28 * GRID), snap(g_row - 7 * GRID)), "Through-port A15 = A15 OR A15_DENY (74AHCT1G32 on the Spectrum's +5V,\n"
              "so the through-port works with the card unpowered): a ROM device behind the card stays off while the\n"
              "card's window is in.  The card's own A15 input is the edge's.", 1.27)
    pwr_pin(page, page.pin_end('U_A15', 3), 'GND')
    via_pos = page.pin_end('U_A15', 5)                                 # VCC = ZX_5V, by name, its 100 nF on a tee
    orient = (via_pos.dx, via_pos.dy)
    via_end = (snap(via_pos[0] + orient[0] * 4 * GRID), snap(via_pos[1] + orient[1] * 4 * GRID))
    page.wire(via_pos, via_end)
    page.rail(via_end, 'ZX_5V', {(0, -1): 0, (-1, 0): 90, (0, 1): 180, (1, 0): 270}[orient])
    tee_pt = (snap(via_pos[0] + orient[0] * 2 * GRID), snap(via_pos[1] + orient[1] * 2 * GRID))
    start = (snap(tee_pt[0] + 3 * GRID), tee_pt[1]) if orient[0] == 0 else tee_pt
    if start != tee_pt:
        page.wire(tee_pt, start)
    tee_cap(page, 'C_A15', start) if orient[0] == 0 and orient[1] > 0 else None
    if not (orient[0] == 0 and orient[1] > 0):
        fit(page, 'C_A15', 1, (start[0], snap(start[1] - GRID)), {1: SOUTH}, fields='right')
        page.wire(start, page.pin_end('C_A15', 1))
        pwr_pin(page, page.pin_end('C_A15', 2), 'GND')
    # ---- J1's spare positions (sawn off) and its key position: no connect
    ysp = row(BLOCK_ROWS['rom2'] + 30)
    dval = pin_place(page, J_SOCKET, J1_NC_UNIT, design.J1_SPARE_PADS[0], (x_h, ysp), fields='abovebelow')
    dval['hide_fields'] = ('Value',)
    for pad in design.J1_SPARE_PADS + design.J1_KEY_PADS:
        page.nc(page.pin_end(J_SOCKET, pad, J1_NC_UNIT))
    # ---- J2's +5V (lower 3): the ZX_5V rail, flagged (the machine drives it)
    y_5v = row(BLOCK_ROWS['rom2'] + 30)
    j_unit(page, J_FINGERS, 12, 'A3', (x_t2, y_5v))
    pin_a3 = page.pin_end(J_FINGERS, 'A3', 12)
    pin_e5 = (snap(pin_a3[0] - 3 * GRID), pin_a3[1])
    page.wire(pin_a3, pin_e5)
    page.rail(pin_e5, 'ZX_5V', 90)
    page.wire((snap(pin_a3[0] - GRID), pin_a3[1]), (snap(pin_a3[0] - GRID), snap(pin_a3[1] - 2 * GRID)))
    page.flag((snap(pin_a3[0] - GRID), snap(pin_a3[1] - 2 * GRID)), 'ZX_5V')
    page.text((snap(x_h + 3 * GRID), snap(ysp - 2 * GRID)),
              "J1's spare positions 0 and 29 (sawn off with the end walls) and position 5 (the key): not connected.", 1.27)
    return page


# =========================================================================
@sheet('rp-core')
def rp_core(page):
    """The RP2354B: its GPIO units on the left (rp_gpio), taking the buses and lines from zx-bus; its core
    unit and the circuit around it (FujiNet-StudioII Rev0's drawing) on the right: every supply pin
    with its 100 nF beside it; along the top the QSPI_SS strap and BOOTSEL, the USB pair and the
    core-regulator corner (VREG_LX -> 3.3 uH -> DVDD, VREG_AVDD through 33R); along the bottom the
    crystal, SWD and RUN with its pull-up, the S3's RUN control and the RESET steering pair.  The USB
    pair, the S3's BOOTSEL / RUN controls and S3_EN leave on the right, to the fujinet sheet."""
    page.wired = True
    page.crossing_budget = 0                         # planar
    UNIT = 'U_RP'
    page.place(UNIT, 210.82, 160.02, unit=design.RP_CORE_UNIT, fields='abovebelow')
    pin = lambda num: page.pin_end(UNIT, num, design.RP_CORE_UNIT)
    RP_RAIL, DVDD_NET = design.RP_IO_RAIL, 'DVDD'
    ncs(page, UNIT, design.RP_CORE_UNIT)                         # the QSPI flash pins: no flash fitted
    # ---- the decoupling ring: every supply pin to its rail, its cap beside it ------------------
    for num, cap in ((76, 'C_IOV76'), (69, 'C_QSPI'), (68, 'C_OTP'), (64, 'C_VREGIN')):
        supply_pin(page, pin(num), RP_RAIL, cap)
    for num, cap in ((41, 'C_IOV41'), (50, 'C_IOV50'), (59, 'C_ADC'), (60, 'C_IOV60'), (24, 'C_IOV24'),
                     (29, 'C_IOV29'), (5, 'C_IOV5'), (15, 'C_IOV15')):
        supply_pin(page, pin(num), RP_RAIL, cap)
    for num, cap in ((51, 'C_DV51'), (32, 'C_DV32'), (10, 'C_DV10')):
        supply_pin(page, pin(num), DVDD_NET, cap)
    supply_pin(page, pin(65), DVDD_NET)                          # VREG_FB senses DVDD
    for num in (62, 81):
        supply_pin(page, pin(num), 'GND')
    i76 = pin(76)                                        # the IO rail's bulk, on IOVDD 76's run
    tee_pt = (i76[0], snap(i76[1] - 20.32))
    fit(page, 'C_IOBULK', 1, (snap(tee_pt[0] - 5.08), tee_pt[1]), {1: NORTH}, fields='left')
    page.wire(tee_pt, page.pin_end('C_IOBULK', 1))
    page.gnd(page.pin_end('C_IOBULK', 2))
    # ---- the core regulator: VREG_LX -> 3.3 uH -> DVDD; VREG_AVDD through 33R from the IO rail ---
    local_x = pin(63)
    fit(page, 'L_RP', 2, (local_x[0], snap(local_x[1] - 10.16)), {2: SOUTH}, fields='right')
    page.wire(local_x, page.pin_end('L_RP', 2))
    page.label((local_x[0], snap(local_x[1] - 1.27)), 'RP_LX', 'U')
    page.sup(page.pin_end('L_RP', 1), DVDD_NET)
    pin_avdd = pin(61)
    tee = (pin_avdd[0], snap(pin_avdd[1] - 12.7))
    fit(page, 'R_AVDD', 2, tee, {2: SOUTH}, fields='right')
    page.wire(pin_avdd, tee)
    page.label((pin_avdd[0], snap(pin_avdd[1] - 1.27)), 'VREG_AVDD', 'U')
    page.sup(page.pin_end('R_AVDD', 1), RP_RAIL)
    start = (snap(tee[0] + 12.7), tee[1])
    page.wire(tee, start)
    fit(page, 'C_AVDD', 1, start, {1: NORTH}, fields='right')
    page.gnd(page.pin_end('C_AVDD', 2))
    page.flag(start, 'VREG_AVDD')
    # DVDD's bulk, its bring-up pad and its PWR_FLAG (the regulator drives it through the inductor)
    x_drop, y_drop = snap(start[0] + 15.24), snap(tee[1] - 5.08)
    page.rail((x_drop, y_drop), DVDD_NET, 0)
    elem = page.wire((x_drop, y_drop), (snap(x_drop + 12.7), y_drop))
    fit(page, 'C_DVBULK', 1, (x_drop, y_drop), {1: NORTH}, fields='right')
    page.gnd(page.pin_end('C_DVBULK', 2))
    fit(page, 'TP_DVDD', 1, elem, {1: NORTH}, fields='right')
    page.flag(elem, DVDD_NET)
    # ---- above the RP: BOOTSEL on QSPI_SS, then the USB pair out to the power sheet ---------------
    x_right = snap(pin(60)[0] + 63.5)                         # the page's right-hand port column
    y_bs, y_ss, y_usb = 68.58, 73.66, 83.82
    for num, rkey, net, inner, ypos in ((67, 'R_USBP', 'USB_DP', 'RP_USB_DP', y_usb),
                                        (66, 'R_USBM', 'USB_DM', 'RP_USB_DM', snap(y_usb + 2.54))):
        pnt = pin(num)
        fit(page, rkey, 2, (pnt[0], snap(pnt[1] - 15.24)), {2: SOUTH}, fields='left' if num == 67 else 'right')
        page.wire(pnt, page.pin_end(rkey, 2))
        page.label((pnt[0], snap(pnt[1] - 1.27)), inner, 'U')
        second = page.pin_end(rkey, 1)
        page.wire(second, (second[0], ypos), (x_right, ypos))
        page.hlabel(Pt(x_right, ypos, 1, 0), net, 'R', 'bidirectional')
    # QSPI_SS: up to the BOOTSEL row, the pull-up on a tee to the left
    pin_ss = pin(75)
    page.label((pin_ss[0], snap(pin_ss[1] - 1.27)), 'QSPI_SS', 'U')
    page.wire(pin_ss, (pin_ss[0], snap(y_ss + 5.08)), (pin_ss[0], y_ss), (pin_ss[0], y_bs))
    xvals = snap(pin_ss[0] - 5.08)
    page.wire((pin_ss[0], y_ss), (xvals, y_ss))
    fit(page, 'R_SS', 2, (xvals, snap(y_ss - 2.54)), {2: SOUTH}, fields='left')
    page.wire((xvals, y_ss), page.pin_end('R_SS', 2))
    page.sup(page.pin_end('R_SS', 1), RP_RAIL)
    y_ct = snap(y_ss + 5.08)                           # the S3's BOOTSEL control: a tee, out right
    xcen = snap(pin_ss[0] + 7.62)
    page.wire((pin_ss[0], y_ct), (xcen, y_ct))
    fit(page, 'R_BSELCTL', 2, (snap(xcen + 2.54), y_ct), {2: WEST}, fields='below')
    page.wire((xcen, y_ct), page.pin_end('R_BSELCTL', 2))
    page.wire(page.pin_end('R_BSELCTL', 1), (x_right, y_ct))
    page.hlabel(Pt(x_right, y_ct, 1, 0), 'BOOTSEL_CTL', 'R', 'input')
    fit(page, 'R_BSEL', 1, (snap(pin_ss[0] + 7.62), y_bs), {1: WEST}, fields='above')
    page.wire((pin_ss[0], y_bs), page.pin_end('R_BSEL', 1))
    fit(page, 'SW_BOOTSEL', 1, (snap(page.pin_end('R_BSEL', 2)[0] + 22.86), y_bs), {1: WEST}, fields='above')
    ground(page, page.pin_end('SW_BOOTSEL', 2))
    page.wire(page.pin_end('R_BSEL', 2), page.pin_end('SW_BOOTSEL', 1))
    page.label((snap(page.pin_end('R_BSEL', 2)[0] + 2.54), y_bs), 'BOOTSEL_BTN', 'R')
    # ---- the crystal: XIN straight into it, XOUT through 1k, both 15 pF to GND -------------------
    pin_xin, pin_xout = pin(30), pin(31)
    fit(page, 'R_XOUT', 1, (pin_xout[0], snap(pin_xout[1] + 7.62)), {1: NORTH}, fields='right')
    page.wire(pin_xout, page.pin_end('R_XOUT', 1))
    page.label((pin_xout[0], snap(pin_xout[1] + 6.35)), 'XOUT', 'U')
    y_c = snap(page.pin_end('R_XOUT', 2)[1] + 10.16)
    fit(page, 'Y_RP', 1, (snap(pin_xin[0] + 2.54), y_c), {1: WEST, 3: EAST}, fields='above')
    page.gnd(page.pin_end('Y_RP', 2))
    for col, ykey, cap in ((pin_xin, 1, 'C_XIN'), (page.pin_end('R_XOUT', 2), 3, 'C_XOUT')):
        fit(page, cap, 1, (col[0], snap(y_c + 5.08)), {1: NORTH}, fields='left' if cap == 'C_XIN' else 'right')
        page.wire(col, page.pin_end(cap, 1))
        page.wire((col[0], y_c), page.pin_end('Y_RP', ykey))
        page.gnd(page.pin_end(cap, 2))
    page.label((pin_xin[0], snap(pin_xin[1] + 6.35)), 'XIN', 'U')
    page.label((pin_xout[0], snap(y_c - 1.27)), 'XOUT_Y', 'U')
    # ---- SWD: down and left under the crystal to the bring-up pads -------------------------------
    y_end2 = snap(y_c + 22.86)
    rows = {'SWCLK': y_end2, 'SWDIO': snap(y_end2 + 5.08)}
    x_tp = snap(pin(24)[0] - 5.08)
    for num, testpad in (('SWCLK', 'TP_SWCLK'), ('SWDIO', 'TP_SWDIO')):
        pnt = page.N(design.KEY[UNIT], num)
        fit(page, testpad, 1, (x_tp, rows[num]), {1: EAST}, fields='left')
        page.wire(pnt, (pnt[0], rows[num]), page.pin_end(testpad, 1))
        page.label((pnt[0], snap(pnt[1] + 6.35)), num, 'U')
    y_gate = snap(rows['SWDIO'] + 5.08)
    fit(page, 'TP_GND', 1, (x_tp, y_gate), {1: EAST}, fields='left')
    ground(page, page.pin_end('TP_GND', 1))
    # ---- RUN: down to its pad; the pull-up, the S3's RUN control and the RESET steering pair -------
    run = pin(35)
    page.label((run[0], snap(run[1] + 6.35)), 'RUN', 'U')
    y_r = snap(pin(62)[1] + 33.02)
    y_end = snap(y_end2 + 17.78)
    page.wire(run, (run[0], y_r), (run[0], y_end))
    fit(page, 'TP_RUN', 1, (run[0], y_end), {1: NORTH}, fields='right')
    x_pu = snap(pin(81)[0] + 10.16)
    x_rc, x_d = snap(x_pu + 10.16), snap(x_pu + 25.4)
    fit(page, 'D_RST', 1, (x_d, y_r), {1: WEST, 2: EAST, 3: SOUTH}, fields='above')
    rail_line(page, (run[0], y_r), [x_pu, x_rc, x_d])
    fit(page, 'R_RUN', 2, (x_pu, snap(y_r - 2.54)), {2: SOUTH}, fields='left')
    page.wire((x_pu, y_r), page.pin_end('R_RUN', 2))
    page.sup(page.pin_end('R_RUN', 1), RP_RAIL)
    fit(page, 'R_RUNCTL', 2, (x_rc, snap(y_r - 2.54)), {2: SOUTH}, fields='right')
    page.wire((x_rc, y_r), page.pin_end('R_RUNCTL', 2))
    root_c = page.pin_end('R_RUNCTL', 1)
    y_rc = snap(root_c[1] - 5.08)
    page.wire(root_c, (root_c[0], y_rc), (x_right, y_rc))
    page.hlabel(Pt(x_right, y_rc, 1, 0), 'RUN_CTL', 'R', 'input')
    pin_en = page.pin_end('D_RST', 2)
    page.wire(pin_en, (x_right, pin_en[1]))
    page.hlabel(Pt(x_right, pin_en[1], 1, 0), 'S3_EN', 'R', 'bidirectional')
    kval = page.pin_end('D_RST', 3)
    fit(page, 'SW_RESET', 1, (kval[0], snap(kval[1] + 7.62)), {1: NORTH}, fields='right')
    page.wire(kval, page.pin_end('SW_RESET', 1))
    page.label((kval[0], snap(kval[1] + 1.27)), 'RST_BTN', 'D')
    page.gnd(page.pin_end('SW_RESET', 2))
    page.text((snap(pin(5)[0] - 40.64), 25.4),
              'Supplies (RP2350 datasheet 6.3.7): IOVDD, QSPI_IOVDD, USB_OTP_VDD, ADC_AVDD and VREG_VIN on +3V3_RP, the\n'
              'AP2112K LDO that rises with +5V; the core regulator switches VREG_LX through 3.3 uH onto DVDD (VREG_FB senses\n'
              'it), its analog supply VREG_AVDD through 33R / 4.7 uF.  One 100 nF at every supply pin, drawn at the pin it serves.\n'
              "RESET resets the RP2354B and the ESP32-S3 together (%s steers RST_BTN onto RUN and S3_EN): the way back to\n"
              "the FujiNet's CONFIG.  Hold BOOTSEL while pressing RESET for the RP's USB boot ROM; the S3 does both itself: IO4\n"
              '(RUN_CTL) low resets the RP, IO5 (BOOTSEL_CTL) low through that reset selects BOOTSEL.  USB: 27R at the RP, the S3\n'
              'is the host.  SWD and RUN on bring-up pads.  QSPI_SD0-3 / SCLK unused: the 2 MB flash is in the package.'
              % design.KEY['D_RST'])
    page.translate(116.84, 0)
    rp_gpio(page)
    return page


def rp_gpio(page):
    """The RP's GPIO units left of its core, in the order of the bus groups: the buses and lines from zx-bus land on
    their left sides; unit 5 takes the ports sheet's lines on the left, the LED, the debug-UART pads and the spares on
    the right."""
    UNIT = 'U_RP'
    x_g = 119.38                                 # the GPIO units' left pin ends
    x_b = snap(x_g - 6 * GRID)                      # the buses
    x_l = snap(x_g - 14 * GRID)                     # where everything arrives from zx-bus
    ypos = 40.64
    for unit in (1, 2, 3, 4):
        first = next(gitem for gitem in RP_LEFT[unit] if gitem is not None)
        dval = pin_place(page, UNIT, unit, design.RP_GPIO_PIN[first], (x_g, ypos), fields='abovebelow')
        second = dval['body']
        dval['fields'] = [(second[0], snap(second[1] - 1.27), 'left'), (second[0], snap(second[3] + 2.54), 'left')]
        if unit > 1:
            dval['hide_fields'] = ('Value',)
        ypos = snap(ypos + (len(RP_LEFT[unit]) + 5) * GRID)
    gpins = lambda units: [(page.pin_end(UNIT, design.RP_GPIO_PIN[gitem], unit), design.RP_GPIO_NET[gitem])
                           for unit in units for gitem in RP_LEFT[unit] if gitem is not None]
    for units, name, shape in (((1,), 'RP_A[0..15]', 'input'), ((2,), 'RP_D[0..7]', 'bidirectional')):
        members = [(pnt, num) for pnt, num in gpins(units) if num.startswith(name.split('[')[0])]
        top, bot = page.bus_group(members, x_b, upper=True)
        page.bus(top, (x_l, top[1]))
        page.hlabel(Pt(x_l, top[1], -1, 0), name, 'L', shape)
    outs = ('DRIVE', 'ROMCS_EN', 'A15_DENY', 'ROM2OE_EN', 'RESET_PULL', 'NMI_PULL')
    for pnt, num in gpins((2, 3, 4)):
        if num.startswith('RP_D'):
            continue
        page.wire(pnt, (x_l, pnt[1]))
        page.label((snap(pnt[0] - 1.27), pnt[1]), num, 'L')
        page.hlabel(Pt(x_l, pnt[1], -1, 0), num, 'L', 'output' if num in outs else 'input')
    ports_rp(page, x_g, x_l, snap(ypos + 2 * GRID))


def ports_rp(page, x_5v, x_l, y_5v):
    """RP unit 5: EAR and the 74LVC165's three lines out to the ports sheet, the LED, the debug-UART pads, the spares."""
    UNIT = 'U_RP'
    pin_place(page, UNIT, 5, design.RP_GPIO_PIN[38], (x_5v, y_5v), fields='abovebelow')
    dval = page.placed[(design.KEY[UNIT], 5)]
    unit_box = dval['body']
    dval['fields'] = [(unit_box[0], snap(unit_box[1] - 1.27), 'left'), (unit_box[0], snap(unit_box[3] + 2.54), 'left')]
    dval['hide_fields'] = ('Value',)
    for gitem, net, kind in ((38, 'EAR_OUT', 'output'), (39, 'SR_LOAD', 'output'), (40, 'SR_CLK', 'output'),
                             (41, 'SR_DATA', 'input')):
        pnt = page.pin_end(UNIT, design.RP_GPIO_PIN[gitem], 5)
        page.wire(pnt, (x_l, pnt[1]))
        page.label((snap(pnt[0] - 1.27), pnt[1]), net, 'L')
        page.hlabel(Pt(x_l, pnt[1], -1, 0), net, 'L', kind)
    gpio_pin = lambda gitem: page.pin_end(UNIT, design.RP_GPIO_PIN[gitem], 5)
    for gitem, testpad, net in ((44, 'TP_DBGTX', 'DBG_TX'), (45, 'TP_DBGRX', 'DBG_RX')):
        pnt = gpio_pin(gitem)
        fit(page, testpad, 1, (snap(pnt[0] + 15.24), pnt[1]), {1: WEST}, fields='right')
        page.wire(pnt, page.pin_end(testpad, 1))
        page.label((snap(pnt[0] + 1.27), pnt[1]), net, 'R')
    pnt = gpio_pin(47)                                     # GP47 -> 680R -> red LED -> GND
    hres(page, 'R_LED', (snap(pnt[0] + 12.7), pnt[1]))
    page.wire(pnt, page.pin_end('R_LED', 1))
    page.label((snap(pnt[0] + 1.27), pnt[1]), 'RP_LED', 'R')
    fit(page, 'D_LED', 2, (snap(page.pin_end('R_LED', 2)[0] + 10.16), pnt[1]), {2: WEST}, fields='above')
    page.wire(page.pin_end('R_LED', 2), page.pin_end('D_LED', 2))
    page.label((snap(page.pin_end('R_LED', 2)[0] + 1.27), pnt[1]), 'RP_LED_A', 'R')
    ground(page, page.pin_end('D_LED', 1))
    ncs(page, UNIT, 5)


# =========================================================================
@sheet('ports')
def ports(page):
    """The card's own ports, left to right: EAR out (GP38 through a 1k / 1k divider and 1 uF to the jack's tip), the
    Kempston DE9 (Atari pinout) through 1k series into the 74LVC165's inputs, joined by the NMI button and the three
    DIP switches into the same shift register, which GP39-41 poll (load, clock, data).  The DE9's pin 7 takes the
    card's +5V through a 200 mA PTC."""
    page.wired = True
    page.crossing_budget = 2
    x_start, y_start = 40.64, 40.64
    # ---- EAR: out of rp-core's GPIO 38, divider, DC block, jack (the top band)
    fit(page, 'R_EARS', 1, (snap(x_start + 20.32), y_start), {1: WEST}, fields='above')
    parts = page.pin_end('R_EARS', 1)
    page.wire((x_start, y_start), parts)
    page.hlabel(Pt(x_start, y_start, -1, 0), 'EAR_OUT', 'L', 'input')
    page.label((snap(x_start + 1.27), y_start), 'EAR_OUT', 'R')
    mid = page.pin_end('R_EARS', 2)
    x_mid = snap(mid[0] + 5.08)
    page.wire(mid, (x_mid, y_start))
    page.label((snap(mid[0] + 1.27), y_start), 'EAR_MID', 'R')
    fit(page, 'R_EARG', 1, (x_mid, snap(y_start + 5.08)), {1: NORTH}, fields='right')
    page.wire((x_mid, y_start), page.pin_end('R_EARG', 1))
    page.gnd(page.pin_end('R_EARG', 2))
    fit(page, 'C_EAR', 1, (snap(x_mid + 10.16), y_start), {1: WEST}, fields='above')
    page.wire((x_mid, y_start), page.pin_end('C_EAR', 1))
    tip_c = page.pin_end('C_EAR', 2)
    pin_place(page, 'J_EAR', 1, 3, (snap(tip_c[0] + 20.32), y_start), fields='abovebelow')
    jack_tip = page.pin_end('J_EAR', 3)
    page.wire(tip_c, jack_tip)
    page.label((snap(tip_c[0] + 1.27), y_start), 'EAR_TIP', 'R')
    jack_sleeve = page.pin_end('J_EAR', 1)
    page.wire(jack_sleeve, (snap(jack_sleeve[0] - 2 * GRID), jack_sleeve[1]))
    page.rail((snap(jack_sleeve[0] - 2 * GRID), jack_sleeve[1]), 'GND', 270)
    for num in (2, 4, 5):
        page.nc(page.pin_end('J_EAR', num))
    page.text((snap(x_start + 120.0), snap(y_start - 2 * GRID)), 'EAR out: GP38 (PIO) -> 1k / 1k -> 1 uF -> the 3.5 mm jack, about 1.5 V p-p\n'
              'into the Spectrum\'s EAR socket (2k-10k load: 1.3-1.6 V p-p); a mono lead to\n'
              'the EAR socket plays tapes in real time.  Sleeve pad 1, tip pad 3.', 1.27)
    # ---- the 74LVC165: nine inputs 5.08 mm apart (SER = Kempston-off DIP, A = card-off DIP, B = +3 DIP, C = NMI button,
    # D-H = fire, up, down, left, right), pulled up 10k to +3V3_RP (low = pressed / closed), polled by GP39-41
    xvals, yvals = 330.2, 137.16
    dval = pin_place(page, 'U_SR', 1, 10, (xvals, yvals), fields='abovebelow')
    second = dval['body']
    dval['fields'] = [(snap(second[2] + 1.27), snap(second[3] - 3.81), 'left'),
                      (snap(second[2] + 1.27), snap(second[3] - 1.27), 'left')]
    order = [(10, 'SR_DIP_KEMP'), (11, 'SR_DIP_OFF'), (12, 'SR_DIP_PLUS3'), (13, 'SR_NMI'), (14, 'SR_FIRE'),
             (3, 'SR_UP'), (4, 'SR_DOWN'), (5, 'SR_LEFT'), (6, 'SR_RIGHT')]
    pu_unit = {}
    for key in ('RN_SR1', 'RN_SR2'):
        for unit in range(1, 5):
            pu_unit[design.BY_KEY[key].pins[str(unit)]] = (key, unit)
    x_pd = snap(xvals - 22 * GRID)                     # the pull-up tees
    x_j = snap(x_pd - 18 * GRID)                    # the 1k series resistors (joystick), pin 1
    x_src = snap(x_j - 16 * GRID)                   # the sources' pin ends (the NMI button's)
    rows = {}
    for idx, (pad, net) in enumerate(order):
        ypos = snap(yvals + 2 * idx * GRID)
        pin = page.pin_end('U_SR', pad)
        assert pin[1] == ypos, (pad, pin, ypos)
        rows[net] = (ypos, pin)
        if net == 'SR_DIP_KEMP':
            side_r(page, 'R_KEMPPU', (x_pd, ypos), design.RP_RAIL, upper=True)
        else:
            key, unit = pu_unit[net]
            side_res(page, key, unit, (x_pd, ypos), design.RP_RAIL, upper=True, show='left' if unit == 1 else False)
    # the DIP switch (three rows, further left) and the NMI button (under it, clear of its body) feed straight in
    x_dip = snap(x_src - 12 * GRID)
    reach = fit(page, 'SW_DIP', 3, (x_dip, rows['SR_DIP_KEMP'][0]), {3: EAST, 2: EAST, 1: EAST}, fields='above')
    for pad, net in ((3, 'SR_DIP_KEMP'), (2, 'SR_DIP_OFF'), (1, 'SR_DIP_PLUS3')):
        pnt = page.pin_end('SW_DIP', pad)
        assert pnt[1] == rows[net][0], (pad, pnt, rows[net])
        page.wire(pnt, rows[net][1])
        page.label((snap(pnt[0] + 1.27), pnt[1]), net, 'R')
    for pad in (4, 5, 6):
        page.rail(page.pin_end('SW_DIP', pad), 'GND', 270)
    ypos = rows['SR_NMI'][0]
    nmi_sw = fit(page, 'SW_NMI', 1, (x_src, ypos), {1: EAST}, fields='above')
    pnt2 = page.pin_end('SW_NMI', 2)
    nmi_sw['fields'] = [(snap(pnt2[0] - 7.62), snap(ypos - 1.27), 'right'),
                        (snap(pnt2[0] - 7.62), snap(ypos + 1.27), 'right')]
    page.wire(page.pin_end('SW_NMI', 1), rows['SR_NMI'][1])
    page.label((snap(x_src + 1.27), ypos), 'SR_NMI', 'R')
    page.rail(page.pin_end('SW_NMI', 2), 'GND', 270)
    # the Kempston DE9 (pins in the order the inputs take them), each line through its 1k to the input
    x_drop = snap(x_j - 30 * GRID)
    y_f = rows['SR_FIRE'][0]
    dval = pin_place(page, 'J_JOY', 1, 6, (x_drop, y_f), fields='abovebelow')
    data_box = dval['body']
    dval['fields'] = [(snap(data_box[0] - 1.27), snap(data_box[1] + 1.27), 'right'),
                      (snap(data_box[0] - 1.27), snap(data_box[1] + 3.81), 'right')]
    for pad, joy, net in ((6, 'JOY_FIRE', 'SR_FIRE'), (1, 'JOY_UP', 'SR_UP'), (2, 'JOY_DOWN', 'SR_DOWN'),
                          (3, 'JOY_LEFT', 'SR_LEFT'), (4, 'JOY_RIGHT', 'SR_RIGHT')):
        pnt = page.pin_end('J_JOY', pad)
        ypos = rows[net][0]
        assert pnt[1] == ypos, (pad, pnt, ypos)
        res_key = 'R_J' + joy[4]
        hres(page, res_key, (x_j, ypos))
        page.wire(pnt, page.pin_end(res_key, 1))
        page.label((snap(pnt[0] + 1.27), ypos), joy, 'R')
        page.wire(page.pin_end(res_key, 2), (x_pd, ypos), rows[net][1])
        page.label((snap(page.pin_end(res_key, 2)[0] + 1.27), ypos), net, 'R')
    for pad in (5, 9):
        page.nc(page.pin_end('J_JOY', pad))
    pin7 = page.pin_end('J_JOY', 7)
    fit(page, 'F_JOY', 2, (snap(pin7[0] + 20.32), pin7[1]), {2: WEST}, fields='above')
    page.wire(pin7, page.pin_end('F_JOY', 2))
    page.label((snap(pin7[0] + 1.27), pin7[1]), 'JOY_5V', 'R')
    pwr_pin(page, page.pin_end('F_JOY', 1), '+5V')
    pin8 = page.pin_end('J_JOY', 8)
    page.wire(pin8, (snap(pin8[0] + 2 * GRID), pin8[1]))
    page.rail((snap(pin8[0] + 2 * GRID), pin8[1]), 'GND', 90)
    s10, s11 = page.pin_end('J_JOY', 10), page.pin_end('J_JOY', 11)       # the shell: both tabs joined, one symbol
    y_b = snap(max(s10[1], s11[1]) + GRID)
    page.wire(s10, (s10[0], y_b))
    page.wire(s11, (s11[0], y_b))
    page.wire((s10[0], y_b), (s11[0], y_b))
    x_gate = s10[0] if s10[0] < s11[0] else s11[0]
    page.rail((x_gate, y_b), 'GND', 0) if False else None
    page.wire((x_gate, y_b), (x_gate, snap(y_b + GRID)))
    page.rail((x_gate, snap(y_b + GRID)), 'GND', 0)
    # controls on top: load, clock, the inhibit tied low; QH out and back to the left edge under the EAR band
    y_top = snap(yvals - 10 * GRID)
    pins, pin_cp, pin_ce = page.pin_end('U_SR', 1), page.pin_end('U_SR', 2), page.pin_end('U_SR', 15)
    for pin, net, y_a in ((pins, 'SR_LOAD', snap(y_top - 6 * GRID)), (pin_cp, 'SR_CLK', snap(y_top - 8 * GRID))):
        page.wire(pin, (pin[0], y_a), (x_start, y_a))
        page.hlabel(Pt(x_start, y_a, -1, 0), net, 'L', 'input')
        page.label((snap(x_start + 1.27), y_a), net, 'R')
    ground(page, pin_ce)
    vcc = page.pin_end('U_SR', 16)
    vcc_cap(page, vcc, 'C_SR', side=-1)
    ground(page, page.pin_end('U_SR', 8))
    pin_qh = page.pin_end('U_SR', 9)
    y_probe = snap(y_top - 10 * GRID)
    x_probe = snap(pin_qh[0] + 6 * GRID)
    page.wire(pin_qh, (x_probe, pin_qh[1]), (x_probe, y_probe), (x_start, y_probe))
    page.hlabel(Pt(x_start, y_probe, -1, 0), 'SR_DATA', 'L', 'output')
    page.label((snap(x_start + 1.27), y_probe), 'SR_DATA', 'R')
    page.nc(page.pin_end('U_SR', 7))
    page.text((x_start, snap(rows['SR_RIGHT'][0] + 20 * GRID)),
              "The 74LVC165 (GP39-41, polled every 1 ms): H (the first bit out) = RIGHT, then LEFT, DOWN, UP, FIRE, the NMI\n"
              "button, DIP +3, DIP card-off, all low when pressed / closed; SER, the ninth bit, is the Kempston-off DIP.\n"
              "The DIP switches close to GND.  The Kempston DE9 is the Atari pinout: 1 up, 2 down, 3 left, 4 right,\n"
              "6 fire, 7 +5V (the card's rail through a 200 mA PTC), 8 GND.", 1.27)
    return page


# =========================================================================
@sheet('fujinet')
def fujinet(page):
    """The ESP32-S3 and what hangs off it: the module's 3V3 decoupling above it; EN's power-on RC and
    the S3_RST button on the EN line above its left end, BOOT on IO0 left of it; the RP2354B's RUN /
    BOOTSEL controls and USB pair in from the left (the rp-core sheet); the UART out to the USB
    bridge on the right; the microSD below it, its SPI lines stepping down into the socket with the
    pull-ups between them; the WS2812 at the page's foot."""
    page.wired = True
    page.crossing_budget = 0                         # planar
    UNIT = 'U_S3'
    dval = page.place(UNIT, 190.5, 116.84, fields='abovebelow')
    second = dval['body']                                      # the value under the body, clear of its pins
    dval['fields'][1] = (second[0] - 1.27, second[3] + 1.778, 'right')
    pin = lambda num: page.pin_end(UNIT, num)
    ncs(page, UNIT)
    xpos = 190.5
    y_t = second[1]                                         # the body's top edge
    # ---- 3V3 and its decoupling, bulk to the right -----------------------------------------------
    val = pin(2)
    y_top = snap(val[1] - 15.24)
    page.wire(val, (val[0], snap(val[1] - 22.86)))
    page.sup((val[0], snap(val[1] - 22.86)), design.S3_RAIL)
    pin_c1 = fit(page, 'C_S3', 1, (snap(val[0] + 7.62), y_top), {1: NORTH}, fields='right')['pins']['1']
    pin_c2 = fit(page, 'C_S3BULK', 1, (snap(val[0] + 20.32), y_top), {1: NORTH}, fields='right')['pins']['1']
    page.wire((val[0], y_top), pin_c1)
    page.wire(pin_c1, pin_c2)
    for cval in ('C_S3', 'C_S3BULK'):
        page.gnd(page.pin_end(cval, 2))
    # ---- EN: up to its line; the 10k pull-up, the 1 uF delay, S3_RST, then out left -------------
    pin_en = pin(3)
    y_en = snap(y_t - 20.32)
    x_l = snap(xpos - 121.92)                             # the page's left-hand port column
    page.wire(pin_en, (pin_en[0], y_en), (x_l, y_en))
    page.hlabel(Pt(x_l, y_en, -1, 0), 'S3_EN', 'L', 'bidirectional')
    fit(page, 'R_EN', 2, (snap(pin_en[0] - 7.62), snap(y_en - 2.54)), {2: SOUTH}, fields='right')
    page.wire((snap(pin_en[0] - 7.62), y_en), page.pin_end('R_EN', 2))
    page.sup(page.pin_end('R_EN', 1), design.S3_RAIL)
    fit(page, 'C_EN', 1, (snap(pin_en[0] - 15.24), snap(y_en + 2.54)), {1: NORTH}, fields='right')
    page.wire((snap(pin_en[0] - 15.24), y_en), page.pin_end('C_EN', 1))
    page.gnd(page.pin_end('C_EN', 2))
    xvals = snap(xpos - 76.2)
    fit(page, 'SW_S3EN', 1, (xvals, snap(y_en + 2.54)), {1: NORTH}, fields='right')
    page.wire((xvals, y_en), page.pin_end('SW_S3EN', 1))
    page.gnd(page.pin_end('SW_S3EN', 2))
    # ---- IO0: S3_BOOT on a tee, then out left (esptool's auto-program pair drives it too) --------
    io0 = pin(27)
    page.wire(io0, (x_l, io0[1]))
    page.hlabel(Pt(x_l, io0[1], -1, 0), 'S3_IO0', 'L', 'bidirectional')
    x_b = snap(xpos - 88.9)
    fit(page, 'SW_S3BOOT', 1, (x_b, snap(io0[1] + 2.54)), {1: NORTH}, fields='right')
    page.wire((x_b, io0[1]), page.pin_end('SW_S3BOOT', 1))
    page.gnd(page.pin_end('SW_S3BOOT', 2))
    # ---- the RP2354B's controls and USB, straight in from the left -----------------------------
    for num, net, shape in ((4, 'RUN_CTL', 'output'), (5, 'BOOTSEL_CTL', 'output'),
                            (14, 'USB_DP', 'bidirectional'), (13, 'USB_DM', 'bidirectional')):
        pnt = pin(num)
        page.wire(pnt, (x_l, pnt[1]))
        page.hlabel(Pt(x_l, pnt[1], -1, 0), net, 'L', shape)
    # ---- the UART to the CP2102N, out right ----------------------------------------------------
    x_r = snap(xpos + 88.9)
    for num, net, shape in ((37, 'S3_TXD', 'output'), (36, 'S3_RXD', 'input')):
        pnt = pin(num)
        page.wire(pnt, (x_r, pnt[1]))
        page.hlabel(Pt(x_r, pnt[1], 1, 0), net, 'R', shape)
    page.gnd(pin(1))
    # ---- the microSD: the SPI lines step down and right into the socket --------------------------
    y_b = pin(31)[1]
    x_j = snap(xpos + 53.34)
    conn = 'J_SD'
    dval = page.place(conn, 0, 0, fields='abovebelow')
    delta_y = snap(y_b + 10.16 - dval['pins']['8'][1])
    delta_x = snap(x_j - dval['pins']['8'][0])
    dval = page.place(conn, delta_x, delta_y, fields='abovebelow')
    jlc_board = dval['body']
    dval['fields'][1] = (jlc_board[2] + 1.27, jlc_board[3] - 1.27, 'left')
    for net in ('SD_MOSI', 'SD_SCK', 'SD_MISO', 'SD_CS', 'SD_CD'):
        first, second = page.N(design.KEY[UNIT], net), page.N(design.KEY[conn], net)
        page.wire(first, (first[0], second[1]), second)
        page.label((snap(x_j - 12.7), second[1]), net, 'R')
    # pull-ups: CD, CS and MISO each in the gap right of its line, DAT1 / DAT2 off the socket's pins
    for net, key, unit in (('SD_CD', 'R_SDCD', 1), ('SD_CS', 'RN_SD', 1), ('SD_MISO', 'RN_SD', 2)):
        first, second = page.N(design.KEY[UNIT], net), page.N(design.KEY[conn], net)
        x_pull = snap(first[0] + 5.08)                        # room for the +3V3 text clear of the line
        pin_no = 2 if key == 'R_SDCD' else unit           # the pin on the line (RN unit k: pins k, 9 - k)
        fit(page, key, pin_no, (x_pull, snap(second[1] - 2.54)), {pin_no: SOUTH}, unit=unit, fields='right')
        page.wire((x_pull, second[1]), page.pin_end(key, pin_no, unit))
        page.sup(page.pin_end(key, 1 if key == 'R_SDCD' else 9 - unit, unit), design.S3_RAIL)
    for net, unit, x_pull in (('SD_DAT1', 3, snap(xpos + 40.64)), ('SD_DAT2', 4, snap(xpos + 33.02))):
        second = page.N(design.KEY[conn], net)
        fit(page, 'RN_SD', unit, (x_pull, snap(second[1] - 2.54)), {unit: SOUTH}, unit=unit, fields='right')
        page.wire(second, (x_pull, second[1]), page.pin_end('RN_SD', unit, unit))
        page.sup(page.pin_end('RN_SD', 9 - unit, unit), design.S3_RAIL)
        page.label((snap(x_pull + 1.27 if unit == 3 else x_j - 12.7), second[1]), net, 'R')
    for unit2 in (1, 2, 4):                                # the pack named once, on its DAT1 element
        page.placed[(design.KEY['RN_SD'], unit2)]['hide_fields'] = ('Reference', 'Value')
    # the socket's supply with its 10 uF, its ground and the shell
    vdd, vss = page.N(design.KEY[conn], design.S3_RAIL), page.pin_end(conn, 6)
    elem = (snap(vdd[0] - 10.16), vdd[1])
    page.wire(vdd, (snap(vdd[0] - 7.62), vdd[1]), elem)
    page.sup(elem, design.S3_RAIL, rot=90)
    fit(page, 'C_SD', 1, (snap(vdd[0] - 7.62), snap(vdd[1] + 5.08)), {1: NORTH}, fields='left')
    page.wire((snap(vdd[0] - 7.62), vdd[1]), page.pin_end('C_SD', 1))
    page.gnd(page.pin_end('C_SD', 2))
    ground(page, vss)
    shp = sorted((page.pin_end(conn, num) for num in (10, 11, 12, 13)), key=lambda pnt: pnt[0])
    for first, second in zip(shp, shp[1:]):
        page.wire(first, second)
    page.gnd(shp[0], 2.54)
    # ---- the status LED: IO48 -> the 74AHCT1G32 shifter (on +5V, B tied low) -> 330R -> WS2812B DIN, on +5V, down
    # at the page's foot, flowing west
    led = pin(25)
    y_l = snap((jlc_board[1] + jlc_board[3]) / 2 + 22.86)          # below the socket's middle
    x_w = snap(xpos - 66.04)                             # east of the module, between it and its buttons
    pin_place(page, 'U_LEDBUF', 1, 1, (snap(led[0] - 7.62), y_l), mirror='y', fields='above')
    ledbuf_box = page.placed[(design.KEY['U_LEDBUF'], 1)]['body']
    page.placed[(design.KEY['U_LEDBUF'], 1)]['fields'] = [(ledbuf_box[0] - 1.27, snap(ledbuf_box[3] + 3.81), 'right'),
                                                    (ledbuf_box[0] - 1.27, snap(ledbuf_box[3] + 6.35), 'right')]
    a_in, b_in, out = page.pin_end('U_LEDBUF', 1), page.pin_end('U_LEDBUF', 2), page.pin_end('U_LEDBUF', 4)
    page.wire(led, (led[0], y_l), a_in)
    page.label((led[0], snap(led[1] + 1.27)), 'LED_STRIP', 'D')
    page.wire(b_in, (snap(b_in[0] + 2.54), b_in[1]))
    page.rail((snap(b_in[0] + 2.54), b_in[1]), 'GND', 90)
    pwr_pin(page, page.pin_end('U_LEDBUF', 3), 'GND')
    victim_b = page.pin_end('U_LEDBUF', 5)
    e_bottom = (victim_b[0], snap(victim_b[1] - 7.62))
    page.wire(victim_b, (victim_b[0], snap(victim_b[1] - 5.08)), e_bottom)
    page.sup(e_bottom, '+5V')
    fit(page, 'C_LEDBUF', 1, (snap(victim_b[0] - 7.62), snap(victim_b[1] - 2.54)), {1: NORTH}, fields='left')
    page.wire((victim_b[0], snap(victim_b[1] - 5.08)), (snap(victim_b[0] - 7.62), snap(victim_b[1] - 5.08)),
              page.pin_end('C_LEDBUF', 1))
    page.gnd(page.pin_end('C_LEDBUF', 2))
    y_o = out[1]
    fit(page, 'R_WS', 1, (snap(out[0] - 15.24), y_o), {1: EAST}, fields='above')
    page.wire(out, page.pin_end('R_WS', 1))
    page.label((snap(out[0] - 1.27), y_o), 'LED_DATA5', 'L')
    dval = fit(page, 'D_WS', 3, (snap(page.pin_end('R_WS', 2)[0] - 10.16), y_o), {3: EAST, 4: NORTH}, fields='right')
    pcbway_bom = dval['body']                                     # its long value under the data line
    dval['fields'] = [(pcbway_bom[2] + 1.27, y_o + 3.81, 'left'), (pcbway_bom[2] + 1.27, y_o + 6.35, 'left')]
    page.wire(page.pin_end('R_WS', 2), page.pin_end('D_WS', 3))
    page.label((snap(page.pin_end('R_WS', 2)[0] - 1.27), y_o), 'WS_DIN', 'L')
    page.nc(page.pin_end('D_WS', 1))
    page.gnd(page.pin_end('D_WS', 2))
    via_d = page.pin_end('D_WS', 4)
    pt5 = (via_d[0], snap(via_d[1] - 5.08))
    page.wire(via_d, pt5, (via_d[0], snap(via_d[1] - 7.62)))
    page.sup((via_d[0], snap(via_d[1] - 7.62)), '+5V')
    fit(page, 'C_WS', 1, (snap(via_d[0] - 12.7), snap(pt5[1] + 2.54)), {1: NORTH}, fields='left')
    page.wire(pt5, (snap(via_d[0] - 12.7), pt5[1]), page.pin_end('C_WS', 1))
    page.gnd(page.pin_end('C_WS', 2))
    page.text((snap(x_l - 2.54), 30.48),
              'ESP32-S3-WROOM-1-N16R8: the FujiNet (fujiversal-o2.h pin map), on +3V3 (the buck).\n'
              'EN: 10k / 1 uF power-on delay.  The S3_RST button, the cart RESET\n'
              '(rp-core, through the BAT54C) and the USB bridge\'s auto-program pair\n'
              '(usb sheet) all pull it low; S3_BOOT and the same pair pull IO0.\n'
              'IO4 / IO5 drive the RP2354B\'s RUN and BOOTSEL (every on-cart S3\'s\n'
              'pins); IO19 / IO20, the S3\'s own USB, host the RP\'s.\n'
              'microSD in SPI mode, 10k pull-ups on CS, DO, DAT1, DAT2 and CD.\n'
              'WS2812B-2020 on +5V: its data input (VIH 2.7 V) takes the S3\'s 3.3 V.\n'
              'The 23 spare GPIOs (right) are not connected.')
    return page


# =========================================================================
@sheet('usb')
def usb(page):
    """USB-C to the ESP32-S3, right to left (the receptacle on the page's right): VBUS up and along the
    top with its decoupling and the bridge's VBUS-sense divider; CC1 / CC2 to their 5.1k; the D- / D+
    pair through the USBLC6-2SC6 (flow-through: each line in two pieces, joined inside the package,
    its VBUS clamp up to the VBUS line) into the CP2102N (drawn mirrored, USB side toward the receptacle); the bridge's UART out to the
    S3 on the left and its RTS / DTR into the esptool auto-program pair (UMH3N), whose collectors
    pull the S3's EN and IO0.  That pair is the page's one crossing: RTS and DTR leave the bridge
    side by side and each reaches the base of one transistor and the emitter of the other."""
    page.wired = True
    page.crossing_budget = 1
    page.through = {design.KEY['U_ESD']}                     # USBLC6: I/O1 = pins 1 / 6, I/O2 = 3 / 4 inside
    UNIT, conn, AUTOPROG = 'U_UART', 'J_USB', 'U_AUTOPROG'
    xcen, ycen = 165.1, 139.7
    dval = fit(page, UNIT, '4', (snap(xcen + 12.7), snap(ycen - 10.16)), {'4': EAST, '25': WEST, '6': NORTH},
               fields='abovebelow')
    dval['fields'][1] = (dval['body'][2] + 1.27, dval['body'][3] + 1.778, 'left')
    pin2 = lambda num: page.pin_end(UNIT, num)
    ncs(page, UNIT)
    page.gnd(pin2(3))
    x_l = snap(xcen - 88.9)                              # the left-hand port column, to the S3
    # ---- the bridge's supply: VDD and VREGIN on +3V3, 4.7 uF bulk left, 100 nF right ---------
    vdd, vri = pin2(6), pin2(7)
    y_bar = snap(vdd[1] - 12.7)
    page.wire(vdd, (vdd[0], y_bar))
    page.wire(vri, (vri[0], y_bar))
    first, second = sorted(((vdd[0], y_bar), (vri[0], y_bar)))
    page.wire(first, second)
    copper = fit(page, 'C_UART', 1, (snap(second[0] + 7.62), y_bar), {1: NORTH}, fields='right')['pins']['1']
    page.wire(second, copper)
    page.sup(copper, design.S3_RAIL)
    cap_bulk = fit(page, 'C_UARTBULK', 1, (snap(first[0] - 7.62), y_bar), {1: NORTH}, fields='left')['pins']['1']
    page.wire(first, cap_bulk)
    for cval in ('C_UART', 'C_UARTBULK'):
        page.gnd(page.pin_end(cval, 2))
    # ---- the UART, out left to the S3 -------------------------------------------------------------
    for num, net, shape in (('26', 'S3_RXD', 'output'), ('25', 'S3_TXD', 'input')):
        pnt = pin2(num)
        page.wire(pnt, (x_l, pnt[1]))
        page.hlabel(Pt(x_l, pnt[1], -1, 0), net, 'L', shape)
    elem = page.stub(pin2('23'), 2.54)                         # /CTS held asserted
    page.rail(elem, 'GND', 270)
    # ---- RTS / DTR into the auto-program pair: Q1 (DTR base) pulls EN, Q2 (RTS base) pulls IO0 ---
    rts, dtr = pin2('24'), pin2('28')
    x_j2, x_j1 = snap(rts[0] - 12.7), snap(rts[0] - 20.32)
    y_q2 = snap(rts[1] + 15.24)
    y_q1 = snap(y_q2 + 17.78)
    x_q2b = snap(x_j1 - 12.7)

    def q_fields(dval):                                   # ref / value right of the body, under the base line
        second = dval['body']
        dval['fields'] = [(second[2] + 1.27, dval['y'] + 3.81, 'left'), (second[2] + 1.27, dval['y'] + 6.35, 'left')]
    q_fields(fit(page, AUTOPROG, '5', (x_q2b, y_q2), {'5': EAST, '3': NORTH}, unit=2))
    page.wire(rts, (x_j1, rts[1]), (x_j1, y_q2), (x_q2b, y_q2))
    page.label((snap(rts[0] - 2.54), rts[1]), 'UART_RTS', 'L')
    pin_e2 = page.pin_end(AUTOPROG, '4', 2)
    x_q1b = snap(pin_e2[0] - 7.62)
    q_fields(fit(page, AUTOPROG, '2', (x_q1b, y_q1), {'2': EAST, '6': NORTH}, unit=1))
    page.wire(dtr, (x_j2, dtr[1]), (x_j2, y_q1), (x_q1b, y_q1))
    page.label((snap(dtr[0] - 2.54), dtr[1]), 'UART_DTR', 'L')
    page.wire(pin_e2, (pin_e2[0], y_q1))
    pin_c2 = page.pin_end(AUTOPROG, '3', 2)
    y_io = snap(pin_c2[1] - 2.54)
    page.wire(pin_c2, (pin_c2[0], y_io), (x_l, y_io))
    page.hlabel(Pt(x_l, y_io, -1, 0), 'S3_IO0', 'L', 'bidirectional')
    pin_c1 = page.pin_end(AUTOPROG, '6', 1)
    y_en = snap(y_q2 + 5.08)
    page.wire(pin_c1, (pin_c1[0], y_en), (x_l, y_en))
    page.hlabel(Pt(x_l, y_en, -1, 0), 'S3_EN', 'L', 'bidirectional')
    pin_e1 = page.pin_end(AUTOPROG, '1', 1)
    x_t = snap(x_q2b + 7.62)
    y_low = snap(pin_e1[1] + 5.08)
    page.wire(pin_e1, (pin_e1[0], y_low), (x_t, y_low), (x_t, y_q2))
    page.text((snap(x_l + 2.54), snap(y_low + 7.62)),
              "esptool's auto-program pair, as on the ESP32-S3-DevKitC-1:\n"
              'DTR low with RTS high pulls EN low; RTS low with DTR high pulls\n'
              'IO0 low; both high or both low leave the S3 alone.', 1.27)
    # ---- the USB side: reset pull-up, VBUS sense, the pair to the receptacle ---------------------
    rst = pin2('9')
    x_rst = snap(rst[0] + 12.7)
    fit(page, 'R_CPRST', 2, (x_rst, snap(rst[1] - 2.54)), {2: SOUTH}, fields='right')
    page.wire(rst, (x_rst, rst[1]), page.pin_end('R_CPRST', 2))
    page.sup(page.pin_end('R_CPRST', 1), design.S3_RAIL)
    page.label((snap(rst[0] + 1.27), rst[1]), 'CP_RST', 'R')
    pin_dm, pin_dp, sns = pin2('5'), pin2('4'), pin2('8')
    y_m = pin_dm[1]
    x_n = snap(pin_dm[0] + 25.4)
    x_em = snap(x_n + 38.1)
    x_u = snap(x_em + 22.86)
    dval = fit(page, conn, 'A7', (x_u, y_m), {'A7': WEST}, fields='abovebelow')
    dval['fields'][1] = (dval['body'][2] + 1.27, dval['body'][3] - 1.27, 'left')
    conn_pin = lambda num: page.pin_end(conn, num)
    # VBUS: up from the receptacle and along the top, its shunts hanging from it
    val = conn_pin('A4')
    y_v = snap(y_m - 33.02)
    page.wire(val, (val[0], y_v), (x_n, y_v))
    page.rail((val[0], y_v), 'VBUS', 0)
    for key, col in (('C_VBUS', snap(x_u - 38.1)), ('C_VBUSHF', snap(x_u - 50.8))):
        fit(page, key, 1, (col, snap(y_v + 2.54)), {1: NORTH}, fields='right')
        page.wire((col, y_v), page.pin_end(key, 1))
        page.gnd(page.pin_end(key, 2))
    # the sense divider: 22k from VBUS down to the node, 47k from it to GND
    node = (x_n, sns[1])
    fit(page, 'R_VBSH', 1, (x_n, snap(y_v + 2.54)), {1: NORTH}, fields='left')
    page.wire((x_n, y_v), page.pin_end('R_VBSH', 1))
    page.wire(page.pin_end('R_VBSH', 2), node)
    page.wire(sns, node)
    page.label((snap(sns[0] + 1.27), sns[1]), 'VBUS_SNS', 'R')
    fit(page, 'R_VBSL', 1, (snap(x_n + 5.08), sns[1]), {1: WEST}, fields='above')
    page.wire(node, page.pin_end('R_VBSL', 1))
    elem = page.pin_end('R_VBSL', 2)
    page.rail(elem, 'GND', 90)
    # CC1 / CC2: 5.1k to GND right at the receptacle
    for pin, key in (('A5', 'R_CC1'), ('B5', 'R_CC2')):
        pnt = conn_pin(pin)
        fit(page, key, 1, (snap(pnt[0] - 7.62), pnt[1]), {1: EAST}, fields='above')
        page.wire(pnt, page.pin_end(key, 1))
        page.rail(page.pin_end(key, 2), 'GND', 270)
        page.label((snap(pnt[0] - 6.35), pnt[1]), page.parts[design.KEY[key]].pins['1'], 'R')
    # D- and D+ through the USBLC6-2SC6 (I/O1 pins 1 -> 6 carries D-, I/O2 pins 3 -> 4 D+): each line
    # is two drawn pieces joined inside the package, both labeled; its VBUS clamp rises to the VBUS line
    x_e = snap(x_n + 30.48)                           # its VBUS riser clear of the 1 uF's fields
    fit(page, 'U_ESD', 1, (x_e, y_m), {1: WEST, 6: EAST, 5: NORTH}, fields='below')
    esd_unit = page.placed[(design.KEY['U_ESD'], 1)]
    e_bottom = esd_unit['body']
    esd_unit['fields'] = [(e_bottom[2] + 1.27, e_bottom[1] - 1.27, 'left'),
                          (e_bottom[2] + 1.27, e_bottom[3] + 3.81, 'left')]
    esd_pin = lambda num: page.pin_end('U_ESD', num)
    page.wire(pin_dm, esd_pin(1))
    page.label((snap(pin_dm[0] + 1.27), y_m), 'UBRG_DM', 'R')
    page.wire(esd_pin(6), conn_pin('A7'))
    page.label((snap(esd_pin(6)[0] + 1.27), y_m), 'UBRG_DM', 'R')
    pin_b7 = conn_pin('B7')
    page.wire(pin_b7, (snap(pin_b7[0] - 2.54), pin_b7[1]), (snap(pin_b7[0] - 2.54), y_m))
    pnt3 = esd_pin(3)
    if pin_dp[1] == pnt3[1]:
        page.wire(pin_dp, pnt3)
    else:
        x_s = snap(x_e - 5.08)
        page.wire(pin_dp, (x_s, pin_dp[1]), (x_s, pnt3[1]), pnt3)
    page.label((snap(pin_dp[0] + 1.27), pin_dp[1]), 'UBRG_DP', 'R')
    pin_a6 = conn_pin('A6')
    pin4 = esd_pin(4)
    x_jp = snap(pin4[0] + 5.08)
    page.wire(pin4, (x_jp, pin4[1]), (x_jp, pin_a6[1]), pin_a6)
    page.label((snap(pin4[0] + 1.27), pin4[1]), 'UBRG_DP', 'R')
    pin_b6 = conn_pin('B6')
    page.wire(pin_b6, (snap(pin_b6[0] - 2.54), pin_b6[1]), (snap(pin_b6[0] - 2.54), pin_a6[1]))
    pin_ev = esd_pin(5)
    page.wire(pin_ev, (pin_ev[0], y_v))
    page.gnd(esd_pin(2))
    for num in ('A8', 'B8'):
        page.nc(conn_pin(num))
    page.gnd(conn_pin('A1'))
    page.gnd(conn_pin('SH'))
    return page


# =========================================================================
@sheet('power')
def power(page):
    """The power tree, left to right: USB's VBUS through the 1.1 A resettable fuse onto +5V; along +5V
    its bulk and pad, the RP2354B's LDO under the line (+3V3_RP: the RP and the bus buffers), then the
    S3's TLV62569 buck, its 2.2 uH out to +3V3 with the 100k / 22k feedback divider under it.  The
    PWR_FLAGs of the rails only passive parts drive sit together, bottom left."""
    page.wired = True
    page.crossing_budget = 0                         # planar
    x_start, y_o = 50.8, 99.06
    # ---- VBUS -> fuse -> +5V ------------------------------------------------------------------------
    x_tv = snap(x_start + 10.16)
    x_f = snap(x_start + 20.32)
    page.rail((x_start, y_o), 'VBUS', 0)
    rail_line(page, (x_start, y_o), [x_tv, x_f])
    tee_tp(page, 'TP_VBUS', (x_tv, y_o))
    fit(page, 'F_VBUS', 1, (x_f, y_o), {1: WEST}, fields='above')
    orient = page.pin_end('F_VBUS', 2)
    x_sym, x_cb, x_tp5 = snap(orient[0] + 7.62), snap(orient[0] + 15.24), snap(orient[0] + 25.4)
    x_ldo = snap(orient[0] + 35.56)
    x_ci, x_ch = snap(x_ldo + 45.72), snap(x_ldo + 55.88)
    x_bk = snap(x_ch + 12.7)
    rail_line(page, orient, [x_sym, x_cb, x_tp5, x_ldo, x_ci, x_ch, x_bk])
    page.wire((x_sym, orient[1]), (x_sym, snap(orient[1] - 2.54)))
    page.rail((x_sym, snap(orient[1] - 2.54)), '+5V', 0)
    tee_cap(page, 'C_5VBULK', (x_cb, orient[1]))
    tee_tp(page, 'TP_5V', (x_tp5, orient[1]))
    tee_cap(page, 'C_BIN', (x_ci, orient[1]))
    tee_cap(page, 'C_BINHF', (x_ch, orient[1]))
    # ---- the RP2354B's LDO under the line: +5V down into VIN and EN -----------------------------------
    dval = fit(page, 'U_LDO', '1', (snap(x_ldo + 5.08), snap(orient[1] + 22.86)), {'1': WEST, '5': EAST},
               fields='below')
    dval['fields'] = [(dval['body'][0], dval['body'][1] - 1.778, 'left'),
                      (dval['body'][0] - 1.27, dval['body'][3] + 1.778, 'right')]
    vin, pin_en = page.pin_end('U_LDO', 1), page.pin_end('U_LDO', 3)
    tee_pt = (x_ldo, snap(orient[1] + 10.16))
    page.wire((x_ldo, orient[1]), tee_pt, (x_ldo, vin[1]), (x_ldo, pin_en[1]), pin_en)
    page.wire((x_ldo, vin[1]), vin)
    page.wire(tee_pt, (snap(x_ldo - 7.62), tee_pt[1]))
    tee_cap(page, 'C_LDOIN', (snap(x_ldo - 7.62), tee_pt[1]), fields='left')
    page.nc(page.pin_end('U_LDO', 4))
    page.gnd(page.pin_end('U_LDO', 2))
    low = page.pin_end('U_LDO', 5)
    xvals = [snap(low[0] + 7.62), snap(low[0] + 17.78), snap(low[0] + 27.94)]
    rail_line(page, low, xvals)
    tee_cap(page, 'C_LDOOUT', (xvals[0], low[1]))
    tee_tp(page, 'TP_3V3', (xvals[1], low[1]), fields='right', upper=False)
    page.wire((xvals[2], low[1]), (xvals[2], snap(low[1] - 2.54)))
    page.rail((xvals[2], snap(low[1] - 2.54)), design.RP_RAIL, 0)
    # ---- the S3's 3.3 V buck, under the line: +5V down into VIN and EN; SW out to the inductor ---------
    dval = fit(page, 'U_BUCK', '4', (snap(x_bk + 5.08), snap(orient[1] + 17.78)), {'4': WEST, '3': EAST, '2': SOUTH},
               fields='below')
    dval['fields'] = [(dval['body'][0], dval['body'][1] - 1.778, 'left'),
                      (dval['body'][0] - 1.27, dval['body'][3] + 1.778, 'right')]
    vin, pin_en = page.pin_end('U_BUCK', 4), page.pin_end('U_BUCK', 1)
    page.wire((x_bk, orient[1]), (x_bk, vin[1]), (x_bk, pin_en[1]), pin_en)
    page.wire((x_bk, vin[1]), vin)
    page.gnd(page.pin_end('U_BUCK', 2))
    sw_node, f_end = page.pin_end('U_BUCK', 3), page.pin_end('U_BUCK', 5)
    fit(page, 'L_BUCK', 1, (snap(sw_node[0] + 12.7), sw_node[1]), {1: WEST}, fields='above')
    page.wire(sw_node, page.pin_end('L_BUCK', 1))
    page.label((snap(sw_node[0] + 1.27), sw_node[1]), 'BUCK_SW', 'R')
    buck_out = page.pin_end('L_BUCK', 2)
    x_fh = snap(buck_out[0] + 7.62)
    xvals = [x_fh, snap(buck_out[0] + 17.78), snap(buck_out[0] + 27.94), snap(buck_out[0] + 38.1),
             snap(buck_out[0] + 48.26)]
    rail_line(page, buck_out, xvals)
    # the feedback divider hanging from +3V3: R1 100k down to BUCK_FB, R2 22k on to GND; FB's own wire
    # comes in under the inductor
    fit(page, 'R_FBH', 1, (x_fh, snap(buck_out[1] + 5.08)), {1: NORTH}, fields='right')
    page.wire((x_fh, buck_out[1]), page.pin_end('R_FBH', 1))
    nfb = page.pin_end('R_FBH', 2)
    fit(page, 'R_FBL', 1, (x_fh, snap(nfb[1] + 5.08)), {1: NORTH}, fields='right')
    page.wire(nfb, page.pin_end('R_FBL', 1))
    page.gnd(page.pin_end('R_FBL', 2))
    x_probe = snap(f_end[0] + 2.54)
    page.wire(f_end, (x_probe, f_end[1]), (x_probe, nfb[1]), nfb)
    page.label((snap(x_probe + 1.27), nfb[1]), 'BUCK_FB', 'R')
    tee_cap(page, 'C_BOUT1', (xvals[1], buck_out[1]))
    tee_cap(page, 'C_BOUT2', (xvals[2], buck_out[1]))
    tee_tp(page, 'TP_3V3S3', (xvals[3], buck_out[1]), fields='right', upper=False)
    page.wire((xvals[4], buck_out[1]), (xvals[4], snap(buck_out[1] - 2.54)))
    page.rail((xvals[4], snap(buck_out[1] - 2.54)), design.S3_RAIL, 0)
    # ---- PWR_FLAGs: the rails driven only through passive parts --------------------------------
    y_f = snap(y_o + 53.34)
    for idx, net in enumerate(('GND', 'VBUS', '+5V', design.S3_RAIL)):
        xpos = snap(x_start + 25.4 * idx)
        page.wire((xpos, y_f), (snap(xpos + 10.16), y_f))
        page.flag((snap(xpos + 10.16), y_f), net)
        page.rail((xpos, y_f), net, 0)
    page.text((x_start, snap(y_f - 12.7)), "PWR_FLAG: these rails reach their loads only through passive parts (USB-C, the fuse, "
              "the buck's inductor).", 1.27)
    rval = lambda kval: design.KEY[kval]
    page.text((x_start, 25.4),
              "Power tree: J1 carries no +5V (the 610 takes its power from the 600's own J4), so the card runs from its\n"
              "USB-C alone.\n"
              '  VBUS -> %s, 1.1 A hold / 2.2 A trip resettable fuse -> +5V: the WS2812, the two regulators.\n'
              '  %s AP2112K -> +3V3_RP: every RP2354B supply pin and every bus buffer (they come up together, fast).\n'
              '  %s TLV62569 (2 A buck, 2.5-5.5 V in, 1.5 MHz) -> +3V3: the ESP32-S3, the CP2102N and the microSD;\n'
              '  VOUT = 0.6 V x (1 + %s 100k / %s 22k) = 3.33 V; 2.2 uH and 2 x 22 uF (datasheet Table 4).\n'
              '%s, %s, %s and %s are bring-up pads.'
              % (rval('F_VBUS'), rval('U_LDO'), rval('U_BUCK'), rval('R_FBH'), rval('R_FBL'), rval('TP_VBUS'),
                 rval('TP_5V'),
                 rval('TP_3V3'), rval('TP_3V3S3')), 1.27)
    return page


# =========================================================================
ROOT_NOTES = """FujiNet for the ZX Spectrum, Rev0: an RP2354B card on the Spectrum's rear edge (every Sinclair / Amstrad model: 16K,
48K, 48K+, 128K, +2, +2A / +2B, +3 / +3B), + ESP32-S3.

The card serves the Z80's cycles in software (fujinet-firmware pico/zxspectrum): it pages its own memory into 0000h-3FFFh by
holding the internal ROM off (/ROMCS on 48K / 128K / +2, /ROM1 OE and /ROM2 OE on +2A / +3), answers its own I/O ports and
traps M1 fetches.  Every line meets an LVC buffer at the edge; the data buffer listens in every cycle and drives only while
/RD is low (its /OE = DRIVE . /RD).  J1 is a socket onto the machine's edge (sawn open-ended and keyed after assembly);
J2, gold fingers on the card's rear edge, passes the bus on to the next device, A15 through a gate the card holds high
while its window is in.  Upper 28 (+2A / +3 RESET, active high) passes through; it is NOT /RESET.

  zx-bus    J1 and J2, 100k pull-downs, the buffers (2 x 74LVC245A address, a 74LVC245A for data through 33R, 5 x 74LVC2G17
            strobes / CLK / INT / RESET / +5V sense), the ROM-disable drivers (74LVC1G126), /RESET and /NMI (74LVC2G07),
            the A15 gate (74AHCT1G32 on the machine's +5V), the logic-analyser header; every buffer's RP side to rp-core
  rp-core   the RP2354B: its GPIOs (the buses from zx-bus), LED, debug-UART pads; its supplies and decoupling, core
            regulator, crystal, SWD, RUN / BOOTSEL / RESET, its USB out to the S3
  ports     EAR out (GP38), the Kempston DE9, the 74LVC165 (joystick, NMI button, three DIP switches)
  fujinet   the ESP32-S3 (the FujiNet, the RP's USB host), microSD, WS2812 status light
  usb       USB-C (the card's only power), the USBLC6 ESD array, the CP2102N bridge and esptool's auto-program pair
  power     VBUS -> 1.1 A fuse -> +5V, the RP's LDO (+3V3_RP), the S3's buck (+3V3)

Firmware contract (tools/check_nets.py checks this netlist against it): pico/zxspectrum zx_card.h (A0-A15 GPIO0-15,
D0-D7 16-23, /MREQ /IORQ /RD /WR /M1 24-28, DRIVE 29, ROMCS_EN 30, A15_DENY 31, ROM2OE_EN 32, CLK 33, /INT 34, /RESET 35,
RESET pull 36, NMI pull 37, EAR 38, 165 39-41, +5V sense 42, debug UART 44 / 45, LED 47).  The S3: fujiversal-zxspectrum.h
(SD 38-41, UART0 43 / 44, WS2812 48, USB host 19 / 20) + RUN / BOOTSEL on IO4 / IO5 and SD card detect on IO42."""


POWER_NOTE = """Rails, joined by their power symbols on every sheet (GND, VBUS, +5V, +3V3, +3V3_RP, DVDD, ZX_5V):
USB-C VBUS -> 1.1 A fuse -> +5V (WS2812, the joystick's PTC) -> TLV62569 buck -> +3V3 (ESP32-S3, CP2102N, microSD)
+5V -> AP2112K LDO -> +3V3_RP (RP2354B, the bus buffers) -> the RP's core regulator -> DVDD.  ZX_5V, the Spectrum's
own +5V, feeds only the sense divider and the through-port's A15 gate."""

# the Spectrum side of the RP, top to bottom on zx-bus's right and rp-core's left (None = a 2.54 gap)
ZX_RP = [('RP_A[0..15]', 'output'), None, ('RP_D[0..7]', 'bidirectional'), None, ('RP_MREQ_N', 'output'),
         ('RP_IORQ_N', 'output'), ('RP_RD_N', 'output'), ('RP_WR_N', 'output'), ('RP_M1_N', 'output'), None,
         ('RP_CLK', 'output'), ('RP_INT_N', 'output'), ('RP_RESET_N', 'output'), ('RP_PWROK', 'output'), None,
         ('DRIVE', 'input'), ('ROMCS_EN', 'input'), ('A15_DENY', 'input'), ('ROM2OE_EN', 'input'),
         ('RESET_PULL', 'input'), ('NMI_PULL', 'input')]


def root(root_sheet, sheets):
    """The block diagram in signal-flow order, left to right: zx-bus (the edge, the buffers, the glue) into rp-core
    (the RP2354B), with ports beside it, then the FujiNet half -- fujinet with usb under it; power above.  Every signal
    between sheets wired without a crossing: the Spectrum side of the RP straight across (two buses and the lines);
    the RP's controls and USB straight across to the S3; EAR and the 165's three lines to ports; S3_EN, S3_IO0 and the
    UART down nested channels to the USB bridge, S3_EN tapped by the RP's RESET on the way."""
    bidir, inp, outp = 'bidirectional', 'input', 'output'
    flip = {inp: outp, outp: inp, bidir: bidir}
    root_sheet.block('power', 30.48, 33.02, 63.5, 20.32)
    zxbus_pins = root_sheet.block('zx-bus', 30.48, 76.2, 40.64, 71.12, right=ZX_RP)
    rpcore_pins = root_sheet.block('rp-core', 106.68, 76.2, 63.5, 81.28,
                                   left=[(elem[0], flip[elem[1]]) if elem else None for elem in ZX_RP],
                                   right=[('USB_DP', bidir), ('USB_DM', bidir), ('RUN_CTL', inp),
                                          ('BOOTSEL_CTL', inp)] + [None] * 4 +
                                   [('EAR_OUT', outp), ('SR_LOAD', outp), ('SR_CLK', outp),
                                    ('SR_DATA', inp)] + [None] * 6 + [('S3_EN', bidir)])
    ports_pins = root_sheet.block('ports', 193.04, 96.52, 30.48, 25.4,
                                  left=[('EAR_OUT', inp), ('SR_LOAD', inp), ('SR_CLK', inp), ('SR_DATA', outp)])
    fujinet_pins = root_sheet.block('fujinet', 254.0, 33.02, 30.48, 99.06,
                                    left=[None] * 17 + [('USB_DP', bidir), ('USB_DM', bidir), ('RUN_CTL', outp),
                                                        ('BOOTSEL_CTL', outp)]
                                    + [None] * 10 + [('S3_EN', bidir), ('S3_IO0', bidir), ('S3_TXD', outp),
                                                     ('S3_RXD', inp)])
    usb_pins = root_sheet.block('usb', 254.0, 152.4, 30.48, 35.56,
                                left=[('S3_RXD', outp), ('S3_TXD', inp), ('S3_IO0', bidir), ('S3_EN', bidir)])
    for entry in ZX_RP:
        if not entry:
            continue
        net = entry[0]
        assert zxbus_pins[net][1] == rpcore_pins[net][1], (net, zxbus_pins[net], rpcore_pins[net])
        if '[' in net:
            root_sheet.bus(zxbus_pins[net], rpcore_pins[net])
        else:
            root_sheet.wire(zxbus_pins[net], rpcore_pins[net])
        root_sheet.label((snap(zxbus_pins[net][0] + 2.54), zxbus_pins[net][1]), net)
    for net in ('USB_DP', 'USB_DM', 'RUN_CTL', 'BOOTSEL_CTL'):
        assert rpcore_pins[net][1] == fujinet_pins[net][1], (net, rpcore_pins[net], fujinet_pins[net])
        root_sheet.wire(rpcore_pins[net], fujinet_pins[net])
        root_sheet.label((snap(rpcore_pins[net][0] + 1.27), rpcore_pins[net][1]), net)
    for net in ('EAR_OUT', 'SR_LOAD', 'SR_CLK', 'SR_DATA'):
        assert rpcore_pins[net][1] == ports_pins[net][1], (net, rpcore_pins[net], ports_pins[net])
        root_sheet.wire(rpcore_pins[net], ports_pins[net])
        root_sheet.label((snap(rpcore_pins[net][0] + 1.27), rpcore_pins[net][1]), net)
    for idx, net in enumerate(('S3_EN', 'S3_IO0', 'S3_TXD', 'S3_RXD')):
        xcen = snap(fujinet_pins[net][0] - 10.16 + 2.54 * idx)
        root_sheet.wire(fujinet_pins[net], (xcen, fujinet_pins[net][1]), (xcen, usb_pins[net][1]), usb_pins[net])
        root_sheet.label((xcen, snap(usb_pins[net][1] - 1.27)), net, 'U')
    root_sheet.wire(rpcore_pins['S3_EN'], (snap(fujinet_pins['S3_EN'][0] - 10.16), rpcore_pins['S3_EN'][1]))
    root_sheet.text((30.48, 58.42), POWER_NOTE, 1.27)
    root_sheet.text((30.48, 200.66), ROOT_NOTES, 1.27)
    for stem, title, page in design.SHEETS:
        have = {label[1] for label in sheets[stem].labels if label[0] == 'hierarchical_label'}
        blk = next(block for block in root_sheet.blocks if block['stem'] == stem)
        assert have == set(blk['pins']), (stem, sorted(have ^ set(blk['pins'])))
    return root_sheet


DRAW['root'] = root
