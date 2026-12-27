"""How each sheet is drawn: placement and wiring, one function per sheet, and the root.

design.py owns the circuit; these functions only say where each part sits and how its pins are
joined (sch_draw.Sheet).  Parts are addressed by their design.py key (U_RP, C_IOV76, ...), never
by reference.  A sheet without a drawing function would be drawn in draft form (sch_draft.py: every pin
labeled); every sheet here is drawn.  sch_draw.Sheet.check(), gen_sch.check_hierarchy() and
gen_sch.netlist_parity() prove the drawing is exactly design.py's netlist, so a wiring slip here
fails the build.

The sheets follow the signal: s100-bus (each line straight from its finger to the part that meets it), decode (the address
switches and comparators), glue (the block decode and the wait state in gates), rp-core (those buses and lines into the
RP2354B's GPIO units, its core on the right), then the FujiNet half.  The rp-core core, fujinet and usb drawings are the
sibling cards' (FujiNet-ZX, FujiNet-BBC Rev0); power is FujiNet-ISA Rev0's mux with the +8 V buck before it.
"""
import os
import design as design
import sch_draft
from sch_draw import Sheet, Pt, snap

DRAW = {}
PAPER = {'s100-bus': 'A1', 'decode': 'A2', 'glue': 'A1', 'rp-core': 'A2', 'fujinet': 'A3', 'usb': 'A3', 'power': 'A2'}
GRID = 2.54

