"""How each sheet is drawn: placement and wiring, one function per sheet, and the root.

design.py owns the circuit; these functions only say where each part sits and how its pins are
joined (sch_draw.Sheet).  Parts are addressed by their design.py key (U_RP, C_IOV76, ...), never
by reference.  A sheet without a drawing function would be drawn in draft form (sch_draft.py: every pin
labeled); every sheet here is drawn.  sch_draw.Sheet.check(), gen_sch.check_hierarchy() and
gen_sch.netlist_parity() prove the drawing is exactly design.py's netlist, so a wiring slip here
fails the build.

The sheets follow the signal: on bbc-bus the 1MHz bus header J1 on the left, every line one wire through its receiver
to the right edge, the feed-through J2 in a column left of J1, each group's two headers joined by a bus wrapped under
J1's unit; the data buffer's OE* gate under it, the interrupt and audio hooks below the receivers; on rp-core those
buses into the RP2354B's GPIO units, its core on the right, the S3 link on GPIO unit 5.  The rp-core core, fujinet and
usb drawings are FujiNet-ZX Rev0's (the same parts and nets, plus the link, the LEDs and button B); power is
FujiNet-ISA Rev0's (the TPS2116 mux).
"""
import os
import design as design
import sch_draft
from sch_draw import Sheet, Pt, snap

DRAW = {}
PAPER = {'bbc-bus': 'A1', 'rp-core': 'A2', 'fujinet': 'A3', 'usb': 'A3', 'power': 'A3'}
GRID = 2.54

# ---- bbc-bus rows (2.54 mm each).  The groups (A0-A7, D0-D7, the strobes, the interrupt hooks, Analogue In, the
# grounds) each on their own rows, every line on an even row so its pull-down / probe sits in the row beside it; J1 and
# J2 are drawn in the same units on these rows (one symbol: J2 is J1 pin for pin), J2's in a column left of J1's.
_every_other = lambda items: [xpos for item in items for xpos in (item, None)][:-1]
_pins = lambda nets: [design.BUS_NET_PIN[net] for net in nets]
R_AB, R_DB, R_ST = 0, 32, 90
# the strobe group's rows (2 apart): the E_N delay chain on top (no J1 pin), a gap, 1MHzE (its 74LVC1G14 inverter has
# supply pins above and below: a gap under it too), then R/W, NPGFC, NPGFD, NRST, the spare channel
STROBE_ROWS = [None, None, 'BBC_E', None, None, 'BBC_RNW', 'BBC_NPGFC', 'BBC_NPGFD', 'BBC_NRST']
R_SUP = R_ST + 2 * len(STROBE_ROWS) + 8         # the 74LVC2G17s' supply units, under the spare channel
R_IRQ = R_SUP + 16
_strobe_pins = [design.BUS_NET_PIN[net] if net else None for net in STROBE_ROWS]
R_AIN = R_IRQ + 18
R_GND = R_AIN + 12
IRQ_LINES = ['BBC_NIRQ', 'BBC_NNMI']           # the 74LVC2G07's channel order (1Y IRQ, 2Y NMI)
J_UNITS = {1: _every_other(_pins(design.ADDR)), 2: _every_other(_pins(design.DATA)),
           3: [pin for idx, pin in enumerate(_every_other(_strobe_pins)) if idx >= 4],
           4: _every_other(_pins(IRQ_LINES)), 5: _pins(['BBC_AIN']), 6: design.BUS_GND_PINS}
GROUPS = [  # (J unit, first row, lines (top first), buffer key, the J1-J2 bus)
    (1, R_AB, design.ADDR, 'U_AB', 'BBC_A[0..7]'), (2, R_DB, design.DATA, 'U_DB', 'BBC_D[0..7]')]
STROBE_BUS = '{BBC_E BBC_RNW BBC_NPGFC BBC_NPGFD BBC_NRST}'
IRQ_BUS = '{BBC_NIRQ BBC_NNMI}'

# ---- the RP's GPIO units on rp-core, in the order of their bus groups
RP_LEFT = {1: list(range(8)), 2: list(range(8, 16)) + [None, 21], 3: [16, 17, 18, 19, 20], 4: [22, 23, 24],
           5: [36, 37, 38, 39]}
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
    return DRAW['root'](Sheet('root', syms, [], 'A3'), sheets)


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
    if key == 'U_AB':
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



