"""How each sheet is drawn: placement and wiring, one function per sheet, and the root.

design.py owns the circuit; these functions only say where each part sits and how its pins are
joined (sch_draw.Sheet).  Parts are addressed by their design.py key (U_RP, C_IOV76, ...), never
by reference.  A sheet without a drawing function would be drawn as a draft (sch_draft.py: every pin
labelled); every sheet here is drawn.  sch_draw.Sheet.check(), gen_sch.check_hierarchy() and
gen_sch.netlist_parity() prove the drawing is exactly design.py's netlist, so a wiring slip here
fails the build.

The sheets follow the signal: on pcjr-bus the card edge on the left, every line one straight wire
through its bus switch to the right edge; on rp-core those buses into the RP2354B's GPIO units, its core
on the right.  The rp-core core, fujinet, usb and power drawings are FujiNet-C1P Rev0's (the same parts
and nets), the power sheet with the ISA / USB mux in front.
"""
import os
import design as D
import sch_draft
from sch_draw import Sheet, Pt, snap

DRAW = {}
PAPER = {'pcjr-bus': 'A1', 'memory': 'A3', 'rp-core': 'A2', 'fujinet': 'A3', 'usb': 'A3', 'power': 'A3'}
G = 2.54

# ---- pcjr-bus rows (2.54 mm each), one block per bus switch, every line on an even row so its pull-up /
# probe sits in the row beside it.  The edge is drawn in units by switch on these rows.
_every_other = lambda items: [x for it in items for x in (it, None)][:-1]
def _unit_pads(chans):
    """The edge pads a switch's unit draws, top first, in its channel order (the IRQ hook's five fingers in
    its place, the IOCHRDY hook's finger in its)."""
    out = []
    for net_a, net_b in chans:
        if net_a == 'HOOK_IRQ':
            out += [D.EDGE_PIN[D.IRQ_NET % i] for i in D.IRQS]
        elif net_a == 'HOOK_RDY':
            out.append(D.EDGE_PIN[D.RDY_NET])
        elif net_a:
            out.append(D.EDGE_PIN[net_a])
    return out


EDGE_UNIT_PADS = {u + 1: _unit_pads(chans) for u, (key, chans) in enumerate(D.SWITCHES)}   # unit -> pads, top first
EDGE_RIGHT = {u: _every_other(pads) for u, pads in EDGE_UNIT_PADS.items()}
_gnd = sorted((p for p, (n, _) in D.EDGE.items() if n == 'GND'), key=lambda p: (p[0], int(p[1:])))
_p5 = sorted((p for p, (n, _) in D.EDGE.items() if n == D.EDGE_5V), key=lambda p: (p[0], int(p[1:])))
_nc = sorted((p for p, (n, _) in D.EDGE.items() if n is None), key=lambda p: (p[0], int(p[1:])))
EDGE_BOTTOM = _every_other(_gnd) + [None, None] + [_p5[0], None, None, None, _p5[1]] + [None, None] + _every_other(_nc)
EDGE_PWR_UNIT = len(EDGE_UNIT_PADS) + 1
GROUP_ROW = {1: 0, 2: 32, 3: 64, 4: 96, 5: 128}      # each unit's first row
UNIT_SWITCH = {u + 1: key for u, (key, chans) in enumerate(D.SWITCHES)}

# ---- the RP's GPIO units on rp-core, in their switches' channel order
RP_LEFT = {u: list(gp) for u, gp in D.RP_UNIT_GPIOS.items() if u < D.RP_REST_UNIT}
RP_LEFT[D.RP_REST_UNIT] = _every_other([D.GPIO_OF[n] for n in D.JUMPERS])
RP_RIGHT = {D.RP_REST_UNIT: [33, None, None, 37, None, None, 39, None, None, 40, None, None, 46, None, None, 47]}


class KSheet(Sheet):
    """A Sheet whose parts are addressed by design.py key (references also work)."""
    def place(self, ref, *a, **k):
        return Sheet.place(self, D.KEY.get(ref, ref), *a, **k)

    def N(self, ref, net):
        return Sheet.N(self, D.KEY.get(ref, ref), net)

    def P(self, ref, num, unit=None):
        return Sheet.P(self, D.KEY.get(ref, ref), num, unit)


def sheet(stem):
    def deco(f):
        DRAW[stem] = f
        return f
    return deco


def draw(stem, syms, parts, cross):
    sh = KSheet(stem, syms, parts, PAPER[stem])
    if stem in DRAW and not os.environ.get('SCH_ALL_DRAFT'):
        DRAW[stem](sh)
    else:
        sch_draft.draft(sh, cross)
    return sh


def draw_root(syms, sheets):
    if os.environ.get('SCH_ALL_DRAFT') or 'root' not in DRAW:
        return sch_draft.draft_root(syms, sheets)
    return DRAW['root'](Sheet('root', syms, [], 'A3'), sheets)


# =========================================================================
# helpers
L_, R_, U_, D_ = (-1, 0), (1, 0), (0, -1), (0, 1)


def pin_place(sh, key, unit, pad, xy, **kw):
    """Place a unit so that pin `pad` lands on xy (both on the grid)."""
    d = sh.place(key, 0, 0, unit=unit, **kw)
    p = d['pins'][str(pad)]
    return sh.place(key, snap(xy[0] - p[0]), snap(xy[1] - p[1]), unit=unit, **kw)


def npin(sh, key, net, unit=None):
    """The pin end of `key`'s pin on `net` (in `unit` if given)."""
    ref = D.KEY[key]
    for (r, u), d in sh.placed.items():
        if r == ref and (unit is None or u == unit):
            for num, pt in d['pins'].items():
                if d['part'].pins.get(num) == net:
                    return pt
    raise KeyError('%s: %s has no placed pin on %s' % (sh.stem, key, net))


def fit(sh, key, pad, xy, want, unit=1, **kw):
    """Place a unit with pin `pad` on xy, turned (mirrored if need be) so that every pin in
    `want` ({pad: (dx, dy)}) points out that way."""
    for mirror in (None, 'x', 'y'):
        for rot in (0, 90, 180, 270):
            d = pin_place(sh, key, unit, pad, xy, rot=rot, mirror=mirror, **kw)
            if all((d['pins'][str(k)].dx, d['pins'][str(k)].dy) == v for k, v in want.items()):
                return d
    raise ValueError('%s: no orientation of %s fits %s' % (sh.stem, key, want))


def ncs(sh, key, unit=1):
    """No-connect flags on every unused pin of a placed unit."""
    ref = D.KEY[key]
    for num, pt in sh.placed[(ref, unit)]['pins'].items():
        if sh.parts[ref].pins[num] is None:
            sh.nc(pt)


def ground(sh, pin, n=2.54):
    """A pin to GND: a short stub, then the symbol hanging below (sideways pins turn down)."""
    if (pin.dx, pin.dy) == (0, 1):
        return sh.gnd(pin, n)
    e = sh.stub(pin, n)
    sh.rail(e, 'GND', 0)
    return e


def tee_cap(sh, key, pt, fields='right'):
    """A capacitor hanging from a point ON a horizontal line (the caller splits the line there),
    its ground under it."""
    fit(sh, key, 1, (pt[0], snap(pt[1] + 2.54)), {1: U_}, fields=fields)
    sh.wire(pt, sh.P(key, 1))
    sh.gnd(sh.P(key, 2))


def tee_tp(sh, key, pt, fields='right', up=True):
    """A bring-up pad standing on (up) or hanging from (not up) a point of a horizontal line."""
    if up:
        fit(sh, key, 1, (pt[0], snap(pt[1] - 2.54)), {1: D_}, fields=fields)
    else:
        fit(sh, key, 1, (pt[0], snap(pt[1] + 2.54)), {1: U_}, fields=fields)
    sh.wire(pt, sh.P(key, 1))


def rail_line(sh, a, xs):
    """A horizontal line from a, split at every x in xs (so tees land on wire ends)."""
    pts = [a] + [(x, a[1]) for x in xs]
    for p, q in zip(pts, pts[1:]):
        sh.wire(p, q)
    return pts[-1]


def supply_pin(sh, pin, net, cap=None, fields=None):
    """A supply pin wired straight out to its rail symbol, its decoupling capacitor on a tee
    beside it, hanging down from a short stub (to the right of a vertical pin, below a horizontal
    one) with its ground under it -- beside the pin it serves."""
    o = (pin.dx, pin.dy)
    out, t = {(0, -1): (22.86, 15.24), (0, 1): (22.86, 7.62), (1, 0): (22.86, 7.62), (-1, 0): (22.86, 7.62)}[o]
    end = (snap(pin[0] + o[0] * out), snap(pin[1] + o[1] * out))
    sh.wire(pin, end)
    if net == 'GND':
        sh.rail(end, 'GND', {(0, 1): 0, (1, 0): 90, (0, -1): 180, (-1, 0): 270}[o])
    else:
        sh.rail(end, net, {(0, -1): 0, (-1, 0): 90, (0, 1): 180, (1, 0): 270}[o])
    if not cap:
        return end
    tee = (snap(pin[0] + o[0] * t), snap(pin[1] + o[1] * t))
    st = (tee[0] + 5.08, tee[1]) if o[1] != 0 else (tee[0], tee[1] + 2.54)
    sh.wire(tee, st)
    pin_place(sh, cap, 1, 1, st, fields=fields or ('left' if o == (-1, 0) else 'right'))
    sh.gnd(sh.P(cap, 2))
    return end


def hres(sh, key, xy):
    """A horizontal resistor, pin 1 on xy facing left, its reference and value side by side above
    it (a ladder of these 2 x 2.54 apart keeps every name clear of the neighbouring lines)."""
    d = fit(sh, key, 1, xy, {1: L_})
    cx = (sh.P(key, 1)[0] + sh.P(key, 2)[0]) / 2
    y = snap(xy[1] - 2.54)
    d['fields'] = [(round(cx - 0.635, 3), y, 'right'), (round(cx + 0.635, 3), y, 'left')]
    return d


# =========================================================================
def hres_u(sh, key, unit, xy):
    """hres() for one resistor of a 4-resistor array (unit u = pins u and 9-u), pin u on xy facing left."""
    d = fit(sh, key, unit, xy, {unit: L_}, unit=unit)
    cx = (sh.P(key, unit, unit)[0] + sh.P(key, 9 - unit, unit)[0]) / 2
    y = snap(xy[1] - 2.54)
    d['fields'] = [(round(cx - 0.635, 3), y, 'right'), (round(cx + 0.635, 3), y, 'left')]
    return d


def side_res(sh, key, unit, pt, rail, up=False, show=False):
    """A resistor of an array hanging off a horizontal line at pt, drawn horizontally in the row beside
    it (below, or above with up): a 2.54 stub from the line, the resistor running right, its far end on a
    rail symbol pointing right.  Fields hidden unless show (then right of the rail symbol)."""
    y = snap(pt[1] + (-G if up else G))
    sh.wire(pt, (pt[0], y))
    d = fit(sh, key, unit, (pt[0], y), {unit: L_}, unit=unit)
    far = sh.P(key, 9 - unit, unit)
    sh.rail(far, rail, 90 if rail == 'GND' else 270)
    if show == 'left':                   # the array's name left of its first resistor, in its row
        near = sh.P(key, unit, unit)
        d['fields'] = [(snap(near[0] - 8.89), y, 'right'), (snap(near[0] - 1.27), y, 'right')]
    elif show:
        off = 8.89 if rail == 'GND' else 13.97
        d['fields'] = [(snap(far[0] + off), y, 'left'), (snap(far[0] + off + 7.62), y, 'left')]
    else:
        d['hide_fields'] = ('Reference', 'Value')
    return d


def side_r(sh, key, pt, rail, up=True):
    """side_res() for a single resistor (pin 2 on the line), its fields beyond the rail symbol."""
    y = snap(pt[1] + (-G if up else G))
    sh.wire(pt, (pt[0], y))
    d = fit(sh, key, 2, (pt[0], y), {2: L_})
    far = sh.P(key, 1)
    sh.rail(far, rail, 90 if rail == 'GND' else 270)
    d['fields'] = [(snap(far[0] + 13.97), y, 'left'), (snap(far[0] + 19.05), y, 'left')]
    return d


