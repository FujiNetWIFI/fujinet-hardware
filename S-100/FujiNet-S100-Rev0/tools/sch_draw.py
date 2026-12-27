"""Drawing toolkit for the wired sheets (sch_layout.py draws, gen_sch.py writes).

A Sheet collects placed symbols, wires, buses, labels, rail symbols and
no-connect flags in sheet coordinates (mm, y down), on the 1.27 mm grid.
Symbols are placed by reference designator; their pins are then addressed by
pad number, so the drawing scripts never repeat a coordinate from a symbol.

Connectivity is checked here before KiCad ever sees the file: finish()
unions every wire, pin, label and rail symbol by position exactly as eeschema
does (wire ends join wires and pins, a wire end on another wire's run makes a
T and gets a junction), then demands that each connected group holds pins of
exactly one design.py net and carries that net's name.  A pin lying on the
run of a wire it does not end on, a wire through a symbol body, overlapping
symbols or texts, and a dangling wire end are errors too.

Hierarchy: the sheets join only through hierarchical labels, wired to the
sheet pins of the root's block diagram (Sheet.block).  Rails and the board's
plane / island nets are power symbols whose Value is the net (GND, +5V, +3V3,
CONS_5V, VBUS, DVDD) and stay global.  A net that leaves a sheet does
so on a hierarchical label at the page edge; a net that lives on one sheet is
named by a local label on a short stub (KiCad then calls it /sheet/NET, the
tools compare the last path element).  Bus members carry local labels on
their wires and leave under one hierarchical bus label (A[0..15]) on a free
bus stub; every sheet uses the same full vector for a bus, because KiCad joins
buses of different vectors by POSITION, not by member name (checked in a
prototype, 2026-10-06: A[2..3] wired to A[0..3] put A2 on A0).
"""
import math, os
from collections import defaultdict

from sexpr import find, findall, Q

GRID = 1.27


def snap(val):
    return round(round(val / GRID) * GRID, 4)


def font(size=1.27):
    return ['effects', ['font', ['size', size, size]]]


# ---------------------------------------------------------------------------
# symbol geometry (library coordinates, y up)
def lib_pins(sym):
    """[(unit, number, x, y, angle)], body style 1 only."""
    out = []
    for sub in findall(sym, 'symbol'):
        unit, style = (int(val) for val in sub[1].rsplit('_', 2)[-2:])
        if style > 1:
            continue
        for pin in findall(sub, 'pin'):
            at_node = find(pin, 'at')
            out.append((unit, str(find(pin, 'number')[1]), float(at_node[1]), float(at_node[2]),
                        int(float(at_node[3]))))
    return out


def lib_body(sym, unit):
    """Body outline box (graphics only, no pins) in library coordinates."""
    xvals, yvals = [], []

    def walk(elem):
        for xpos in elem:
            if isinstance(xpos, list) and xpos:
                if xpos[0] in ('xy', 'start', 'end', 'center', 'mid') and len(xpos) >= 3:
                    xvals.append(float(xpos[1])); yvals.append(float(xpos[2]))
                elif xpos[0] == 'circle':
                    center_node = find(xpos, 'center'); rval = float(find(xpos, 'radius')[1])
                    xvals.extend([float(center_node[1]) - rval,
                                  float(center_node[1]) + rval]); yvals.extend([float(center_node[2]) - rval,
                                                                                float(center_node[2]) + rval])
                elif xpos[0] not in ('property', 'pin'):
                    walk(xpos)
    for sub in findall(sym, 'symbol'):
        unit2, style = (int(val) for val in sub[1].rsplit('_', 2)[-2:])
        if unit2 in (0, unit) and style <= 1:
            walk(sub)
    if not xvals:
        return (0, 0, 0, 0)
    return (min(xvals), min(yvals), max(xvals), max(yvals))


def units_of(sym):
    usb_sheet = sorted({unit for unit, *_unused in lib_pins(sym) if unit})
    return usb_sheet or [1]