@sheet('bbc-bus')
def bbc_bus(page):
    """The 1MHz bus header to the RP2354B's buses, left to right, one block per group, J2 (the feed-through) in a
    column left of J1, each group's two headers joined by a bus wrapped under J1's unit.  A0-A7: a 74LVC245A, A -> B,
    always on.  D0-D7: 33R, the 74LVC245A turned round (bus on its left), DIR = DRIVE, OE* = DRIVE . E_N_DLY (the
    74LVC1G08 under it).  1MHzE: a 74LVC1G14 (E_N to the RP), E_N's 1k / 56 pF delay squared up by a Schmitt channel
    into the OE* gate; R/W, NPGFC, NPGFD, NRST: 74LVC2G17 channels, each line its own row.  Under them the NIRQ / NNMI
    hooks (the 74LVC2G07 behind open solder jumpers), Analogue In (the PWM's filter behind its jumper), the grounds."""
    page.wired = True
    page.crossing_budget = 0
    J_IN, J_OUT = 'J_BBC', 'J_THRU'
    y_start = 40.64
    row = lambda rval: snap(y_start + rval * GRID)
    x_j2 = 30.48                                 # J2's units' pin ends
    x_a = snap(x_j2 + 5 * GRID)                     # the J1-J2 buses, J2's side
    x_h = snap(x_a + 12 * GRID)                     # J1's units' pin ends
    x_jb = snap(x_h + 6 * GRID)                     # the J1-J2 buses, J1's side
    x_r = snap(x_jb + 3 * GRID)                     # data series resistor, pin 1
    x_pd = snap(x_r + 7 * GRID)                     # pull-down tees
    x_bi = snap(x_pd + 11 * GRID)                   # every receiver's bus-side pin ends
    x_bo = snap(x_bi + 10 * GRID)                   # the '245s' RP-side pin ends
    x_pr = snap(x_bo + 6 * GRID)                    # probes on the address / data lines
    x_rb = snap(x_bo + 11 * GRID)                   # the RP_A / RP_D buses
    x_e = snap(x_bo + 48 * GRID)                    # where everything leaves for rp-core
    pd_unit = {}                                 # pulled net -> (array key, unit)
    for key in ('RN_A1', 'RN_A2', 'RN_D1', 'RN_D2', 'RN_CT'):
        for unit2 in range(1, 5):
            line2 = design.BY_KEY[key].pins.get(str(unit2))
            if line2:
                pd_unit[line2] = (key, unit2)
    shown = set()
    jbus = {}                                    # J1-J2 bus name -> [(J1 point, J2 point)]
    rp_pts = {'RP_A[0..7]': [], 'RP_D[0..7]': []}

    def both_units(unit_no, pin, ypos, value=False):
        j_unit(page, J_IN, unit_no, pin, (x_h, ypos), value=value)
        j_unit(page, J_OUT, unit_no, pin, (x_j2, ypos), value=value)

    def j1_line(line2, unit_no, ypos, bname):
        """J1's pin on line2 out to the bus tap (J2's pin into its side of the same bus); returns the line's end."""
        height = page.pin_end(J_IN, design.BUS_NET_PIN[line2], unit_no)
        assert height[1] == ypos, (line2, height, ypos)
        end_x = snap(x_jb - GRID)
        page.wire(height, (end_x, ypos))
        page.label((snap(height[0] + 1.27), ypos), line2, 'R')
        pnt1 = bus_tap(page, (end_x, ypos), line2, x_jb, upper=False)
        net_j2 = page.pin_end(J_OUT, design.BUS_NET_PIN[line2], unit_no)
        assert net_j2[1] == ypos, (line2, net_j2, ypos)
        pnt2 = page.entry(net_j2, line2, x_a, upper=False)
        jbus.setdefault((bname, unit_no), []).append((pnt1, pnt2))
        return (end_x, ypos)

    # ---- the address and data groups -------------------------------------------------------------------------
    for unit_no, row0, lines, key, bname in GROUPS:
        y_end = row(row0)
        both_units(unit_no, design.BUS_NET_PIN[lines[0]], y_end, value=unit_no == 1)
        part = design.BY_KEY[key]
        bus_pin = next(num for num, val in part.pins.items() if val in (lines[0], design.ds_of(lines[0])))
        data_box = pin_place(page, key, 1, bus_pin, (x_bi, y_end), fields='abovebelow')
        bbox = data_box['body']
        data_box['fields'] = [(bbox[0], snap(bbox[1] - 1.27), 'left'), (bbox[2], snap(bbox[1] - 1.27), 'right')]
        for idx, line2 in enumerate(lines):
            ypos = row(row0 + 2 * idx)
            end_x, _unused = j1_line(line2, unit_no, ypos, bname)
            if key == 'U_DB':
                datasheet = design.ds_of(line2)
                res_key, ru_ = next((kval, unit) for kval in ('RS_D1', 'RS_D2') for unit in range(1, 5)
                                    if design.BY_KEY[kval].pins[str(unit)] == line2)
                hres_u(page, res_key, ru_, (snap(x_r + 10 * GRID), ypos))
                if ru_ != 1:
                    page.placed[(design.KEY[res_key], ru_)]['hide_fields'] = ('Reference', 'Value')
                tee = (snap(x_jb + GRID), ypos)            # the pull-down sits on BBC_D, before the 33R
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
                pol_kicad, pu_unit = pd_unit[line2]
            assert bpin[1] == ypos, (line2, bpin, ypos)
            side_res(page, pol_kicad, pu_unit, tee, 'GND',
                     show=(True if key == 'U_DB' else 'left') if pol_kicad not in shown else False)
            shown.add(pol_kicad)
            rpn = design.rp_of(line2)
            orient = page.N(design.KEY[key], rpn)
            assert orient[1] == ypos, (rpn, orient, ypos)
            bus_name = 'RP_D[0..7]' if key == 'U_DB' else 'RP_A[0..7]'
            rp_pts[bus_name].append(page.entry(orient, rpn, x_rb, upper=True))
            if rpn in PROBE_UNIT:
                side_probe(page, PROBE_UNIT[rpn], (x_pr, ypos), show=rpn == 'RP_A0')
        foot(page, key)
    # ---- the data buffer's DIR and OE*: DRIVE out to the right edge, OE* from the 74LVC1G08 (DRIVE . E_N_DLY) under it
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
    xgo = snap(pin_oe[0] + 8 * GRID)                    # the gate's output, right of OE*'s drop
    ins, gout = gate(page, 'U_DOE', 1, (xgo, y_gate), mirror='y', fields='above')
    doe_gate = page.placed[(design.KEY['U_DOE'], 1)]
    body = doe_gate['body']
    doe_gate['fields'] = [(snap(body[2] + 1.27), snap(body[1] - 1.27), 'left'), (snap(body[2] + 1.27), snap(body[3] + 2.54), 'left')]
    page.wire(pin_oe, (pin_oe[0], y_gate), (xgo, y_gate))          # OE* down and right into the gate's output
    page.label((pin_oe[0], snap(pin_oe[1] + 2.54)), 'DB_OE_N', 'D')
    x_probe = snap(pin_oe[0] - 6 * GRID)                     # its probe, tapped off the gate's output row to the left
    page.wire((pin_oe[0], y_gate), (x_probe, y_gate))
    side_probe(page, PROBE_UNIT['DB_OE_N'], (x_probe, y_gate))
    pu_unit, pins2 = page.pin_end('U_DOE', 1), page.pin_end('U_DOE', 2)
    assert pu_unit[1] < pins2[1]
    page.wire(pu_unit, (pu_unit[0], y_drop))                     # DRIVE into the upper input, tapped off DRIVE's line
    dly_from = pins2                                # wired to the delay channel's output once the strobes are drawn
    page.label((snap(pins2[0] + 1.27), pins2[1]), 'E_N_DLY', 'R')
    pwr_pin(page, page.pin_end('U_DOE', 3), 'GND')
    vcc_cap(page, page.pin_end('U_DOE', 5), 'C_DOE', side=-1)
    # ---- the strobes: J1's unit 3 (1MHzE, R/W, NPGFC, NPGFD, NRST), each line from its pin through its receiver to the
    # right edge; the E_N delay on the group's top row, fed from E_N's line, its output up into the OE* gate
    y_e = row(R_ST + 2 * STROBE_ROWS.index('BBC_E'))
    both_units(3, design.BUS_NET_PIN['BBC_E'], y_e)
    chan_of = {}                                 # input net -> (package, channel 0 / 1)
    for pkg, chans in design.STROBE_PKGS:
        for chan, (n_in, n_out) in enumerate(chans):
            chan_of[n_in] = (pkg, chan, n_out)

    def schmitt(n_in, xpos, ypos):
        pkg, chan, n_out = chan_of[n_in]
        a_pad, y_pad = design.CH2G17[chan]
        dval = pin_place(page, pkg, chan + 1, a_pad, (xpos, ypos), fields='abovebelow')
        second = dval['body']
        ctr_x = round((second[0] + second[2]) / 2, 3)
        dval['fields'] = [(ctr_x, round(second[1] + 1.0, 3), None), (ctr_x, round(second[1] + 1.0, 3), None)]
        dval['hide_fields'] = ('Value',)
        return page.pin_end(pkg, a_pad, chan + 1), page.pin_end(pkg, y_pad, chan + 1), n_out

    for idx, line in enumerate(STROBE_ROWS):
        if not line:
            continue
        ypos = row(R_ST + 2 * idx)
        end_x, _unused = j1_line(line, 3, ypos, STROBE_BUS)
        pol_kicad, pu_ = pd_unit.get(line, (None, None))
        if line == 'BBC_E':                       # the 74LVC1G14: E_N to the RP, the delay tapped off it
            gate_in = pin_place(page, 'U_E', 1, 2, (x_bi, ypos), fields='above')
            gbox = gate_in['body']
            gate_in['fields'] = [(gbox[0], snap(gbox[1] - 3.81), 'left'), (gbox[0], snap(gbox[1] - 1.27), 'left')]
            bpin, orient = page.pin_end('U_E', 2), page.pin_end('U_E', 4)
            assert bpin[1] == ypos and orient[1] == ypos, (bpin, orient, ypos)
            page.wire((end_x, ypos), (x_pd, ypos), bpin)
            page.nc(page.pin_end('U_E', 1))
            e_gnd = page.pin_end('U_E', 3)          # its GND west, clear of the R/W receiver under it
            page.wire(e_gnd, (snap(e_gnd[0] - 2 * GRID), e_gnd[1]))
            page.rail((snap(e_gnd[0] - 2 * GRID), e_gnd[1]), 'GND', 270)
            vcc_cap(page, page.pin_end('U_E', 5), 'C_E', side=-1)
            x_tap = snap(x_bo + 6 * GRID)
            x_pe = snap(x_bo + 14 * GRID)
            page.wire(orient, (x_tap, ypos), (x_pe, ypos), (x_e, ypos))
            page.label((snap(orient[0] + 1.27), ypos), 'RP_E_N', 'R')
            page.hlabel(Pt(x_e, ypos, 1, 0), 'RP_E_N', 'R', 'output')
            side_probe(page, PROBE_UNIT['RP_E_N'], (x_pe, ypos))
            # the delay, on the group's top row: 1k from the tap, 56 pF standing on the node, the Schmitt channel
            y_dly = row(R_ST)
            page.wire((x_tap, ypos), (x_tap, y_dly))
            hres(page, 'R_EDLY', (snap(x_tap + 2 * GRID), y_dly))
            page.wire((x_tap, y_dly), page.pin_end('R_EDLY', 1))
            x_node = snap(page.pin_end('R_EDLY', 2)[0] + 3 * GRID)
            x_ch = snap(x_node + 4 * GRID)
            cin, cout, n_out = schmitt('E_N_RC', x_ch, y_dly)
            page.wire(page.pin_end('R_EDLY', 2), (x_node, y_dly), cin)
            page.label((snap(page.pin_end('R_EDLY', 2)[0] + 1.27), y_dly), 'E_N_RC', 'R')
            fit(page, 'C_EDLY', 1, (x_node, snap(y_dly - GRID)), {1: SOUTH}, fields='left')
            page.wire((x_node, y_dly), page.pin_end('C_EDLY', 1))
            pwr_pin(page, page.pin_end('C_EDLY', 2), 'GND')
            x_gate = snap(x_e - 4 * GRID)
            x_pdl = snap(cout[0] + 6 * GRID)
            page.wire(cout, (x_pdl, y_dly), (x_gate, y_dly), (x_gate, dly_from[1]), dly_from)
            page.label((snap(cout[0] + 1.27), y_dly), 'E_N_DLY', 'R')
            side_probe(page, PROBE_UNIT['E_N_DLY'], (x_pdl, y_dly))
        else:
            bpin, orient, n_out = schmitt(line, x_bi, ypos)
            page.wire((end_x, ypos), (x_pd, ypos), bpin)
            page.wire(orient, (x_e, ypos))
            page.label((snap(orient[0] + 1.27), ypos), n_out, 'R')
            page.hlabel(Pt(x_e, ypos, 1, 0), n_out, 'R', 'output')
            if n_out in PROBE_UNIT:
                side_probe(page, PROBE_UNIT[n_out], (snap(orient[0] + 8 * GRID), ypos))
        if pol_kicad:
            side_res(page, pol_kicad, pu_, (x_pd, ypos), 'GND', show='left' if pol_kicad not in shown else False)
            shown.add(pol_kicad)
        elif line == 'BBC_NRST':
            side_r(page, 'R_RSTPD', (x_pd, ypos), 'GND', upper=False, line_pin=1, fields='left')
    page.text((x_j2, snap(row(R_ST) - 6 * GRID)),
              "1MHzE into a 74LVC1G14 (E_N, the RP's clock input); E_N through 1k into 56 pF, squared up by\n"
              "a Schmitt channel (E_N_DLY): the data buffer's OE* lets go 36-88 ns after 1MHzE falls (AN003:\n"
              "30 ns read hold).  R/W, NPGFC, NPGFD, NRST into Schmitt receivers (5 V-tolerant, Ioff).\n"
              "330k pull-downs: 15 uA at 5 V, under one LS-TTL load.", 1.27)
    # the spare channel (U_CT3 channel 2): its input to GND, its output open, in the row under NRST
    pkg_sp = design.STROBE_PKGS[-1][0]
    a_pad, y_pad = design.CH2G17[1]
    y_sp = row(R_ST + 2 * len(STROBE_ROWS))
    dval = pin_place(page, pkg_sp, 2, a_pad, (x_bi, y_sp), fields='abovebelow')
    dval['hide_fields'] = ('Value',)
    second = dval['body']
    ctr_x = round((second[0] + second[2]) / 2, 3)
    dval['fields'] = [(ctr_x, round(second[1] + 1.0, 3), None), (ctr_x, round(second[1] + 1.0, 3), None)]
    page.wire(page.pin_end(pkg_sp, a_pad, 2), (snap(x_bi - 2 * GRID), y_sp))
    page.rail((snap(x_bi - 2 * GRID), y_sp), 'GND', 270)
    page.nc(page.pin_end(pkg_sp, y_pad, 2))
    for kval, (pkg, chans) in enumerate(design.STROBE_PKGS):   # each package's supply unit and its decoupling, in a row
        fit(page, pkg, 5, (snap(x_bo + (2 + 12 * kval) * GRID), row(R_SUP)), {5: SOUTH}, unit=3, fields='right')
        pwr_pin(page, page.pin_end(pkg, 2, 3), 'GND')
        vcc_cap(page, page.pin_end(pkg, 5, 3), 'C_' + pkg[2:])
    bus_buffer_bulk(page, snap(x_bo + 40 * GRID), row(R_SUP))
    # ---- NIRQ and NNMI: J1 -> the open solder jumper -> the 74LVC2G07's open-drain output; its inputs from the right
    y_irq = row(R_IRQ)
    both_units(4, design.BUS_NET_PIN[IRQ_LINES[0]], y_irq)
    pin_place(page, 'U_IRQ', 1, 6, (x_bi, y_irq), fields='abovebelow')
    irq_box = page.placed[(design.KEY['U_IRQ'], 1)]
    ibox = irq_box['body']
    irq_box['fields'] = [(ibox[0], snap(ibox[1] - 3.81), 'left'), (ibox[0], snap(ibox[1] - 1.27), 'left')]
    x_jp = snap(x_pd + 2 * GRID)
    for idx, (line, jkey, hook, pull, res_key) in enumerate((('BBC_NIRQ', 'JP_IRQ', 'IRQ_HOOK', 'IRQ_PULL', 'R_IRQPD'),
                                                            ('BBC_NNMI', 'JP_NMI', 'NMI_HOOK', 'NMI_PULL', 'R_NMIPD'))):
        ypos = row(R_IRQ + 2 * idx)
        end_x, _unused = j1_line(line, 4, ypos, IRQ_BUS)
        jdv = fit(page, jkey, 2, (x_jp, ypos), {2: WEST}, fields='above')
        jbox = jdv['body']
        jctr = round((jbox[0] + jbox[2]) / 2, 3)
        jdv['fields'] = [(snap(jbox[0] - 0.635), snap(jbox[1] - 1.27), 'right'), (snap(jbox[2] + 0.635), snap(jbox[1] - 1.27), 'left')]
        page.wire((end_x, ypos), page.pin_end(jkey, 2))
        out_pin = page.N(design.KEY['U_IRQ'], hook)
        assert out_pin[1] == ypos, (hook, out_pin, ypos)
        page.wire(page.pin_end(jkey, 1), out_pin)
        page.label((snap(page.pin_end(jkey, 1)[0] + 1.27), ypos), hook, 'R')
        in_pin = page.N(design.KEY['U_IRQ'], pull)
        page.wire(in_pin, (x_e, ypos))
        page.label((snap(in_pin[0] + 1.27), ypos), pull, 'R')
        page.hlabel(Pt(x_e, ypos, 1, 0), pull, 'R', 'input')
        side_r(page, res_key, (snap(in_pin[0] + 8 * GRID), ypos), 'GND', upper=False, line_pin=1)
    vcc_cap(page, page.pin_end('U_IRQ', 5), 'C_IRQ')
    pwr_pin(page, page.pin_end('U_IRQ', 2), 'GND', GRID)
    page.text((snap(x_bo + 14 * GRID), snap(y_irq - 4 * GRID)),
              'NIRQ / NNMI hooks (open drain, low only, onto the BBC\'s 3k3 pull-ups): both solder jumpers ship OPEN.', 1.27)
    # ---- Analogue In: J1 -> the open jumper -> 10k to GND, 1 uF, the 1k / 10 nF low-pass, GP24's PWM -------------
    y_ain = row(R_AIN)
    both_units(5, design.BUS_NET_PIN['BBC_AIN'], y_ain)
    pin_ain = page.pin_end(J_IN, design.BUS_NET_PIN['BBC_AIN'], 5)
    pin_ain2 = page.pin_end(J_OUT, design.BUS_NET_PIN['BBC_AIN'], 5)
    y_wrap = snap(y_ain + 3 * GRID)                  # J2's line wrapped under J1's unit, up into J1's line
    page.wire(pin_ain, (x_jb, y_ain))
    page.wire(pin_ain2, (x_a, y_ain), (x_a, y_wrap), (x_jb, y_wrap), (x_jb, y_ain))
    page.label((snap(pin_ain[0] + 1.27), y_ain), 'BBC_AIN', 'R')
    jdv = fit(page, 'JP_AUD', 2, (x_jp, y_ain), {2: WEST}, fields='above')
    jbox = jdv['body']
    jctr = round((jbox[0] + jbox[2]) / 2, 3)
    jdv['fields'] = [(snap(jbox[0] - 0.635), snap(jbox[1] - 1.27), 'right'), (snap(jbox[2] + 0.635), snap(jbox[1] - 1.27), 'left')]
    page.wire((x_jb, y_ain), page.pin_end('JP_AUD', 2))
    x_bias = snap(page.pin_end('JP_AUD', 1)[0] + 6 * GRID)
    fit(page, 'C_AUDB', 2, (snap(x_bias + 4 * GRID), y_ain), {2: WEST}, fields='above')
    page.wire(page.pin_end('JP_AUD', 1), (x_bias, y_ain), page.pin_end('C_AUDB', 2))
    page.label((snap(page.pin_end('JP_AUD', 1)[0] + 1.27), y_ain), 'AUD_OUT', 'R')
    fit(page, 'R_AUDB', 1, (x_bias, snap(y_ain + 2 * GRID)), {1: NORTH}, fields='left')
    page.wire((x_bias, y_ain), page.pin_end('R_AUDB', 1))
    page.gnd(page.pin_end('R_AUDB', 2))
    x_filt = snap(page.pin_end('C_AUDB', 1)[0] + 6 * GRID)
    fit(page, 'R_AUD', 2, (snap(x_filt + 4 * GRID), y_ain), {2: WEST}, fields='above')
    page.wire(page.pin_end('C_AUDB', 1), (x_filt, y_ain), page.pin_end('R_AUD', 2))
    page.label((snap(page.pin_end('C_AUDB', 1)[0] + 1.27), y_ain), 'AUD_RC', 'R')
    tee_cap(page, 'C_AUDF', (x_filt, y_ain))
    page.wire(page.pin_end('R_AUD', 1), (x_e, y_ain))
    page.label((snap(page.pin_end('R_AUD', 1)[0] + 1.27), y_ain), 'AUD_PWM', 'R')
    page.hlabel(Pt(x_e, y_ain, 1, 0), 'AUD_PWM', 'R', 'input')
    page.text((snap(x_bo + 14 * GRID), snap(y_ain - 3 * GRID)),
              'Analogue In hook (the audio amplifier, 9k; 3 V RMS is full volume): GP24 PWM, 1k / 10 nF, 1 uF, 10k; '
              'the jumper ships OPEN.', 1.27)
    # ---- the grounds: each header's ten 0V pins on a bar, one symbol ---------------------------------------------
    y_gnd = row(R_GND)
    both_units(6, design.BUS_GND_PINS[0], y_gnd)
    for ref in (J_IN, J_OUT):
        pins = [page.pin_end(ref, pad, 6) for pad in design.BUS_GND_PINS]
        x_b = snap(pins[0][0] + 2 * GRID)
        for pin in pins:
            page.wire(pin, (x_b, pin[1]))
        ys_ = sorted(pin[1] for pin in pins)
        page.wire((x_b, ys_[0]), (x_b, snap(ys_[-1] + GRID)))
        page.rail((x_b, snap(ys_[-1] + GRID)), 'GND', 0)
    # ---- the J1-J2 buses, wrapped under J1's unit: J1's side, under, J2's side ----------------------------------
    for (bname, unit_no), pairs in jbus.items():
        last = max(max(pnt[1] for pnt in pair) for pair in pairs)
        top = min(min(pnt[1] for pnt in pair) for pair in pairs)
        y_wire = snap(last + 3 * GRID)
        page.bus((x_jb, top), (x_jb, y_wire), (x_a, y_wire), (x_a, top))
        page.label((snap(x_a + GRID), y_wire), bname, 'R')
    # ---- the RP buses out to the right ---------------------------------------------------------------------
    for bname, pts in rp_pts.items():
        top = min(pnt[1] for pnt in pts)
        bot = max(pnt[1] for pnt in pts)
        page.bus((x_rb, bot), (x_rb, top), (x_e, top))
        page.hlabel(Pt(x_e, top, 1, 0), bname, 'R', 'output' if bname.startswith('RP_A') else 'bidirectional')
    page.text((snap(x_h - 10 * GRID), snap(row(R_AB) - 8 * GRID)),
              "J1: the 34-way ribbon from the BBC's 1MHz bus (Acorn AN003: B, B+, Master 128; an Electron through an AP5-style\n"
              "add-on).  J2: the feed-through, J1 pin for pin, drawn in the same units in the column to its left.  No power on\n"
              "the bus: the card draws nothing from it.", 1.27)
    return page