def side_probe(sh, unit, pt, show=False):
    """One unit of the logic-analyser header in the row under a line, tapped at pt; its ground right."""
    y = snap(pt[1] + G)
    sh.wire(pt, (pt[0], y))
    d = pin_place(sh, 'J_LA', unit, 2 * unit - 1, (pt[0], y), fields='above')
    sh.rail(sh.P('J_LA', 2 * unit, unit), 'GND', 90)
    if show:
        b = d['body']
        d['fields'] = [(snap(b[2] + 10.16), y, 'left'), (snap(b[2] + 15.24), y, 'left')]
    else:
        d['hide_fields'] = ('Reference', 'Value')
    return d


def foot_supply(sh, pin, cap, side=1):
    """A logic part's VCC pin (pointing down) to +3V3_RP: a stub down, the rail symbol beside it, its
    100 nF on a tee further along (side +1 = right)."""
    y = snap(pin[1] + 2 * G)
    xr, xc = snap(pin[0] + side * 2 * G), snap(pin[0] + side * 4 * G)
    sh.wire(pin, (pin[0], y), (xr, y), (xc, y))
    sh.wire((xr, y), (xr, snap(y - G)))
    sh.rail((xr, snap(y - G)), D.RP_RAIL, 0)
    fit(sh, cap, 1, (xc, snap(y + G)), {1: U_}, fields='right' if side > 0 else 'left')
    sh.wire((xc, y), sh.P(cap, 1))
    sh.gnd(sh.P(cap, 2))


# =========================================================================
PROBE_UNIT = {net: idx + 1 for idx, net in enumerate(D.LA_NETS)}


def j_unit(sh, key, unit, pad, xy, value=False):
    """One unit of the edge with pin `pad` on xy: reference over the body, the value under unit 1 only."""
    d = pin_place(sh, key, unit, pad, xy, fields='abovebelow')
    b = d['body']
    d['fields'] = [(b[0], snap(b[1] - 1.27), 'left'), (b[0], snap(b[3] + 2.54), 'left')]
    if not value:
        d['hide_fields'] = ('Value',)
    return d


def spare_res(sh, key, unit, xy, rail):
    """An unused resistor of an array in the row at xy: its line end open, its common end on the rail."""
    d = fit(sh, key, unit, xy, {unit: L_}, unit=unit)
    d['hide_fields'] = ('Reference', 'Value')
    sh.nc(sh.P(key, unit, unit))
    sh.rail(sh.P(key, 9 - unit, unit), rail, 270)


def jumper(sh, key, xy):
    """A solder jumper lying in a line, its slot-side pin (2) on xy facing left; name and label above it."""
    d = fit(sh, key, 2, xy, {2: L_})
    b = d['body']
    cx = round((b[0] + b[2]) / 2, 3)
    y = snap(xy[1] - 2.54)
    d['fields'] = [(round(cx - 0.635, 3), y, 'right'), (round(cx + 0.635, 3), y, 'left')]
    return d


@sheet('pcjr-bus')
def pcjr_bus(sh):
    """The card edge to the RP2354B's buses, left to right, one block per bus switch: the edge's unit, each
    line one straight wire into its SN74CB3T3245 (A = the PCjr) and out of it (B = the RP) to the rp-core
    sheet.  The control block takes the hooks first: IRQ2 / 3 / 4 / 5 / 7 each through its solder jumper onto
    one comb, HOOK_IRQ, that meets the switch's first channel on IRQ7's row; IOCHRDY through its jumper.  The
    strobes take their 100k pull-ups in the row under them (RP side), the probed lines the logic-analyser
    header's units.  No crossings."""
    sh.wired = True
    sh.crossing_budget = 0
    J = 'J_ISA'
    y0 = 40.64
    row = lambda r: snap(y0 + r * G)
    x_e0 = 50.8                                  # the edge units' pin ends
    x_jp = snap(x_e0 + 10 * G)                   # the jumpers' slot-side pins
    x_cb = snap(x_e0 + 18 * G)                   # the IRQ comb
    x_si = snap(x_e0 + 24 * G)                   # every switch's A (slot-side) pin ends
    x_so = snap(x_si + 10 * G)                   # every switch's B (RP-side) pin ends
    x_pu = snap(x_so + 3 * G)                    # strobe pull-up tees
    x_pr = snap(x_so + 22 * G)                   # probe tees
    x_rb = snap(x_so + 30 * G)                   # the RP_A / RP_D buses
    x_e = snap(x_so + 38 * G)                    # where everything leaves for rp-core
    shown = set()
    rp_pts = {'RP_A[0..19]': [], 'RP_D[0..7]': []}
    for u, pads in EDGE_UNIT_PADS.items():
        r0 = GROUP_ROW[u]
        key = UNIT_SWITCH[u]
        j_unit(sh, J, u, pads[0], (x_e0, row(r0)), value=u == 1)
        part = D.BY_KEY[key]
        chans = dict(D.SWITCHES)[key]
        # the switch: its first channel on the row of the edge pin that feeds it
        first_net = chans[0][0]
        first_pad = D.EDGE_PIN[D.IRQ_NET % D.IRQS[-1]] if first_net == 'HOOK_IRQ' else D.EDGE_PIN[first_net]
        y_first = row(r0 + 2 * pads.index(first_pad))
        a_pin = next(num for num, n in part.pins.items() if n == first_net)
        db = pin_place(sh, key, 1, a_pin, (x_si, y_first), fields='abovebelow')
        bb = db['body']
        db['fields'] = [(bb[0], snap(bb[1] - 1.27), 'left'), (bb[2], snap(bb[1] - 1.27), 'right')]
        comb = []
        for i, pad in enumerate(pads):
            y = row(r0 + 2 * i)
            net = D.EDGE[pad][0]
            h = sh.P(J, pad, u)
            assert h[1] == y, (pad, h, y)
            sh.label((snap(h[0] + 1.27), y), net, 'R')
            if net in [D.IRQ_NET % i for i in D.IRQS]:   # -> its jumper -> the comb
                jkey = 'JP_IRQ%s' % net.rsplit('IRQ', 1)[1]
                jumper(sh, jkey, (x_jp, y))
                sh.wire(h, sh.P(jkey, 2))
                sh.wire(sh.P(jkey, 1), (x_cb, y))
                comb.append(y)
                continue
            if net == D.RDY_NET:                     # -> its jumper -> the switch
                jumper(sh, 'JP_RDY', (x_jp, y))
                sh.wire(h, sh.P('JP_RDY', 2))
                a = sh.P('JP_RDY', 1)
                sh.label((snap(a[0] + 1.27), y), 'HOOK_RDY', 'R')
                sh.wire(a, sh.N(D.KEY[key], 'HOOK_RDY'))
                net = 'HOOK_RDY'
            else:
                sh.wire(h, sh.N(D.KEY[key], net))
            assert sh.N(D.KEY[key], net)[1] == y, (net, y)
        if comb:                                     # the IRQ comb: down to IRQ7's row, on into channel 1
            for ya, yb in zip(comb, comb[1:]):
                sh.wire((x_cb, ya), (x_cb, yb))
            hk = sh.N(D.KEY[key], 'HOOK_IRQ')
            assert hk[1] == comb[-1], (hk, comb)
            sh.wire((x_cb, comb[-1]), hk)
            sh.label((snap(x_cb + 1.27), comb[-1]), 'HOOK_IRQ', 'R')
        # the RP side
        for k, (net_a, net_b) in enumerate(chans):
            pin_a, pin_b = D.CH3245[k]
            if net_b is None:                        # a spare channel: both ends open
                sh.nc(sh.P(key, pin_a))
                sh.nc(sh.P(key, pin_b))
                continue
            o = sh.P(key, pin_b)
            y = o[1]
            if net_b.startswith(('RP_A', 'RP_D')) and net_b[4:].isdigit():
                bn = 'RP_D[0..7]' if net_b.startswith('RP_D') else 'RP_A[0..19]'
                rp_pts[bn].append(sh.entry(o, net_b, x_rb, up=True))
            else:
                sh.wire(o, (x_e, y))
                sh.label((snap(o[0] + 1.27), y), net_b, 'R')
                sh.hlabel(Pt(x_e, y, 1, 0), net_b, 'R', 'input' if net_b in ('RP_IRQ', 'RP_RDY') else 'output')
            if net_b in D.STROBES:
                unit = D.STROBES.index(net_b) + 1
                side_res(sh, 'RN_STB', unit, (x_pu, y), D.RP_RAIL, show='RN_STB' not in shown)
                shown.add('RN_STB')
            if net_b in PROBE_UNIT:
                side_probe(sh, PROBE_UNIT[net_b], (x_pr, y), show=net_b == 'RP_MEMR_N')
        foot(sh, key)
    # ---- the expansion RAM's taps (the memory sheet): the A and D buses leave on the left by name, beside the
    # edge units that carry their first members; -MEMR / -MEMW off their lines, each into the odd row above it
    for bname, net in (('JR_A[0..19]', 'JR_A0'), ('JR_D[0..7]', 'JR_D0')):
        y = sh.P(J, D.EDGE_PIN[net])[1]
        sh.bus((snap(x_e0 - 12 * G), y), (snap(x_e0 - 8 * G), y))
        sh.hlabel(Pt(snap(x_e0 - 12 * G), y, -1, 0), bname, 'L', 'output' if bname.startswith('JR_A') else 'bidirectional')
    for net in ('JR_MEMR_N', 'JR_MEMW_N'):
        y = sh.P(J, D.EDGE_PIN[net])[1]
        t = (snap(x_e0 + 8 * G), y)
        sh.wire(t, (t[0], snap(y - G)), (snap(t[0] + G), snap(y - G)))
        sh.hlabel(Pt(snap(t[0] + G), snap(y - G), 1, 0), net, 'R', 'output')
    # ---- the RP buses out to the right ---------------------------------------------------------------
    for bname, pts in rp_pts.items():
        top = min(p[1] for p in pts)
        bot = max(p[1] for p in pts)
        sh.bus((x_rb, bot), (x_rb, top), (x_e, top))
        sh.hlabel(Pt(x_e, top, 1, 0), bname, 'R', 'output' if bname.startswith('RP_A') else 'bidirectional')

    # ---- the edge's grounds, +5V and open fingers; the switches' bulk -----------------------------------
    j_unit(sh, J, EDGE_PWR_UNIT, _gnd[0], (snap(x_e + 20 * G), row(GROUP_ROW[3] + 4)))
    for pad in _gnd:
        sh.gnd(sh.P(J, pad, EDGE_PWR_UNIT))
    for pad in _p5:
        sh.sup(sh.P(J, pad, EDGE_PWR_UNIT), D.EDGE_5V, rot=180)
    for pad in _nc:
        sh.nc(sh.P(J, pad, EDGE_PWR_UNIT))
    bus_buffer_bulk(sh, snap(x_e + 20 * G), row(GROUP_ROW[4] + 8))
    sh.text((snap(x_e + 14 * G), row(GROUP_ROW[1])),
            'The IBM PCjr I/O channel (Technical Reference p.2-22), the sidecar connector: an AMP 532771-2 receptacle\n'
            'toward the PCjr and an AMP 532773-2 shroud for the next sidecar, pressed through the board (pass-through).\n'
            'Every line the firmware uses reaches the RP2354B through an SN74CB3T3245 FET bus switch (OE* low, VCC =\n'
            '+3V3_RP): transparent both ways, its RP side clamped to ~VCC and isolated while the card\'s rails are down.\n'
            'In PCjr mode (CLK strapped low on rp-core) the firmware pulls -CARD SLCTD (GP32) low, open drain, in each\n'
            'answer, and drives D0-D7 straight from its GPIOs.  The strobes are pulled up (RP side) off the PCjr.\n'
            'Hooks, open as shipped: GP36 to READY through JP_RDY; GP38 to IRQ2 or IRQ7 through its jumper.\n'
            'The expansion RAM (the memory sheet) takes A0-A19, D0-D7, -MEMR and -MEMW on the PCjr side of the switches.\n'
            'Not used: +12V, CLK, DRQ0 / -DACK0, HLDA / -HRQ, IO/-M, IRQ1, AUDIO IN, the reserved pin.', 1.27)
    return sh


def bus_buffer_bulk(sh, x, y):
    """The bus switches' 10 uF on +3V3_RP."""
    sh.rail((x, y), D.RP_RAIL, 0)
    sh.wire((x, y), (snap(x + 3 * G), y))
    fit(sh, 'C_SWBULK', 1, (snap(x + 3 * G), snap(y + G)), {1: U_}, fields='right')
    sh.wire((snap(x + 3 * G), y), sh.P('C_SWBULK', 1))
    sh.gnd(sh.P('C_SWBULK', 2))