# ---- the S-100 edge's symbol units: a list of pins top to bottom (None = an empty row)
_every_other = lambda items: [xpos for item in items for xpos in (item, None)][:-1]
_pins = lambda nets: [design.BUS_NET_PIN[net] for net in nets]
J_UNITS = {1: _every_other(_pins(design.ADDR[:8])), 2: _every_other(_pins(design.ADDR[8:])),
           3: _every_other(_pins(design.STATUS)), 4: _every_other(_pins(design.DOUT)), 5: _every_other(_pins(design.DIN[::-1])),
           6: _every_other(_pins([net for net, _unused in design.STROBES])), 7: _pins(['BUS_PINTE']),
           8: _every_other(_pins(['BUS_PRDY', 'BUS_PHANTOM_N', 'BUS_INT_N'])),
           9: _every_other(_pins(['BUS_GND20', 'BUS_GND53', 'BUS_GND70'])), 10: [1, 51, None, 50, 100],
           11: design.BUS_NC_PINS[:len(design.BUS_NC_PINS) // 2], 12: design.BUS_NC_PINS[len(design.BUS_NC_PINS) // 2:]}

# ---- the RP's GPIO units on rp-core
RP_LEFT = {1: list(range(8)), 2: list(range(8, 16)), 3: [16, 17, 18, 19, 20, 21, None, 30, 31, 32, 33, None, 34, 35, 36, 37, 38, 39],
           4: list(range(22, 30))}
SPARE_GPIOS = [gpio for gpio in design.RP_UNIT_GPIOS[5] if design.RP_GPIO_NET[gpio] is None]
RP_RIGHT = {5: [44, None, None, 45, None, None, 47, None, None] + SPARE_GPIOS}


class KSheet(Sheet):
    """A Sheet whose parts are addressed by design.py key (references also work)."""
    def place(self, ref, *args, **kwargs):
        return Sheet.place(self, design.KEY.get(ref, ref), *args, **kwargs)

    def N(self, ref, net):
        return Sheet.N(self, design.KEY.get(ref, ref), net)

    def pin_end(self, ref, num, unit=None):
        return Sheet.pin_end(self, design.KEY.get(ref, ref), num, unit)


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
    return DRAW['root'](Sheet('root', syms, [], 'A1'), sheets)


# =========================================================================
# helpers
WEST, EAST, NORTH, SOUTH = (-1, 0), (1, 0), (0, -1), (0, 1)


def pin_place(page, key, unit, pad, pos, **kwargs):
    """Place a unit so that pin `pad` lands on xy (both on the grid)."""
    dval = page.place(key, 0, 0, unit=unit, **kwargs)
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
    page.rail(page.pin_end(key, 9 - unit, unit), rail, 90 if rail == 'GND' else 270)


def pwr_pin(page, pin, net, num=GRID):
    """A supply / ground pin to its rail symbol on a short stub, whichever way the pin points."""
    orient = (pin.dx, pin.dy)
    elem = page.stub(pin, num) if num else pin
    if net == 'GND':
        page.rail(elem, 'GND', {(0, 1): 0, (1, 0): 90, (0, -1): 180, (-1, 0): 270}[orient])
    else:
        page.rail(elem, net, {(0, -1): 0, (-1, 0): 90, (0, 1): 180, (1, 0): 270}[orient])
    return elem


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


def vcc_cap(page, pin, cap, side=1, rail=None):
    """A supply pin to its rail (+3V3_RP unless given) on a short run, its decoupling capacitor on a tee beside it (hanging below / right of a
    pin that points down or sideways, standing above a tee when the pin points up; side=-1: left of it)."""
    orient = (pin.dx, pin.dy)
    elem = (snap(pin[0] + orient[0] * 4 * GRID), snap(pin[1] + orient[1] * 4 * GRID))
    page.wire(pin, elem)
    page.rail(elem, rail or design.RP_RAIL, {(0, -1): 0, (-1, 0): 90, (0, 1): 180, (1, 0): 270}[orient])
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



# =========================================================================
def feet(page, key, cap, rail, nets=None, side=-1):
    """An octal part's supply and control pins, along its foot: VCC to its rail with its 100 nF beside it, GND and the
    grounded controls each to a ground symbol.  Controls on a net are left to the caller."""
    ref = design.KEY[key]
    dval = next(val for (rval, _unit), val in page.placed.items() if rval == ref)
    pins = dval['part'].pins
    for num, pnt in sorted(dval['pins'].items()):
        if (pnt.dx, pnt.dy) != (0, 1):
            continue
        if pins[num] == 'GND':
            page.gnd(pnt, GRID)
        elif pins[num] == rail and num in ('20', '16'):
            y_t = snap(pnt[1] + GRID)
            page.wire(pnt, (pnt[0], y_t), (pnt[0], snap(y_t + 3 * GRID)))
            page.rail((pnt[0], snap(y_t + 3 * GRID)), rail, 180)
            x_c = snap(pnt[0] + side * 3 * GRID)
            page.wire((pnt[0], y_t), (x_c, y_t))
            tee_cap(page, cap, (x_c, y_t), fields='left' if side < 0 else 'right')
        elif pins[num] == rail:                       # a '245's DIR: A to B
            elem = page.stub(pnt, 2 * GRID)
            page.rail(elem, rail, 180)


def name_in(page, pnt, net, off=1.27):
    page.label((snap(pnt[0] + pnt.dx * off), pnt[1]), net, 'R' if pnt.dx > 0 else 'L')


_PULL = {}
for _idx in range(8):
    for _unit, _pad in ((kdx + 1, kdx + 1) for kdx in range(4)):
        _net = design.BY_KEY['RN_P%d' % (_idx + 1)].pins[str(_pad)]
        if _net:
            _PULL[_net] = ('RN_P%d' % (_idx + 1), _unit)


def bus_line(page, pin, net, x_pull, x_end):
    """One S-100 line from the edge: its net's name, its 330k pull-down hanging in the row below, on to x_end."""
    ypos = pin[1]
    page.label((snap(pin[0] + 1.27), ypos), net, 'R')
    page.wire(pin, (x_pull, ypos), (x_end, ypos))
    if net in _PULL:
        key, unit = _PULL[net]
        side_res(page, key, unit, (x_pull, ypos), 'GND', show=unit == 1)


@sheet('s100-bus')
def s100_bus(page):
    """The S-100 edge, group by group, each line straight from its finger to the part that meets it: on the left what the
    card listens to (A0-A7, A8-A15, DO0-DO7, the status lines), on the right the strobes and what it drives (DI0-DI7, PRDY,
    PHANTOM*, INT*), then the three jumpered grounds, the supply and the fingers it leaves alone."""
    page.wired = True
    page.crossing_budget = 3
    x_j = 48.26                                             # the fingers' pin ends, left column
    x_pull, x_buf = snap(x_j + 12 * GRID), snap(x_j + 25 * GRID)
    x_mid = snap(x_buf + 10 * GRID + 8 * GRID)                 # the buses between a buffer and its '245
    x_245 = snap(x_mid + 6 * GRID)
    x_out = snap(x_245 + 10 * GRID + 6 * GRID)
    x_edge = snap(x_out + 6 * GRID)
    # ---- A0-A7: '541, then the RP's '245; A2-A7 to the comparators ------------------------------
    top = 45.72
    for unit, nets, key, cap in ((1, design.ADDR[:8], 'U_AL', 'C_AL'), (2, design.ADDR[8:], 'U_AH', 'C_AH')):
        ypos = snap(top + (unit - 1) * 86.36)
        j_unit(page, 'J_S100', unit, design.BUS_NET_PIN[nets[0]], (x_j, ypos), value=unit == 1)
        pin_place(page, key, 1, 2, (x_buf, ypos), fields='above')
        for idx, net in enumerate(nets):
            bus_line(page, page.pin_end('J_S100', design.BUS_NET_PIN[net], unit), net, x_pull, x_buf)
        feet(page, key, cap, design.LOGIC_RAIL)
        taps = []
        if unit == 1:
            pin_place(page, 'U_RA', 1, 2, (x_245, ypos), fields='above')
            feet(page, 'U_RA', 'C_RA', design.RP_RAIL)
            members = []
        for idx, net in enumerate(nets):
            inner = design.b_of(net)
            pnt = npin(page, key, inner)
            if unit == 1:
                far = npin(page, 'U_RA', inner)
                name_in(page, pnt, inner)
                if idx < 2:
                    page.wire(pnt, far)
                else:
                    x_e = snap(x_mid - GRID)
                    page.wire(pnt, (x_e, pnt[1]), far)
                    taps.append(bus_tap(page, (x_e, pnt[1]), inner, x_mid, True))
                members.append((npin(page, 'U_RA', design.rp_of(inner)), design.rp_of(inner)))
            else:
                taps.append(page.entry(pnt, inner, x_mid, True))
        y_out = snap(ypos + 8 * 2 * GRID)
        page.bus((x_mid, min(pnt[1] for pnt in taps)), (x_mid, y_out), (x_edge, y_out)) if unit == 2 else \
            page.bus((x_mid, max(pnt[1] for pnt in taps)), (x_mid, snap(ypos - 4 * GRID)), (x_edge, snap(ypos - 4 * GRID)))
        name = 'B_A[2..7]' if unit == 1 else 'B_A[8..15]'
        page.hlabel(Pt(x_edge, y_out if unit == 2 else snap(ypos - 4 * GRID), 1, 0), name, 'R', 'output')
        if unit == 1:
            _top, bot = page.bus_group(members, x_out, upper=False)
            page.bus(bot, (x_edge, bot[1]))
            page.hlabel(Pt(x_edge, bot[1], 1, 0), 'RP_A[0..7]', 'R', 'output')
    # ---- DO0-DO7 straight into their '245 ----------------------------------------------------------
    ypos = snap(top + 2 * 86.36)
    j_unit(page, 'J_S100', 4, design.BUS_NET_PIN['BUS_DO0'], (x_j, ypos))
    pin_place(page, 'U_RD', 1, 2, (x_buf, ypos), fields='above')
    for net in design.DOUT:
        bus_line(page, page.pin_end('J_S100', design.BUS_NET_PIN[net], 4), net, x_pull, x_buf)
    feet(page, 'U_RD', 'C_RD', design.RP_RAIL)
    _top, bot = page.bus_group([(npin(page, 'U_RD', design.rp_of(net)), design.rp_of(net)) for net in design.DOUT], x_mid, upper=False)
    page.bus(bot, (x_edge, bot[1]))
    page.hlabel(Pt(x_edge, bot[1], 1, 0), 'RP_DO[0..7]', 'R', 'output')
    # ---- the status lines ---------------------------------------------------------------------------
    ypos = snap(top + 3 * 86.36)
    j_unit(page, 'J_S100', 3, design.BUS_NET_PIN['BUS_SINP'], (x_j, ypos))
    pin_place(page, 'U_SB', 1, 2, (x_buf, ypos), fields='above')
    for net in design.STATUS:
        bus_line(page, page.pin_end('J_S100', design.BUS_NET_PIN[net], 3), net, x_pull, x_buf)
        pnt = npin(page, 'U_SB', design.b_of(net))
        page.wire(pnt, (x_edge, pnt[1]))
        name_in(page, pnt, design.b_of(net))
        page.hlabel(Pt(x_edge, pnt[1], 1, 0), design.b_of(net), 'R', 'output')
    feet(page, 'U_SB', 'C_SB', design.LOGIC_RAIL)
    for kdx in range(4, 8):
        a_pad, y_pad = design.CH541[kdx]
        page.rail(page.pin_end('U_SB', a_pad), 'GND', 270)
        page.nc(page.pin_end('U_SB', y_pad))

    # ==== the right half ===============================================================================
    x_j = snap(x_edge + 32 * GRID)
    x_pull, x_buf = snap(x_j + 12 * GRID), snap(x_j + 26 * GRID)
    x_edge = snap(x_buf + 46 * GRID)
    # ---- the strobes through their Schmitt triggers; RESET* . POC* -------------------------------------
    ypos = 45.72
    j_unit(page, 'J_S100', 6, design.BUS_NET_PIN['BUS_RESET_N'], (x_j, ypos))
    outs = {}
    for kdx, (net, inner) in enumerate(design.STROBES):
        key = design.STROBE_PKGS[kdx // 2][0]
        pnt = page.pin_end('J_S100', design.BUS_NET_PIN[net], 6)
        pull = {'BUS_RESET_N': 'R_RESPU', 'BUS_POC_N': 'R_POCPU'}.get(net)
        page.label((snap(pnt[0] + 1.27), pnt[1]), net, 'R')
        page.wire(pnt, (x_pull, pnt[1]), (x_buf, pnt[1]))
        if pull:
            side_r(page, pull, (x_pull, pnt[1]), design.RP_RAIL, upper=False)
        else:
            side_res(page, *_PULL[net], (x_pull, pnt[1]), 'GND', show='left' if net == 'BUS_PDBIN' else False)
        dval = pin_place(page, key, kdx % 2 + 1, design.CH2G17[kdx % 2][0], (x_buf, pnt[1]), fields='above')
        second = dval['body']
        dval['fields'] = [(second[2] + 0.6, snap(second[1] - 1.27), 'left'), (second[2] + 0.6, snap(second[1] - 1.27), 'left')]
        dval['hide_fields'] = ('Value',)
        outs[inner] = page.pin_end(key, design.CH2G17[kdx % 2][1], kdx % 2 + 1)
    x_g = snap(x_buf + 22 * GRID)
    gate = pin_place(page, 'U_RST', 1, 1, (x_g, outs['RESET_S'][1]), fields='above')
    body = gate['body']
    gate['fields'] = [(body[2] - 1.27, snap(body[1] - 1.27), 'left'), (body[2] - 1.27, snap(body[3] + 2.54), 'left')]
    first, second = page.pin_end('U_RST', 1), page.pin_end('U_RST', 2)
    assert second[1] == outs['POC_S'][1]
    page.wire(outs['RESET_S'], first)
    page.wire(outs['POC_S'], second)
    name_in(page, outs['RESET_S'], 'RESET_S', 8.89)
    name_in(page, outs['POC_S'], 'POC_S', 8.89)
    rst = page.pin_end('U_RST', 4)
    page.wire(rst, (x_edge, rst[1]))
    page.hlabel(Pt(x_edge, rst[1], 1, 0), 'RST_N', 'R', 'output')
    vcc_cap(page, page.pin_end('U_RST', 5), 'C_RST', side=1)
    page.gnd(page.pin_end('U_RST', 3), GRID)
    for net in ('PSYNC', 'DBIN'):
        pnt = outs[net]
        y_p = snap(pnt[1] + 3 * GRID)
        x_t = snap(pnt[0] + (4 if net == 'PSYNC' else 2) * GRID)
        page.wire(pnt, (x_t, pnt[1]), (x_t, y_p), (x_edge, y_p))
        page.label((snap(x_t + 1.27), y_p), net, 'R')
        page.hlabel(Pt(x_edge, y_p, 1, 0), net, 'R', 'output')
    # PINTE, on its own finger, straight to the glue
    ypos = snap(ypos + 14 * GRID)
    j_unit(page, 'J_S100', 7, 28, (x_j, ypos))
    pnt = page.pin_end('J_S100', 28, 7)
    bus_line(page, pnt, 'BUS_PINTE', x_pull, x_edge)
    page.hlabel(Pt(x_edge, ypos, 1, 0), 'BUS_PINTE', 'R', 'output')
    spare_res(page, 'RN_P8', 4, (snap(x_pull + 14 * GRID), snap(ypos + 2 * GRID)), 'GND')
    # the two packages' supplies
    ypos = snap(ypos + 15 * GRID)
    for kdx, key in enumerate(('U_ST1', 'U_ST2')):
        dval = page.place(key, snap(x_pull + kdx * 18 * GRID), ypos, unit=3, fields='left')
        dval['hide_fields'] = ('Value',)
        vcc_cap(page, page.pin_end(key, 5, 3), 'C_' + key[2:])
        page.gnd(page.pin_end(key, 2, 3), GRID)
    # ---- DI0-DI7: from the RP through the '541 onto the bus ----------------------------------------------
    ypos = snap(ypos + 17 * GRID)
    j_unit(page, 'J_S100', 5, design.BUS_NET_PIN['BUS_DI7'], (x_j, ypos))
    pin_place(page, 'U_DI', 1, 18, (x_buf, ypos), fields='above')
    for net in design.DIN:
        pnt = page.pin_end('J_S100', design.BUS_NET_PIN[net], 5)
        page.wire(pnt, npin(page, 'U_DI', net))
        page.label((snap(pnt[0] + 1.27), pnt[1]), net, 'R')
    feet(page, 'U_DI', 'C_DI', design.LOGIC_RAIL)
    x_b = snap(x_buf + 10 * GRID + 8 * GRID)
    high, _bot = page.bus_group([(npin(page, 'U_DI', 'RP_DI%d' % idx), 'RP_DI%d' % idx) for idx in range(8)], x_b, upper=True)
    page.bus(high, (x_edge, high[1]))
    page.hlabel(Pt(x_edge, high[1], 1, 0), 'RP_DI[0..7]', 'R', 'input')
    for kdx, net in enumerate(('DI_OE2_N', 'DI_OE1_N')):
        pnt = npin(page, 'U_DI', net)
        y_e = snap(pnt[1] + (1 + kdx) * GRID)
        page.wire(pnt, (pnt[0], y_e), (x_edge, y_e))
        page.label((snap(x_b + 1.27), y_e), net, 'R')
        page.hlabel(Pt(x_edge, y_e, 1, 0), net, 'R', 'input')
    tee = (snap(x_b + 12 * GRID), snap(ypos + 6 * GRID))
    page.rail(tee, design.LOGIC_RAIL, 0)
    fit(page, 'C_DIBULK', 1, tee, {1: NORTH}, fields='right')
    page.gnd(page.pin_end('C_DIBULK', 2))
    # ---- PRDY, PHANTOM*, INT*: open drain, pulled low only ------------------------------------------------
    ypos = snap(ypos + 31 * GRID)
    j_unit(page, 'J_S100', 8, design.BUS_NET_PIN['BUS_PRDY'], (x_j, ypos))
    for kdx, (net, ctl) in enumerate((('BUS_PRDY', 'WAIT_N'), ('BUS_PHANTOM_N', 'PHAN_N'), ('BUS_INT_N', 'INT_PULL_N'))):
        pnt = page.pin_end('J_S100', design.BUS_NET_PIN[net], 8)
        dval = pin_place(page, 'U_OD', kdx + 1, design.CH07[kdx][1], (x_buf, pnt[1]))
        second = dval['body']
        dval['fields'] = [(second[2] + 0.6, snap(second[1] - 1.27), 'left')] * 2
        dval['hide_fields'] = ('Value',)
        out, ain = page.pin_end('U_OD', design.CH07[kdx][1], kdx + 1), page.pin_end('U_OD', design.CH07[kdx][0], kdx + 1)
        page.label((snap(pnt[0] + 1.27), pnt[1]), net, 'R')
        if net == 'BUS_INT_N':
            fit(page, 'JP_INT', 2, (snap(pnt[0] + 8 * GRID), pnt[1]), {2: WEST}, fields='below')
            page.wire(pnt, page.pin_end('JP_INT', 2))
            page.wire(page.pin_end('JP_INT', 1), out)
            page.label((snap(page.pin_end('JP_INT', 1)[0] + 1.27), pnt[1]), 'INT_HOOK', 'R')
            x_r = snap(ain[0] + 8 * GRID)
            page.wire(ain, (x_r, ain[1]), (x_edge, ain[1]))
            side_r(page, 'R_INT', (x_r, ain[1]), design.RP_RAIL, upper=False)
        else:
            page.wire(pnt, out)
            page.wire(ain, (x_edge, ain[1]))
        name_in(page, ain, ctl, 6 * GRID if net != 'BUS_INT_N' else 1.27)
        page.hlabel(Pt(x_edge, ain[1], 1, 0), ctl, 'R', 'input')
    # the package's spares and supply
    ypos = snap(ypos + 17 * GRID)
    for kdx in range(3, 6):
        a_pad, y_pad = design.CH07[kdx]
        dval = pin_place(page, 'U_OD', kdx + 1, y_pad, (snap(x_buf + (kdx - 3) * 14 * GRID), ypos))
        second = dval['body']
        dval['fields'] = [(second[0], snap(second[1] - 1.27), 'left')] * 2
        dval['hide_fields'] = ('Value',)
        page.nc(page.pin_end('U_OD', y_pad, kdx + 1))
        page.rail(page.pin_end('U_OD', a_pad, kdx + 1), 'GND', 90)
    dval = page.place('U_OD', snap(x_buf + 44 * GRID), ypos, unit=7, fields='left')
    dval['hide_fields'] = ('Value',)
    vcc_cap(page, page.pin_end('U_OD', 14, 7), 'C_OD', side=-1)
    page.gnd(page.pin_end('U_OD', 7, 7), GRID)
    # ---- the jumpered grounds, the supply, the fingers left alone --------------------------------------------
    j_unit(page, 'J_S100', 9, 20, (x_j, ypos))
    for num in (20, 53, 70):
        pnt = page.pin_end('J_S100', num, 9)
        fit(page, 'JP_G%d' % num, 1, (snap(pnt[0] + 8 * GRID), pnt[1]), {1: WEST}, fields='above')
        dval = page.placed[(design.KEY['JP_G%d' % num], 1)]
        far = page.pin_end('JP_G%d' % num, 2)
        dval['fields'] = [(snap(far[0] + 9 * GRID), pnt[1], 'left'), (snap(far[0] + 12 * GRID), pnt[1], 'left')]
        page.wire(pnt, page.pin_end('JP_G%d' % num, 1))
        page.label((snap(pnt[0] + 1.27), pnt[1]), 'BUS_GND%d' % num, 'R')
        elem = page.stub(far, GRID)
        page.rail(elem, 'GND', 90)
    ypos = snap(ypos + 12 * GRID)
    j_unit(page, 'J_S100', 10, 1, (x_j, ypos))
    first, second = page.pin_end('J_S100', 1, 10), page.pin_end('J_S100', 51, 10)
    x_t = snap(first[0] + 2 * GRID)
    page.wire(first, (x_t, first[1]), (x_t, snap(first[1] - GRID)))
    page.wire(second, (x_t, second[1]), (x_t, first[1]))
    page.rail((x_t, snap(first[1] - GRID)), 'BUS_8V', 0)
    first, second = page.pin_end('J_S100', 50, 10), page.pin_end('J_S100', 100, 10)
    page.wire(first, (x_t, first[1]), (x_t, second[1]), (x_t, snap(second[1] + GRID)))
    page.wire(second, (x_t, second[1]))
    page.rail((x_t, snap(second[1] + GRID)), 'GND', 0)
    x_nc = snap(x_edge + 22 * GRID)
    for unit, y_nc in ((11, 60.96), (12, 142.24)):
        j_unit(page, 'J_S100', unit, J_UNITS[unit][0], (x_nc, y_nc))
        ncs(page, 'J_S100', unit)
    page.text((snap(x_pull + 22 * GRID), snap(ypos - 2 * GRID)),
              'Every line the card hears meets a TTL-threshold part with no clamp to its supply, one load a line, and a\n'
              '330k pull-down (RESET* and POC*: pull-up), so it is defined on the bench with no machine round it.\n'
              'Pins 20, 53 and 70 are 0V in IEEE 696 but UNPROT, SSW DSB and PROT on an Altair 8800 or IMSAI 8080:\n'
              'their jumpers ship open, as does INT*\'s.  DI0-DI7: 24 mA, on only inside a decoded read with bus power.\n'
              'PRDY and PHANTOM* are pulled low only; the CPU board or the terminator pulls them up.')
    page.center()
    return page


# =========================================================================
def options(page, x_sr, x_e, y_2, y_3):
    """The option switches the RP reads (decode): ON = +5 V = 1, 10k down.  The console pair on U_SR2's last two inputs,
    PHANTOM and power-on jump on U_SR3's first two and on to the glue with the boot-page switch, and the spare."""
    def switch(unit, ypos):
        dval = pin_place(page, 'SW_OPT', unit, unit, (snap(x_sr - 15 * GRID), ypos), mirror='y')
        far = page.pin_end('SW_OPT', 17 - unit, unit)
        dval['fields'] = [(snap(far[0] - 6 * GRID), ypos, 'right')] * 2
        dval['hide_fields'] = ('Value',)
        return page.pin_end('SW_OPT', unit, unit), far
    for net, unit, rkey, x_t in (('CON0', 6, 'R_CON0', snap(x_sr - 7 * GRID)), ('CON1', 7, 'R_CON1', snap(x_sr - 12 * GRID))):
        pnt = npin(page, 'U_SR2', net)
        near, far = switch(unit, pnt[1])
        page.rail(far, design.LOGIC_RAIL, 90)
        page.wire(near, (x_t, pnt[1]), pnt)
        name_in(page, pnt, net)
        y_r = snap(pnt[1] + (3 if net == 'CON0' else 2) * GRID)
        fit(page, rkey, 1, (x_t, y_r), {1: NORTH}, fields='right')
        page.wire((x_t, pnt[1]), page.pin_end(rkey, 1))
        page.gnd(page.pin_end(rkey, 2))
    y_f = snap(y_3 + 19 * GRID)
    for idx, (net, unit, r_unit) in enumerate((('POJ_EN', 5, 3), ('PHAN_EN', 4, 2), ('BOOT_EN', 3, 1))):
        y_o = snap(y_f + idx * 4 * GRID)
        x_r = snap(x_sr + 4 * GRID)
        if net == 'BOOT_EN':
            near, far = switch(unit, y_o)
            page.wire(near, (x_r, y_o), (x_e, y_o))
            page.label((snap(near[0] + 1.27), y_o), net, 'R')
        else:
            pnt = npin(page, 'U_SR3', net)
            near, far = switch(unit, pnt[1])
            x_t = snap(x_sr - (7 if net == 'POJ_EN' else 12) * GRID)
            page.wire(near, (x_t, pnt[1]), pnt)
            name_in(page, pnt, net)
            page.wire((x_t, pnt[1]), (x_t, y_o), (x_r, y_o), (x_e, y_o))
        page.rail(far, design.LOGIC_RAIL, 90)
        dval = side_res(page, 'RN_D6', r_unit, (x_r, y_o), 'GND', show=net == 'BOOT_EN')
        page.hlabel(Pt(x_e, y_o, 1, 0), net, 'R', 'output')
    near, far = switch(8, snap(y_f + 12 * GRID))
    page.nc(near)
    page.nc(far)
    spare_res(page, 'RN_D6', 4, (snap(x_sr + 4 * GRID), snap(y_f + 12 * GRID)), 'GND')



@sheet('decode')
def decode(page):
    """The four blocks' address compares, one row each, left to right: the address from s100-bus along the top of the row,
    the switches under it, straight across into the comparator's Q side; the bank's bus on to the read-back registers on
    the right.  The two spare pairs of each I/O comparator qualify it: IOQ = 1, sINTA = 0."""
    page.wired = True
    page.crossing_budget = 24
    x_l = 27.94                                                    # the sheet's left edge: ports
    x_tb, x_ioq, x_int = snap(x_l + 6 * GRID), snap(x_l + 9 * GRID), snap(x_l + 11 * GRID)
    x_rail = snap(x_l + 15 * GRID)
    x_sw = snap(x_rail + 2 * GRID)                                  # the switches' supply ends
    x_bus = snap(x_sw + 12 * GRID)
    x_pb = snap(x_bus + 4 * GRID)
    x_cmp = snap(x_bus + 9 * GRID)
    x_o = snap(x_cmp + 10 * GRID + 7 * GRID)
    x_sr = snap(x_o + 50 * GRID)
    rows = {'U_CFDC': 40.64, 'U_CSIO': 121.92, 'U_CPIPE': 203.2, 'U_CPAGE': 284.48}
    bank = {'U_CSIO': ('SW_SIO', 'SIO_A[2..7]'), 'U_CPIPE': ('SW_PIPE', 'PIPE_A[2..7]'), 'U_CPAGE': ('SW_PAGE', 'PAGE_A[8..15]')}
    down = {}
    for kdx in range(5):
        for unit in range(1, 5):
            down[design.BY_KEY['RN_D%d' % (kdx + 1)].pins[str(unit)]] = ('RN_D%d' % (kdx + 1), unit)
    bank_end = {}
    trunk = []
    for key, ypos in rows.items():
        pin_place(page, key, 1, 2, (x_cmp, ypos), fields='above')
        part = design.BY_KEY[key]
        out = page.pin_end(key, 19)
        page.wire(out, (x_o, out[1]))
        page.hlabel(Pt(x_o, out[1], 1, 0), part.pins['19'], 'R', 'output')
        feet(page, key, 'C_' + key[2:], design.LOGIC_RAIL)
        # the bus side: the address on a branch along the top of the row, down onto the P pins
        addr = [(page.pin_end(key, p_pad), part.pins[str(p_pad)]) for p_pad, _unused in design.CH688
                if part.pins[str(p_pad)].startswith('B_A')]
        high, _low = page.bus_group(addr, x_pb, upper=True)
        y_b = high[1]
        if key == 'U_CPAGE':
            page.bus((x_l, y_b), (x_pb, y_b))
            page.hlabel(Pt(x_l, y_b, -1, 0), 'B_A[8..15]', 'L', 'input')
        else:
            page.bus((x_tb, y_b), (x_pb, y_b))
            trunk.append(y_b)
            for net, x_t in (('IOQ', x_ioq), ('B_SINTA', x_int)):
                page.wire((x_t, npin(page, key, net)[1]), npin(page, key, net))
                page.label((snap(x_bus - 6 * GRID), npin(page, key, net)[1]), net, 'R')
        # the switch side
        if key in bank:
            sw_key, bus = bank[key]
            nets = design.DIP[sw_key]
            pts, tops = [], []
            for unit, net in enumerate(nets, 1):
                pnt = npin(page, key, net)
                pts.append(page.entry(pnt, net, x_bus, False))
                num = len(nets)
                dval = pin_place(page, sw_key, unit, unit, (snap(x_sw + 5 * GRID), pnt[1]), mirror='y')
                if unit == 1:
                    dval['fields'] = [(snap(x_rail + 2 * GRID), snap(pnt[1] - 1.5 * GRID), 'left'), (snap(x_rail + 5 * GRID), snap(pnt[1] - 1.5 * GRID), 'left')]
                else:
                    dval['hide_fields'] = ('Reference', 'Value')
                near, far = page.pin_end(sw_key, unit, unit), page.pin_end(sw_key, 2 * num + 1 - unit, unit)
                pts.append(page.entry(near, net, x_bus, False))
                page.wire(far, (x_rail, far[1]))
                tops.append(far[1])
            for y_1, y_2 in zip(tops, tops[1:]):
                page.wire((x_rail, y_1), (x_rail, y_2))
            page.wire((x_rail, tops[0]), (x_rail, snap(tops[0] - GRID)))
            page.rail((x_rail, snap(tops[0] - GRID)), design.LOGIC_RAIL, 0)
            y_r, grounds = snap(tops[-1] + 3 * GRID), []
            for idx, net in enumerate(nets):
                rkey, unit = down[net]
                dval = fit(page, rkey, unit, (snap(x_sw + 5 * GRID), snap(y_r + idx * GRID)), {unit: EAST}, unit=unit)
                near, far = page.pin_end(rkey, unit, unit), page.pin_end(rkey, 9 - unit, unit)
                dval['hide_fields'] = ('Reference', 'Value')
                if unit == 1 or idx == 0:
                    dval['hide_fields'] = ('Value',)
                    dval['fields'] = [(snap(x_rail - GRID), near[1], 'right')] * 2
                pts.append(page.entry(near, net, x_bus, False))
                page.wire(far, (x_rail, far[1]))
                grounds.append(far[1])
            for y_1, y_2 in zip(grounds, grounds[1:]):
                page.wire((x_rail, y_1), (x_rail, y_2))
            page.wire((x_rail, grounds[-1]), (x_rail, snap(grounds[-1] + GRID)))
            page.rail((x_rail, snap(grounds[-1] + GRID)), 'GND', 0)
            y_e = snap(max(pnt[1] for pnt in pts) + GRID)
            page.bus((x_bus, min(pnt[1] for pnt in pts)), (x_bus, y_e))
            bank_end[key] = (x_bus, y_e)
            if key == 'U_CSIO':                              # its bus ends here; the other two are named on the way out
                page.label((x_bus, y_e), bus, 'D')
    # the trunks of the three I/O rows
    page.bus((x_l, trunk[0]), (x_tb, trunk[0]), (x_tb, trunk[-1]))
    page.hlabel(Pt(x_l, trunk[0], -1, 0), 'B_A[2..7]', 'L', 'input')
    for net, x_t in (('IOQ', x_ioq), ('B_SINTA', x_int)):
        yvals = [npin(page, key, net)[1] for key in ('U_CFDC', 'U_CSIO', 'U_CPIPE')]
        page.wire((x_l, yvals[0]), (x_t, yvals[0]))
        page.wire((x_t, yvals[0]), (x_t, yvals[1]), (x_t, yvals[2]))
        page.hlabel(Pt(x_l, yvals[0], -1, 0), net, 'L', 'input')
    # the FDC's address is fixed: 000010, ports 08h-0Bh; every comparator's fixed Q pins
    for key in ('U_CFDC', 'U_CSIO', 'U_CPIPE'):
        part = design.BY_KEY[key]
        for _unused, q_pad in design.CH688:
            net = part.pins[str(q_pad)]
            if net in ('GND', design.LOGIC_RAIL):
                page.rail(page.pin_end(key, q_pad), net, 270 if net == 'GND' else 90)
    # the enables: FDC and 2SIO by their option switches (closed = GND = decoded), the page by ROM_ON
    for key, net, unit, rkey in (('U_CFDC', 'FDC_EN_N', 1, 'R_FDCEN'), ('U_CSIO', 'SIO_EN_N', 2, 'R_SIOEN')):
        pnt = npin(page, key, net)
        y_e = snap(pnt[1] + 2 * GRID)
        x_s = snap(pnt[0] + 14 * GRID)
        x_t = snap(pnt[0] + 6 * GRID)
        page.wire(pnt, (pnt[0], y_e), (x_t, y_e), (x_s, y_e))
        page.label((snap(pnt[0] + 1.27), y_e), net, 'R')
        fit(page, rkey, 2, (x_t, snap(y_e - GRID)), {2: SOUTH}, fields='right')
        page.wire((x_t, y_e), page.pin_end(rkey, 2))
        page.sup(page.pin_end(rkey, 1), design.LOGIC_RAIL)
        dval = pin_place(page, 'SW_OPT', unit, unit, (x_s, y_e))
        second = dval['body']
        dval['fields'] = [(second[0], snap(second[3] + 1.27), 'left'), (snap(second[0] + 3 * GRID), snap(second[3] + 1.27), 'left')]
        page.rail(page.pin_end('SW_OPT', 17 - unit, unit), 'GND', 90)
    pnt = npin(page, 'U_CPAGE', 'ROMON_N')
    y_e = snap(pnt[1] + 2 * GRID)
    page.wire(pnt, (pnt[0], y_e), (x_o, y_e))
    page.hlabel(Pt(x_o, y_e, 1, 0), 'ROMON_N', 'R', 'input')
    # ---- the switches read back: U_SR1's Q7 first out, U_SR2 and U_SR3 behind it ----------------------------------
    y_sr = {1: 71.12, 2: 144.78, 3: 218.44}
    x_sb = snap(x_sr - 28 * GRID)
    x_e = snap(x_sr + 10 * GRID + 14 * GRID)
    for kdx, ypos in y_sr.items():
        pin_place(page, 'U_SR%d' % kdx, 1, 6, (x_sr, ypos), fields='above')
        feet(page, 'U_SR%d' % kdx, 'C_SR%d' % kdx, design.LOGIC_RAIL)
        page.nc(page.pin_end('U_SR%d' % kdx, 7))
    member = lambda kdx, pre: [(page.pin_end('U_SR%d' % kdx, pad), net) for pad, net in
                               zip(design.PIN165, design.READBACK[8 * (kdx - 1):8 * kdx]) if net.startswith(pre)]
    # the pipe bank's bus: under its row, right, up to U_SR1's first six
    pts = [page.entry(pnt, net, x_sb, True) for pnt, net in member(1, 'PIPE')]
    x_p, y_p = bank_end['U_CPIPE']
    x_v = snap(x_sb - 3 * GRID)
    page.bus((x_sb, max(pnt[1] for pnt in pts)), (x_sb, min(pnt[1] for pnt in pts)), (x_v, min(pnt[1] for pnt in pts)), (x_v, y_p), (x_p, y_p))
    page.label((snap(x_v - 12 * GRID), y_p), 'PIPE_A[2..7]', 'R')
    pts = [page.entry(pnt, net, x_sb, False) for pnt, net in member(1, 'PAGE') + member(2, 'PAGE')]
    x_p, y_p = bank_end['U_CPAGE']
    y_hi, y_lo = min(pnt[1] for pnt in pts), max(pnt[1] for pnt in pts)
    page.bus((x_sb, y_hi), (x_sb, y_lo), (x_sb, y_p), (x_p, y_p))
    page.label((snap(x_v - 12 * GRID), y_p), 'PAGE_A[8..15]', 'R')
    options(page, x_sr, x_e, y_sr[2], y_sr[3])
    # the serial side: each register's Q7 into the one before it; load and clock to all three
    x_d, x_ld, x_ck = (snap(x_sr + 10 * GRID + num * GRID) for num in (2, 4, 6))
    for kdx in (1, 2):
        first, second = page.pin_end('U_SR%d' % kdx, 10), page.pin_end('U_SR%d' % (kdx + 1), 9)
        page.wire(first, (x_d, first[1]), (x_d, second[1]), second)
        page.label((x_d, snap(second[1] - 3 * GRID)), design.BY_KEY['U_SR%d' % kdx].pins['10'], 'U')
    page.rail(page.pin_end('U_SR3', 10), 'GND', 90)
    pnt = page.pin_end('U_SR1', 9)
    page.wire(pnt, (x_e, pnt[1]))
    page.hlabel(Pt(x_e, pnt[1], 1, 0), 'DIP_Q', 'R', 'output')
    for num, net, x_t in ((1, 'DIP_LD', x_ld), (2, 'DIP_CK', x_ck)):
        ends = [page.pin_end('U_SR%d' % kdx, num) for kdx in (1, 2, 3)]
        page.wire(ends[0], (x_t, ends[0][1]), (x_e, ends[0][1]))
        page.hlabel(Pt(x_e, ends[0][1], 1, 0), net, 'R', 'input')
        page.wire((x_t, ends[0][1]), (x_t, ends[1][1]), (x_t, ends[2][1]))
        for pnt in ends[1:]:
            page.wire(pnt, (x_t, pnt[1]))
    for pad, net in zip(design.PIN165, design.READBACK[16:]):
        if net == 'GND':
            page.rail(page.pin_end('U_SR3', pad), 'GND', 270)
    page.text((x_sr - 27 * GRID, 40.64),
              'Every address and option switch: ON = 1.  Read back first bit out first: pipe A2-A7, page A8-A15,\n'
              'console type (2), PHANTOM, power-on jump (docs/s100_card.h).  Shipped: pipe A0h, 2SIO 14h, page FFh.\n'
              'The FDC and 2SIO switches close their comparators\' G* to ground; open, the block is not decoded.')
    page.center()
    return page


# =========================================================================
@sheet('glue')
def glue(page):
    """s100_glue.h in gates, left to right: what the bus and the switches say in, the block decode, the wait state, out to
    the bus drivers and the RP.  The gates stand in columns, joined through channels (sch_route.py)."""
    import sch_route as sch_route
    page.wired = True
    x_port = 45.72
    x_0 = snap(x_port + 14 * GRID)
    widths = [22, 22, 21, 21, 20, 19, 17, 17]                        # the channels, in tracks
    cols, chans, xpos = [], [], x_0
    for kdx, width in enumerate(widths):
        chans.append((xpos, snap(xpos + width * GRID)))
        cols.append(snap(xpos + (width + 3) * GRID))             # a gate column's center
        xpos = snap(xpos + (width + 6) * GRID)
    nets = {}
    term = lambda net, chan, ypos, side: nets.setdefault(net, []).append((chan, snap(ypos), side))

    def quad(key, unit, col, ypos):
        pad = _out_pad(key, unit)
        ins, out = gate(page, key, unit, (snap(cols[col] + 3 * GRID), ypos), fields='above')
        dval = page.placed[(design.KEY[key], unit)]
        second = dval['body']
        dval['fields'] = [(second[0], snap(second[1] - 1.27), 'left')] * 2
        dval['hide_fields'] = ('Value',)
        for net, pnts in ins.items():
            for pnt in pnts:
                term(net, col, pnt[1], 'R')
        term(design.BY_KEY[key].pins[pad], col + 1, out[1], 'L')

    def flop(key, unit, col, ypos):
        pads = {1: (2, 3, 1, 4, 5, 6), 2: (12, 11, 13, 10, 9, 8)}[unit]
        pin_place(page, key, unit, pads[1], (snap(cols[col] - 3 * GRID), ypos))
        dval = page.placed[(design.KEY[key], unit)]
        second = dval['body']
        dval['fields'] = [(second[2] + 0.6, snap(second[1] - 1.27), 'left')] * 2
        dval['hide_fields'] = ('Value',)
        part = design.BY_KEY[key]
        ends = {num: page.pin_end(key, num, unit) for num in pads}
        page.rail(ends[pads[3]], design.LOGIC_RAIL, 0)
        for num in pads[:2]:
            net = part.pins[str(num)]
            if net == design.LOGIC_RAIL:
                page.rail(ends[num], net, 0)
            else:
                term(net, col, ends[num][1], 'R')
        clr = ends[pads[2]]
        y_c = snap(clr[1] + GRID)
        page.wire(clr, (clr[0], y_c), (chans[col][1], y_c))
        term(part.pins[str(pads[2])], col, y_c, 'R')
        for num in pads[4:]:
            net = part.pins[str(num)]
            if net is None:
                page.nc(ends[num])
            else:
                term(net, col + 1, ends[num][1], 'L')

    def pad(key, col, ypos):
        fit(page, key, 1, (chans[col][1], ypos), {1: WEST}, fields='right')
        dval = page.placed[(design.KEY[key], 1)]
        dval['fields'] = [(snap(chans[col][1] + 2.0 * GRID), snap(ypos - 1.27), 'left')] * 2
        dval['hide_fields'] = ('Value',)
        term(design.BY_KEY[key].pins['1'], col, ypos, 'R')

    base = 48.26
    row = lambda num: snap(base + num * 2 * GRID)                # rows 5.08 apart; a gate's inputs sit half way between
    for unit_of, col, num in ((('U_N1', 1), 0, 0), (('U_OR', 1), 0, 3), (('U_OR', 2), 0, 6), (('U_AND', 4), 0, 19),
                              (('U_N3', 4), 0, 22), (('U_N3', 3), 0, 25), (('U_AND', 1), 1, 1), (('U_N1', 2), 1, 9),
                              (('U_AND', 3), 1, 14), (('U_N1', 3), 2, 5), (('U_N2', 2), 2, 14), (('U_AND', 2), 3, 7),
                              (('U_N2', 1), 3, 11), (('U_N2', 3), 3, 15), (('U_OR', 3), 3, 22), (('U_N1', 4), 4, 8),
                              (('U_N2', 4), 5, 12), (('U_N3', 2), 5, 5), (('U_N3', 1), 6, 11)):
        quad(unit_of[0], unit_of[1], col, row(num))
    flop('U_FF2', 1, 0, snap(row(10) + GRID))
    flop('U_FF2', 2, 0, snap(row(14) + 2 * GRID))
    flop('U_FF1', 1, 1, snap(row(19) + GRID))
    pad('TP_PAGE_N', 3, row(3))
    pad('TP_ARM', 3, row(18))
    pad('TP_DECODE', 5, row(9))
    pad('TP_WAITQ', 7, row(4))
    # ---- the '245 to the RP, last on the right ------------------------------------------------------------
    y_rs = row(9)
    x_rs = snap(chans[7][1] + 5 * GRID)                           # its capacitor stands left of it
    pin_place(page, 'U_RS', 1, 2, (x_rs, y_rs), fields='above')
    feet(page, 'U_RS', 'C_RS', design.RP_RAIL)
    x_end = snap(x_rs + 10 * GRID + 16 * GRID)
    part = design.BY_KEY['U_RS']
    for a_pad, b_pad in design.CH245:
        pnt = page.pin_end('U_RS', a_pad)
        term(part.pins[str(a_pad)], 7, pnt[1], 'R')
        page.wire((chans[7][1], pnt[1]), pnt)
        out = page.pin_end('U_RS', b_pad)
        net = part.pins[str(b_pad)]
        page.wire(out, (x_end, out[1]))
        name_in(page, out, net)
        page.hlabel(Pt(x_end, out[1], 1, 0), net, 'R', 'output')
    # ---- the ports: in on the left, out on the right ---------------------------------------------------------
    ports = [('B_SINTA', 0), ('B_SINP', 2), ('B_SOUT', 3.5), ('B_SMEMR', 5), ('PGEQ_N', 7), ('BOOT_EN', 9), ('ROMOFF_N', 11),
             ('POJ_EN', 13), ('POJCLR_N', 15), ('FDC_N', 17), ('PIPE_N', 18), ('SIO_N', 19), ('PSYNC', 20), ('WAITCLR_N', 21.5),
             ('RST_N', 23.5), ('PHAN_EN', 24.5), ('DBIN', 25.5), ('DIP_Q', 31), ('BUS_PINTE', 32)]
    pulls = {'WAITCLR_N': 'R_WCLR', 'ROMOFF_N': 'R_ROFF', 'POJCLR_N': 'R_POJC'}
    for net, num in ports:
        ypos = snap(row(0) + round(num * 2) * GRID)
        page.hlabel(Pt(x_port, ypos, -1, 0), net, 'L', 'input')
        if net in pulls:
            x_t = snap(x_port + GRID)
            page.wire((x_port, ypos), (x_t, ypos), (x_0, ypos))
            dval = side_r(page, pulls[net], (x_t, ypos), design.RP_RAIL, upper=False)
            dval['fields'] = [(snap(x_port - 5 * GRID), snap(ypos + GRID), 'right'), (snap(x_port - 0.5 * GRID), snap(ypos + GRID), 'right')]
        else:
            page.wire((x_port, ypos), (x_0, ypos))
        term(net, 0, ypos, 'L')
    # BUS_PWR: the bus's +8 V sensed, 100k / 47k, filtered
    y_p = snap(row(28))
    x_n = snap(x_port + 2 * GRID)
    fit(page, 'R_BPH', 2, (x_n, snap(y_p - GRID)), {2: SOUTH}, fields='left')
    page.sup(page.pin_end('R_BPH', 1), 'BUS_8V_F')
    fit(page, 'R_BPL', 1, (x_n, snap(y_p + GRID)), {1: NORTH}, fields='left')
    page.gnd(page.pin_end('R_BPL', 2))
    page.wire(page.pin_end('R_BPH', 2), (x_n, y_p), page.pin_end('R_BPL', 1))
    x_c = snap(x_n + 5 * GRID)
    page.wire((x_n, y_p), (x_c, y_p), (x_0, y_p))
    tee_cap(page, 'C_BP', (x_c, y_p))
    term('BUS_PWR', 0, y_p, 'L')
    for net, num in (('IOQ', 0), ('DI_OE1_N', 2), ('ROMON_N', 5), ('WAIT_N', 25), ('PHAN_N', 27), ('DI_OE2_N', 29)):
        ypos = row(num)
        x_h = x_end
        page.wire((chans[7][1], ypos), (x_h, ypos))
        page.hlabel(Pt(x_h, ypos, 1, 0), net, 'R', 'output')
        term(net, 7, ypos, 'R')
    rows = {kdx: sch_route.free_rows(page, chans[kdx][1], chans[kdx + 1][0], row(-3), row(33)) for kdx in range(7)}
    where, lanes = sch_route.route(page, chans, nets, rows, seed=int(os.environ.get('GLUE_SEED', '7')), steps=int(os.environ.get('GLUE_STEPS', '90000')))
    for net, tracks in where.items():                         # each net named once, at its first run
        if net in dict(ports) or net in ('IOQ', 'ROMON_N', 'DI_OE1_N', 'DI_OE2_N', 'WAIT_N', 'PHAN_N'):
            continue
        chan, ypos, side = next(item for item in sorted(nets[net]) if item[2] == 'L')
        page.label((snap(chans[chan][0]), ypos), net, 'R')
    # ---- the packages' supplies and spares, along the foot ----------------------------------------------------
    y_s = row(39)
    x_s = snap(x_port + 6 * GRID)
    for key, unit in (('U_OR', 5), ('U_AND', 5), ('U_N1', 5), ('U_N2', 5), ('U_N3', 5), ('U_FF1', 3), ('U_FF2', 3)):
        page.place(key, x_s, y_s, unit=unit, fields='left')
        vcc_cap(page, page.pin_end(key, 14, unit), 'C_' + key[2:], rail=design.LOGIC_RAIL)
        page.gnd(page.pin_end(key, 7, unit), GRID)
        x_s = snap(x_s + 18 * GRID)
    page.rail((x_s, snap(y_s - 2 * GRID)), design.LOGIC_RAIL, 0)
    fit(page, 'C_GLBULK', 1, (x_s, snap(y_s - 2 * GRID)), {1: NORTH}, fields='right')
    page.gnd(page.pin_end('C_GLBULK', 2))
    x_s = snap(x_s + 15 * GRID)
    ins, out = gate(page, 'U_OR', 4, (snap(x_s + 6 * GRID), y_s))
    page.placed[(design.KEY['U_OR'], 4)]['hide_fields'] = ('Value',)
    for pnt in ins['GND']:
        page.rail(pnt, 'GND', 270)
    page.nc(out)
    x_s = snap(x_s + 16 * GRID)
    pin_place(page, 'U_FF1', 2, 11, (x_s, y_s))
    dval = page.placed[(design.KEY['U_FF1'], 2)]
    dval['fields'] = [(snap(dval['body'][2] + 1.27), snap(dval['body'][1] - 1.27), 'left')] * 2
    dval['hide_fields'] = ('Value',)
    for num, turn in ((12, 270), (11, 270), (10, 0), (13, 180)):
        page.rail(page.pin_end('U_FF1', num, 2), design.BY_KEY['U_FF1'].pins[str(num)], turn)
    for num in (9, 8):
        page.nc(page.pin_end('U_FF1', num, 2))
    page.text((x_port, row(45)),
              'pico/s100 s100_glue.h, term for term (tools/audit/bus_logic.py runs these gates against it):\n'
              'IOQ = sINP + sOUT and sINTA = 0 qualify the three I/O comparators (sheet decode).\n'
              'PAGE = sMEMR . /sINTA . (A8-A15 match while ROM_ON, or POJ_ARMED); DECODE = PAGE + FDC + PIPE + 2SIO.\n'
              'BLK1 BLK0: 3 page, 2 FDC, 0 pipe, 1 2SIO, the page first.\n'
              'ARM: set by the rise of pSYNC, cleared by the RP (WAITCLR_N) or reset; WAIT = ARM . DECODE pulls PRDY.\n'
              'DI on: DECODE . (sINP + sMEMR), and pDBIN . bus power, one enable each on the 74ACT541.\n'
              'ROM_ON and POJ_ARMED take their switches as reset ends; the RP clears them (ROMOFF_N, POJCLR_N).')
    page.crossing_budget = 95
    page.center()
    return page


# =========================================================================
@sheet('rp-core')
def rp_core(page):
    """The RP2354B: its GPIO units on the left (rp_gpio), taking the buses and lines from s100-bus, decode and glue; its core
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
    """The RP's GPIO units left of its core, in the order of the bus groups: the buses and lines land on their left sides;
    unit 5 has the LED, the debug-UART pads and the spares on its right."""
    UNIT = 'U_RP'
    x_g = 119.38                                 # the GPIO units' left pin ends
    x_b = snap(x_g - 6 * GRID)                      # the buses
    x_l = snap(x_g - 14 * GRID)                     # where everything arrives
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
    for units, name, shape in (((1,), 'RP_DO[0..7]', 'input'), ((2,), 'RP_A[0..7]', 'input'), ((4,), 'RP_DI[0..7]', 'output')):
        members = [(pnt, num) for pnt, num in gpins(units) if num.startswith(name.split('[')[0])]
        top, bot = page.bus_group(members, x_b, upper=True)
        page.bus(top, (x_l, top[1]))
        page.hlabel(Pt(x_l, top[1], -1, 0), name, 'L', shape)
    outs = ('WAITCLR_N', 'DIP_LD', 'DIP_CK', 'ROMOFF_N', 'POJCLR_N', 'INT_PULL_N')
    for pnt, num in gpins((3,)):
        page.wire(pnt, (x_l, pnt[1]))
        page.label((snap(pnt[0] - 1.27), pnt[1]), num, 'L')
        page.hlabel(Pt(x_l, pnt[1], -1, 0), num, 'L', 'output' if num in outs else 'input')
    rp_misc(page, x_g, snap(ypos + 2 * GRID))


def rp_misc(page, x_5v, y_5v):
    """RP unit 5: the LED, the debug-UART pads, the spares."""
    UNIT = 'U_RP'
    pin_place(page, UNIT, 5, design.RP_GPIO_PIN[44], (snap(x_5v + 10 * GRID), y_5v), fields='abovebelow')
    dval = page.placed[(design.KEY[UNIT], 5)]
    unit_box = dval['body']
    dval['fields'] = [(unit_box[0], snap(unit_box[1] - 1.27), 'left'), (unit_box[0], snap(unit_box[3] + 2.54), 'left')]
    dval['hide_fields'] = ('Value',)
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
    dval = page.place(UNIT, 190.5, 127.0, fields='abovebelow')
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
    # ---- the RP2354B's controls and USB, straight in from the left -------------------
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
    # ---- the GPIO LEDs (active low: the pin sinks, the anode on +3V3 through 1k) and button B, out right ---------
    x_led = snap(xpos + 43.18)
    for num, dkey, rkey, net in ((38, 'D_WIFI', 'R_LWIFI', 'LED_WIFI'), (39, 'D_BUS', 'R_LBUS', 'LED_BUS')):
        pnt = pin(num)
        dval = fit(page, dkey, 1, (x_led, pnt[1]), {1: WEST}, fields='above')
        page.wire(pnt, page.pin_end(dkey, 1))
        page.label((snap(pnt[0] + 1.27), pnt[1]), net, 'R')
        fit(page, rkey, 2, (snap(page.pin_end(dkey, 2)[0] + 12.7), pnt[1]), {2: WEST}, fields='above')
        page.wire(page.pin_end(dkey, 2), page.pin_end(rkey, 2))
        page.label((snap(page.pin_end(dkey, 2)[0] + 1.27), pnt[1]), net + '_A', 'R')
        page.sup(page.pin_end(rkey, 1), design.S3_RAIL, rot=270)
    btn = pin(22)                                     # IO14: 10k up to +3V3, the button down to GND
    x_btn, x_bpu = snap(xpos + 106.68), snap(xpos + 96.52)
    page.wire(btn, (x_bpu, btn[1]), (x_btn, btn[1]))
    page.label((snap(btn[0] + 1.27), btn[1]), 'BTN_B', 'R')
    fit(page, 'R_BTNB', 2, (x_bpu, snap(btn[1] - 2.54)), {2: SOUTH}, fields='left')
    page.wire((x_bpu, btn[1]), page.pin_end('R_BTNB', 2))
    page.sup(page.pin_end('R_BTNB', 1), design.S3_RAIL)
    fit(page, 'SW_BTNB', 1, (x_btn, snap(btn[1] + 2.54)), {1: NORTH}, fields='right')
    page.wire((x_btn, btn[1]), page.pin_end('SW_BTNB', 1))
    page.gnd(page.pin_end('SW_BTNB', 2))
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
              'ESP32-S3-WROOM-1U-N16R8: the FujiNet (the fujiversal-s100 pin map), on +3V3 (the buck).  Its antenna is\n'
              'outside the machine: a U.FL lead to an RP-SMA jack on the rear panel.\n'
              'EN: 10k / 1 uF power-on delay.  The S3_RST button, the card RESET\n'
              '(rp-core, through the BAT54C) and the USB bridge\'s auto-program pair\n'
              '(usb sheet) all pull it low; S3_BOOT (button A) and the same pair pull IO0.\n'
              'IO4 / IO5 drive the RP2354B\'s RUN and BOOTSEL; IO19 / IO20, the S3\'s own USB, host the RP\'s.\n'
              'microSD in SPI mode, 10k pull-ups on CS, DO, DAT1, DAT2 and CD.  WiFi (IO2) and bus (IO1) LEDs\n'
              'active low; button B on IO14.  WS2812B-2020 on +5V through the AHCT shifter.\n'
              'The spare GPIOs are not connected.')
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
    """The power tree, left to right: the bus's +8 V through its 1.1 A resettable fuse, a 24 V TVS across it, into the
    AP63205 buck (top row); its 5 V (BUCK5) down into the TPS2116's VIN1 (its MODE tied there: priority mode; PR1 from the
    33k / 10k divider: valid above ~4.3 V), USB's VBUS through its 1.1 A fuse into VIN2 (FujiNet-ISA Rev0's drawing from
    here on); the mux's VOUT onto +5V; along +5V its bulk and pad, the RP2354B's LDO under the line (+3V3_RP: the RP and
    the 3.3 V bus parts), then the S3's TLV62569 buck, its 2.2 uH out to +3V3 with the 100k / 22k feedback divider under
    it.  One crossing: PR1 sits between VIN1 and MODE, the two pins its divider's top shares, so its line crosses the MODE
    tie."""
    page.wired = True
    page.crossing_budget = 1
    x_start = 50.8
    # the mux, VIN1 / VOUT on the +5V row
    y_o = 182.88
    dval = fit(page, 'U_MUX', '3', (snap(x_start + 76.2), y_o), {'3': WEST, '2': EAST, '1': SOUTH}, fields='abovebelow')
    mux_box = dval['body']
    dval['fields'] = [(mux_box[0], snap(mux_box[1] - 1.27), 'left'), (mux_box[2], snap(mux_box[1] - 1.27), 'right')]
    vin1, pr1, mode, vin2 = (page.pin_end('U_MUX', 3), page.pin_end('U_MUX', 4), page.pin_end('U_MUX', 5),
                             page.pin_end('U_MUX', 6))
    assert vin1[1] == y_o and pr1[1] < mode[1] < vin2[1]
    page.gnd(page.pin_end('U_MUX', 1))
    page.nc(page.pin_end('U_MUX', 8))
    # ---- the bus's +8 V: fuse, TVS, the 5 V buck, along the top ------------------------------------------------
    y_b = snap(y_o - 25 * GRID)
    x_tp, x_fu = snap(x_start + 4 * GRID), snap(x_start + 7 * GRID)
    page.rail((x_start, y_b), 'BUS_8V', 0)
    rail_line(page, (x_start, y_b), [x_tp, x_fu])
    tee_tp(page, 'TP_8V', (x_tp, y_b), fields='left', upper=False)
    fit(page, 'F_BUS', 1, (x_fu, y_b), {1: WEST}, fields='above')
    far = page.pin_end('F_BUS', 2)
    x_s8, x_z, x_c1, x_c2, x_c3, x_en = (snap(far[0] + num * GRID) for num in (2, 5, 13, 20, 27, 35))
    rail_line(page, far, [x_s8, x_z, x_c1, x_c2, x_c3, x_en])
    page.wire((x_s8, y_b), (x_s8, snap(y_b - GRID)))
    page.rail((x_s8, snap(y_b - GRID)), 'BUS_8V_F', 0)
    fit(page, 'D_TVS', 1, (x_z, snap(y_b + GRID)), {1: NORTH}, fields='right')
    page.wire((x_z, y_b), page.pin_end('D_TVS', 1))
    page.gnd(page.pin_end('D_TVS', 2))
    for key, x_cap in (('C_5IN1', x_c1), ('C_5IN2', x_c2), ('C_5INHF', x_c3)):
        tee_cap(page, key, (x_cap, y_b))
    dval = fit(page, 'U_BUCK5', '3', (snap(x_en + 3 * GRID), y_b), {'3': WEST, '5': EAST, '4': SOUTH}, fields='above')
    vin, ena, gnd5 = (page.pin_end('U_BUCK5', num) for num in (3, 2, 4))
    page.wire((x_en, y_b), vin)
    page.wire((x_en, y_b), (x_en, ena[1]), ena)
    page.gnd(gnd5)
    s_w, bst, fdb = (page.pin_end('U_BUCK5', num) for num in (5, 6, 1))
    x_1, x_2 = snap(s_w[0] + 11 * GRID), snap(s_w[0] + 14 * GRID)
    y_c = snap(bst[1])                                          # the bootstrap between BST and SW
    fit(page, 'C_BST5', 1, (snap(bst[0] + 4 * GRID), y_c), {1: WEST}, fields='below')
    page.wire(bst, page.pin_end('C_BST5', 1))
    page.label((snap(bst[0] + 1.27), y_c), 'BST5', 'R')
    page.wire(page.pin_end('C_BST5', 2), (x_1, y_c), (x_1, s_w[1]))
    page.wire(s_w, (x_1, s_w[1]), (x_2, s_w[1]))
    page.label((snap(s_w[0] + 1.27), s_w[1]), 'SW5', 'R')
    fit(page, 'L_BUCK5', 1, (x_2, s_w[1]), {1: WEST}, fields='above')
    orient = page.pin_end('L_BUCK5', 2)
    x_fb, x_o1, x_o2, x_t5, x_dn = (snap(orient[0] + num * GRID) for num in (2, 5, 12, 19, 23))
    rail_line(page, orient, [x_fb, x_o1, x_o2, x_t5, x_dn])
    y_fb = snap(fdb[1] + 5 * GRID)                              # FB senses the output (fixed 5 V part)
    page.wire(fdb, (snap(fdb[0] + GRID), fdb[1]), (snap(fdb[0] + GRID), y_fb), (x_fb, y_fb), (x_fb, orient[1]))
    tee_cap(page, 'C_5OUT1', (x_o1, orient[1]))
    tee_cap(page, 'C_5OUT2', (x_o2, orient[1]))
    tee_tp(page, 'TP_BUCK5', (x_t5, orient[1]))
    # BUCK5 down and back to the mux's row, a line 12.7 above VIN1
    y_f = snap(y_o - 12.7)
    x_t = snap(vin1[0] - 7.62)                     # the drop to VIN1 and MODE
    x_n = snap(x_t - 10.16)                        # the PR1 divider
    x_cm = snap(x_n - 9 * GRID)
    y_m = snap(y_f - 3 * GRID)
    page.wire((x_dn, orient[1]), (x_dn, y_m), (x_t, y_m), (x_t, y_f))
    page.label((snap(x_t + 1.27), y_m), 'BUCK5', 'R')
    page.flag((x_t, y_m), 'BUCK5')
    rail_line(page, (x_t, y_f), [x_n, x_cm])
    tee_cap(page, 'C_MUX1', (x_cm, y_f), fields='left')
    page.wire((x_t, y_f), (x_t, y_o), (x_t, mode[1]), mode)
    page.wire((x_t, y_o), vin1)
    # PR1: R_PR1H down from the line to the node on PR1's row, R_PR1L from the node left to GND
    fit(page, 'R_PR1H', 2, (x_n, pr1[1]), {2: SOUTH}, fields='left')
    page.wire((x_n, y_f), page.pin_end('R_PR1H', 1))
    page.wire(page.pin_end('R_PR1H', 2), pr1)
    page.label((snap(pr1[0] - 1.27), pr1[1]), 'MUX_PR1', 'L')
    x_pl = snap(x_n - 5.08)
    fit(page, 'R_PR1L', 1, (x_pl, pr1[1]), {1: EAST}, fields='below')
    page.wire(page.pin_end('R_PR1L', 1), (x_n, pr1[1]))
    page.rail(page.pin_end('R_PR1L', 2), 'GND', 270)
    # ---- USB's VBUS -> fuse -> VBUS_F -> VIN2 ------------------------------------------------------------
    y_v = vin2[1]
    x_tv, x_fv = snap(x_start + 5.08), snap(x_start + 15.24)
    page.rail((x_start, y_v), 'VBUS', 0)
    rail_line(page, (x_start, y_v), [x_tv, x_fv])
    tee_tp(page, 'TP_VBUS', (x_tv, y_v), fields='left', upper=False)
    fit(page, 'F_VBUS', 1, (x_fv, y_v), {1: WEST}, fields='below')
    ovb = page.pin_end('F_VBUS', 2)
    x_vf, x_c2 = snap(ovb[0] + 5.08), snap(ovb[0] + 12.7)
    rail_line(page, ovb, [x_vf, x_c2, vin2[0]])
    page.label((snap(x_c2 + 1.27), y_v), 'VBUS_F', 'R')
    page.flag((x_vf, y_v), 'VBUS_F')
    tee_cap(page, 'C_MUX2', (x_c2, y_v))
    # ---- +5V from VOUT: bulk, pad, the RP's LDO, the S3's buck -----------------------------------------
    orient = page.pin_end('U_MUX', 2)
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
    y_f2 = snap(y_o + 58.42)
    for idx, net in enumerate(('GND', 'BUS_8V', 'BUS_8V_F', 'VBUS', design.S3_RAIL)):
        xpos = snap(x_start + 25.4 * idx)
        page.wire((xpos, y_f2), (snap(xpos + 10.16), y_f2))
        page.flag((snap(xpos + 10.16), y_f2), net)
        page.rail((xpos, y_f2), net, 0)
    page.text((x_start, snap(y_f2 + 10.16)), "PWR_FLAG: these nets reach their loads only through passive parts (the "
              "connectors, the fuses, the bucks' inductors).", 1.27)
    rval = lambda kval: design.KEY[kval]
    page.text((x_start, 25.4),
              "Power tree: in a machine the bus's unregulated +8 V (IEEE 696: above 7 V, below 11 V average, peaks to 25 V) runs the\n"
              "card; on the bench USB-C does.  Neither source feeds the other.\n"
              '  BUS_8V -> %s 1.1 A 33 V fuse, %s 24 V TVS -> %s AP63205 (3.8-32 V in, 5 V 2 A buck) -> BUCK5: no heat sink.\n'
              '  BUCK5 -> VIN1 of the %s TPS2116 power mux (priority mode: MODE on VIN1; PR1 from %s 33k / %s 10k, so\n'
              '  VIN1 counts above 1.0 V x 43 / 10 = 4.3 V); VBUS -> %s 1.1 A fuse -> VIN2.  Reverse current blocked both ways.\n'
              '  +5V: the glue, the DI driver, the status LED and the two regulators.\n'
              '  %s AP2112K -> +3V3_RP: every RP2354B supply pin and the 3.3 V bus parts (they come up together).\n'
              '  %s TLV62569 (2 A buck) -> +3V3: the ESP32-S3, the CP2102N and the microSD;\n'
              '  VOUT = 0.6 V x (1 + %s 100k / %s 22k) = 3.33 V; 2.2 uH and 2 x 22 uF (datasheet Table 4).\n'
              'The bus stays untouched with the machine off: BUS_PWR (sheet glue) holds the DI driver off.'
              % tuple(rval(key) for key in ('F_BUS', 'D_TVS', 'U_BUCK5', 'U_MUX', 'R_PR1H', 'R_PR1L', 'F_VBUS', 'U_LDO', 'U_BUCK',
                                            'R_FBH', 'R_FBL')), 1.27)
    page.center()
    return page


# =========================================================================
ROOT_NOTES = """FujiNet for the S-100 bus, Rev0: an RP2354B + ESP32-S3 card for an Altair 8800, IMSAI 8080 or IEEE 696 machine.

The RP serves four blocks in software: the FujiNet's four pipe ports, two 88-2SIO serial ports, a WD1793-style disk controller
and a boot page.  Gates decode the cycle and hold PRDY before the RP knows of it (ARM . DECODE); the RP answers, puts the byte on
DI and lets the CPU go.  Every line meets a TTL-threshold part at the edge; the card drives only DI0-DI7, PRDY and PHANTOM*.

  s100-bus  the card edge, 330k pull-downs, the receivers and the bus drivers
  decode    the address and option switches, four 74HC688 comparators, the switches' read-back
  glue      pico/s100's s100_glue.h in gates: block code, wait state, DI enables, boot flags; status to the RP
  rp-core   the RP2354B: GPIOs, supplies and decoupling, core regulator, crystal, SWD, RUN / BOOTSEL / RESET, USB to the S3
  fujinet   the ESP32-S3 (the FujiNet, the RP's USB host), microSD, LEDs, button B, the WS2812 status light
  usb       USB-C (power on the bench, console, flashing), the USBLC6 ESD array, the CP2102N, esptool's auto-program pair
  power     the bus's +8 V through a 5 V buck and USB's VBUS, each fused, into the TPS2116 mux -> +5V, the RP's LDO
            (+3V3_RP), the S3's buck (+3V3)

Firmware contract (tools/check_nets.py checks this netlist against it): docs/s100_card.h.  The S3: the fujiversal-s100 map
(SD 38-41, UART0 43 / 44, WS2812 48, USB host 19 / 20) plus card detect 42 and RUN / BOOTSEL 4 / 5."""


POWER_NOTE = """Rails, joined by their power symbols on every sheet:
BUS_8V (the edge) -> fuse, TVS -> AP63205 -> BUCK5 -> TPS2116 VIN1 (priority)
VBUS (USB-C) -> fuse -> VIN2; VOUT = +5V (the glue, the DI driver)
+5V -> TLV62569 -> +3V3 (ESP32-S3, CP2102N, microSD)
+5V -> AP2112K -> +3V3_RP (RP2354B, 3.3 V bus parts) -> DVDD (its own regulator)"""


def root(root_sheet, sheets):
    """The block diagram, left to right in signal order: the bus, the decode, the glue, the RP2354B, then the FujiNet half
    with the USB bridge under it; power below.  Every signal between sheets a wire (buses thick), through channels."""
    import sch_route as sch_route
    bidir, inp, outp = 'bidirectional', 'input', 'output'
    shape = {(stem, label[1]): label[5] for stem in sheets for label in sheets[stem].labels if label[0] == 'hierarchical_label'}
    pins = lambda stem, names: [(net, shape[(stem, net)]) if net else None for net in names]
    y_t = 43.18
    w_l = 14 * GRID                                       # room for a name beside each block
    count = [26, 31, 30, 11]                               # the channels, in tracks
    size = [50.8, 40.64, 45.72, 50.8, 40.64]
    xpos, col_x, chans = 25.4, [], []
    for kdx, width in enumerate(size):
        col_x.append(xpos)
        if kdx < 4:
            x_lo = snap(xpos + width + (w_l if kdx < 3 else 6 * GRID))
            chans.append((x_lo, snap(x_lo + count[kdx] * GRID)))
            xpos = snap(chans[-1][1] + (w_l if kdx in (0, 1, 2) else 2 * GRID))
    blocks = [
        ('s100-bus', 0, y_t, [], ['B_A[2..7]', 'B_A[8..15]', None, 'B_SINTA', 'B_SINP', 'B_SOUT', 'B_SMEMR', None, 'DBIN', 'BUS_PINTE',
                                  'DI_OE1_N', 'DI_OE2_N', 'PHAN_N', 'WAIT_N', None, 'PSYNC', 'RST_N', None, 'INT_PULL_N', None,
                                  'RP_DO[0..7]', 'RP_A[0..7]', 'RP_DI[0..7]']),
        ('decode', 1, y_t, ['B_A[2..7]', 'B_A[8..15]', 'B_SINTA'],
         ['IOQ', 'FDC_N', 'SIO_N', 'PIPE_N', 'PGEQ_N', 'ROMON_N', None, 'BOOT_EN', 'PHAN_EN', 'POJ_EN', None, 'DIP_Q', 'DIP_LD',
          'DIP_CK']),
        ('glue', 2, snap(y_t + 8 * GRID),
         ['IOQ', 'FDC_N', 'SIO_N', 'PIPE_N', 'PGEQ_N', 'ROMON_N', None, 'BOOT_EN', 'PHAN_EN', 'POJ_EN', None, 'DIP_Q', None, 'B_SINTA',
          'B_SINP', 'B_SOUT', 'B_SMEMR', None, 'DBIN', 'BUS_PINTE', 'DI_OE1_N', 'DI_OE2_N', 'PHAN_N', 'WAIT_N', None, 'PSYNC', 'RST_N'],
         ['RP_SINP', 'RP_SOUT', 'RP_SMEMR', 'RP_WAITQ', 'RP_BLK0', 'RP_BLK1', 'WAITCLR_N', None, 'RP_PINTE', None, 'RP_DIPQ',
          'ROMOFF_N', 'POJCLR_N']),
        ('rp-core', 3, snap(y_t + 8 * GRID),
         ['RP_SINP', 'RP_SOUT', 'RP_SMEMR', 'RP_WAITQ', 'RP_BLK0', 'RP_BLK1', 'WAITCLR_N', None, 'RP_PINTE', None, 'RP_DIPQ',
          'ROMOFF_N', 'POJCLR_N', None, 'DIP_LD', 'DIP_CK', None, 'PSYNC', 'RST_N', None, 'INT_PULL_N', None, 'RP_DO[0..7]', 'RP_A[0..7]',
          'RP_DI[0..7]'],
         ['USB_DP', 'USB_DM', 'RUN_CTL', 'BOOTSEL_CTL', None, 'S3_EN']),
        ('fujinet', 4, snap(y_t + 8 * GRID), ['USB_DP', 'USB_DM', 'RUN_CTL', 'BOOTSEL_CTL', None, 'S3_EN', 'S3_IO0', 'S3_TXD', 'S3_RXD'], []),
        ('usb', 4, snap(y_t + 30 * GRID), ['S3_RXD', 'S3_TXD', 'S3_IO0', 'S3_EN'], [])]
    nets = {}
    for stem, col, ypos, left, right in blocks:
        height = snap((max(len(left), len(right)) + 3) * GRID)
        got = root_sheet.block(stem, col_x[col], ypos, size[col], height, left=pins(stem, left), right=pins(stem, right))
        for names, side, chan in ((left, 'R', col - 1), (right, 'L', col)):
            for net in names:
                if not net:
                    continue
                pnt = got[net]
                x_c = chans[chan][1 if side == 'R' else 0]
                nets.setdefault(net, []).append((chan, pnt[1], side))
                (root_sheet.bus if '[' in net else root_sheet.wire)(pnt, (x_c, pnt[1]))
                if chan < 3 or side == 'L' or stem == 'usb' and net != 'S3_EN':
                    root_sheet.label((snap(pnt[0] + pnt.dx * GRID), pnt[1]), net, 'R' if pnt.dx > 0 else 'L')
    root_sheet.block('power', 25.4, snap(y_t + 42 * GRID), 50.8, 20.32)
    y_max = snap(y_t + 62 * GRID)
    rows = {kdx: sch_route.free_rows(root_sheet, chans[kdx][1], chans[kdx + 1][0], snap(y_t - 6 * GRID), y_max) for kdx in range(3)}
    sch_route.route(root_sheet, chans, nets, rows, seed=int(os.environ.get('ROOT_SEED', '3')), steps=int(os.environ.get('ROOT_STEPS', '90000')),
                    draw=lambda net, pts: (root_sheet.bus if '[' in net else root_sheet.wire)(*pts))
    root_sheet.text((25.4, snap(y_t + 53 * GRID)), POWER_NOTE, 1.27)
    root_sheet.text((snap(chans[0][0]), snap(y_t + 66 * GRID)), ROOT_NOTES, 1.27)
    for stem, _title, _page in design.SHEETS:
        have = {label[1] for label in sheets[stem].labels if label[0] == 'hierarchical_label'}
        blk = next(block for block in root_sheet.blocks if block['stem'] == stem)
        assert have == set(blk['pins']), (stem, sorted(have ^ set(blk['pins'])))
    root_sheet.center()
    return root_sheet


DRAW['root'] = root