# =========================================================================
# =========================================================================
@sheet('rp-core')
def rp_core(page):
    """The RP2354B: its GPIO units on the left (rp_gpio), taking the buses and lines from bbc-bus; its core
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
    """The RP's GPIO units left of its core, in the order of the bus groups: the buses and lines from bbc-bus land on
    their left sides; unit 5 takes the S3 link UART on the left, the LED, the debug-UART pads and the spares on the
    right."""
    UNIT = 'U_RP'
    x_g = 119.38                                 # the GPIO units' left pin ends
    x_b = snap(x_g - 6 * GRID)                      # the buses
    x_l = snap(x_g - 14 * GRID)                     # where everything arrives from bbc-bus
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
    for units, name, shape in (((1,), 'RP_A[0..7]', 'input'), ((2,), 'RP_D[0..7]', 'bidirectional')):
        members = [(pnt, num) for pnt, num in gpins(units) if num.startswith(name.split('[')[0])]
        top, bot = page.bus_group(members, x_b, upper=True)
        page.bus(top, (x_l, top[1]))
        page.hlabel(Pt(x_l, top[1], -1, 0), name, 'L', shape)
    outs = ('DRIVE', 'IRQ_PULL', 'NMI_PULL', 'AUD_PWM')
    for pnt, num in gpins((2, 3, 4)):
        if num.startswith('RP_D'):
            continue
        page.wire(pnt, (x_l, pnt[1]))
        page.label((snap(pnt[0] - 1.27), pnt[1]), num, 'L')
        page.hlabel(Pt(x_l, pnt[1], -1, 0), num, 'L', 'output' if num in outs else 'input')
    link_rp(page, x_g, x_l, snap(ypos + 2 * GRID))


def link_rp(page, x_5v, x_l, y_5v):
    """RP unit 5: the S3 link UART (UART1, GP36-39) out to the fujinet sheet, the LED, the debug-UART pads, the
    spares."""
    UNIT = 'U_RP'
    pin_place(page, UNIT, 5, design.RP_GPIO_PIN[36], (x_5v, y_5v), fields='abovebelow')
    dval = page.placed[(design.KEY[UNIT], 5)]
    unit_box = dval['body']
    dval['fields'] = [(unit_box[0], snap(unit_box[1] - 1.27), 'left'), (unit_box[0], snap(unit_box[3] + 2.54), 'left')]
    dval['hide_fields'] = ('Value',)
    for gitem, net, kind in ((36, 'LINK_RP_TX', 'output'), (37, 'LINK_S3_TX', 'input'), (38, 'LINK_S3_RTS', 'input'),
                             (39, 'LINK_RP_RTS', 'output')):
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
    # ---- the RP2354B's controls, USB and link UART, straight in from the left -------------------
    for num, net, shape in ((4, 'RUN_CTL', 'output'), (5, 'BOOTSEL_CTL', 'output'),
                            (14, 'USB_DP', 'bidirectional'), (13, 'USB_DM', 'bidirectional'),
                            (10, 'LINK_S3_TX', 'output'), (11, 'LINK_RP_TX', 'input'),
                            (8, 'LINK_S3_RTS', 'output'), (9, 'LINK_RP_RTS', 'input')):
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
    # ---- NIO's GPIO LEDs (active low: the pin sinks, the anode on +3V3 through 1k) and button B, out right ---------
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
              'ESP32-S3-WROOM-1-N16R8: the FujiNet (fujinet-nio first; the fujiversal on-cart S3 map), on +3V3 (the buck).\n'
              'EN: 10k / 1 uF power-on delay.  The S3_RST button, the card RESET\n'
              '(rp-core, through the BAT54C) and the USB bridge\'s auto-program pair\n'
              '(usb sheet) all pull it low; S3_BOOT (NIO button A) and the same pair pull IO0.\n'
              'IO4 / IO5 drive the RP2354B\'s RUN and BOOTSEL; IO19 / IO20, the S3\'s own USB, host the RP\'s;\n'
              'IO17 / IO18 / IO15 / IO16: the link UART to the RP (TX, RX, RTS, CTS), the link NIO takes.\n'
              'microSD in SPI mode, 10k pull-ups on CS, DO, DAT1, DAT2 and CD.  WiFi (IO2) and bus (IO1) LEDs\n'
              'active low, as NIO drives them; button B on IO14.  WS2812B-2020 on +5V through the AHCT shifter.\n'
              'The 16 spare GPIOs (right) are not connected.')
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
    """The power tree, left to right (FujiNet-ISA Rev0's drawing): the BBC's aux +5V from J_AUX through its 0.75 A
    resettable fuse into the TPS2116's VIN1 (its MODE tied there: priority mode; PR1 from the 33k / 10k divider:
    valid above ~4.3 V), USB's VBUS through its 1.1 A fuse into VIN2; the mux's VOUT onto +5V; along +5V its bulk and
    pad, the RP2354B's LDO under the line (+3V3_RP: the RP and the bus buffers), then the S3's TLV62569 buck, its
    2.2 uH out to +3V3 with the 100k / 22k feedback divider under it.  One crossing: PR1 sits between VIN1 and MODE,
    the two pins its divider's top shares, so its line crosses the MODE tie."""
    page.wired = True
    page.crossing_budget = 1
    x_start = 50.8
    # the mux, VIN1 / VOUT on the +5V row
    y_o = 109.22
    dval = fit(page, 'U_MUX', '3', (snap(x_start + 76.2), y_o), {'3': WEST, '2': EAST, '1': SOUTH}, fields='abovebelow')
    mux_box = dval['body']
    dval['fields'] = [(mux_box[0], snap(mux_box[1] - 1.27), 'left'), (mux_box[2], snap(mux_box[1] - 1.27), 'right')]
    vin1, pr1, mode, vin2 = (page.pin_end('U_MUX', 3), page.pin_end('U_MUX', 4), page.pin_end('U_MUX', 5),
                             page.pin_end('U_MUX', 6))
    assert vin1[1] == y_o and pr1[1] < mode[1] < vin2[1]
    page.gnd(page.pin_end('U_MUX', 1))
    page.nc(page.pin_end('U_MUX', 8))
    # ---- the BBC's aux +5V: J_AUX -> fuse -> AUX_5V_F, along a line 12.7 above VIN1 ----------------------------
    y_f = snap(y_o - 12.7)
    x_t = snap(vin1[0] - 7.62)                     # the drop to VIN1 and MODE
    x_n = snap(x_t - 10.16)                        # the PR1 divider
    x_jx = snap(x_start - 15.24)
    for mirror in (None, 'x', 'y'):              # pins east, pin 1 on top (on the +5V line), pin 2 under it to GND
        jdv = pin_place(page, 'J_AUX', 1, 1, (x_jx, y_f), mirror=mirror, rot=180 if mirror else 0, fields='left')
        if page.pin_end('J_AUX', 1).dx > 0 and page.pin_end('J_AUX', 2)[1] > y_f:
            break
    assert page.pin_end('J_AUX', 1).dx > 0 and page.pin_end('J_AUX', 2)[1] > y_f
    page.wire(page.pin_end('J_AUX', 1), (x_start, y_f))
    ground(page, page.pin_end('J_AUX', 2))
    x_ta = snap(x_start + 2.54)
    x_fu = snap(x_start + 12.7)
    page.wire((x_start, y_f), (x_ta, y_f))
    page.wire((x_ta, y_f), (snap(x_ta), snap(y_f - 2.54)))
    page.rail((x_ta, snap(y_f - 2.54)), 'AUX_5V', 0)
    x_tpa = snap(x_start + 7.62)
    rail_line(page, (x_ta, y_f), [x_tpa, x_fu])
    tee_tp(page, 'TP_AUX', (x_tpa, y_f), fields='left', upper=False)
    fit(page, 'F_AUX', 1, (x_fu, y_f), {1: WEST}, fields='above')
    orient = page.pin_end('F_AUX', 2)
    x_cm, x_fl = snap(orient[0] + 5.08), snap(orient[0] + 12.7)
    rail_line(page, orient, [x_cm, x_fl, x_n, x_t])
    page.label((snap(x_fl + 1.27), y_f), 'AUX_5V_F', 'R')
    page.flag((x_fl, y_f), 'AUX_5V_F')
    tee_cap(page, 'C_MUX1', (x_cm, y_f))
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
    for idx, net in enumerate(('GND', 'AUX_5V', 'VBUS', design.S3_RAIL)):
        xpos = snap(x_start + 25.4 * idx)
        page.wire((xpos, y_f2), (snap(xpos + 10.16), y_f2))
        page.flag((snap(xpos + 10.16), y_f2), net)
        page.rail((xpos, y_f2), net, 0)
    page.text((x_start, snap(y_f2 + 10.16)), "PWR_FLAG: these nets reach their loads only through passive parts (the "
              "connectors, the fuses, the buck's inductor).", 1.27)
    rval = lambda kval: design.KEY[kval]
    page.text((x_start, 25.4),
              "Power tree: the 1MHz bus carries no power.  A lead from the BBC's auxiliary power output (Model B: the 6-way AMP\n"
              "on the PSU, +5V at 1.25 A for every add-on together; README, Power) into %s runs the card; USB-C runs it on\n"
              "the bench or on an Electron.\n"
              '  AUX_5V -> %s 0.75 A fuse -> VIN1 of the %s TPS2116 power mux (priority mode: MODE on VIN1; PR1 from\n'
              '  %s 33k / %s 10k, so VIN1 counts above 1.0 V x 43 / 10 = 4.3 V); VBUS -> %s 1.1 A fuse -> VIN2.\n'
              '  The mux takes the BBC\'s lead whenever it is up and blocks reverse current both ways.\n'
              '  +5V: the status LED and the two regulators.\n'
              '  %s AP2112K -> +3V3_RP: every RP2354B supply pin and the bus buffers (they come up together).\n'
              '  %s TLV62569 (2 A buck) -> +3V3: the ESP32-S3, the CP2102N and the microSD;\n'
              '  VOUT = 0.6 V x (1 + %s 100k / %s 22k) = 3.33 V; 2.2 uH and 2 x 22 uF (datasheet Table 4).\n'
              '%s, %s, %s, %s and %s are bring-up pads.'
              % (rval('J_AUX'), rval('F_AUX'), rval('U_MUX'), rval('R_PR1H'), rval('R_PR1L'), rval('F_VBUS'),
                 rval('U_LDO'), rval('U_BUCK'), rval('R_FBH'), rval('R_FBL'), rval('TP_AUX'), rval('TP_VBUS'),
                 rval('TP_5V'), rval('TP_3V3'), rval('TP_3V3S3')), 1.27)
    return page