def foot(sh, key):
    """VCC / GND / OE* / NC of a placed bus switch (VCC leftmost: its 100 nF goes left)."""
    sh.gnd(sh.P(key, 19))                                  # OE* low: always on
    sh.gnd(sh.P(key, 10))
    sh.nc(sh.P(key, 1))
    foot_supply(sh, sh.P(key, 20), 'C_' + key[2:], side=-1)


# =========================================================================
def rail_foot(sh, pin, net, caps, side=-1):
    """A supply pin pointing down to `net`: a stub down, the rail symbol beside it, its capacitors on tees further
    along (side -1 = left), each hanging from the line with its ground under it."""
    y = snap(pin[1] + 2 * G)
    xr = snap(pin[0] + side * 2 * G)
    xs = [snap(pin[0] + side * (4 + 5 * k) * G) for k in range(len(caps))]
    sh.wire(pin, (pin[0], y), (xr, y), *[(x, y) for x in xs])
    sh.wire((xr, y), (xr, snap(y - G)))
    sh.rail((xr, snap(y - G)), net, 0)
    for x, cap in zip(xs, caps):
        fit(sh, cap, 1, (x, snap(y + G)), {1: U_}, fields='right' if side > 0 else 'left')
        sh.wire((x, y), sh.P(cap, 1))
        sh.gnd(sh.P(cap, 2))


@sheet('memory')
def memory(sh):
    """The expansion RAM, from the address bus on the left: the CY62148E's A pins on the bus, its OE* / WE* and data
    out to the right (-MEMR, -MEMW, the D bus); under it the 74HCT151, its selects on the same bus (A17-A19), its
    inputs tied high (1-4) or low, its Y* up the right into the SRAM's CE*; its E* (the DIP's RAM switch, from rp-core)
    pulled up to the RAM's rail and out under it.  No crossings."""
    sh.wired = True
    sh.crossing_budget = 0
    rail = D.RAM_RAIL
    num = {nm: pin for pin, nm in D.SRAM_PIN.items()}
    x_sa, y_a0 = 127.0, 50.8                     # the SRAM's address pin ends, chip A0's row
    x_b = snap(x_sa - 6 * G)                     # the A bus
    x_l = snap(x_b - 12 * G)                     # its hierarchical label
    d = pin_place(sh, 'U_RAM', 1, num['A0'], (x_sa, y_a0), fields='abovebelow')
    b = d['body']
    d['fields'] = [(b[0], snap(b[1] - 4.318), 'left'), (b[0], snap(b[1] - 1.778), 'left')]
    x_sr = sh.P('U_RAM', num['OE'])[0]           # the SRAM's right pin ends
    x_db = snap(x_sr + 6 * G)                    # the D bus
    x_ce = snap(x_sr + 2 * G)                    # CE*'s run up from the '151
    x_r = snap(x_sr + 20 * G)                    # the right-hand hierarchical labels
    # ---- the '151 under it, its I0 on the SRAM's left pin column
    y_d = snap(y_a0 + 101.6)
    dd = pin_place(sh, 'U_RAMDEC', 1, 4, (x_sa, snap(y_d - 15.24)), fields='abovebelow')
    db = dd['body']
    dd['fields'] = [dd['fields'][0], (snap(db[2] + 1.27), snap(db[3] - 1.27), 'left')]   # the value clear of GND's pin
    assert sh.P('U_RAMDEC', 6)[0] == x_sr, (sh.P('U_RAMDEC', 6), x_sr)
    # ---- the address bus: the SRAM's A pins, then the '151's selects
    pts = [sh.entry(sh.P('U_RAM', num['A%d' % k]), sh.parts[D.KEY['U_RAM']].pins[str(num['A%d' % k])], x_b)
           for k in range(19)]
    pts += [sh.entry(sh.P('U_RAMDEC', p), sh.parts[D.KEY['U_RAMDEC']].pins[str(p)], x_b) for p in (11, 10, 9)]
    top = min(p[1] for p in pts)
    sh.bus((x_b, max(p[1] for p in pts)), (x_b, top), (x_l, top))
    sh.hlabel(Pt(x_l, top, -1, 0), 'JR_A[0..19]', 'L', 'input')
    # ---- OE* / WE* out to the right; the data down the D bus
    for nm, net in (('OE', 'JR_MEMR_N'), ('WE', 'JR_MEMW_N')):
        p = sh.P('U_RAM', num[nm])
        sh.wire(p, (x_r, p[1]))
        sh.label((snap(p[0] + 1.27), p[1]), net, 'R')
        sh.hlabel(Pt(x_r, p[1], 1, 0), net, 'R', 'input')
    dpts = [sh.entry(sh.P('U_RAM', num['IO%d' % k]), sh.parts[D.KEY['U_RAM']].pins[str(num['IO%d' % k])], x_db)
            for k in range(8)]
    dtop = min(p[1] for p in dpts)
    sh.bus((x_db, max(p[1] for p in dpts)), (x_db, dtop), (x_r, dtop))
    sh.hlabel(Pt(x_r, dtop, 1, 0), 'JR_D[0..7]', 'R', 'bidirectional')
    # ---- the SRAM's supply: VCC to the RAM's rail with its 100 nF and the bulk, VSS to ground
    rail_foot(sh, sh.P('U_RAM', num['VCC']), rail, ['C_RAM', 'C_RAMBULK'])
    sh.gnd(sh.P('U_RAM', num['VSS']))
    # ---- the '151: inputs 1-4 high (20000h-9FFFFh), 0 and 5-7 low; Y* up into CE*; Y open
    for k, pin in enumerate((4, 3, 2, 1, 15, 14, 13, 12)):
        p = sh.P('U_RAMDEC', pin)
        if D.DEC_IN[k] == 'GND':
            sh.gnd(p, G, rot=270)
        else:
            sh.sup(p, rail, G, rot=90)
    sh.nc(sh.P('U_RAMDEC', 5))
    yz = sh.P('U_RAMDEC', 6)
    ce = sh.P('U_RAM', num['CE'])
    sh.wire(yz, (x_ce, yz[1]), (x_ce, ce[1]), ce)
    sh.label((snap(yz[0] + 1.27), yz[1]), 'RAM_CE_N', 'R')
    vcc = sh.P('U_RAMDEC', 16)
    y = snap(vcc[1] - 4 * G)
    xr, xc = snap(vcc[0] + 2 * G), snap(vcc[0] + 4 * G)
    sh.wire(vcc, (vcc[0], y), (xr, y), (xc, y))
    sh.rail((xr, y), rail, 0)
    fit(sh, 'C_RAMDEC', 1, (xc, snap(y + G)), {1: U_}, fields='left')
    sh.wire((xc, y), sh.P('C_RAMDEC', 1))
    sh.gnd(sh.P('C_RAMDEC', 2))
    sh.gnd(sh.P('U_RAMDEC', 8))
    # ---- E*: the DIP's RAM switch, pulled up here (OFF = the RAM disabled), in from the right under the '151
    e = sh.P('U_RAMDEC', 7)
    y_en = snap(y_d + 33.02)
    x_e = snap(e[0] - 2 * G)
    x_pu = snap(x_sr + 6 * G)
    sh.wire(e, (x_e, e[1]), (x_e, y_en), (x_pu, y_en), (x_r, y_en))
    sh.label((snap(x_e + 1.27), y_en), 'RAM_EN_N', 'R')
    sh.hlabel(Pt(x_r, y_en, 1, 0), 'RAM_EN_N', 'R', 'input')
    side_r(sh, 'R_RAMEN', (x_pu, y_en), rail, up=False)
    sh.text((x_sa - 10 * G, 20.32),
            'Expansion RAM: 512K at 20000h-9FFFFh (128K-640K), on the PCjr side of the bus switches, independent of the\n'
            'RP2354B.  The 74HCT151 looks A19..A17 up: inputs 1-4 (20000h-9FFFFh) are high, so its Y* (CE*) falls for them;\n'
            'A0-A18 go to the chip straight, so 80000h-9FFFFh lands on its 00000h-1FFFFh.  -MEMR is OE*, -MEMW WE*.\n'
            'No READY (the RAM answers at zero wait states) and no -CARD SLCTD (only bus expansion uses it).  The DIP\n'
            'switch\'s RAM position (rp-core) is the \'151\'s E*: OFF (pulled up) disables the RAM, for a PCjr that\n'
            'already has memory at 128K-640K.  Powered from PCJR_5V ahead of the card\'s 0.5 A fuse (its 0.7 ohm would sag\n'
            'the 4.5 V-minimum SRAM in a WiFi burst): the RAM lives only while the PCjr is on.', 1.27)
    return sh