def xform(rot, mirror):
    """lib (x, y-up) -> sheet offset (y-down), KiCad order: rotate, then mirror."""
    def f(xpos, ypos):
        first, second = xpos, -ypos
        for _unused in range((rot // 90) % 4):
            first, second = second, -first
        if mirror == 'y':
            first = -first
        elif mirror == 'x':
            second = -second
        return first, second
    return f


class Pt(tuple):
    """A pin end: (x, y) plus the outward direction (dx, dy)."""
    def __new__(cls, xpos, ypos, delta_x=0, delta_y=0, owner=None):
        tval = tuple.__new__(cls, (snap(xpos), snap(ypos)))
        tval.dx, tval.dy, tval.owner = delta_x, delta_y, owner
        return tval

    def go(self, num):
        """The point n mm further out along the pin direction."""
        return (snap(self[0] + self.dx * num), snap(self[1] + self.dy * num))


def text_box(xpos, ypos, sval, size, justify, vertical=False):
    width = 0.9 * size * len(sval) + 0.3
    height = size * 1.2
    if justify == 'left':
        x_start, x_end = xpos, xpos + width
    elif justify == 'right':
        x_start, x_end = xpos - width, xpos
    else:
        x_start, x_end = xpos - width / 2, xpos + width / 2
    box = (x_start, ypos - height / 2, x_end, ypos + height / 2)
    if vertical:   # rotate about (x, y)
        box = (xpos - height / 2, ypos - (x_end - xpos), xpos + height / 2, ypos - (x_start - xpos))
    return box


def overlap(first, second, gap=0.0):
    return first[0] < second[2] - gap and second[0] < first[2] - gap and first[1] < second[3] - gap and second[1] < first[3] - gap


# ---------------------------------------------------------------------------
class Sheet:
    RAILS = {'GND': 'power:GND', '+5V': 'power:+5V', '+3V3': 'power:+3V3',
             'BUS_8V': 'power:+5V', 'BUS_8V_F': 'power:+5V', 'VBUS': 'power:VBUS', 'DVDD': 'power:+1V1', '+3V3_RP': 'power:+3V3'}

    def __init__(self, stem, syms, parts, paper='A3'):
        self.stem, self.syms, self.paper = stem, syms, paper
        self.size = {'A4': (297, 210), 'A3': (420, 297), 'A2': (594, 420), 'A1': (841, 594),
                     'A0': (1189, 841)}[paper]
        self.parts = {part.ref: part for part in parts}
        self.placed = {}           # (ref, unit) -> dict
        self.wires, self.buses, self.entries = [], [], []
        self.labels = []           # (kind, net, x, y, angle, shape)
        self.rails = []            # (net, x, y, rot)
        self.flags = []            # (net, x, y)
        self.ncs, self.texts = [], []
        self.blocks = []           # root sheet symbols: dict(stem, x, y, w, h, pins={name: Pt}, shapes={name: shape})
        self.graphics = []         # root drawing only: (points, dashed) polylines, no connectivity
        self.errors = []
        self.lint = True           # geometry lint (overlaps); connectivity is always checked
        self.wired = False         # a hand-drawn sheet: every net one wired piece (see check)
        self.through = set()       # references whose same-net pins are joined inside the part
                                   # (flow-through ESD arrays): their pins may join two drawn pieces
        self.crossing_budget = None
        self.crossings = 0

    # -- symbols ------------------------------------------------------------
    def place(self, ref, xpos, ypos, unit=1, rot=0, mirror=None, fields='auto', ref_at=None, val_at=None):
        pnt = self.parts[ref]
        sym = self.syms[pnt.lib_id]
        xpos, ypos = snap(xpos), snap(ypos)
        fobj = xform(rot, mirror)
        pins = {}
        for (unit2, num, pnt_x, pnt_y, ang) in lib_pins(sym):
            if unit2 not in (0, unit):
                continue
            off_x, off_y = fobj(pnt_x, pnt_y)
            step_x, step_y = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}[ang]
            delta_x, delta_y = fobj(-step_x, -step_y)  # outward, sheet frame (f folds in the lib y-up flip)
            pins[num] = Pt(xpos + off_x, ypos + off_y, delta_x, delta_y, (ref, unit, num))
        bx0, by0, bx1, by1 = lib_body(sym, unit)
        cval = [fobj(bx0, by0), fobj(bx1, by1)]
        body = (xpos + min(cval[0][0], cval[1][0]), ypos + min(cval[0][1], cval[1][1]),
                xpos + max(cval[0][0], cval[1][0]), ypos + max(cval[0][1], cval[1][1]))
        dval = dict(ref=ref, unit=unit, x=xpos, y=ypos, rot=rot, mirror=mirror, pins=pins, body=body, part=pnt)
        dval['fields'] = self._fields(dval, fields, ref_at, val_at)
        self.placed[(ref, unit)] = dval
        return dval

    def _fields(self, dval, mode, ref_at, val_at):
        """Reference / Value text positions (absolute) + justification."""
        x_start, y_start, x_end, y_end = dval['body']
        ref, val = dval['ref'], dval['part'].value
        if mode == 'auto':        # two-pin parts beside themselves when vertical, above when horizontal
            dirs = {(pnt.dx, pnt.dy) for pnt in dval['pins'].values()}
            mode = 'right' if dirs <= {(0, 1), (0, -1)} else 'above'
        ctr_x, ctr_y = round((x_start + x_end) / 2, 3), round((y_start + y_end) / 2, 3)
        if mode == 'right':
            rval = (x_end + 1.27, ctr_y - 1.27, 'left'); val2 = (x_end + 1.27, ctr_y + 1.27, 'left')
        elif mode == 'left':
            rval = (x_start - 1.27, ctr_y - 1.27, 'right'); val2 = (x_start - 1.27, ctr_y + 1.27, 'right')
        elif mode == 'below':
            rval = (ctr_x, y_end + 1.778, None); val2 = (ctr_x, y_end + 4.318, None)
        elif mode == 'above':
            rval = (ctr_x, y_start - 4.318, None); val2 = (ctr_x, y_start - 1.778, None)
        elif mode == 'abovebelow':   # ICs: ref over the top edge, value under the bottom edge
            rval = (x_start, y_start - 1.778, 'left'); val2 = (x_start, y_end + 1.778, 'left')
        else:
            raise ValueError(mode)
        if ref_at:
            rval = ref_at
        if val_at:
            val2 = val_at
        return [rval, val2]

    def N(self, ref, net):
        """Pin end of ref's (first) pin on net."""
        for (rval, unit), val in self.placed.items():
            if rval == ref:
                for num, point in val['pins'].items():
                    if val['part'].pins.get(num) == net:
                        return point
        raise KeyError('%s: no %s pin on %s placed' % (self.stem, ref, net))

    def pin_end(self, ref, num, unit=None):
        """Pin end of ref's pad num (searching the placed units)."""
        num = str(num)
        for (rval, unit2), val in self.placed.items():
            if rval == ref and (unit is None or unit2 == unit) and num in val['pins']:
                return val['pins'][num]
        raise KeyError('%s: %s pin %s not placed' % (self.stem, ref, num))

    # -- wires --------------------------------------------------------------
    def wire(self, *pts):
        pts = [(snap(pnt2[0]), snap(pnt2[1])) for pnt2 in pts]
        for pnt, second in zip(pts, pts[1:]):
            if pnt == second:
                continue
            if pnt[0] != second[0] and pnt[1] != second[1]:
                raise ValueError('%s: diagonal wire %s -> %s' % (self.stem, pnt, second))
            self.wires.append((pnt, second))
        return pts[-1]

    def hv(self, first, second):
        """a -> b, horizontal first."""
        return self.wire(first, (second[0], first[1]), second)

    def vh(self, first, second):
        return self.wire(first, (first[0], second[1]), second)

    def zx(self, first, second, xpos):
        """a -> b through a vertical run at x."""
        return self.wire(first, (xpos, first[1]), (xpos, second[1]), second)

    def zy(self, first, second, ypos):
        return self.wire(first, (first[0], ypos), (second[0], ypos), second)

    def stub(self, pin, num=2.54):
        elem = pin.go(num)
        self.wire(pin, elem)
        return Pt(elem[0], elem[1], pin.dx, pin.dy)

    # -- names ----------------------------------------------------------------
    def _label(self, kind, point, net, dirn, shape):
        if dirn is None:
            dirn = {(-1, 0): 'L', (1, 0): 'R', (0, -1): 'U', (0, 1): 'D'}[(point.dx, point.dy)]
        ang = {'R': 0, 'U': 90, 'L': 180, 'D': 270}[dirn]
        self.labels.append((kind, net, snap(point[0]), snap(point[1]), ang, shape))

    def hlabel(self, point, net, dirn=None, shape='bidirectional'):
        """Hierarchical label at pt, its body pointing away along dirn ('L','R','U','D');
        pt may be a pin (direction from the pin)."""
        self._label('hierarchical_label', point, net, dirn, shape)

    def port(self, pin, net, num=2.54, dirn=None, shape='bidirectional'):
        """Wire stub out of a pin + hierarchical label (the net leaves the sheet)."""
        elem = self.stub(pin, num) if num else pin
        self.hlabel(elem, net, dirn, shape)
        return elem

    def name(self, point, net, dirn='U', flag='R', num=2.54):
        """Name a net drawn on this sheet only: a short stub off its wire at pt and
        a local label on the stub's end (KiCad calls the net /sheet/NET)."""
        delta_x, delta_y = {'U': (0, -1), 'D': (0, 1), 'L': (-1, 0), 'R': (1, 0)}[dirn]
        elem = self.wire(point, (point[0] + delta_x * num, point[1] + delta_y * num))
        self.label(elem, net, flag)
        return elem

    def label(self, point, net, dirn='R'):
        ang = {'R': 0, 'U': 90, 'L': 180, 'D': 270}[dirn]
        self.labels.append(('label', net, snap(point[0]), snap(point[1]), ang, None))

    def rail(self, point, net, rot=0):
        """Power symbol (GND points down, supplies up); its pin sits at pt."""
        self.rails.append((net, snap(point[0]), snap(point[1]), rot))

    def gnd(self, pin, num=0, rot=0):
        elem = self.stub(pin, num) if num else pin
        self.rail(elem, 'GND', rot)
        return elem

    def sup(self, pin, net, num=0, rot=0):
        """Supply symbol at a pin (after an n mm stub); rot 90 points it left,
        180 down, 270 right -- for pins that do not face up."""
        elem = self.stub(pin, num) if num else pin
        self.rail(elem, net, rot)
        return elem

    def flag(self, point, net):
        self.flags.append((net, snap(point[0]), snap(point[1])))

    def nc(self, pin):
        self.ncs.append((snap(pin[0]), snap(pin[1])))

    def poly(self, pts, dash=True):
        """A graphic line (no connectivity): the root's board outline."""
        self.graphics.append(([(round(xpos, 4), round(ypos, 4)) for xpos, ypos in pts], dash))

    def text(self, point, sval, size=1.27, justify='left'):
        # sexpr.dump leaves a string's double quotes unescaped once it holds a backslash (the
        # written newlines), and eeschema then drops the whole note without a word
        assert '"' not in sval, 'sheet text with a double quote: %r' % sval[:60]
        self.texts.append((sval, snap(point[0]), snap(point[1]), size, justify))

    # -- root block diagram ---------------------------------------------------
    def block(self, stem, xpos, ypos, width, height, left=(), right=()):
        """A sheet symbol for sub-sheet stem at (x, y) size (w, h); left / right:
        [(name, shape) or None (a 2.54 gap)] from the top, 5.08 below the top edge.
        Returns {pin name: Pt} (pins point out of the box)."""
        xpos, ypos, width, height = snap(xpos), snap(ypos), snap(width), snap(height)
        pins, shapes = {}, {}
        for side, lst in (('L', left), ('R', right)):
            pnt_y = ypos + 5.08
            for elem in lst:
                if elem:
                    name, shape = elem
                    assert name not in pins, (stem, name)
                    pins[name] = Pt(xpos if side == 'L' else xpos + width, pnt_y, -1 if side == 'L' else 1, 0,
                                    (stem, name))
                    shapes[name] = shape
                pnt_y += 2.54
            if pnt_y > ypos + height:
                raise ValueError('%s: %s pins overflow the block' % (stem, side))
        second = dict(stem=stem, x=xpos, y=ypos, w=width, h=height, pins=pins, shapes=shapes)
        self.blocks.append(second)
        return pins

    # -- buses ----------------------------------------------------------------
    def bus(self, *pts):
        pts = [(snap(pnt2[0]), snap(pnt2[1])) for pnt2 in pts]
        for pnt, second in zip(pts, pts[1:]):
            if pnt[0] != second[0] and pnt[1] != second[1]:
                raise ValueError('diagonal bus')
            self.buses.append((pnt, second))

    def entry(self, pin, net, bus_x, upper=True):
        """Pin -> horizontal wire -> 45 deg entry onto a vertical bus at bus_x; the
        member's local label sits on the wire next to the pin.  Returns the bus point."""
        sval = 1 if bus_x > pin[0] else -1
        end_x = snap(bus_x - sval * 2.54)
        self.wire(pin, (end_x, pin[1]))
        delta_y = -2.54 if upper else 2.54
        self.entries.append(((end_x, pin[1]), (sval * 2.54, delta_y)))
        self.label((snap(pin[0] + sval * 1.27), pin[1]), net, 'R' if sval > 0 else 'L')
        return (bus_x, snap(pin[1] + delta_y))

    def bus_group(self, pins_nets, bus_x, upper=True):
        """Entries for every (pin, net) onto one vertical bus; returns (top, bottom) bus points."""
        pts = [self.entry(pnt, num, bus_x, upper) for pnt, num in pins_nets]
        yvals = [pnt[1] for pnt in pts]
        self.bus((bus_x, min(yvals)), (bus_x, max(yvals)))
        return (bus_x, min(yvals)), (bus_x, max(yvals))

    def boxes(self):
        """(what, box) for every body, field, label, rail symbol and text."""
        boxes = []
        for dval in self.placed.values():
            boxes.append(('body ' + dval['ref'], dval['body']))
            hid = dval.get('hide_fields', ())
            for (fp_x, fp_y, jdx), sval, name in zip(dval['fields'], (dval['ref'], dval['part'].value),
                                                     ('Reference', 'Value')):
                if name not in hid:
                    boxes.append(('field %s %s' % (dval['ref'], sval), text_box(fp_x, fp_y, sval, 1.27, jdx)))
        for kind, net, xpos, ypos, ang, shape in self.labels:
            width = 0.9 * 1.27 * len(net) + (0.6 if kind == 'label' else 2.5)
            height = 1.6
            if ang == 0:
                box = (xpos, ypos - height / 2, xpos + width, ypos + height / 2)
            elif ang == 180:
                box = (xpos - width, ypos - height / 2, xpos, ypos + height / 2)
            elif ang == 90:
                box = (xpos - height / 2, ypos - width, xpos + height / 2, ypos)
            else:
                box = (xpos - height / 2, ypos, xpos + height / 2, ypos + width)
            if kind == 'label':
                box = (box[0], box[1] - 0.6, box[2], box[3] - 0.6) if ang in (0, 180) else box
            boxes.append(('%s %s' % (kind, net), box))
        for net, xpos, ypos, rot in self.rails:
            origin_x, origin_y = (0, 1) if net == 'GND' else (0, -1)
            for _unused in range(rot // 90):
                origin_x, origin_y = origin_y, -origin_x
            width = 0.9 * 1.27 * len(net)
            target_x, target_y = xpos + origin_x * (3.3 + width / 2), ypos + origin_y * 3.81
            boxes.append(('rail %s' % net, (min(xpos, xpos + origin_x * 2.54) - (1.0 if origin_x == 0 else 0), min(ypos, ypos + origin_y * 2.54) - (1.0 if origin_y == 0 else 0),
                                            max(xpos, xpos + origin_x * 2.54) + (1.0 if origin_x == 0 else 0), max(ypos, ypos + origin_y * 2.54) + (1.0 if origin_y == 0 else 0))))
            boxes.append(('rail text %s' % net,
                          (target_x - width / 2, target_y - 0.8, target_x + width / 2, target_y + 0.8)))
        for sval, xpos, ypos, size, jdx in self.texts:
            for idx, line in enumerate(sval.split('\n')):
                boxes.append(('text', text_box(xpos, ypos + idx * size * 1.6, line, size, jdx)))
        for block in self.blocks:
            boxes.append(('block ' + block['stem'],
                          (block['x'], block['y'] - 2.5, block['x'] + block['w'], block['y'] + block['h'] + 2.5)))
        for net, xpos, ypos in self.flags:      # PWR_FLAG: body above the pin, its value above that
            boxes.append(('flag %s' % net, (xpos - 1.3, ypos - 2.6, xpos + 1.3, ypos - 0.3)))
            boxes.append(('flag text %s' % net, text_box(xpos, ypos - 3.81, 'PWR_FLAG', 1.27, None)))
        return boxes

    def translate(self, delta_x, delta_y):
        """Move the whole drawing (dx, dy multiples of 2.54 keep every grid)."""
        shift = lambda pnt: (snap(pnt[0] + delta_x), snap(pnt[1] + delta_y))
        for dval in self.placed.values():
            dval['x'], dval['y'] = snap(dval['x'] + delta_x), snap(dval['y'] + delta_y)
            dval['pins'] = {key: Pt(val[0] + delta_x, val[1] + delta_y, val.dx, val.dy, val.owner) for key,
                            val in dval['pins'].items()}
            x_start, y_start, x_end, y_end = dval['body']
            dval['body'] = (x_start + delta_x, y_start + delta_y, x_end + delta_x, y_end + delta_y)
            dval['fields'] = [(fp_x + delta_x, fp_y + delta_y, jdx) for fp_x, fp_y, jdx in dval['fields']]
        self.wires = [(shift(first), shift(second)) for first, second in self.wires]
        self.buses = [(shift(first), shift(second)) for first, second in self.buses]
        self.entries = [(shift(pnt), sval) for pnt, sval in self.entries]
        self.labels = [(kval, num) + shift((xpos, ypos)) + (first, sval) for kval, num, xpos, ypos, first,
                       sval in self.labels]
        self.rails = [(num,) + shift((xpos, ypos)) + (rval,) for num, xpos, ypos, rval in self.rails]
        self.flags = [(num,) + shift((xpos, ypos)) for num, xpos, ypos in self.flags]
        self.ncs = [shift(pnt) for pnt in self.ncs]
        self.texts = [(sval,) + shift((xpos, ypos)) + (zpos, jdx) for sval, xpos, ypos, zpos, jdx in self.texts]
        for block in self.blocks:
            block['x'], block['y'] = snap(block['x'] + delta_x), snap(block['y'] + delta_y)
            block['pins'] = {key: Pt(val[0] + delta_x, val[1] + delta_y, val.dx, val.dy, val.owner) for key,
                             val in block['pins'].items()}
        self.graphics = [([(round(xpos + delta_x, 4), round(ypos + delta_y, 4)) for xpos, ypos in pts], dash) for pts,
                         dash in self.graphics]

    def center(self):
        """Center the drawing in the frame, clear of the title block."""
        box = [second for _unused,
               second in self.boxes()] + [(min(first[0], second[0]), min(first[1], second[1]), max(first[0], second[0]),
                                           max(first[1], second[1]))
                                                              for first, second in self.wires + self.buses]
        x_start, y_start = min(second[0] for second in box), min(second[1] for second in box)
        x_end, y_end = max(second[2] for second in box), max(second[3] for second in box)
        grid_w, grid_h = self.size
        gitem = 2.54
        delta_x = round(((grid_w / 2) - (x_start + x_end) / 2) / gitem) * gitem
        delta_y = round(((15 + grid_h - 45) / 2 - (y_start + y_end) / 2) / gitem) * gitem
        if y_start + delta_y < 15:
            delta_y = math.ceil((15 - y_start) / gitem) * gitem
        self.translate(delta_x, delta_y)

    # ======================================================================
    def check(self):
        """Union-find connectivity + geometry lint; raises on any error."""
        err = self.errors
        par = {}

        def find_root(first):
            while par.setdefault(first, first) != first:
                par[first] = par[par[first]]
                first = par[first]
            return first

        def U(first, second):
            par[find_root(first)] = find_root(second)
        is_bus = lambda num: '[' in num or '{' in num      # a vector bus, or a group bus {A B C}
        pin_at = defaultdict(list)       # point -> [(ref, num, net)]
        for dval in self.placed.values():
            for num, val in dval['pins'].items():
                pin_at[tuple(val)].append((dval['ref'], num, dval['part'].pins.get(num)))
        bus_pin_at = defaultdict(list)   # root: sheet pins carrying a bus
        for block in self.blocks:
            for key, val in block['pins'].items():
                (bus_pin_at if is_bus(key) else pin_at)[tuple(val)].append(('sheet ' + block['stem'], key, key))
        for kind, net, *_unused in self.labels:
            if kind == 'global_label':
                err.append('global label %s: sheets join through hierarchical labels only' % net)
        wlabels = {(label[2], label[3]) for label in self.labels if not is_bus(label[1])}
        blabels = [label for label in self.labels if is_bus(label[1])]
        railpts = {(rail[1], rail[2]) for rail in self.rails}
        # wire ends, and the points that lie on a run
        ends = defaultdict(int)
        for first, block in self.wires:
            ends[first] += 1; ends[block] += 1
            U(first, block)
        pts = set(pin_at) | set(ends) | wlabels | railpts | {(flag[1], flag[2]) for flag in self.flags}
        for entry in self.entries:
            pts.add(entry[0])
        juncs = set()

        def on_run(pnt, first, second):
            if first[0] == second[0] == pnt[0]:
                return min(first[1], second[1]) < pnt[1] < max(first[1], second[1])
            if first[1] == second[1] == pnt[1]:
                return min(first[0], second[0]) < pnt[0] < max(first[0], second[0])
            return False
        flagpts = {(flag[1], flag[2]) for flag in self.flags}
        for first, block in self.wires:
            for pnt in pts:
                if on_run(pnt, first, block):
                    if pnt in ends or pnt in wlabels:
                        U(pnt, first)
                        if pnt in ends:
                            juncs.add(pnt)
                    # eeschema joins a pin (power symbols and flags included) only at a wire's end
                    if pnt in pin_at:
                        err.append('pin %s on the run of wire %s-%s' % (pin_at[pnt], first, block))
                    if (pnt in railpts or pnt in flagpts) and pnt not in ends:
                        err.append('power symbol / flag at %s on the run of wire %s-%s, not at an end' % (pnt, first,
                                                                                                          block))
        for pnt, val2 in ends.items():
            kdx = val2 + len(pin_at.get(pnt, []))
            if kdx >= 3:
                juncs.add(pnt)
            if val2 == 1 and pnt not in pin_at and pnt not in juncs and pnt not in wlabels and pnt not in railpts and \
                    pnt not in {entry[0] for entry in self.entries} and pnt not in {flag[1:] for flag in self.flags}:
                err.append('dangling wire end at %s' % (pnt,))
        # buses: their own graph (a bus point is ('b', x, y)); T joins need a junction
        bends = defaultdict(int)
        for first, block in self.buses:
            bends[first] += 1; bends[block] += 1
            U(('b',) + first, ('b',) + block)
        bpts = set(bends) | set(bus_pin_at) | {(blabel[2], blabel[3]) for blabel in blabels}
        for first, block in self.buses:
            for pnt in bpts:
                if on_run(pnt, first, block):
                    U(('b',) + pnt, ('b',) + first)
                    if pnt in bends:
                        juncs.add(pnt)
        for pnt, val2 in bends.items():
            if val2 >= 3 or (val2 == 2 and pnt in bus_pin_at):
                juncs.add(pnt)
        for pnt in bus_pin_at:
            if pnt not in bends:
                err.append('bus sheet pin %s at %s not on a bus' % (bus_pin_at[pnt], pnt))
        bnames, bmembers = defaultdict(set), defaultdict(list)
        for kind, net, xpos, ypos, ang, shape in blabels:
            if (xpos, ypos) not in bends and not any(on_run((xpos, ypos), first, second) for first,
                                                     second in self.buses):
                err.append('bus label %s at %s not on a bus' % (net, (xpos, ypos)))
            bnames[find_root(('b', xpos, ypos))].add(net)
        for pnt, lst in bus_pin_at.items():
            bmembers[find_root(('b',) + pnt)] += lst
        for gitem in set(bnames) | set(bmembers):
            key, mem = bnames.get(gitem, set()), {num2 for _unused, _unused, num2 in bmembers.get(gitem, [])}
            if len(key) > 1:
                err.append('two names on one bus: %s' % sorted(key))
            if mem and not key:
                err.append('unnamed bus joining %s' % sorted(bmembers[gitem]))
            if mem and key and mem != key:
                err.append('bus %s joins sheet pins %s' % (sorted(key), sorted(mem)))
        self.junctions = sorted(juncs)
        # groups
        names = defaultdict(set)
        for kind, net, xpos, ypos, ang, shape in self.labels:
            if not is_bus(net):
                names[find_root((xpos, ypos))].add(net)
        for net, xpos, ypos, rot in self.rails:
            names[find_root((xpos, ypos))].add(net)
        for net, xpos, ypos in self.flags:
            names[find_root((xpos, ypos))].add(net)
        members = defaultdict(list)
        for pnt, lst in pin_at.items():
            for ref, num, net in lst:
                members[find_root(pnt)].append((ref, num, net))
        ncset = set(self.ncs)
        for gitem in set(members) | set(names):
            nets = {num2 for (_unused, _unused, num2) in members.get(gitem, [])}
            key = names.get(gitem, set())
            if None in nets:
                for ref, num, net in members[gitem]:
                    if net is None and (len(members[gitem]) > 1 or key or gitem not in {find_root(cval) for cval in ncset}):
                        if not (gitem in {find_root(cval) for cval in ncset} and len({(rval, num2) for rval, num2,
                                                                                      _unused in members[gitem]}) == 1):
                            err.append('NC pin %s %s is connected/unflagged (%s)' % (ref, num, key or ''))
                nets.discard(None)
            if len(nets) > 1:
                err.append('short: %s join %s' % (sorted(nets), sorted(members[gitem])[:6]))
            if len(key) > 1:
                err.append('two names on one net: %s' % sorted(key))
            if nets and key and nets != key:
                err.append('net %s named %s' % (sorted(nets), sorted(key)))
            if nets and not key:
                err.append('unnamed group %s: %s' % (sorted(nets), sorted(members[gitem])[:6]))
        # every design pin on this sheet placed and reached; every sheet pin wired
        for dval in self.placed.values():
            for num, val in dval['pins'].items():
                net = dval['part'].pins.get(num)
                gitem = find_root(tuple(val))
                if net is None:
                    if tuple(val) not in ncset and len(pin_at[tuple(val)]) == 1:
                        err.append('%s pin %s: NC without a flag' % (dval['ref'], num))
                elif gitem not in names:
                    err.append('%s pin %s (%s) floats' % (dval['ref'], num, net))
        via_entry = {find_root(entry[0]) for entry in self.entries}       # a bus member broken out on an entry
        for block in self.blocks:
            for key, val in block['pins'].items():
                gitem = find_root(tuple(val))
                if not is_bus(key) and (tuple(val) not in ends or (len(members[gitem]) < 2 and gitem not in via_entry)):
                    err.append('sheet pin %s %s is not wired to another sheet' % (block['stem'], key))
        for ref, pnt in self.parts.items():
            sym = self.syms[pnt.lib_id]
            for unit in units_of(sym):
                if pnt.unit_sheets and pnt.unit_sheets.get(unit, pnt.sheet) != self.stem:
                    continue                 # this unit is drawn on another sheet
                if (ref, unit) not in self.placed:
                    err.append('%s unit %d not placed' % (ref, unit))
        # wires / buses through bodies and blocks
        bodies = [(dval['ref'], dval['body'],
                   {tuple(pnt) for pnt in dval['pins'].values()}) for dval in self.placed.values()]
        bodies += [('sheet ' + block['stem'],
                    (block['x'], block['y'], block['x'] + block['w'], block['y'] + block['h']), set())
                   for block in self.blocks]
        for ref, (x_start, y_start, x_end, y_end), own in bodies:
            for first, block in self.wires + self.buses:
                if first in own or block in own:      # a pin's own stub may start inside the drawing
                    continue
                if first[0] == block[0] and x_start + 0.01 < first[0] < x_end - 0.01 and \
                        max(min(first[1], block[1]), y_start) < min(max(first[1], block[1]), y_end) - 0.01:
                    err.append('wire %s-%s through %s' % (first, block, ref))
                if first[1] == block[1] and y_start + 0.01 < first[1] < y_end - 0.01 and \
                        max(min(first[0], block[0]), x_start) < min(max(first[0], block[0]), x_end) - 0.01:
                    err.append('wire %s-%s through %s' % (first, block, ref))
        boxes = self.boxes()
        for idx in range(len(boxes) if self.lint else 0):
            for kdx in range(idx + 1, len(boxes)):
                first, block = boxes[idx], boxes[kdx]
                if overlap(first[1], block[1], 0.05):
                    # a symbol's own fields may sit inside its bounding box (gates)
                    if first[0].startswith('body') and block[0].startswith('field ' + first[0][5:] + ' '):
                        continue
                    if block[0].startswith('body') and first[0].startswith('field ' + block[0][5:] + ' '):
                        continue
                    err.append('overlap: %s / %s at %s' % (first[0], block[0],
                                                           tuple(round(val, 2) for val in first[1])))
        if self.wired:
            # every net with pins on this sheet is ONE wired piece: labels may name a wire or
            # leave the sheet, never join two pieces (rails are power symbols: exempt)
            # a piece that reaches a drawn bus through an entry is joined to the bus's other pieces
            # carrying the same member (KiCad's bus semantics): key it by (bus group, net)
            via_bus = {}
            for (end_x, end_y), (ddx, ddy) in self.entries:
                bend_pt = (snap(end_x + ddx), snap(end_y + ddy))
                for first, block in self.buses:
                    if bend_pt in (first, block) or on_run(bend_pt, first, block):
                        via_bus[find_root((end_x, end_y))] = find_root(('b',) + first)
                        break
            pieces = defaultdict(set)
            for gitem, lst in members.items():
                for ref, num, net in lst:
                    if net and net not in self.RAILS:
                        pieces[net].add(('bus', via_bus[gitem]) if gitem in via_bus else gitem)
            # a flow-through part (self.through) joins its own same-net pins inside the package
            for ref in self.through:
                for net in list(pieces):
                    hit = {piece for piece in pieces[net] if any(rval == ref and num == net for rval, _unused,
                                                                 num in members.get(piece, ()))}
                    if len(hit) > 1:
                        pieces[net] = (pieces[net] - hit) | {('through', ref, net)}
            for net, groups in sorted(pieces.items()):
                if len(groups) > 1:
                    err.append('net %s drawn in %d pieces joined only by labels: %s' % (
                        net, len(groups), [sorted(members[gitem])[:3] for gitem in groups][:3]))
            # no 4-way junctions (two wires meeting a third and fourth at one point read as a crossing)
            for pnt, val2 in ends.items():
                if val2 >= 4:
                    err.append('4-way junction at %s' % (pnt,))
            # crossings: a horizontal and a vertical wire of different groups crossing mid-run
            horiz = [(first, second) for first, second in self.wires if first[1] == second[1]]
            verts = [(first, second) for first, second in self.wires if first[0] == second[0]]
            norm_x = 0
            for first, block in horiz:
                ypos, x_a, x_b = first[1], min(first[0], block[0]), max(first[0], block[0])
                for cval, dval in verts:
                    xpos, ycen, y_drop = cval[0], min(cval[1], dval[1]), max(cval[1], dval[1])
                    if x_a < xpos < x_b and ycen < ypos < y_drop and find_root(first) != find_root(cval):
                        norm_x += 1
            self.crossings = norm_x
            if self.crossing_budget is not None and norm_x > self.crossing_budget:
                err.append('%d wire crossings, budget %d' % (norm_x, self.crossing_budget))
            # no wire through a field or a text block
            txt = [(width, second) for width,
                   second in boxes if width.startswith(('field', 'text', 'rail text', 'flag text'))]
            for first, block in self.wires:
                x_start, x_end = min(first[0], block[0]), max(first[0], block[0])
                y_start, y_end = min(first[1], block[1]), max(first[1], block[1])
                for width, box in txt:
                    if x_start < box[2] - 0.1 and box[0] + 0.1 < x_end if y_start == y_end else y_start < box[3] - 0.1 and box[1] + 0.1 < y_end:
                        if (box[1] + 0.15 < first[1] < box[3] - 0.15) if y_start == y_end else (box[0] + 0.15 < first[0] < box[2] - 0.15):
                            err.append('wire %s-%s through %s' % (first, block, width))
        grid_w, grid_h = self.size
        for name, block in boxes:
            if block[0] < 10 or block[1] < 10 or block[2] > grid_w - 10 or block[3] > grid_h - 40 and block[2] > grid_w - 180:
                err.append('off the page / under the title block: %s %s' % (name, block))
        if err:
            msg = '%s:\n  %s' % (self.stem, '\n  '.join(err[:80]))
            if os.environ.get('SCH_DRAFT'):     # layout work: report, write anyway
                print(msg)
            else:
                raise SystemExit(msg)