# =========================================================================
ROOT_NOTES = """FujiNet for the BBC Micro, Rev0: an RP2354B + ESP32-S3 card at the end of a 34-way ribbon from the 1MHz bus (BBC
Model B, B+, Master 128; an Electron through an add-on that provides the same bus, such as the AP5; the Master Compact
has no 1MHz bus).

The RP serves FRED (&FC00-&FCFF) and JIM (&FD00-&FDFF) in software from a PIO core: a few registers at &FCD8 by default
(set in firmware) carry FujiBus bytes to and from the S3.  Every line meets a 3.3 V LVC part at J1; the data buffer listens
in every cycle and drives only while 1MHzE is high (its OE* = DRIVE . E_N delayed), letting go 36-88 ns after 1MHzE falls.
J2 passes the bus on, pin for pin.  The RP reaches the S3 by its native USB (the classic fujiversal link) and by its UART1
with RTS / CTS (the link fujinet-nio takes).

  bbc-bus   J1 and J2, 330k pull-downs, the receivers (a 74LVC245A for A0-A7, a 74LVC245A for D0-D7 through 33R, a 74LVC1G14
            for 1MHzE and its 1k / 56 pF delay, 3 x 74LVC2G17 for R/W, NPGFC, NPGFD, NRST and the delay), the OE* gate
            (74LVC1G08), the NIRQ / NNMI hooks (74LVC2G07) and the Analogue In hook behind open solder jumpers, the
            logic-analyser header; every receiver's RP side to rp-core
  rp-core   the RP2354B: its GPIOs (the buses from bbc-bus, the link UART), LED, debug-UART pads; its supplies and
            decoupling, core regulator, crystal, SWD, RUN / BOOTSEL / RESET, its USB out to the S3
  fujinet   the ESP32-S3 (the FujiNet, the RP's USB host and its link UART's other end), microSD, the WiFi / bus LEDs,
            button B, the WS2812 status light
  usb       USB-C (power, console, flashing), the USBLC6 ESD array, the CP2102N bridge and esptool's auto-program pair
  power     the BBC's aux +5V and USB's VBUS, each fused, into the TPS2116 mux -> +5V, the RP's LDO (+3V3_RP), the
            S3's buck (+3V3)

Firmware contract (tools/check_nets.py checks this netlist against it): docs/bbc_card.h (A0-A7 GPIO0-7, D0-D7 8-15, E_N 16,
R/W 17, NPGFC 18, NPGFD 19, NRST 20, DRIVE 21, IRQ pull 22, NMI pull 23, audio PWM 24, link UART1 36-39, debug UART 44 / 45,
LED 47).  The S3: the fujiversal on-cart map (SD 38-41, card detect 42, UART0 43 / 44, WS2812 48, USB host 19 / 20, RUN /
BOOTSEL 4 / 5) + the link UART 17 / 18 / 15 / 16, button B 14, LEDs 2 / 1 (fujinet-nio)."""