# =========================================================================
@sheet('rp-core')
def rp_core(sh):
    """The RP2354B: its GPIO units on the left (rp_gpio), taking the buses and lines from pcjr-bus; its core
    unit and the circuit around it (FujiNet-StudioII Rev0's drawing) on the right: every supply pin
    with its 100 nF beside it; along the top the QSPI_SS strap and BOOTSEL, the USB pair and the
    core-regulator corner (VREG_LX -> 3.3 uH -> DVDD, VREG_AVDD through 33R); along the bottom the
    crystal, RUN with its pull-up (SWD open), the S3's RUN control and the RESET steering pair.  The USB
    pair, the S3's BOOTSEL / RUN controls and S3_EN leave on the right, to the fujinet sheet."""
    sh.wired = True
    sh.crossing_budget = 0                         # planar
    U = 'U_RP'
    sh.place(U, 210.82, 160.02, unit=D.RP_CORE_UNIT, fields='abovebelow')
    P = lambda n: sh.P(U, n, D.RP_CORE_UNIT)
    R3, DV = D.RP_IO_RAIL, 'DVDD'
    ncs(sh, U, D.RP_CORE_UNIT)                         # the QSPI flash pins: no flash fitted
    # ---- the decoupling ring: every supply pin to its rail, its cap beside it ------------------
    for n, cap in ((76, 'C_IOV76'), (69, 'C_QSPI'), (68, 'C_OTP'), (64, 'C_VREGIN')):
        supply_pin(sh, P(n), R3, cap)
    for n, cap in ((41, 'C_IOV41'), (50, 'C_IOV50'), (59, 'C_ADC'), (60, 'C_IOV60'), (24, 'C_IOV24'),
                   (29, 'C_IOV29'), (5, 'C_IOV5'), (15, 'C_IOV15')):
        supply_pin(sh, P(n), R3, cap)
    for n, cap in ((51, 'C_DV51'), (32, 'C_DV32'), (10, 'C_DV10')):
        supply_pin(sh, P(n), DV, cap)
    supply_pin(sh, P(65), DV)                          # VREG_FB senses DVDD
    for n in (62, 81):
        supply_pin(sh, P(n), 'GND')
    i76 = P(76)                                        # the IO rail's bulk, on IOVDD 76's run
    t = (i76[0], snap(i76[1] - 20.32))
    fit(sh, 'C_IOBULK', 1, (snap(t[0] - 5.08), t[1]), {1: U_}, fields='left')
    sh.wire(t, sh.P('C_IOBULK', 1))
    sh.gnd(sh.P('C_IOBULK', 2))
    # ---- the core regulator: VREG_LX -> 3.3 uH -> DVDD; VREG_AVDD through 33R from the IO rail ---
    lx = P(63)
    fit(sh, 'L_RP', 2, (lx[0], snap(lx[1] - 10.16)), {2: D_}, fields='right')
    sh.wire(lx, sh.P('L_RP', 2))
    sh.label((lx[0], snap(lx[1] - 1.27)), 'RP_LX', 'U')
    sh.sup(sh.P('L_RP', 1), DV)
    av = P(61)
    tee = (av[0], snap(av[1] - 12.7))
    fit(sh, 'R_AVDD', 2, tee, {2: D_}, fields='right')
    sh.wire(av, tee)
    sh.label((av[0], snap(av[1] - 1.27)), 'VREG_AVDD', 'U')
    sh.sup(sh.P('R_AVDD', 1), R3)
    st = (snap(tee[0] + 12.7), tee[1])
    sh.wire(tee, st)
    fit(sh, 'C_AVDD', 1, st, {1: U_}, fields='right')
    sh.gnd(sh.P('C_AVDD', 2))
    sh.flag(st, 'VREG_AVDD')
    # DVDD's bulk, its bring-up pad and its PWR_FLAG (the regulator drives it through the inductor)
    xd, yd = snap(st[0] + 15.24), snap(tee[1] - 5.08)
    sh.rail((xd, yd), DV, 0)
    e = sh.wire((xd, yd), (snap(xd + 12.7), yd))
    fit(sh, 'C_DVBULK', 1, (xd, yd), {1: U_}, fields='right')
    sh.gnd(sh.P('C_DVBULK', 2))
    fit(sh, 'TP_DVDD', 1, e, {1: U_}, fields='right')
    sh.flag(e, DV)
    # ---- above the RP: BOOTSEL on QSPI_SS, then the USB pair out to the power sheet ---------------
    xr = snap(P(60)[0] + 63.5)                         # the page's right-hand port column
    y_bs, y_ss, y_usb = 68.58, 73.66, 83.82
    for n, rkey, net, inner, y in ((67, 'R_USBP', 'USB_DP', 'RP_USB_DP', y_usb),
                                   (66, 'R_USBM', 'USB_DM', 'RP_USB_DM', snap(y_usb + 2.54))):
        p = P(n)
        fit(sh, rkey, 2, (p[0], snap(p[1] - 15.24)), {2: D_}, fields='left' if n == 67 else 'right')
        sh.wire(p, sh.P(rkey, 2))
        sh.label((p[0], snap(p[1] - 1.27)), inner, 'U')
        b = sh.P(rkey, 1)
        sh.wire(b, (b[0], y), (xr, y))
        sh.hlabel(Pt(xr, y, 1, 0), net, 'R', 'bidirectional')
    # QSPI_SS: up to the BOOTSEL row, the pull-up on a tee to the left
    ss = P(75)
    sh.label((ss[0], snap(ss[1] - 1.27)), 'QSPI_SS', 'U')
    sh.wire(ss, (ss[0], snap(y_ss + 5.08)), (ss[0], y_ss), (ss[0], y_bs))
    xs = snap(ss[0] - 5.08)
    sh.wire((ss[0], y_ss), (xs, y_ss))
    fit(sh, 'R_SS', 2, (xs, snap(y_ss - 2.54)), {2: D_}, fields='left')
    sh.wire((xs, y_ss), sh.P('R_SS', 2))
    sh.sup(sh.P('R_SS', 1), R3)
    y_ct = snap(y_ss + 5.08)                           # the S3's BOOTSEL control: a tee, out right
    xc = snap(ss[0] + 7.62)
    sh.wire((ss[0], y_ct), (xc, y_ct))
    fit(sh, 'R_BSELCTL', 2, (snap(xc + 2.54), y_ct), {2: L_}, fields='below')
    sh.wire((xc, y_ct), sh.P('R_BSELCTL', 2))
    sh.wire(sh.P('R_BSELCTL', 1), (xr, y_ct))
    sh.hlabel(Pt(xr, y_ct, 1, 0), 'BOOTSEL_CTL', 'R', 'input')
    fit(sh, 'R_BSEL', 1, (snap(ss[0] + 7.62), y_bs), {1: L_}, fields='above')
    sh.wire((ss[0], y_bs), sh.P('R_BSEL', 1))
    fit(sh, 'SW_BOOTSEL', 1, (snap(sh.P('R_BSEL', 2)[0] + 22.86), y_bs), {1: L_}, fields='above')
    ground(sh, sh.P('SW_BOOTSEL', 2))
    sh.wire(sh.P('R_BSEL', 2), sh.P('SW_BOOTSEL', 1))
    sh.label((snap(sh.P('R_BSEL', 2)[0] + 2.54), y_bs), 'BOOTSEL_BTN', 'R')
    # ---- the crystal: XIN straight into it, XOUT through 1k, both 15 pF to GND -------------------
    xi, xo = P(30), P(31)
    fit(sh, 'R_XOUT', 1, (xo[0], snap(xo[1] + 7.62)), {1: U_}, fields='right')
    sh.wire(xo, sh.P('R_XOUT', 1))
    sh.label((xo[0], snap(xo[1] + 6.35)), 'XOUT', 'U')
    y_c = snap(sh.P('R_XOUT', 2)[1] + 10.16)
    fit(sh, 'Y_RP', 1, (snap(xi[0] + 2.54), y_c), {1: L_, 3: R_}, fields='above')
    sh.gnd(sh.P('Y_RP', 2))
    for col, ykey, cap in ((xi, 1, 'C_XIN'), (sh.P('R_XOUT', 2), 3, 'C_XOUT')):
        fit(sh, cap, 1, (col[0], snap(y_c + 5.08)), {1: U_}, fields='left' if cap == 'C_XIN' else 'right')
        sh.wire(col, sh.P(cap, 1))
        sh.wire((col[0], y_c), sh.P('Y_RP', ykey))
        sh.gnd(sh.P(cap, 2))
    sh.label((xi[0], snap(xi[1] + 6.35)), 'XIN', 'U')
    sh.label((xo[0], snap(y_c - 1.27)), 'XOUT_Y', 'U')
    # ---- SWD open (the S3 flashes the RP over USB); a GND pad beside RUN's for the probe ---------------
    y1 = snap(y_c + 22.86)
    sh.nc(P(33))
    sh.nc(P(34))
    x_tp = snap(P(24)[0] - 5.08)
    fit(sh, 'TP_GND', 1, (x_tp, snap(y1 + 10.16)), {1: R_}, fields='left')
    ground(sh, sh.P('TP_GND', 1))
    # ---- RUN: down to its pad; the pull-up, the S3's RUN control and the RESET steering pair -------
    run = P(35)
    sh.label((run[0], snap(run[1] + 6.35)), 'RUN', 'U')
    y_r = snap(P(62)[1] + 33.02)
    y_end = snap(y1 + 17.78)
    sh.wire(run, (run[0], y_r), (run[0], y_end))
    fit(sh, 'TP_RUN', 1, (run[0], y_end), {1: U_}, fields='right')
    x_pu = snap(P(81)[0] + 10.16)
    x_rc, x_d = snap(x_pu + 10.16), snap(x_pu + 25.4)
    fit(sh, 'D_RST', 1, (x_d, y_r), {1: L_, 2: R_, 3: D_}, fields='above')
    rail_line(sh, (run[0], y_r), [x_pu, x_rc, x_d])
    fit(sh, 'R_RUN', 2, (x_pu, snap(y_r - 2.54)), {2: D_}, fields='left')
    sh.wire((x_pu, y_r), sh.P('R_RUN', 2))
    sh.sup(sh.P('R_RUN', 1), R3)
    fit(sh, 'R_RUNCTL', 2, (x_rc, snap(y_r - 2.54)), {2: D_}, fields='right')
    sh.wire((x_rc, y_r), sh.P('R_RUNCTL', 2))
    rc = sh.P('R_RUNCTL', 1)
    y_rc = snap(rc[1] - 5.08)
    sh.wire(rc, (rc[0], y_rc), (xr, y_rc))
    sh.hlabel(Pt(xr, y_rc, 1, 0), 'RUN_CTL', 'R', 'input')
    en = sh.P('D_RST', 2)
    sh.wire(en, (xr, en[1]))
    sh.hlabel(Pt(xr, en[1], 1, 0), 'S3_EN', 'R', 'bidirectional')
    k = sh.P('D_RST', 3)
    fit(sh, 'SW_RESET', 1, (k[0], snap(k[1] + 7.62)), {1: U_}, fields='right')
    sh.wire(k, sh.P('SW_RESET', 1))
    sh.label((k[0], snap(k[1] + 1.27)), 'RST_BTN', 'D')
    sh.gnd(sh.P('SW_RESET', 2))
    sh.text((snap(P(5)[0] - 40.64), 25.4),
            'Supplies (RP2350 datasheet 6.3.7): IOVDD, QSPI_IOVDD, USB_OTP_VDD, ADC_AVDD and VREG_VIN on +3V3_RP, the\n'
            'AP2112K LDO that rises with +5V; the core regulator switches VREG_LX through 3.3 uH onto DVDD (VREG_FB senses\n'
            'it), its analog supply VREG_AVDD through 33R / 4.7 uF.  One 100 nF at every supply pin, drawn at the pin it serves.\n'
            "RESET resets the RP2354B and the ESP32-S3 together (%s steers RST_BTN onto RUN and S3_EN): the way back to\n"
            "the FujiNet's CONFIG.  Hold BOOTSEL while pressing RESET for the RP's USB boot ROM; the S3 does both itself: IO4\n"
            '(RUN_CTL) low resets the RP, IO5 (BOOTSEL_CTL) low through that reset selects BOOTSEL.  USB: 27R at the RP, the S3\n'
            'is the host.  RUN on a bring-up pad; SWD open: the S3 flashes the RP (PICOBOOT).  QSPI_SD0-3 / SCLK unused.'
            % D.KEY['D_RST'])
    sh.translate(116.84, 0)
    rp_gpio(sh)
    return sh


def rp_gpio(sh):
    """The RP's GPIO units left of its core, one per bus switch in its channel order (U_SWH's: A16-19 and D0-3): the
    buses and lines from pcjr-bus land on their left sides; unit 6 takes the DIP switch, the select pad, the LED and the test pads."""
    U = 'U_RP'
    x_g = 119.38                                 # the GPIO units' left pin ends
    x_b = snap(x_g - 6 * G)                      # the buses
    x_l = snap(x_g - 14 * G)                     # where everything arrives from pcjr-bus
    y = 40.64
    for u in range(1, D.RP_REST_UNIT):
        first = next(g for g in RP_LEFT[u] if g is not None)
        d = pin_place(sh, U, u, D.RP_GPIO_PIN[first], (x_g, y), fields='abovebelow')
        b = d['body']
        d['fields'] = [(b[0], snap(b[1] - 1.27), 'left'), (b[0], snap(b[3] + 2.54), 'left')]
        if u > 1:
            d['hide_fields'] = ('Value',)
        y = snap(y + (len(RP_LEFT[u]) + 5) * G)
    gpins = lambda units: [(sh.P(U, D.RP_GPIO_PIN[g], u), D.RP_GPIO_NET[g])
                           for u in units for g in RP_LEFT[u] if g is not None]
    is_bus = lambda n: n[:4] in ('RP_A', 'RP_D') and n[4:].isdigit()
    bus_units = lambda pre: tuple(u for u in range(1, D.RP_REST_UNIT)
                                  if any(is_bus(D.RP_GPIO_NET[g]) and D.RP_GPIO_NET[g].startswith(pre)
                                         for g in RP_LEFT[u]))
    # the D bus one column left of the A bus: U_SWH's unit carries A16-19 over D0-3, so the two buses meet end to end
    for units, name, shape, xb in ((bus_units('RP_D'), 'RP_D[0..7]', 'bidirectional', snap(x_b - 2 * G)),
                                   (bus_units('RP_A'), 'RP_A[0..19]', 'input', x_b)):
        members = [(p, n) for p, n in gpins(units) if is_bus(n) and n.startswith(name[:4])]
        top, bot = sh.bus_group(members, xb, up=True)
        sh.bus(top, (x_l, top[1]))
        sh.hlabel(Pt(x_l, top[1], -1, 0), name, 'L', shape)
    for p, n in gpins(tuple(range(1, D.RP_REST_UNIT))):
        if is_bus(n):
            continue
        sh.wire(p, (x_l, p[1]))
        sh.label((snap(p[0] - 1.27), p[1]), n, 'L')
        sh.hlabel(Pt(x_l, p[1], -1, 0), n, 'L', 'output' if n in ('RP_IRQ', 'RP_RDY') else 'input')
    dip_rp(sh, x_g, snap(y + 2 * G))


def dip_rp(sh, x6, y6):
    """RP unit 6: the J3 jumpers as the first five positions of a 6-way DIP switch into GP41-45 (each pulled up); the
    sixth (RAM) down to the memory sheet; the select pad, the LED, the diagnostic UART's pad and the spare pads."""
    U = 'U_RP'
    unit = D.RP_REST_UNIT
    pin_place(sh, U, unit, D.RP_GPIO_PIN[41], (x6, y6), fields='abovebelow')
    d = sh.placed[(D.KEY[U], unit)]
    ub = d['body']
    d['fields'] = [(ub[0], snap(ub[1] - 1.27), 'left'), (ub[0], snap(ub[3] + 2.54), 'left')]
    d['hide_fields'] = ('Value',)
    gps = [sh.N(D.KEY[U], n) for n in D.JUMPERS]
    # the switch (pins 1-5 toward the RP, 2.54 apart) and each line jogging onto its GPIO row (5.08 apart):
    # the lower a line, the nearer the switch its jog, so none crosses; each takes its pull-up in the row above
    x_sw = snap(x6 - 34 * G)
    sw = pin_place(sh, 'SW_DIP', 1, 1, (x_sw, y6), mirror='y', fields='abovebelow')
    sb = sw['body']
    sw['fields'] = [(sb[0], snap(sb[1] - 4.318), 'left'), (sb[0], snap(sb[1] - 1.778), 'left')]
    assert sh.P('SW_DIP', 1)[1] < sh.P('SW_DIP', 2)[1]
    for i, net in enumerate(D.JUMPERS):
        a = sh.P('SW_DIP', i + 1)
        if i:
            xj = snap(x_sw + (8 - i) * G)
            sh.wire(a, (xj, a[1]), (xj, gps[i][1]), gps[i])
        else:
            sh.wire(a, gps[i])
        sh.label((snap(a[0] + 1.27), a[1]), net, 'R')
        if i < 4:
            side_res(sh, 'RN_DIP', i + 1, (snap(x6 - 18 * G), gps[i][1]), D.RP_RAIL, up=True, show=i == 0)
        else:
            side_r(sh, 'R_DIP5', (snap(x6 - 18 * G), gps[i][1]), D.RP_RAIL)
    for p in (7, 8, 9, 10, 11, 12):
        sh.gnd(sh.P('SW_DIP', p), G, rot=270)
    # the sixth position (RAM): out under the switch, the memory sheet's '151 enable (its pull-up is there, on 5 V)
    a = sh.P('SW_DIP', 6)
    xr = snap(x_sw + 2 * G)
    sh.wire(a, (xr, a[1]), (xr, snap(a[1] + 5 * G)))
    sh.label((snap(a[0] + 1.27), a[1]), 'RAM_EN_N', 'R')
    sh.hlabel(Pt(xr, snap(a[1] + 5 * G), 0, 1), 'RAM_EN_N', 'D', 'output')
    gp = lambda g: sh.P(U, D.RP_GPIO_PIN[g], unit)
    # GP37: the PC-mode select side-set (idle on a PCjr): a pad
    p = gp(37)
    fit(sh, 'TP_SEL', 1, (snap(p[0] + 15.24), p[1]), {1: L_}, fields='right')
    sh.wire(p, sh.P('TP_SEL', 1))
    sh.label((snap(p[0] + 1.27), p[1]), 'RP_SEL', 'R')
    # GP33: held low through 1k (the firmware reads a stopped CLK as a PCjr)
    q = gp(33)
    hres(sh, 'R_CLK', (snap(q[0] + 12.7), q[1]))
    sh.wire(q, sh.P('R_CLK', 1))
    sh.label((snap(q[0] + 1.27), q[1]), 'RP_CLK', 'R')
    sh.rail(sh.P('R_CLK', 2), 'GND', 90)
    for g, tp, net in ((40, 'TP_DBGTX', 'DBG_TX'), (46, 'TP_GP46', 'RP_GP46'), (47, 'TP_GP47', 'RP_GP47')):
        p = gp(g)
        fit(sh, tp, 1, (snap(p[0] + 15.24), p[1]), {1: L_}, fields='right')
        sh.wire(p, sh.P(tp, 1))
        sh.label((snap(p[0] + 1.27), p[1]), net, 'R')
    p = gp(39)                                     # GP39 -> 680R -> red LED -> GND
    hres(sh, 'R_LED', (snap(p[0] + 12.7), p[1]))
    sh.wire(p, sh.P('R_LED', 1))
    sh.label((snap(p[0] + 1.27), p[1]), 'RP_LED', 'R')
    fit(sh, 'D_LED', 2, (snap(sh.P('R_LED', 2)[0] + 10.16), p[1]), {2: L_}, fields='above')
    sh.wire(sh.P('R_LED', 2), sh.P('D_LED', 2))
    sh.label((snap(sh.P('R_LED', 2)[0] + 1.27), p[1]), 'RP_LED_A', 'R')
    ground(sh, sh.P('D_LED', 1))
    ncs(sh, U, unit)


# =========================================================================
@sheet('fujinet')
def fujinet(sh):
    """The ESP32-S3 and what hangs off it: the module's 3V3 decoupling above it; EN's power-on RC and
    the S3_RST button on the EN line above its left end, BOOT on IO0 left of it; the RP2354B's RUN /
    BOOTSEL controls and USB pair in from the left (the rp-core sheet); the UART out to the USB
    bridge on the right; the microSD below it, its SPI lines stepping down into the socket with the
    pull-ups between them; the WS2812 at the page's foot."""
    sh.wired = True
    sh.crossing_budget = 0                         # planar
    U = 'U_S3'
    d = sh.place(U, 190.5, 116.84, fields='abovebelow')
    b = d['body']                                      # the value under the body, clear of its pins
    d['fields'][1] = (b[0] - 1.27, b[3] + 1.778, 'right')
    P = lambda n: sh.P(U, n)
    ncs(sh, U)
    x = 190.5
    y_t = b[1]                                         # the body's top edge
    # ---- 3V3 and its decoupling, bulk to the right -----------------------------------------------
    v = P(2)
    yt = snap(v[1] - 15.24)
    sh.wire(v, (v[0], snap(v[1] - 22.86)))
    sh.sup((v[0], snap(v[1] - 22.86)), D.S3_RAIL)
    c1 = fit(sh, 'C_S3', 1, (snap(v[0] + 7.62), yt), {1: U_}, fields='right')['pins']['1']
    c2 = fit(sh, 'C_S3BULK', 1, (snap(v[0] + 20.32), yt), {1: U_}, fields='right')['pins']['1']
    sh.wire((v[0], yt), c1)
    sh.wire(c1, c2)
    for c in ('C_S3', 'C_S3BULK'):
        sh.gnd(sh.P(c, 2))
    # ---- EN: up to its line; the 10k pull-up, the 1 uF delay, S3_RST, then out left -------------
    en = P(3)
    y_en = snap(y_t - 20.32)
    x_l = snap(x - 121.92)                             # the page's left-hand port column
    sh.wire(en, (en[0], y_en), (x_l, y_en))
    sh.hlabel(Pt(x_l, y_en, -1, 0), 'S3_EN', 'L', 'bidirectional')
    fit(sh, 'R_EN', 2, (snap(en[0] - 7.62), snap(y_en - 2.54)), {2: D_}, fields='right')
    sh.wire((snap(en[0] - 7.62), y_en), sh.P('R_EN', 2))
    sh.sup(sh.P('R_EN', 1), D.S3_RAIL)
    fit(sh, 'C_EN', 1, (snap(en[0] - 15.24), snap(y_en + 2.54)), {1: U_}, fields='right')
    sh.wire((snap(en[0] - 15.24), y_en), sh.P('C_EN', 1))
    sh.gnd(sh.P('C_EN', 2))
    xs = snap(x - 76.2)
    fit(sh, 'SW_S3EN', 1, (xs, snap(y_en + 2.54)), {1: U_}, fields='right')
    sh.wire((xs, y_en), sh.P('SW_S3EN', 1))
    sh.gnd(sh.P('SW_S3EN', 2))
    # ---- IO0: S3_BOOT on a tee, then out left (esptool's auto-program pair drives it too) --------
    io0 = P(27)
    sh.wire(io0, (x_l, io0[1]))
    sh.hlabel(Pt(x_l, io0[1], -1, 0), 'S3_IO0', 'L', 'bidirectional')
    xb = snap(x - 88.9)
    fit(sh, 'SW_S3BOOT', 1, (xb, snap(io0[1] + 2.54)), {1: U_}, fields='right')
    sh.wire((xb, io0[1]), sh.P('SW_S3BOOT', 1))
    sh.gnd(sh.P('SW_S3BOOT', 2))
    # ---- the RP2354B's controls and USB, straight in from the left -----------------------------
    for n, net, shape in ((4, 'RUN_CTL', 'output'), (5, 'BOOTSEL_CTL', 'output'),
                          (14, 'USB_DP', 'bidirectional'), (13, 'USB_DM', 'bidirectional')):
        p = P(n)
        sh.wire(p, (x_l, p[1]))
        sh.hlabel(Pt(x_l, p[1], -1, 0), net, 'L', shape)
    # ---- the UART to the CP2102N, out right ----------------------------------------------------
    x_r = snap(x + 88.9)
    for n, net, shape in ((37, 'S3_TXD', 'output'), (36, 'S3_RXD', 'input')):
        p = P(n)
        sh.wire(p, (x_r, p[1]))
        sh.hlabel(Pt(x_r, p[1], 1, 0), net, 'R', shape)
    sh.gnd(P(1))
    # ---- the microSD: the SPI lines step down and right into the socket --------------------------
    y_b = P(31)[1]
    x_j = snap(x + 53.34)
    J = 'J_SD'
    d = sh.place(J, 0, 0, fields='abovebelow')
    dy = snap(y_b + 10.16 - d['pins']['8'][1])
    dx = snap(x_j - d['pins']['8'][0])
    d = sh.place(J, dx, dy, fields='abovebelow')
    jb = d['body']
    d['fields'][1] = (jb[2] + 1.27, jb[3] - 1.27, 'left')
    for net in ('SD_MOSI', 'SD_SCK', 'SD_MISO', 'SD_CS', 'SD_CD'):
        a, b = sh.N(D.KEY[U], net), sh.N(D.KEY[J], net)
        sh.wire(a, (a[0], b[1]), b)
        sh.label((snap(x_j - 12.7), b[1]), net, 'R')
    # pull-ups: CD, CS and MISO each in the gap right of its line, DAT1 / DAT2 off the socket's pins
    for net, key, unit in (('SD_CD', 'R_SDCD', 1), ('SD_CS', 'RN_SD', 1), ('SD_MISO', 'RN_SD', 2)):
        a, b = sh.N(D.KEY[U], net), sh.N(D.KEY[J], net)
        xp = snap(a[0] + 5.08)                        # room for the +3V3 text clear of the line
        pn = 2 if key == 'R_SDCD' else unit           # the pin on the line (RN unit k: pins k, 9 - k)
        fit(sh, key, pn, (xp, snap(b[1] - 2.54)), {pn: D_}, unit=unit, fields='right')
        sh.wire((xp, b[1]), sh.P(key, pn, unit))
        sh.sup(sh.P(key, 1 if key == 'R_SDCD' else 9 - unit, unit), D.S3_RAIL)
    for net, unit, xp in (('SD_DAT1', 3, snap(x + 40.64)), ('SD_DAT2', 4, snap(x + 33.02))):
        b = sh.N(D.KEY[J], net)
        fit(sh, 'RN_SD', unit, (xp, snap(b[1] - 2.54)), {unit: D_}, unit=unit, fields='right')
        sh.wire(b, (xp, b[1]), sh.P('RN_SD', unit, unit))
        sh.sup(sh.P('RN_SD', 9 - unit, unit), D.S3_RAIL)
        sh.label((snap(xp + 1.27 if unit == 3 else x_j - 12.7), b[1]), net, 'R')
    for u in (1, 2, 4):                                # the pack named once, on its DAT1 element
        sh.placed[(D.KEY['RN_SD'], u)]['hide_fields'] = ('Reference', 'Value')
    # the socket's supply with its 10 uF, its ground and the shell
    vdd, vss = sh.N(D.KEY[J], D.S3_RAIL), sh.P(J, 6)
    e = (snap(vdd[0] - 10.16), vdd[1])
    sh.wire(vdd, (snap(vdd[0] - 7.62), vdd[1]), e)
    sh.sup(e, D.S3_RAIL, rot=90)
    fit(sh, 'C_SD', 1, (snap(vdd[0] - 7.62), snap(vdd[1] + 5.08)), {1: U_}, fields='left')
    sh.wire((snap(vdd[0] - 7.62), vdd[1]), sh.P('C_SD', 1))
    sh.gnd(sh.P('C_SD', 2))
    ground(sh, vss)
    shp = sorted((sh.P(J, n) for n in (10, 11, 12, 13)), key=lambda p: p[0])
    for a, b in zip(shp, shp[1:]):
        sh.wire(a, b)
    sh.gnd(shp[0], 2.54)
    # ---- the status LED: IO48 -> 74AHCT1G125 (3.3 V -> 5 V) -> 330R -> SK6812SIDE DIN, right to left at the foot
    led = P(25)
    y_l = snap((jb[1] + jb[3]) / 2 + 22.86)          # below the socket's middle
    x_w = snap(x - 96.52)                             # the LED, left; the buffer between it and IO48
    db = fit(sh, 'U_LEDBUF', 4, (snap(x_w + 38.1), y_l), {4: L_, 2: R_, 5: U_}, fields='below')
    bb = db['body']
    db['fields'] = [(snap(bb[0] - 1.27), snap(bb[3] - 1.27), 'right'), (snap(bb[0] - 1.27), snap(bb[3] + 1.27), 'right')]
    sh.wire(led, (led[0], y_l), sh.P('U_LEDBUF', 2))
    sh.label((led[0], snap(led[1] + 1.27)), 'LED_STRIP', 'D')
    sh.gnd(sh.P('U_LEDBUF', 3))
    oe = sh.P('U_LEDBUF', 1)
    sh.gnd(oe, 2.54, rot=180)                         # OE* low: always on
    vb = sh.P('U_LEDBUF', 5)
    tb = (vb[0], snap(vb[1] - 7.62))
    sh.wire(vb, tb, (vb[0], snap(vb[1] - 10.16)))
    sh.sup((vb[0], snap(vb[1] - 10.16)), '+5V')
    fit(sh, 'C_LEDBUF', 1, (snap(vb[0] - 12.7), snap(tb[1] + 2.54)), {1: U_}, fields='left')
    sh.wire(tb, (snap(vb[0] - 12.7), tb[1]), sh.P('C_LEDBUF', 1))
    sh.gnd(sh.P('C_LEDBUF', 2))
    fit(sh, 'R_WS', 1, (snap(x_w + 22.86), y_l), {1: R_}, fields='above')
    sh.wire(sh.P('U_LEDBUF', 4), sh.P('R_WS', 1))
    sh.label((snap(sh.P('U_LEDBUF', 4)[0] - 1.27), y_l), 'LED_5V', 'L')
    d = fit(sh, 'D_WS', 1, (x_w, y_l), {1: R_, 2: U_}, fields='right')
    wb = d['body']                                     # its long value under the data line
    d['fields'] = [(wb[2] + 1.27, y_l + 3.81, 'left'), (wb[2] + 1.27, y_l + 6.35, 'left')]
    sh.wire(sh.P('R_WS', 2), sh.P('D_WS', 1))
    sh.label((snap(sh.P('R_WS', 2)[0] - 1.27), y_l), 'WS_DIN', 'L')
    sh.nc(sh.P('D_WS', 3))
    sh.gnd(sh.P('D_WS', 4))
    vd = sh.P('D_WS', 2)
    t5 = (vd[0], snap(vd[1] - 5.08))
    sh.wire(vd, t5, (vd[0], snap(vd[1] - 7.62)))
    sh.sup((vd[0], snap(vd[1] - 7.62)), '+5V')
    fit(sh, 'C_WS', 1, (snap(vd[0] - 15.24), snap(t5[1] + 2.54)), {1: U_}, fields='left')
    sh.wire(t5, (snap(vd[0] - 15.24), t5[1]), sh.P('C_WS', 1))
    sh.gnd(sh.P('C_WS', 2))
    sh.text((snap(x_l - 2.54), 30.48),
            'ESP32-S3-WROOM-1U-N16R8: the FujiNet (fujiversal-isa.h pin map), on +3V3 (the buck).\n'
            'Its U.FL port takes a pigtail to the RP-SMA in the bracket: inside a steel PC the\n'
            'antenna lives outside the case.\n'
            'EN: 10k / 1 uF power-on delay.  The S3_RST button, the card RESET\n'
            '(rp-core, through the BAT54C) and the USB bridge\'s auto-program pair\n'
            '(usb sheet) all pull it low; S3_BOOT and the same pair pull IO0.\n'
            'IO4 / IO5 drive the RP2354B\'s RUN and BOOTSEL (every on-cart S3\'s\n'
            'pins); IO19 / IO20, the S3\'s own USB, host the RP\'s.\n'
            'microSD in SPI mode, 10k pull-ups on CS, DO, DAT1, DAT2 and CD.\n'
            'SK6812SIDE-A on +5V, side-emitting through the bracket; its data input\n'
            '(VIH 2.6 V) through a 74AHCT1G125 at 5 V.  The spare GPIOs are not connected.')
    return sh