POWER_NOTE = """Rails, joined by their power symbols on every sheet (GND, AUX_5V, VBUS, +5V, +3V3, +3V3_RP, DVDD):
AUX_5V (the BBC's aux lead) -> fuse -> TPS2116 VIN1 (priority) / VBUS (USB-C) -> fuse -> VIN2; VOUT = +5V (status LED)
+5V -> TLV62569 buck -> +3V3 (ESP32-S3, CP2102N, microSD)
+5V -> AP2112K LDO -> +3V3_RP (RP2354B, the bus buffers) -> the RP's core regulator -> DVDD"""

# the bus side of the RP, top to bottom on bbc-bus's right and rp-core's left (None = a 2.54 gap)
BUS_RP = [('RP_A[0..7]', 'output'), None, ('RP_D[0..7]', 'bidirectional'), None, ('DRIVE', 'input'), None,
          ('RP_E_N', 'output'), ('RP_RNW', 'output'), ('RP_PGFC_N', 'output'), ('RP_PGFD_N', 'output'),
          ('RP_RST_N', 'output'), None, ('IRQ_PULL', 'input'), ('NMI_PULL', 'input'), ('AUD_PWM', 'input')]
LINK = [('LINK_RP_TX', 'output'), ('LINK_S3_TX', 'input'), ('LINK_S3_RTS', 'input'), ('LINK_RP_RTS', 'output')]


def root(root_sheet, sheets):
    """The block diagram in signal-flow order, left to right: bbc-bus (the headers, the receivers, the glue) into
    rp-core (the RP2354B), then the FujiNet half -- fujinet with usb under it; power above.  Every signal between
    sheets wired without a crossing: the bus side of the RP straight across (two buses and the lines); the RP's
    controls, USB and link UART straight across to the S3; S3_EN, S3_IO0 and the UART down nested channels to the USB
    bridge, S3_EN tapped by the RP's RESET on the way."""
    bidir, inp, outp = 'bidirectional', 'input', 'output'
    flip = {inp: outp, outp: inp, bidir: bidir}
    root_sheet.block('power', 30.48, 33.02, 63.5, 20.32)
    bus_pins = root_sheet.block('bbc-bus', 30.48, 76.2, 40.64, 50.8, right=BUS_RP)
    rp_right = ([('USB_DP', bidir), ('USB_DM', bidir), ('RUN_CTL', inp), ('BOOTSEL_CTL', inp), None] + LINK +
                [None] * 4 + [('S3_EN', bidir)])
    rpcore_pins = root_sheet.block('rp-core', 106.68, 76.2, 63.5, 50.8,
                                   left=[(elem[0], flip[elem[1]]) if elem else None for elem in BUS_RP],
                                   right=rp_right)
    fujinet_left = ([None] * 17 + [('USB_DP', bidir), ('USB_DM', bidir), ('RUN_CTL', outp), ('BOOTSEL_CTL', outp),
                                   None] + [(name, flip[kind]) for name, kind in LINK] + [None] * 4 +
                    [('S3_EN', bidir), ('S3_IO0', bidir), ('S3_TXD', outp), ('S3_RXD', inp)])
    fujinet_pins = root_sheet.block('fujinet', 254.0, 33.02, 30.48, 99.06, left=fujinet_left)
    usb_pins = root_sheet.block('usb', 254.0, 152.4, 30.48, 35.56,
                                left=[('S3_RXD', outp), ('S3_TXD', inp), ('S3_IO0', bidir), ('S3_EN', bidir)])
    for entry in BUS_RP:
        if not entry:
            continue
        net = entry[0]
        assert bus_pins[net][1] == rpcore_pins[net][1], (net, bus_pins[net], rpcore_pins[net])
        if '[' in net:
            root_sheet.bus(bus_pins[net], rpcore_pins[net])
        else:
            root_sheet.wire(bus_pins[net], rpcore_pins[net])
        root_sheet.label((snap(bus_pins[net][0] + 2.54), bus_pins[net][1]), net)
    for net in ('USB_DP', 'USB_DM', 'RUN_CTL', 'BOOTSEL_CTL') + tuple(name for name, kind in LINK):
        assert rpcore_pins[net][1] == fujinet_pins[net][1], (net, rpcore_pins[net], fujinet_pins[net])
        root_sheet.wire(rpcore_pins[net], fujinet_pins[net])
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