# =========================================================================
@sheet('usb')
def usb(sh):
    """USB-C to the ESP32-S3, right to left (the receptacle on the page's right): VBUS up and along the
    top with its decoupling and the bridge's VBUS-sense divider; CC1 / CC2 to their 5.1k; the D- / D+
    pair through the USBLC6-2SC6 (flow-through: each line in two pieces, joined inside the package,
    its VBUS clamp up to the VBUS line) into the CP2102N (drawn mirrored, USB side toward the receptacle); the bridge's UART out to the
    S3 on the left and its RTS / DTR into the esptool auto-program pair (UMH3N), whose collectors
    pull the S3's EN and IO0.  That pair is the page's one crossing: RTS and DTR leave the bridge
    side by side and each reaches the base of one transistor and the emitter of the other."""
    sh.wired = True
    sh.crossing_budget = 1
    sh.through = {D.KEY['U_ESD']}                     # USBLC6: I/O1 = pins 1 / 6, I/O2 = 3 / 4 inside
    U, J, Q = 'U_UART', 'J_USB', 'U_AUTOPROG'
    xc, yc = 165.1, 139.7
    d = fit(sh, U, '4', (snap(xc + 12.7), snap(yc - 10.16)), {'4': R_, '25': L_, '6': U_}, fields='abovebelow')
    d['fields'][1] = (d['body'][2] + 1.27, d['body'][3] + 1.778, 'left')
    P = lambda n: sh.P(U, n)
    ncs(sh, U)
    sh.gnd(P(3))
    x_l = snap(xc - 88.9)                              # the left-hand port column, to the S3
    # ---- the bridge's supply: VDD and VREGIN on +3V3, 4.7 uF bulk left, 100 nF right ---------
    vdd, vri = P(6), P(7)
    y_bar = snap(vdd[1] - 12.7)
    sh.wire(vdd, (vdd[0], y_bar))
    sh.wire(vri, (vri[0], y_bar))
    a, b = sorted(((vdd[0], y_bar), (vri[0], y_bar)))
    sh.wire(a, b)
    cu = fit(sh, 'C_UART', 1, (snap(b[0] + 7.62), y_bar), {1: U_}, fields='right')['pins']['1']
    sh.wire(b, cu)
    sh.sup(cu, D.S3_RAIL)
    cb = fit(sh, 'C_UARTBULK', 1, (snap(a[0] - 7.62), y_bar), {1: U_}, fields='left')['pins']['1']
    sh.wire(a, cb)
    for c in ('C_UART', 'C_UARTBULK'):
        sh.gnd(sh.P(c, 2))
    # ---- the UART, out left to the S3 -------------------------------------------------------------
    for n, net, shape in (('26', 'S3_RXD', 'output'), ('25', 'S3_TXD', 'input')):
        p = P(n)
        sh.wire(p, (x_l, p[1]))
        sh.hlabel(Pt(x_l, p[1], -1, 0), net, 'L', shape)
    e = sh.stub(P('23'), 2.54)                         # /CTS held asserted
    sh.rail(e, 'GND', 270)
    # ---- RTS / DTR into the auto-program pair: Q1 (DTR base) pulls EN, Q2 (RTS base) pulls IO0 ---
    rts, dtr = P('24'), P('28')
    x_j2, x_j1 = snap(rts[0] - 12.7), snap(rts[0] - 20.32)
    y_q2 = snap(rts[1] + 15.24)
    y_q1 = snap(y_q2 + 17.78)
    x_q2b = snap(x_j1 - 12.7)

    def q_fields(d):                                   # ref / value right of the body, under the base line
        b = d['body']
        d['fields'] = [(b[2] + 1.27, d['y'] + 3.81, 'left'), (b[2] + 1.27, d['y'] + 6.35, 'left')]
    q_fields(fit(sh, Q, '5', (x_q2b, y_q2), {'5': R_, '3': U_}, unit=2))
    sh.wire(rts, (x_j1, rts[1]), (x_j1, y_q2), (x_q2b, y_q2))
    sh.label((snap(rts[0] - 2.54), rts[1]), 'UART_RTS', 'L')
    e2 = sh.P(Q, '4', 2)
    x_q1b = snap(e2[0] - 7.62)
    q_fields(fit(sh, Q, '2', (x_q1b, y_q1), {'2': R_, '6': U_}, unit=1))
    sh.wire(dtr, (x_j2, dtr[1]), (x_j2, y_q1), (x_q1b, y_q1))
    sh.label((snap(dtr[0] - 2.54), dtr[1]), 'UART_DTR', 'L')
    sh.wire(e2, (e2[0], y_q1))
    c2 = sh.P(Q, '3', 2)
    y_io = snap(c2[1] - 2.54)
    sh.wire(c2, (c2[0], y_io), (x_l, y_io))
    sh.hlabel(Pt(x_l, y_io, -1, 0), 'S3_IO0', 'L', 'bidirectional')
    c1 = sh.P(Q, '6', 1)
    y_en = snap(y_q2 + 5.08)
    sh.wire(c1, (c1[0], y_en), (x_l, y_en))
    sh.hlabel(Pt(x_l, y_en, -1, 0), 'S3_EN', 'L', 'bidirectional')
    e1 = sh.P(Q, '1', 1)
    x_t = snap(x_q2b + 7.62)
    y_low = snap(e1[1] + 5.08)
    sh.wire(e1, (e1[0], y_low), (x_t, y_low), (x_t, y_q2))
    sh.text((snap(x_l + 2.54), snap(y_low + 7.62)),
            "esptool's auto-program pair, as on the ESP32-S3-DevKitC-1:\n"
            'DTR low with RTS high pulls EN low; RTS low with DTR high pulls\n'
            'IO0 low; both high or both low leave the S3 alone.', 1.27)
    # ---- the USB side: reset pull-up, VBUS sense, the pair to the receptacle ---------------------
    rst = P('9')
    x_rst = snap(rst[0] + 12.7)
    fit(sh, 'R_CPRST', 2, (x_rst, snap(rst[1] - 2.54)), {2: D_}, fields='right')
    sh.wire(rst, (x_rst, rst[1]), sh.P('R_CPRST', 2))
    sh.sup(sh.P('R_CPRST', 1), D.S3_RAIL)
    sh.label((snap(rst[0] + 1.27), rst[1]), 'CP_RST', 'R')
    dm, dp, sns = P('5'), P('4'), P('8')
    y_m = dm[1]
    x_n = snap(dm[0] + 25.4)
    x_em = snap(x_n + 38.1)
    x_u = snap(x_em + 22.86)
    d = fit(sh, J, 'A7', (x_u, y_m), {'A7': L_}, fields='abovebelow')
    d['fields'][1] = (d['body'][2] + 1.27, d['body'][3] - 1.27, 'left')
    JP = lambda n: sh.P(J, n)
    # VBUS: up from the receptacle and along the top, its shunts hanging from it
    v = JP('A4')
    y_v = snap(y_m - 33.02)
    sh.wire(v, (v[0], y_v), (x_n, y_v))
    sh.rail((v[0], y_v), 'VBUS', 0)
    for key, xx in (('C_VBUS', snap(x_u - 38.1)), ('C_VBUSHF', snap(x_u - 50.8))):
        fit(sh, key, 1, (xx, snap(y_v + 2.54)), {1: U_}, fields='right')
        sh.wire((xx, y_v), sh.P(key, 1))
        sh.gnd(sh.P(key, 2))
    # the sense divider: 22k from VBUS down to the node, 47k from it to GND
    node = (x_n, sns[1])
    fit(sh, 'R_VBSH', 1, (x_n, snap(y_v + 2.54)), {1: U_}, fields='left')
    sh.wire((x_n, y_v), sh.P('R_VBSH', 1))
    sh.wire(sh.P('R_VBSH', 2), node)
    sh.wire(sns, node)
    sh.label((snap(sns[0] + 1.27), sns[1]), 'VBUS_SNS', 'R')
    fit(sh, 'R_VBSL', 1, (snap(x_n + 5.08), sns[1]), {1: L_}, fields='above')
    sh.wire(node, sh.P('R_VBSL', 1))
    e = sh.P('R_VBSL', 2)
    sh.rail(e, 'GND', 90)
    # CC1 / CC2: 5.1k to GND right at the receptacle
    for pin, key in (('A5', 'R_CC1'), ('B5', 'R_CC2')):
        p = JP(pin)
        fit(sh, key, 1, (snap(p[0] - 7.62), p[1]), {1: R_}, fields='above')
        sh.wire(p, sh.P(key, 1))
        sh.rail(sh.P(key, 2), 'GND', 270)
        sh.label((snap(p[0] - 6.35), p[1]), sh.parts[D.KEY[key]].pins['1'], 'R')
    # D- and D+ through the USBLC6-2SC6 (I/O1 pins 1 -> 6 carries D-, I/O2 pins 3 -> 4 D+): each line
    # is two drawn pieces joined inside the package, both labelled; its VBUS clamp rises to the VBUS line
    x_e = snap(x_n + 30.48)                           # its VBUS riser clear of the 1 uF's fields
    fit(sh, 'U_ESD', 1, (x_e, y_m), {1: L_, 6: R_, 5: U_}, fields='below')
    ed = sh.placed[(D.KEY['U_ESD'], 1)]
    eb = ed['body']
    ed['fields'] = [(eb[2] + 1.27, eb[1] - 1.27, 'left'), (eb[2] + 1.27, eb[3] + 3.81, 'left')]
    E = lambda n: sh.P('U_ESD', n)
    sh.wire(dm, E(1))
    sh.label((snap(dm[0] + 1.27), y_m), 'UBRG_DM', 'R')
    sh.wire(E(6), JP('A7'))
    sh.label((snap(E(6)[0] + 1.27), y_m), 'UBRG_DM', 'R')
    b7 = JP('B7')
    sh.wire(b7, (snap(b7[0] - 2.54), b7[1]), (snap(b7[0] - 2.54), y_m))
    p3 = E(3)
    if dp[1] == p3[1]:
        sh.wire(dp, p3)
    else:
        x_s = snap(x_e - 5.08)
        sh.wire(dp, (x_s, dp[1]), (x_s, p3[1]), p3)
    sh.label((snap(dp[0] + 1.27), dp[1]), 'UBRG_DP', 'R')
    a6 = JP('A6')
    p4 = E(4)
    x_jp = snap(p4[0] + 5.08)
    sh.wire(p4, (x_jp, p4[1]), (x_jp, a6[1]), a6)
    sh.label((snap(p4[0] + 1.27), p4[1]), 'UBRG_DP', 'R')
    b6 = JP('B6')
    sh.wire(b6, (snap(b6[0] - 2.54), b6[1]), (snap(b6[0] - 2.54), a6[1]))
    ev = E(5)
    sh.wire(ev, (ev[0], y_v))
    sh.gnd(E(2))
    for n in ('A8', 'B8'):
        sh.nc(JP(n))
    sh.gnd(JP('A1'))
    sh.gnd(JP('SH'))
    return sh


# =========================================================================
@sheet('power')
def power(sh):
    """The power tree, left to right: USB's VBUS through its 1.1 A resettable fuse into the TPS2116's VIN1
    (its MODE tied there: priority mode; PR1 from the 33k / 10k divider: valid above ~4.3 V), the PCjr's +5V
    through its 0.5 A fuse into VIN2; the mux's VOUT onto +5V; along +5V its bulk and pad, the RP2354B's LDO under
    the line (+3V3_RP: the RP and the bus switches), then the S3's TLV62569 buck, its 2.2 uH out to +3V3 with
    the 100k / 22k feedback divider under it.  One crossing: PR1 sits between VIN1 and MODE, the two pins
    its divider's top shares, so its line crosses the MODE tie."""
    sh.wired = True
    sh.crossing_budget = 1
    x0 = 50.8
    # the mux, VIN1 / VOUT on the +5V row
    y_o = 109.22
    d = fit(sh, 'U_MUX', '3', (snap(x0 + 63.5), y_o), {'3': L_, '2': R_, '1': D_}, fields='abovebelow')
    mb = d['body']
    d['fields'] = [(mb[0], snap(mb[1] - 1.27), 'left'), (mb[2], snap(mb[1] - 1.27), 'right')]
    vin1, pr1, mode, vin2 = sh.P('U_MUX', 3), sh.P('U_MUX', 4), sh.P('U_MUX', 5), sh.P('U_MUX', 6)
    assert vin1[1] == y_o and pr1[1] < mode[1] < vin2[1]
    sh.gnd(sh.P('U_MUX', 1))
    sh.nc(sh.P('U_MUX', 8))
    # ---- USB's VBUS -> fuse -> VBUS_F, along a line 12.7 above VIN1 ----------------------------------------
    y_f = snap(y_o - 12.7)
    x_t = snap(vin1[0] - 7.62)                     # the drop to VIN1 and MODE
    x_n = snap(x_t - 10.16)                        # the PR1 divider
    x_tv, x_fu = snap(x0 - 2.54), snap(x0 + 5.08)
    sh.rail((snap(x0 - 7.62), y_f), 'VBUS', 0)
    x0v = snap(x0 - 7.62)
    rail_line(sh, (x0v, y_f), [x_tv, x_fu])
    tee_tp(sh, 'TP_VBUS', (x_tv, y_f))
    fit(sh, 'F_VBUS', 1, (x_fu, y_f), {1: L_}, fields='above')
    o = sh.P('F_VBUS', 2)
    x_cm, x_fl = snap(o[0] + 5.08), snap(o[0] + 12.7)
    rail_line(sh, o, [x_cm, x_fl, x_n, x_t])
    sh.label((snap(x_fl + 1.27), y_f), 'VBUS_F', 'R')
    sh.flag((x_fl, y_f), 'VBUS_F')
    tee_cap(sh, 'C_MUX1', (x_cm, y_f))
    sh.wire((x_t, y_f), (x_t, y_o), (x_t, mode[1]), mode)
    sh.wire((x_t, y_o), vin1)
    # PR1: R_PR1H down from the line to the node on PR1's row, R_PR1L from the node left to GND
    fit(sh, 'R_PR1H', 2, (x_n, pr1[1]), {2: D_}, fields='left')
    sh.wire((x_n, y_f), sh.P('R_PR1H', 1))
    sh.wire(sh.P('R_PR1H', 2), pr1)
    sh.label((snap(pr1[0] - 1.27), pr1[1]), 'MUX_PR1', 'L')
    xl = snap(x_n - 5.08)
    fit(sh, 'R_PR1L', 1, (xl, pr1[1]), {1: R_}, fields='below')
    sh.wire(sh.P('R_PR1L', 1), (x_n, pr1[1]))
    sh.rail(sh.P('R_PR1L', 2), 'GND', 270)
    # ---- the PCjr's +5V -> fuse -> PCJR_5V_F -> VIN2 -------------------------------------------------------
    y_v = vin2[1]
    x_fv = snap(x0 + 10.16)
    sh.rail((x0, y_v), D.EDGE_5V, 0)
    sh.wire((x0, y_v), (x_fv, y_v))
    fit(sh, 'F_ISA', 1, (x_fv, y_v), {1: L_}, fields='below')
    ov = sh.P('F_ISA', 2)
    x_vf, x_c2 = snap(ov[0] + 5.08), snap(ov[0] + 12.7)
    rail_line(sh, ov, [x_vf, x_c2, vin2[0]])
    sh.label((snap(x_c2 + 1.27), y_v), 'PCJR_5V_F', 'R')
    sh.flag((x_vf, y_v), 'PCJR_5V_F')
    tee_cap(sh, 'C_MUX2', (x_c2, y_v))
    # ---- +5V from VOUT: bulk, pad, the RP's LDO, the S3's buck -----------------------------------------
    o = sh.P('U_MUX', 2)
    x_sym, x_cb, x_tp5 = snap(o[0] + 7.62), snap(o[0] + 15.24), snap(o[0] + 25.4)
    x_ldo = snap(o[0] + 35.56)
    x_ci, x_ch = snap(x_ldo + 45.72), snap(x_ldo + 55.88)
    x_bk = snap(x_ch + 12.7)
    rail_line(sh, o, [x_sym, x_cb, x_tp5, x_ldo, x_ci, x_ch, x_bk])
    sh.wire((x_sym, o[1]), (x_sym, snap(o[1] - 2.54)))
    sh.rail((x_sym, snap(o[1] - 2.54)), '+5V', 0)
    tee_cap(sh, 'C_5VBULK', (x_cb, o[1]))
    tee_tp(sh, 'TP_5V', (x_tp5, o[1]))
    tee_cap(sh, 'C_BIN', (x_ci, o[1]))
    tee_cap(sh, 'C_BINHF', (x_ch, o[1]))
    # ---- the RP2354B's LDO under the line: +5V down into VIN and EN -----------------------------------
    d = fit(sh, 'U_LDO', '1', (snap(x_ldo + 5.08), snap(o[1] + 22.86)), {'1': L_, '5': R_}, fields='below')
    d['fields'] = [(d['body'][0], d['body'][1] - 1.778, 'left'), (d['body'][0] - 1.27, d['body'][3] + 1.778, 'right')]
    vin, en = sh.P('U_LDO', 1), sh.P('U_LDO', 3)
    t = (x_ldo, snap(o[1] + 10.16))
    sh.wire((x_ldo, o[1]), t, (x_ldo, vin[1]), (x_ldo, en[1]), en)
    sh.wire((x_ldo, vin[1]), vin)
    sh.wire(t, (snap(x_ldo - 7.62), t[1]))
    tee_cap(sh, 'C_LDOIN', (snap(x_ldo - 7.62), t[1]), fields='left')
    sh.nc(sh.P('U_LDO', 4))
    sh.gnd(sh.P('U_LDO', 2))
    lo = sh.P('U_LDO', 5)
    xs = [snap(lo[0] + 7.62), snap(lo[0] + 17.78), snap(lo[0] + 27.94)]
    rail_line(sh, lo, xs)
    tee_cap(sh, 'C_LDOOUT', (xs[0], lo[1]))
    tee_tp(sh, 'TP_3V3', (xs[1], lo[1]), fields='right', up=False)
    sh.wire((xs[2], lo[1]), (xs[2], snap(lo[1] - 2.54)))
    sh.rail((xs[2], snap(lo[1] - 2.54)), D.RP_RAIL, 0)
    # ---- the S3's 3.3 V buck, under the line: +5V down into VIN and EN; SW out to the inductor ---------
    d = fit(sh, 'U_BUCK', '4', (snap(x_bk + 5.08), snap(o[1] + 17.78)), {'4': L_, '3': R_, '2': D_}, fields='below')
    d['fields'] = [(d['body'][0], d['body'][1] - 1.778, 'left'), (d['body'][0] - 1.27, d['body'][3] + 1.778, 'right')]
    vin, en = sh.P('U_BUCK', 4), sh.P('U_BUCK', 1)
    sh.wire((x_bk, o[1]), (x_bk, vin[1]), (x_bk, en[1]), en)
    sh.wire((x_bk, vin[1]), vin)
    sh.gnd(sh.P('U_BUCK', 2))
    sw, fb = sh.P('U_BUCK', 3), sh.P('U_BUCK', 5)
    fit(sh, 'L_BUCK', 1, (snap(sw[0] + 12.7), sw[1]), {1: L_}, fields='above')
    sh.wire(sw, sh.P('L_BUCK', 1))
    sh.label((snap(sw[0] + 1.27), sw[1]), 'BUCK_SW', 'R')
    bo = sh.P('L_BUCK', 2)
    x_fh = snap(bo[0] + 7.62)
    xs = [x_fh, snap(bo[0] + 17.78), snap(bo[0] + 27.94), snap(bo[0] + 38.1), snap(bo[0] + 48.26)]
    rail_line(sh, bo, xs)
    # the feedback divider hanging from +3V3: R1 100k down to BUCK_FB, R2 22k on to GND; FB's own wire
    # comes in under the inductor
    fit(sh, 'R_FBH', 1, (x_fh, snap(bo[1] + 5.08)), {1: U_}, fields='right')
    sh.wire((x_fh, bo[1]), sh.P('R_FBH', 1))
    nfb = sh.P('R_FBH', 2)
    fit(sh, 'R_FBL', 1, (x_fh, snap(nfb[1] + 5.08)), {1: U_}, fields='right')
    sh.wire(nfb, sh.P('R_FBL', 1))
    sh.gnd(sh.P('R_FBL', 2))
    xq = snap(fb[0] + 2.54)
    sh.wire(fb, (xq, fb[1]), (xq, nfb[1]), nfb)
    sh.label((snap(xq + 1.27), nfb[1]), 'BUCK_FB', 'R')
    tee_cap(sh, 'C_BOUT1', (xs[1], bo[1]))
    tee_cap(sh, 'C_BOUT2', (xs[2], bo[1]))
    tee_tp(sh, 'TP_3V3S3', (xs[3], bo[1]), fields='right', up=False)
    sh.wire((xs[4], bo[1]), (xs[4], snap(bo[1] - 2.54)))
    sh.rail((xs[4], snap(bo[1] - 2.54)), D.S3_RAIL, 0)
    # ---- PWR_FLAGs: the rails driven only through passive parts --------------------------------
    y_f2 = snap(y_o + 58.42)
    for k_, net in enumerate(('GND', D.EDGE_5V, 'VBUS', D.S3_RAIL)):
        x = snap(x0 + 25.4 * k_)
        sh.wire((x, y_f2), (snap(x + 10.16), y_f2))
        sh.flag((snap(x + 10.16), y_f2), net)
        sh.rail((x, y_f2), net, 0)
    sh.text((x0, snap(y_f2 + 10.16)), "PWR_FLAG: these nets reach their loads only through passive parts (the PCjr's "
            "connector, USB-C, the fuses, the buck's inductor).", 1.27)
    r = lambda k: D.KEY[k]
    sh.text((x0, 25.4),
            "Power tree: USB-C's VBUS runs the sidecar when it is plugged in; else the PCjr's +5V (A6, A26), which all\n"
            "the sidecars share (about 400 mA).\n"
            '  VBUS -> %s 1.1 A fuse -> VIN1 of the %s TPS2116 power mux (priority mode: MODE on VIN1; PR1 from\n'
            '  %s 33k / %s 10k, so VIN1 counts above 1.0 V x 43 / 10 = 4.3 V); PCJR_5V -> %s 0.5 A fuse -> VIN2.\n'
            '  Reverse current blocked both ways: USB never back-feeds the PCjr.  +5V: the status LED and the regulators.\n'
            '  %s AP2112K -> +3V3_RP: every RP2354B supply pin and the bus switches\' VCC (they come up together).\n'
            '  %s TLV62569 (2 A buck) -> +3V3: the ESP32-S3, the CP2102N and the microSD;\n'
            '  VOUT = 0.6 V x (1 + %s 100k / %s 22k) = 3.33 V; 2.2 uH and 2 x 22 uF (datasheet Table 4).\n'
            '%s, %s, %s and %s are bring-up pads.'
            % (r('F_VBUS'), r('U_MUX'), r('R_PR1H'), r('R_PR1L'), r('F_ISA'), r('U_LDO'), r('U_BUCK'),
               r('R_FBH'), r('R_FBL'), r('TP_VBUS'), r('TP_5V'), r('TP_3V3'), r('TP_3V3S3')), 1.27)
    return sh


# =========================================================================
ROOT_NOTES = """FujiNet PCjr, Rev0: an IBM PCjr sidecar on the 60-pin I/O channel, with pass-through, RP2354B + ESP32-S3.

The sidecar serves the bus in software with FujiNet-ISA Rev0's firmware (fujinet-firmware fujiversal-isa, RP board
isa_proto_260402): GP33 held low tells it the clock is stopped, so it runs in PCjr mode and answers its 8K option
ROM at CC00h (or C800h: a stock PCjr sends D0000-EFFFF to the cartridges only) and its FujiBus port at 2C0h,
pulling -CARD SLCTD in each answer.  Every line reaches the RP through an SN74CB3T3245 FET bus switch: transparent
both ways, the RP never sees more than its own 3.3 V, powered or not.

  pcjr-bus   the I/O channel (AMP 532771-2 receptacle + 532773-2 shroud, pass-through), the five bus switches, the
             strobes' pull-ups, the READY and IRQ hooks (solder jumpers, open as shipped)
  memory     the expansion RAM: a 512K SRAM at 20000h-9FFFFh on the PCjr side of the switches, its 74HCT151 decoder,
             enabled by the DIP switch's RAM position; on the PCjr's +5V, ahead of the card's fuse
  rp-core    the RP2354B: its GPIOs (the buses from pcjr-bus), the DIP switch (the J3 jumpers + RAM), the CLK strap, LED and
             pads; its supplies, core regulator, crystal, SWD, RUN / BOOTSEL / RESET, its USB out to the S3
  fujinet    the ESP32-S3-WROOM-1 (the FujiNet, the RP's USB host; its antenna at the top edge), microSD, the
             side-emitting status LED
  usb        USB-C (console, flashing, power), the USBLC6 ESD array, the CP2102N bridge and esptool's auto-program pair
  power      USB's VBUS (first) and the PCjr's +5V, each fused, into the TPS2116 mux -> +5V, the RP's LDO (+3V3_RP),
             the S3's buck (+3V3)

Firmware contract (tools/check_nets.py checks this netlist against it): fujiversal boards/isa_proto_260402.pio
(A0-A19 GPIO0-19, D0-D7 GPIO20-27, /MEMR /MEMW /IOR /IOW 28-31, the PCjr select 32, CLK 33 (strapped low), ALE 34,
RESET 35, LED 39, diagnostic UART 40, the jumpers 41-45).  The S3: fujiversal-isa.h + RUN / BOOTSEL on IO4 / IO5
and SD card detect on IO42 (README: firmware changes)."""


POWER_NOTE = """Rails, joined by their power symbols on every sheet (GND, PCJR_5V, VBUS, +5V, +3V3, +3V3_RP, DVDD):
VBUS (USB-C) -> fuse -> TPS2116 VIN1 (priority) / PCJR_5V -> fuse -> VIN2; VOUT = +5V (status LED)
PCJR_5V, ahead of the fuse -> the expansion RAM (memory sheet)
+5V -> TLV62569 buck -> +3V3 (ESP32-S3, CP2102N, microSD)
+5V -> AP2112K LDO -> +3V3_RP (RP2354B, the bus switches) -> the RP's core regulator -> DVDD"""

# the bus side of the RP, top to bottom on pcjr-bus's right and rp-core's left (None = a 2.54 gap)
BUS_RP = [('RP_D[0..7]', 'bidirectional'), None, ('RP_A[0..19]', 'output'), ('RP_IOR_N', 'output'),
          ('RP_IOW_N', 'output'), ('RP_MEMR_N', 'output'), ('RP_MEMW_N', 'output'), None, ('RP_IRQ', 'input'),
          ('RP_ALE', 'output'), ('RP_RESET', 'output'), ('RP_RDY', 'input'), ('RP_SLCTD', 'bidirectional')]
# under them on pcjr-bus's right: the expansion RAM's taps, down to the memory sheet
BUS_RAM = [None, ('JR_D[0..7]', 'bidirectional'), ('JR_MEMR_N', 'output'), ('JR_MEMW_N', 'output')]


def root(sh, sheets):
    """The block diagram in signal-flow order, left to right: pcjr-bus (the connector and the bus switches) into
    rp-core (the RP2354B), memory (the expansion RAM) under pcjr-bus on the same channel, then the FujiNet half --
    fujinet with usb under it; power above.  Every signal
    between sheets wired without a crossing: the bus side of the RP straight across (two buses, eleven
    lines); the RP's controls and USB straight across to the S3; S3_EN, S3_IO0 and the UART down nested
    channels to the USB bridge, S3_EN tapped by the RP's RESET on the way."""
    b, i, o = 'bidirectional', 'input', 'output'
    flip = {i: o, o: i, b: b}
    sh.block('power', 30.48, 33.02, 63.5, 20.32)
    cb = sh.block('pcjr-bus', 30.48, 76.2, 40.64, 50.8, left=[('JR_A[0..19]', o)], right=BUS_RP + BUS_RAM)
    mem = sh.block('memory', 30.48, 137.16, 40.64, 20.32, left=[('JR_A[0..19]', i)],
                   right=[('JR_MEMW_N', i), ('JR_MEMR_N', i), ('JR_D[0..7]', b), None, ('RAM_EN_N', i)])
    rp = sh.block('rp-core', 106.68, 76.2, 63.5, 81.28,
                  left=[(e[0], flip[e[1]]) if e else None for e in BUS_RP] + [None] * 15 + [('RAM_EN_N', o)],
                  right=[('USB_DP', b), ('USB_DM', b), ('RUN_CTL', i), ('BOOTSEL_CTL', i)] + [None] * 14 +
                  [('S3_EN', b)])
    fj = sh.block('fujinet', 208.28, 33.02, 30.48, 99.06,
                  left=[None] * 17 + [('USB_DP', b), ('USB_DM', b), ('RUN_CTL', o), ('BOOTSEL_CTL', o)]
                  + [None] * 10 + [('S3_EN', b), ('S3_IO0', b), ('S3_TXD', o), ('S3_RXD', i)])
    us = sh.block('usb', 208.28, 152.4, 30.48, 35.56,
                  left=[('S3_RXD', o), ('S3_TXD', i), ('S3_IO0', b), ('S3_EN', b)])
    for e in BUS_RP:
        if not e:
            continue
        n = e[0]
        assert cb[n][1] == rp[n][1], (n, cb[n], rp[n])
        if '[' in n:
            sh.bus(cb[n], rp[n])
        else:
            sh.wire(cb[n], rp[n])
        sh.label((snap(cb[n][0] + 2.54), cb[n][1]), n)
    # the expansion RAM's taps, nested so none crosses: the A bus round the left of pcjr-bus, the D bus and the two
    # strobes down the channel between pcjr-bus and rp-core (the outermost from the top pin to the bottom one), the
    # DIP's RAM line straight across under them
    a = cb['JR_A[0..19]']
    sh.bus(a, (snap(a[0] - 3 * G), a[1]), (snap(a[0] - 3 * G), mem['JR_A[0..19]'][1]), mem['JR_A[0..19]'])
    sh.label((snap(a[0] - 3 * G), snap(mem['JR_A[0..19]'][1] - 5.08)), 'JR_A[0..19]', 'U')
    for k, n in enumerate(('JR_D[0..7]', 'JR_MEMR_N', 'JR_MEMW_N')):
        x = snap(cb[n][0] + (6 - 2 * k) * G)
        (sh.bus if '[' in n else sh.wire)(cb[n], (x, cb[n][1]), (x, mem[n][1]), mem[n])
        sh.label((x, snap(mem[n][1] - 5.08)), n, 'U')
    assert rp['RAM_EN_N'][1] == mem['RAM_EN_N'][1], (rp['RAM_EN_N'], mem['RAM_EN_N'])
    sh.wire(rp['RAM_EN_N'], mem['RAM_EN_N'])
    sh.label((snap(mem['RAM_EN_N'][0] + 2.54), mem['RAM_EN_N'][1]), 'RAM_EN_N')
    for n in ('USB_DP', 'USB_DM', 'RUN_CTL', 'BOOTSEL_CTL'):
        assert rp[n][1] == fj[n][1], (n, rp[n], fj[n])
        sh.wire(rp[n], fj[n])
        sh.label((snap(rp[n][0] + 1.27), rp[n][1]), n)
    for k, n in enumerate(('S3_EN', 'S3_IO0', 'S3_TXD', 'S3_RXD')):
        xc = snap(fj[n][0] - 10.16 + 2.54 * k)
        sh.wire(fj[n], (xc, fj[n][1]), (xc, us[n][1]), us[n])
        sh.label((xc, snap(us[n][1] - 1.27)), n, 'U')
    sh.wire(rp['S3_EN'], (snap(fj['S3_EN'][0] - 10.16), rp['S3_EN'][1]))
    sh.text((30.48, 58.42), POWER_NOTE, 1.27)
    sh.text((256.54, 66.04), ROOT_NOTES, 1.27)
    for stem, title, page in D.SHEETS:
        have = {l[1] for l in sheets[stem].labels if l[0] == 'hierarchical_label'}
        blk = next(x for x in sh.blocks if x['stem'] == stem)
        assert have == set(blk['pins']), (stem, sorted(have ^ set(blk['pins'])))
    return sh


DRAW['root'] = root
