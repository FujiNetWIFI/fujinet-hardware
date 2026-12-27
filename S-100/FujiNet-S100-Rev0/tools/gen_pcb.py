#!/usr/bin/env python3
"""Generate FujiNet-S100-Rev0.kicad_pcb (placed, unrouted) from design.py.

Board (tools/board_geom.py; tools/placement.py owns the frame): a full-size S-100 card, 254 x 127 mm over its 100-finger
tab, seen from the component side with the fingers south, pin 1 west; every part on top.  1.6 mm, 2 copper layers:
  F.Cu  signals, the supplies' pours, GND pour between them
  B.Cu  GND, whole under the RP2354B, USB and the regulators; the glue's crossings elsewhere

The RP2354B's supplies join under the package in two F.Cu rings (rp_support, after FujiNet-StudioII Rev0's), its
bus pins leave on F.Cu alone (tools/rp_fan.py), and its
core-regulator corner is Raspberry Pi's own RP2350A minimal-design layout moved onto the QFN-80
(tools/rpi_core_graft.sexpr, MIT): its parts and copper are placed relative to the RP2354B and turned with it.

Footprints are written in S-expression form (the SWIG pcbnew bindings are not reliable under Python
3.14); route.py does the DSN/SES round trip and the zone fills through pcbnew.

Usage: python3 tools/gen_pcb.py
"""
import os, sys, math, copy, json, subprocess, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexpr import parse, dump, find, findall, Q
import design as design
import gen_sch

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.dirname(HERE)
PCB = os.path.join(PRJ, design.PROJECT + '.kicad_pcb')

# ---- geometry (mm, KiCad frame: y down) -----------------------------------
import board_geom as board_geom
import placement as placement
BODY_W, BODY_N, BODY_E, BODY_S = placement.BODY_W, placement.BODY_N, placement.BODY_E, placement.BODY_S      # the board's edges
THICKNESS = board_geom.THICKNESS
HOLES = list(placement.HOLES)    # the ejectors' pin holes: (x, y, diameter)
HOLE_CU = board_geom.HOLE_D / 2 + 0.6   # no copper within this radius of a hole
UNDER = 4.6               # half-size of the square under the RP2354B the finisher keeps off F.Cu
RP_KEEP = 4.45            # half-size of the square under the RP2354B Freerouting never enters (route.rp_keepout)
# Raspberry Pi's regulator corner (RP rotation-0 frame): no F.Cu GND pour here -- the RP2350 datasheet
# 6.3.8.1: "cut away any extra copper underneath the inductor", keep the switching loops "isolated (i.e.
# only connect to main GND at one point)": the graft's PGND pour joins main GND through its own two vias
REG_CUT = [(1.75, -4.6), (6.1, -4.6), (6.1, -10.3), (1.75, -10.3)]
REF_OF = design.KEY

# the RP2354B's supply rings under the package (F.Cu, after Raspberry Pi's minimal design; FujiNet-
# StudioII Rev0's): the exposed pad (GND, 3.4 mm) in the middle, a DVDD ring round it, a +3V3_RP ring
# round that, the pin rows' inner ends at 4.55 -- every supply pin stubs inward to its ring
RING_DVDD = 2.75
RING_3V3 = 3.9
STUB_3V3 = 3.35
STUB_DVDD = 2.3


def arc_pts(ctr_x, ctr_y, rval, ang_start, ang_end, num=6):
    return [(round(ctr_x + rval * math.cos(math.radians(ang_start + (ang_end - ang_start) * kdx / num)), 4),
             round(ctr_y + rval * math.sin(math.radians(ang_start + (ang_end - ang_start) * kdx / num)),
                   4)) for kdx in range(num + 1)]


def outline_pts():
    """Board outline, clockwise (y down) from the tab's south-west corner: the tab, the body, its two cut top corners."""
    rval, cut = board_geom.CORNER_R, board_geom.CHAMFER
    tab_w, tab_e, tip = round(BODY_W + board_geom.TAB_X, 4), round(BODY_W + board_geom.TAB_E, 4), placement.TIP
    pts = arc_pts(tab_w + rval, tip - rval, rval, 90, 180) + [(tab_w, BODY_S)]
    pts += arc_pts(BODY_W + rval, BODY_S - rval, rval, 90, 180)
    pts += [(BODY_W, BODY_N + cut), (BODY_W + cut, BODY_N), (BODY_E - cut, BODY_N), (BODY_E, BODY_N + cut)]
    pts += arc_pts(BODY_E - rval, BODY_S - rval, rval, 0, 90) + [(tab_e, BODY_S)]
    return pts + arc_pts(tab_e - rval, tip - rval, rval, 0, 90)


def body_pts():
    """The body, for the GND pours: they stop at the tab, clear of the gold."""
    cut = board_geom.CHAMFER
    return [(BODY_W + cut, BODY_N), (BODY_E - cut, BODY_N), (BODY_E, BODY_N + cut), (BODY_E, BODY_S), (BODY_W, BODY_S),
            (BODY_W, BODY_N + cut)]


OUTLINE = outline_pts()
BODY = body_pts()

# ref -> (x, y, rotation deg CCW)  -- top view, y down
PLACE = {}


def place(key, xpos, ypos, rot=0):
    """placement.py names parts by design.py key; PLACE is by reference."""
    PLACE[design.KEY[key]] = (round(xpos, 4), round(ypos, 4), rot % 360)


def uid(*args):
    return gen_sch.uid('pcb', *args)


# ---------------------------------------------------------------------------
def rot_pt(xpos, ypos, first):
    rval = math.radians(first)
    # KiCad: positive angle = CCW on screen (y down) -> x' = x cos + y sin, y' = -x sin + y cos
    return xpos * math.cos(rval) + ypos * math.sin(rval), -xpos * math.sin(rval) + ypos * math.cos(rval)


def load_fp(name):
    return parse(open(os.path.join(PRJ, design.LIB + '.pretty', name + '.kicad_mod')).read())


def canon(num):
    """The board's (schematic's) net name -> design.py's: /cart-bus/CA0, /USB_DP, GND -> CA0, USB_DP, GND."""
    return num if num.startswith('unconnected') else num.rsplit('/', 1)[-1]


COMP_SHEET = {}  # ref -> the sheet kicad-cli files the component under ('/cart-bus/')
FULL = {}        # design.py net name -> the schematic's (board's) net name


def schematic_netlist():
    """(ref, pad) -> net name, from the generated schematic (kicad-cli), so the
    board carries exactly the schematic's nets -- hierarchical names (/cart-bus/CA0,
    /USB_DP, GND) and KiCad's own unconnected-(...) names for no-connect pins."""
    from tmpdir import tmp
    fname = tmp('gen.net')
    subprocess.run(['kicad-cli', 'sch', 'export', 'netlist', '--format', 'kicadsexpr', '-o', fname,
                    os.path.join(PRJ, design.PROJECT + '.kicad_sch')], check=True, capture_output=True)
    tree = parse(open(fname).read())
    out = {}
    for comp in findall(find(tree, 'components'), 'comp'):
        COMP_SHEET[str(find(comp, 'ref')[1])] = str(find(find(comp, 'sheetpath'), 'names')[1])
    for net in findall(find(tree, 'nets'), 'net'):
        name = str(find(net, 'name')[1])
        FULL[canon(name)] = name
        for node in findall(net, 'node'):
            out[(str(find(node, 'ref')[1]), str(find(node, 'pin')[1]))] = name
    return out


def NET(num):
    """design.py's net name -> the board's."""
    if not FULL:
        NETLIST.update(schematic_netlist())
    return FULL[num]


def fp_sheet_unit(pnt, syms):
    """The sheet and symbol unit a footprint links to.  A part drawn on several sheets (its units
    split between them) is filed by KiCad under the first of those sheets in hierarchy order, with
    the uuid of the lowest unit drawn there; cross-checked against kicad-cli's netlist."""
    units = gen_sch.units_of(syms[pnt.lib_id])
    unit_sheet = {unit: pnt.unit_sheets.get(unit, pnt.sheet) for unit in units}
    stem = min(set(unit_sheet.values()), key=design.SHEET_ORDER.index)
    unit = min(key for key, val in unit_sheet.items() if val == stem)
    NET('GND')
    if COMP_SHEET and COMP_SHEET.get(pnt.ref) != '/%s/' % stem:
        raise SystemExit('%s: design puts the footprint on /%s/, kicad-cli on %s' % (pnt.ref, stem, COMP_SHEET.get(pnt.ref)))
    return stem, unit


NETLIST = {}
import re as _re
SMALL = _re.compile(r'_0603_|_0805_|0402|SOD-523|SOT-23|SOT-363|SOT-583|R_Array|AOTA|Crystal_SMD|WS2812|TSOT|TestPoint')


def instance(part, xpos, ypos, rot, path, sheetname, sheetfile, datasheet=''):
    footprint = load_fp(part.footprint.split(':')[1])
    for idx, clone in enumerate(footprint):   # legacy (fp_text reference/value ...) -> (property ...)
        if isinstance(clone, list) and clone and clone[0] == 'fp_text' and clone[1] in ('reference', 'value'):
            footprint[idx] = ['property', Q('Reference' if clone[1] == 'reference' else 'Value'), clone[2]] + clone[3:]
    out = ['footprint', Q(part.footprint), ['layer', Q('F.Cu')], ['uuid', uid(part.ref)],
           ['at', xpos, ypos, rot] if rot else ['at', xpos, ypos]]
    for key in ('descr', 'tags'):
        clone = find(footprint, key)
        if clone:
            out.append(clone)
    fields = {'Reference': part.ref, 'Value': part.value, 'Footprint': part.footprint,
              'Datasheet': datasheet, 'Description': part.desc, 'MPN': part.mpn, 'LCSC': part.lcsc}
    if part.mfr:
        fields['Manufacturer'] = part.mfr        # the schematic carries it (gen_sch), so parity wants it too
    done = set()
    for prop in findall(footprint, 'property'):
        key = prop[1]
        if key in fields:
            prop = copy.deepcopy(prop)
            prop[2] = Q(fields[key])
            at_node = find(prop, 'at')
            ang = (float(at_node[3]) if len(at_node) > 3 else 0) + rot
            at_node[:] = ['at', float(at_node[1]), float(at_node[2]), ang % 360]
            prop = [elem for elem in prop if not (isinstance(elem, list) and elem and elem[0] == 'uuid')]
            prop.insert(3, ['uuid', uid(part.ref, 'prop', key)])
            if key == 'Reference' and SMALL.search(part.footprint):
                prop = [elem for elem in prop if not (isinstance(elem, list) and elem and elem[0] == 'effects')]
                prop.append(['effects', ['font', ['size', 0.8, 0.8], ['thickness', 0.12]]])
            out.append(prop); done.add(key)
    for key, val in fields.items():
        if key not in done:
            out.append(['property', Q(key), Q(val), ['at', 0, 0, rot], ['layer', Q('F.Fab')], ['hide', 'yes'],
                        ['uuid', uid(part.ref, 'prop', key)],
                        ['effects', ['font', ['size', 1.27, 1.27], ['thickness', 0.15]]]])
    if path:
        out += [['path', Q(path)], ['sheetname', Q(sheetname)], ['sheetfile', Q(sheetfile)]]
    attr = find(footprint, 'attr')
    first = list(attr) if attr else ['attr', 'smd']
    if not part.bom and 'exclude_from_bom' not in first:
        first.append('exclude_from_bom')
    if getattr(part, 'dnp', False) and 'dnp' not in first:
        first.append('dnp')
    out.append(first)
    for clone in footprint[2:]:
        if not isinstance(clone, list) or not clone:
            continue
        if clone[0] in ('version', 'generator', 'generator_version', 'layer', 'descr', 'tags', 'property',
                        'attr', 'uuid', 'embedded_fonts'):
            continue
        if clone[0] == 'fp_text':
            clone = copy.deepcopy(clone)
            at_node = find(clone, 'at')
            ang = (float(at_node[3]) if len(at_node) > 3 else 0) + rot
            at_node[:] = ['at', float(at_node[1]), float(at_node[2]), ang % 360]
            if clone[2] == '%R':
                clone[2] = Q('${REFERENCE}')
            out.append(clone)
        elif clone[0] == 'pad':
            clone = copy.deepcopy(clone)
            at_node = find(clone, 'at')
            ang = (float(at_node[3]) if len(at_node) > 3 else 0) + rot
            at_node[:] = ['at', float(at_node[1]), float(at_node[2])] + ([ang % 360] if ang % 360 else [])
            clone = [sub for sub in clone if not (isinstance(sub, list) and sub and sub[0] in ('net', 'uuid'))]
            num = str(clone[1])
            net = part.pins.get(num)
            if num and num not in part.pins and clone[2] != 'np_thru_hole':
                raise SystemExit('%s pad %s has no pin in design.py' % (part.ref, num))
            if num and part.pins:
                sch_net = NETLIST.get((part.ref, num))
                if net and (sch_net is None or canon(sch_net) != net):
                    raise SystemExit('%s pad %s: design %s vs schematic %s' % (part.ref, num, net, sch_net))
                net = sch_net
            if net:
                clone.append(['net', Q(net)])
            clone.append(['uuid', uid(part.ref, 'pad', num, len(out))])
            out.append(clone)
        elif clone[0] == 'zone':  # footprint zones are stored in board coordinates
            clone = copy.deepcopy(clone)
            for pts in findall(find(clone, 'polygon'), 'pts'):
                for pnt in pts[1:]:
                    delta_x, delta_y = rot_pt(float(pnt[1]), float(pnt[2]), rot)
                    pnt[1], pnt[2] = round(xpos + delta_x, 4), round(ypos + delta_y, 4)
            out.append(clone)
        else:
            out.append(copy.deepcopy(clone))
    out.append(['embedded_fonts', 'no'])
    return out



FLIP_LAYER = lambda layer: ('B.' + layer[2:]) if layer.startswith('F.') else ('F.' + layer[2:]) if layer.startswith('B.') else layer


def flip_footprint(footprint):
    """Turn a top-side footprint instance (rotation 0) into the same part on the underside, as KiCad stores a
    left-right flip: layer B.Cu, angle 180, every local y negated, every F./B. layer swapped, text mirrored.  On the
    board each pad then lands at (x - lx, y + ly): the mirror image of the top-side part."""
    at_node = find(footprint, 'at')
    assert len(at_node) == 3 or float(at_node[3]) == 0, 'flip_footprint: rotation 0 only'
    at_node[:] = ['at', float(at_node[1]), float(at_node[2]), 180]
    find(footprint, 'layer')[1] = Q('B.Cu')

    def walk(elem):
        if not isinstance(elem, list) or not elem:
            return
        if elem[0] in ('at', 'start', 'end', 'center', 'mid', 'xy') and len(elem) >= 3:
            elem[2] = -float(elem[2])
            if elem[0] == 'at' and len(elem) > 3:
                elem[3] = (180 - float(elem[3])) % 360
            elif elem[0] == 'at':
                elem.append(180)
        if elem[0] in ('layer', 'layers'):
            for idx in range(1, len(elem)):
                if isinstance(elem[idx], str):
                    elem[idx] = Q(FLIP_LAYER(elem[idx].strip('"')))
        for cval in elem[1:]:
            walk(cval)
        if elem[0] in ('fp_text', 'property'):
            eff = find(elem, 'effects')
            if eff is not None and not find(eff, 'justify'):
                eff.append(['justify', 'mirror'])
    for elem in footprint[1:]:
        if isinstance(elem, list) and elem and elem[0] not in ('at', 'layer', 'uuid', 'path', 'sheetname', 'sheetfile',
                                                               'attr',
                                                               'descr', 'tags', 'model', 'embedded_fonts'):
            walk(elem)
    return footprint


def board_pads(board):
    """fanout.Pad list (absolute coordinates) + courtyard boxes by ref."""
    import fanout
    pads, crt = [], {}
    for footprint in board:
        if not (isinstance(footprint, list) and footprint and footprint[0] == 'footprint'):
            continue
        at_node = find(footprint, 'at')
        fp_x, fp_y = float(at_node[1]), float(at_node[2])
        rot = float(at_node[3]) if len(at_node) > 3 else 0.0
        ref = [str(elem[2]) for elem in findall(footprint, 'property') if elem[1] == 'Reference'][0]
        xvals, yvals = [], []
        for gitem in footprint:
            if isinstance(gitem, list) and gitem and gitem[0] in ('fp_rect', 'fp_line') and find(gitem,
                                                                                                 'layer')[1] == 'F.CrtYd':
                for kval in ('start', 'end'):
                    other = find(gitem, kval)
                    delta_x, delta_y = rot_pt(float(other[1]), float(other[2]), rot)
                    xvals.append(fp_x + delta_x); yvals.append(fp_y + delta_y)
        if xvals:
            crt[ref] = (min(xvals), min(yvals), max(xvals), max(yvals))
        for pad in findall(footprint, 'pad'):
            pat = find(pad, 'at'); size_node = find(pad, 'size')
            delta_x, delta_y = rot_pt(float(pat[1]), float(pat[2]), rot)
            pang = (float(pat[3]) if len(pat) > 3 else 0.0) % 180
            width, height = float(size_node[1]), float(size_node[2])
            if abs(pang - 90) < 1:
                width, height = height, width
            elif pang not in (0.0,):
                width = height = max(width, height)
            net = find(pad, 'net')
            layers = [str(sub) for sub in find(pad, 'layers')[1:]]
            thru = pad[2] in ('thru_hole', 'np_thru_hole')
            if thru:
                layers = ['F.Cu', 'B.Cu']
            pads.append(fanout.Pad(ref, str(pad[1]), str(net[1]) if net else None, fp_x + delta_x, fp_y + delta_y,
                                   width / 2, height / 2, layers, thru, (fp_x, fp_y)))
    return pads, crt



# ---------------------------------------------------------------------------
def seg(x_start, y_start, x_end, y_end, width, layer, net, key, locked=True):
    sval = ['segment', ['start', round(x_start, 4), round(y_start, 4)], ['end', round(x_end, 4), round(y_end, 4)],
            ['width', width], ['layer', Q(layer)]]
    if locked:
        sval.append(['locked', 'yes'])
    return sval + [['net', Q(net)], ['uuid', uid(*key)]]


def via(xpos, ypos, net, key, size=0.6, drill=0.3):
    return ['via', ['at', round(xpos, 4), round(ypos, 4)], ['size', size], ['drill', drill],
            ['layers', Q('F.Cu'), Q('B.Cu')], ['locked', 'yes'], ['net', Q(net)], ['uuid', uid(*key)]]


def zone(name, net, layer, pts, keepout=None, priority=0, clearance=0.25, min_thick=0.25, solid=False):
    """keepout: None (copper zone) or a dict of rule-area permissions overriding 'not_allowed'."""
    zpos = ['zone', ['net', Q(net or '')], ['layer', Q(layer)], ['uuid', uid('zone', name, layer)],
            ['name', Q(name)], ['hatch', 'edge', 0.5]]
    if priority:
        zpos.append(['priority', priority])
    zpos += [['connect_pads'] + (['yes'] if solid else []) + [['clearance', 0 if keepout is not None else clearance]],
             ['min_thickness', min_thick]]
    if keepout is not None:
        perm = {'tracks': 'not_allowed', 'vias': 'not_allowed', 'pads': 'allowed', 'copperpour': 'not_allowed',
                'footprints': 'allowed'}
        perm.update(keepout)
        zpos.append(['keepout'] + [[kval, perm[kval]] for kval in ('tracks', 'vias', 'pads', 'copperpour',
                                                                   'footprints')])
        zpos.append(['placement', ['enabled', 'no'], ['sheetname', Q('')]])
        zpos.append(['fill', ['thermal_gap', 0.5], ['thermal_bridge_width', 0.5], ['island_removal_mode', 0]])
    else:
        zpos.append(['fill', 'yes', ['thermal_gap', 0.3], ['thermal_bridge_width', 0.4], ['island_removal_mode', 0]])
    zpos.append(['polygon', ['pts'] + [['xy', round(xpos, 4), round(ypos, 4)] for xpos, ypos in pts]])
    return zpos


def point_in_poly(xpos, ypos, poly):
    inside = False
    count = len(poly)
    for idx in range(count):
        (x_a, y_a), (x_b, y_b) = poly[idx], poly[(idx + 1) % count]
        if (y_a > ypos) != (y_b > ypos) and xpos < x_a + (ypos - y_a) * (x_b - x_a) / (y_b - y_a):
            inside = not inside
    return inside


def footprint_of(board, ref):
    return next(elem for elem in board if isinstance(elem, list) and elem and elem[0] == 'footprint'
                and any(pnt[1] == 'Reference' and pnt[2] == ref for pnt in findall(elem, 'property')))



def pads_of(board, key):
    return {pad.num: pad for pad in board_pads([footprint_of(board, REF_OF[key])])[0]}


def path(pts, width, layer, net, key):
    return [seg(*pts[idx], *pts[idx + 1], width, layer, net, key + (idx,)) for idx in range(len(pts) - 1)
            if math.dist(pts[idx], pts[idx + 1]) > 1e-4]


# ---- the RP2354B -----------------------------------------------------------------
def rp_frame(board):
    unit1 = footprint_of(board, REF_OF['U_RP'])
    at_node = find(unit1, 'at')
    origin_x, origin_y, rot = float(at_node[1]), float(at_node[2]), float(at_node[3]) if len(at_node) > 3 else 0.0
    pads, _unused = board_pads([unit1])
    return (origin_x, origin_y, rot), {pad.num: pad for pad in pads}


def rp_xy(local_x, local_y):
    """RP-local (rotation 0, y down) -> board coordinates, turned with the RP."""
    origin_x, origin_y, rp_rot = PLACE[REF_OF['U_RP']]
    delta_x, delta_y = rot_pt(local_x, local_y, rp_rot)
    return round(origin_x + delta_x, 4), round(origin_y + delta_y, 4)


def square(height):
    return [rp_xy(xpos, ypos) for xpos,
            ypos in ((-height, -height), (height, -height), (height, height), (-height, height))]


def rp_support(board):
    """Locked copper under the RP2354B, after Raspberry Pi's minimal design (which joins its supply
    pins the same way under the QFN-60), sized for the QFN-80:
      * two concentric F.Cu pours inside the pin rows: DVDD round the exposed pad (half-size
        RING_DVDD, the exposed pad cuts its middle) and +3V3 round that (RING_3V3, the DVDD pour --
        higher priority -- cuts its middle);
      * every +3V3_RP supply pin (IOVDD x8, ADC_AVDD, VREG_VIN, USB_OTP_VDD, QSPI_IOVDD) stubs straight inward into the
        +3V3 ring, every DVDD pin (10, 32, 51) through it into the DVDD ring, so no supply pin needs a via among the bus
        pins; outward each runs to its own capacitor in its own lane (rp_fan.FEEDS);
      * the +3V3 ring is fed on F.Cu through the package's corners (rp_fan.FEEDS): there is no supply plane to drop to;
      * the DVDD ring joins the regulator's output node (the graft's two DVDD vias by C_DVBULK / L_RP) through a via and a
        0.6 mm B.Cu link, as the reference does: the one cut in the GND under the package;
      * the exposed pad's 3 x 3 GND via grid is fanout.py's (EP_ARRAYS)."""
    (origin_x, origin_y, rot), pin = rp_frame(board)
    out = []
    pnt3, pdv = NET(design.RP_RAIL), NET('DVDD')
    for num, val in pin.items():
        if val.net not in (pnt3, pdv) or num == '81' or num == '65':
            continue                                   # 65 (VREG_FB) reaches DVDD through the graft
        local_x, local_y = rot_pt(val.cx - origin_x, val.cy - origin_y, -rot)    # back to the RP's rotation-0 frame
        rval = STUB_3V3 if val.net == pnt3 else STUB_DVDD
        if abs(local_x) > abs(local_y):
            end = (math.copysign(rval, local_x), local_y)
        else:
            end = (local_x, math.copysign(rval, local_y))
        out += path([(val.cx, val.cy), rp_xy(*end)], 0.2, 'F.Cu', val.net, ('rpstub', num))
    zones = [zone('rp_dvdd_ring', pdv, 'F.Cu', square(RING_DVDD), priority=9, clearance=0.15, min_thick=0.2),
             zone('rp_3v3_ring', pnt3, 'F.Cu', square(RING_3V3), priority=8, clearance=0.15, min_thick=0.2)]
    # DVDD: a via in the ring on the regulator side, B.Cu straight out to the graft's two DVDD vias
    graft_vias = sorted((float(find(elem, 'at')[1]), float(find(elem, 'at')[2])) for elem in GRAFT[1:]
                        if elem[0] == 'via' and str(find(elem, 'net')[1]) == 'DVDD')
    assert len(graft_vias) == 2 and abs(graft_vias[0][0] - graft_vias[1][0]) < 1e-6, graft_vias
    gap_x = graft_vias[0][0]
    first = (gap_x, -STUB_DVDD)
    out.append(via(*rp_xy(*first), pdv, ('rpdvv',), 0.6, 0.3))
    out += path([rp_xy(*first), rp_xy(gap_x, min(val[1] for val in graft_vias))], 0.6, 'B.Cu', pdv, ('rpdvb',))
    return out, zones


# ---- Raspberry Pi RP2350 minimal-design regulator corner (tools/rpi_graft.py) ----
GRAFT = parse(open(os.path.join(HERE, 'rpi_core_graft.sexpr')).read())
GRAFT_REFS = {REF_OF[str(elem[1])] for elem in GRAFT[1:] if elem[0] == 'part'}


def graft_parts():
    rp_rot = PLACE[REF_OF['U_RP']][2]
    for elem in GRAFT[1:]:
        if elem[0] == 'part':
            key = str(elem[1])
            at_node = find(elem, 'at')
            xpos, ypos = rp_xy(float(at_node[1]), float(at_node[2]))
            PLACE[REF_OF[key]] = (xpos, ypos, (float(at_node[3]) + rp_rot) % 360)
            want = {str(other[0]): str(other[1]) for other in find(elem, 'pads')[1:]}
            have = {kval: val for kval, val in design.BY_KEY[key].pins.items()}
            assert want == have, ('graft %s: reference pads %s, design.py %s' % (key, want, have))


def graft_copper():
    """Raspberry Pi's regulator-corner copper, moved and turned with the RP."""
    out, zones = [], []
    for idx, elem in enumerate(GRAFT[1:]):
        if elem[0] == 'segment':
            seg_start, seg_end = find(elem, 'start'), find(elem, 'end')
            out.append(seg(*rp_xy(float(seg_start[1]), float(seg_start[2])),
                           *rp_xy(float(seg_end[1]), float(seg_end[2])),
                           float(find(elem, 'width')[1]), 'F.Cu', NET(str(find(elem, 'net')[1])), ('graft', idx)))
        elif elem[0] == 'via':
            at_node = find(elem, 'at')
            # Raspberry Pi's 0.25 mm drills as 0.3 (same 0.6 mm pad): below 0.3 JLCPCB adds a 4-wire Kelvin test and
            # Tg155 to a 6-layer order ($58.70 -> $97.15 for 5, quote 2026-12-14)
            out.append(via(*rp_xy(float(at_node[1]), float(at_node[2])), NET(str(find(elem, 'net')[1])), ('graft', idx),
                           float(find(elem, 'size')[1]), max(0.3, float(find(elem, 'drill')[1]))))
        elif elem[0] == 'zone':
            pts = [rp_xy(float(pnt[1]), float(pnt[2])) for pnt in find(elem, 'pts')[1:]]
            zones.append(zone('rpi_graft_%d' % idx, NET(str(find(elem, 'net')[1])), 'F.Cu', pts,
                              priority=int(find(elem, 'priority')[1]) + 10, clearance=float(find(elem, 'clearance')[1]),
                              min_thick=float(find(elem, 'min_thickness')[1]), solid=True))
    return out, zones


def rp_fan_copper(board):
    """Every RP pin's way out (tools/rp_fan.py), locked on F.Cu; each lane must start on a pad of its own net."""
    import rp_fan as rp_fan
    origin_x, origin_y, rot = PLACE[REF_OF['U_RP']]
    assert rot == 90, 'rp_fan is drawn for the RP at rotation 90'
    at_board = lambda pts: [(round(origin_x + xpos, 4), round(origin_y + ypos, 4)) for xpos, ypos in pts]
    pads, _unused = board_pads(board)
    out = []
    for name, pts in rp_fan.LANES.items():
        net, pts = NET(name), at_board(pts)
        assert any(pad.net == net and pad.dist(*pts[0]) < 0.02 for pad in pads), 'rp_fan: %s starts on no pad of its net' % name
        out += path(pts, rp_fan.LANE_W, 'F.Cu', net, ('fan', name))
        if name in rp_fan.VIAS:
            out.append(via(*pts[-1], net, ('fanv', name), 0.55, 0.3))
    for idx, (name, pts, width) in enumerate(rp_fan.FEEDS):
        out += path(at_board(pts), width, 'F.Cu', NET(name), ('feed', idx))
    for idx, (head, under, tail) in enumerate(rp_fan.LDO_FEED):
        head, under, tail = at_board(head), at_board(under), at_board(tail)
        out += path(head, 0.4, 'F.Cu', NET(rp_fan.RAIL), ('ldo', idx, 'head')) + path(tail, 0.4, 'F.Cu', NET(rp_fan.RAIL), ('ldo', idx, 'tail'))
        out += path(under, 0.4, 'B.Cu', NET(rp_fan.RAIL), ('ldo', idx, 'under'))
        out += [via(*pnt, NET(rp_fan.RAIL), ('ldov', idx, num), 0.7, 0.35) for num, pnt in enumerate(under)]
    head, under, tail = [at_board(pts) for pts in rp_fan.PINTE]
    out += path(head, rp_fan.LANE_W, 'F.Cu', NET('RP_PINTE'), ('pinte', 'head')) + path(tail, rp_fan.LANE_W, 'F.Cu', NET('RP_PINTE'), ('pinte', 'tail'))
    out += path(under, rp_fan.LANE_W, 'B.Cu', NET('RP_PINTE'), ('pinte', 'under'))
    out += [via(*pnt, NET('RP_PINTE'), ('pintev', num), 0.55, 0.3) for num, pnt in enumerate(under)]
    for idx, (pts, width) in enumerate(rp_fan.HOPS):
        pts = at_board(pts)
        out += path(pts, width, 'B.Cu', NET(rp_fan.RAIL), ('hop', idx))
        out += [via(*pnt, NET(rp_fan.RAIL), ('hopv', idx, num), 0.6, 0.3) for num, pnt in enumerate(pts)]
    for idx, pts in enumerate(rp_fan.GND_VIAS):
        pts = at_board(pts)
        out += path(pts, 0.25, 'F.Cu', 'GND', ('fangnd', idx))
        out.append(via(*pts[-1], 'GND', ('fangndv', idx)))
    drv = pads_of(board, 'U_DI')                       # DI0-7 straight on to the bus driver
    for idx, xpos in enumerate(rp_fan.DI_X):
        net = NET('RP_DI%d' % idx)
        end = next(pad for pad in drv.values() if pad.net == net)
        first = at_board([(xpos, rp_fan.DI_DOWN)])[0]
        assert abs(first[0] - end.cx) < 1e-3, ('U_DI is not under its lanes', idx, first[0], end.cx)
        out += path([first, (end.cx, end.cy)], rp_fan.LANE_W, 'F.Cu', net, ('di', idx))
    return out


def tp_dvdd_link(board, graft):
    """TP_DVDD (the core rail's bring-up pad, north-west of the RP) to the graft's nearest DVDD via: a
    via just south of the pad, then B.Cu.  Drawn: the grid finisher finds no way through the regulator
    corner's locked copper, and the S3's USB pair, routed past the pad, walls it in (S1)."""
    testpad = next(pad for pad in board_pads([footprint_of(board, REF_OF['TP_DVDD'])])[0] if pad.net == NET('DVDD'))
    graft_vias = [(float(find(elem, 'at')[1]), float(find(elem, 'at')[2])) for elem in graft
                  if elem[0] == 'via' and str(find(elem, 'net')[1]) == NET('DVDD')]
    target_x, target_y = min(graft_vias, key=lambda val: math.dist(val, (testpad.cx, testpad.cy)))
    via_y = round(testpad.cy + testpad.hh + 0.75, 4)
    return [seg(testpad.cx, testpad.cy, testpad.cx, via_y, 0.3, 'F.Cu', testpad.net, ('tpdv', 'f')),
            via(testpad.cx, via_y, testpad.net, ('tpdv', 'v')),
            seg(testpad.cx, via_y, target_x, target_y, 0.3, 'B.Cu', testpad.net, ('tpdv', 'b'))]



def mux_copper(board):
    """The TPS2116's corner (placement.MUX_MACRO), locked, as FujiNet-ISA Rev0's: the SOT-583's 0.5 mm pitch leaves
    the router no way to join MODE (5) to VIN1 (3) across the package, so
      * MODE: under the package, VIN1's pad -> a 0.2 mm jog between the columns -> MODE's pad;
      * VOUT: pin 2 to pin 7 under the package, and pin 7 out north-east into the +5V pour;
      * VIN1's lane west through R_PR1H's and C_MUX1's pad 1 (the aux fuse's output is routed to it);
      * PR1 below it, to R_PR1H's pad 2 and on to R_PR1L's pad 1;
      * VIN2's lane east to C_MUX2's pad 1."""
    mux_x, mux_y, mux_r = PLACE[REF_OF['U_MUX']]
    assert mux_r == 0, 'mux_copper: U_MUX must sit at rotation 0'
    mux_pads = pads_of(board, 'U_MUX')
    rel = lambda delta_x, delta_y: (round(mux_x + delta_x, 4), round(mux_y + delta_y, 4))
    vin1, vin2, pr1, vout = mux_pads['3'].net, mux_pads['6'].net, mux_pads['4'].net, mux_pads['2'].net
    assert mux_pads['5'].net == vin1 and mux_pads['7'].net == vout and vout == NET('+5V'), 'mux_copper: TPS2116 pins'
    rhi, rlo, cap1, cap2 = (pads_of(board, kval) for kval in ('R_PR1H', 'R_PR1L', 'C_MUX1', 'C_MUX2'))
    assert rhi['1'].net == vin1 and rhi['2'].net == pr1 and rlo['1'].net == pr1 and cap1['1'].net == vin1
    assert cap2['1'].net == vin2
    out = []
    out += path([rel(-0.74, 0.25), rel(-0.30, 0.25), rel(0.30, 0.75), rel(0.74, 0.75)], 0.2, 'F.Cu', vin1, ('mux', 'mode'))
    out += path([rel(-0.74, -0.25), rel(0.74, -0.25)], 0.2, 'F.Cu', vout, ('mux', 'vout'))
    out += path([rel(0.74, -0.25), rel(1.35, -0.25), rel(2.0, -0.85)], 0.3, 'F.Cu', vout, ('mux', 'vo5'))
    west = round(cap1['1'].cx - mux_x, 4)                    # VIN1 west to C_MUX1's pad 1
    out += path([rel(-0.74, 0.25), rel(-1.3, 0.25)], 0.3, 'F.Cu', vin1, ('mux', 'in1a'))
    out += path([rel(-1.3, 0.25), rel(west, 0.25)], 0.4, 'F.Cu', vin1, ('mux', 'in1b'))
    out += path([rel(-0.74, 0.75), rel(-1.5, 0.75), (rhi['2'].cx, rhi['2'].cy), (rlo['1'].cx, rlo['1'].cy)], 0.25,
                'F.Cu', pr1, ('mux', 'pr1'))
    out += path([rel(0.74, 0.25), (cap2['1'].cx, rel(0, 0.25)[1]), (cap2['1'].cx, cap2['1'].cy)], 0.4, 'F.Cu', vin2,
                ('mux', 'in2'))
    return out


def supply_trunk(board):
    """The 5 V buck's output to the power mux, 0.6 A over the card's width: placement.TRUNK's locked 2 mm track along the
    middle of its pour, so the router sees the net joined and crosses it on the solder side only."""
    out = []
    for idx, (net, width, pts) in enumerate(placement.TRUNK):
        out += path([placement.to_kicad(*pnt) for pnt in pts], width, 'F.Cu', NET(net), ('trunk', idx))
    return out


def power_fingers():
    """Fingers 1 / 51 (+8 V) and 50 / 100 (0 V), the card's whole supply: a 2 mm track off each on its own side, the pair
    joined by six vias, where the pours alone would meet the gold through a thermal spoke or two."""
    out = []
    for front, net in ((1, 'BUS_8V'), (50, 'GND')):
        x_c = placement.finger(front)
        north, south = board_geom.HEIGHT - 6.0, board_geom.HEIGHT - 0.1
        for layer in ('F.Cu', 'B.Cu'):
            out += path([placement.to_kicad(x_c, south), placement.to_kicad(x_c, north)], 2.0, layer, NET(net), ('finger', front, layer))
        for row in range(3):
            for side in (-0.55, 0.55):
                out.append(via(*placement.to_kicad(x_c + side, north + 0.2 + 1.3 * row), NET(net), ('finger', front, row, side), 0.8, 0.4))
    return out


def add_fanout(board, extra):
    import fanout
    pads, crt = board_pads(board)
    origin_x, origin_y, _unused = PLACE[REF_OF['U_RP']]
    extra_segs, extra_vias, served, inner = [], [], set(), []
    for elem in extra:
        if elem[0] not in ('segment', 'via'):
            continue
        net = str(find(elem, 'net')[1])
        if elem[0] == 'segment':
            seg_start, seg_end = find(elem, 'start'), find(elem, 'end')
            sign = (float(seg_start[1]), float(seg_start[2]), float(seg_end[1]), float(seg_end[2]), net,
                    float(find(elem, 'width')[1]))
            if str(find(elem, 'layer')[1]) == 'B.Cu':
                inner.append(sign)
                continue
            extra_segs.append(sign)
            for pad in pads:
                if pad.net == net and (pad.dist(sign[0], sign[1]) < 1e-6 or pad.dist(sign[2], sign[3]) < 1e-6):
                    served.add(id(pad))
        elif elem[0] == 'via':
            at_node = find(elem, 'at')
            extra_vias.append((float(at_node[1]), float(at_node[2]), net))

    # B.Cu is the GND plane: GND pads get a via to it, nothing else does
    skip = set(served)
    for pad in pads:
        if pad.net != 'GND':
            skip.add(id(pad))
        if pad.ref == REF_OF['U_RP'] and pad.num != '81':
            skip.add(id(pad))                    # every RP supply pin is on its ring (rp_support), PGND on the graft
        if pad.ref in GRAFT_REFS:
            skip.add(id(pad))                    # the graft carries its own pours, traces and vias
    keep = [crt[REF_OF[kval]] for kval in ('J_USB', 'J_SD', 'SW_RESET', 'SW_BOOTSEL', 'SW_S3EN', 'SW_S3BOOT',
                                           'SW_BTNB') if REF_OF[kval] in crt]
    keep.append((origin_x - UNDER, origin_y - UNDER, origin_x + UNDER,
                 origin_y + UNDER))   # no fan-out vias under the RP2354B
    holes = [(xpos, ypos, HOLE_CU) for xpos, ypos, dval in HOLES]
    vias, segs, failed = fanout.plan(pads, keep, (BODY_W, BODY_N, BODY_E, BODY_S), BODY_S - 0.5, holes,
                                     skip_refs=(), extra_segs=extra_segs,
                                     extra_vias=extra_vias, skip_pads=skip, outline=OUTLINE,
                                     via_segs=inner)
    for idx, (xpos, ypos, num) in enumerate(vias):
        board.append(via(xpos, ypos, num, ('fv', idx), fanout.VIA_D, fanout.VIA_DRILL))
    for idx, (x_start, y_start, x_end, y_end, num, width) in enumerate(segs):
        board.append(seg(x_start, y_start, x_end, y_end, round(width, 3), 'F.Cu', num, ('fs', idx)))
    print('fan-out: %d vias, %d stubs%s' % (len(vias), len(segs),
          ('; FAILED: ' + ' '.join(failed)) if failed else ''))


def circle_pts(xpos, ypos, rval, num=16):
    return [(xpos + rval * math.cos(2 * math.pi * kdx / num),
             ypos + rval * math.sin(2 * math.pi * kdx / num)) for kdx in range(num)]




def text(sval, xpos, ypos, layer, size=1.0, mirror=False, rot=0):
    eff = ['effects', ['font', ['size', size, size], ['thickness', size * 0.15]]]
    if mirror:
        eff.append(['justify', 'mirror'])
    return ['gr_text', Q(sval), ['at', xpos, ypos, rot], ['layer', Q(layer)], ['uuid', uid('text', sval, layer, xpos, ypos)], eff]



def outline():
    gitem = []
    count = len(OUTLINE)
    for idx in range(count):
        first, second = OUTLINE[idx], OUTLINE[(idx + 1) % count]
        gitem.append(['gr_line', ['start', *first], ['end', *second], ['stroke', ['width', 0.1], ['type', 'default']],
                      ['layer', Q('Edge.Cuts')], ['uuid', uid('edge', idx)]])
    return gitem


# ---------------------------------------------------------------------------
from placement import do_placement  # noqa: E402  (placement table lives in its own file)


NETCLASSES = [  # name, clearance, track, via dia, via drill, nets
    # the supplies' tracks; the pours (placement.POURS) carry the current over them
    ('PWR', 0.15, 0.4, 0.8, 0.4, ['+5V', 'SW5', 'BUCK5', 'BUS_8V', 'BUS_8V_F', 'BUCK_SW', '+3V3', 'VBUS_F']),
    # the RP's rail to its far loads: the fan (rp_fan.FEEDS) has the narrow pins
    ('RAIL', 0.15, 0.3, 0.6, 0.3, ['+3V3_RP']),
    # VBUS threads between the USB-C pads; 0.3 mm (~0.9 A outer) covers the board's USB draw
    ('VBUS', 0.15, 0.3, 0.6, 0.3, ['VBUS']),
    ('USB', 0.15, 0.25, 0.6, 0.3, ['USB_DP', 'USB_DM', 'RP_USB_DP', 'RP_USB_DM', 'UBRG_DP', 'UBRG_DM']),
]


def configure_project():
    """Design rules + net classes in the .kicad_pro (JLCPCB and PCBWay, 2 layers)."""
    fname = os.path.join(PRJ, design.PROJECT + '.kicad_pro')
    pro = json.load(open(fname))
    rval = pro['board']['design_settings']['rules']
    rval.update({'min_clearance': 0.12, 'min_copper_edge_clearance': 0.3, 'min_track_width': 0.1,
                 'min_via_diameter': 0.5, 'min_through_hole_diameter': 0.25, 'min_hole_clearance': 0.25,
                 'min_hole_to_hole': 0.25, 'min_via_annular_width': 0.125, 'solder_mask_min_width': 0.0,
                 'solder_mask_clearance': 0.0, 'solder_mask_to_copper_clearance': 0.0})
    pro['board']['design_settings'].setdefault('rule_severities', {})['solder_mask_bridge'] = 'warning'
    nsegs = pro['net_settings']
    base = dict(nsegs['classes'][0])
    base.update({'name': 'Default', 'clearance': 0.15, 'track_width': 0.2, 'via_diameter': 0.6, 'via_drill': 0.3})
    classes = [base]
    patterns = []
    for idx, (name, nclass, track_w, via_d, vdr, nets) in enumerate(NETCLASSES):
        nets = [NET(net) for net in nets]
        cval = dict(base)
        cval.update({'name': name, 'clearance': nclass, 'track_width': track_w, 'via_diameter': via_d, 'via_drill': vdr,
                     'priority': idx})
        classes.append(cval)
        patterns += [{'netclass': name, 'pattern': net} for net in nets]
    nsegs['classes'] = classes
    nsegs['netclass_patterns'] = patterns
    nsegs['netclass_assignments'] = None
    root = str(gen_sch.uid('root'))
    pro['sheets'] = [[root, 'Root']] + [[str(gen_sch.uid('sheet', start)), start] for start, _unused,
                                        _unused in design.SHEETS]
    pro.setdefault('schematic',
                   {})['top_level_sheets'] = [{'filename': design.PROJECT + '.kicad_sch', 'name': design.PROJECT,
                                                            'uuid': '00000000-0000-0000-0000-000000000000'}]
    pro['pcbnew'] = pro.get('pcbnew', {})
    pro['pcbnew'].setdefault('last_paths', {})['specctra_dsn'] = ''
    json.dump(pro, open(fname, 'w'), indent=2)
    open(fname, 'a').write('\n')
    solid = ' || '.join("A.memberOfFootprint('%s')" % REF_OF[kval] for kval in ('U_RP', 'U_UART', 'U_BUCK', 'U_BUCK5', 'U_LDO'))
    open(os.path.join(PRJ, design.PROJECT + '.kicad_dru'), 'w').write(
        '(version 1)\n'
        # the grafted Raspberry Pi regulator corner and the 0.4 mm-pitch neck-downs: 0.12 mm
        # (5 mil: both fabs' ordinary 2-layer minimum is 0.127, 0.10 on request); the routers aim for the 0.15 mm netclass value elsewhere
        '(rule "default_clearance"\n'
        '\t(constraint clearance (min 0.12mm)))\n'
        # QFN exposed pads and the regulators' grounds join the pours solidly
        '(rule "gnd_solid_under_ics"\n'
        '\t(condition "A.NetName == \'GND\' && (%s)")\n'
        '\t(constraint zone_connection solid))\n'
        # a pin that has its own via to the B.Cu GND needs only one spoke of the F.Cu pour among the bus tracks
        # (and a supply pad in a pour has its router track besides)
        '(rule "one_spoke"\n'
        '\t(constraint min_resolved_spokes 1))\n'
        # the gold: the finger pads run past the 0.3 mm copper-to-edge rule by design (0.6 mm setback, 45 degree bevel)
        % solid)


FIDUCIALS = placement.FIDUCIALS


def board_only(name, fpname, xpos, ypos, desc):
    footprint = load_fp(fpname)
    for idx, clone in enumerate(footprint):   # legacy (fp_text reference/value ...) -> (property ...)
        if isinstance(clone, list) and clone and clone[0] == 'fp_text' and clone[1] in ('reference', 'value'):
            footprint[idx] = ['property', Q('Reference' if clone[1] == 'reference' else 'Value'), clone[2]] + clone[3:]
    inst = ['footprint', Q(design.LIB + ':' + fpname), ['layer', Q('F.Cu')], ['uuid', uid(name)], ['at', xpos, ypos]]
    for clone in footprint[2:]:
        if not isinstance(clone, list) or not clone or clone[0] in ('version', 'generator', 'generator_version',
                                                                    'layer',
                                                                    'embedded_fonts'):
            continue
        clone = copy.deepcopy(clone)
        if clone[0] == 'property':
            if clone[1] == 'Reference':
                clone[2] = Q(name)
            if clone[1] == 'Description':
                clone[2] = Q(desc)
            clone = [sub for sub in clone if not (isinstance(sub, list) and sub and sub[0] == 'uuid')]
            clone.insert(3, ['uuid', uid(name, 'prop', clone[1])])
        elif clone[0] == 'pad':
            clone = [sub for sub in clone if not (isinstance(sub, list) and sub and sub[0] == 'uuid')]
            clone.append(['uuid', uid(name, 'pad', clone[1])])
        inst.append(clone)
    inst.append(['embedded_fonts', 'no'])
    return inst




def silk_texts():
    """The board's own silkscreen: its name and where it came from; the switch legend is placement.LEGEND."""
    out = [text('FujiNet S-100 Rev0', placement.TITLE_XY[0], placement.TITLE_XY[1], 'F.SilkS', 2.2),
           text('FujiNet S-100 Rev0   RP2354B + ESP32-S3   CERN-OHL-W-2.0', *placement.to_kicad(60.0, 116.0), 'B.SilkS', 1.2,
                mirror=True)]
    for sval, xpos, ypos, size in placement.LEGEND:
        out.append(text(sval, *placement.to_kicad(xpos, ypos), 'F.SilkS', size))
    return out


def check_parts_inside(board):
    _unused, crt = board_pads(board)
    bad = []
    over = placement.OVERHANG
    for part in design.PARTS:
        if part.ref not in crt:
            continue
        x_start, y_start, x_end, y_end = crt[part.ref]
        obj = over.get(part.key, (0.2, 0.2, 0.2, 0.2))           # west, north, east, south allowances
        if x_start < BODY_W - obj[0] or y_start < BODY_N - obj[1] or x_end > BODY_E + obj[2] or y_end > BODY_S + obj[3]:
            bad.append('%s(%s) %s' % (part.ref, part.key,
                                      (round(x_start, 2), round(y_start, 2), round(x_end, 2), round(y_end, 2))))
            continue
        for hole_x, hole_y, hole_d in HOLES:
            delta_x, delta_y = max(x_start - hole_x, 0, hole_x - x_end), max(y_start - hole_y, 0, hole_y - y_end)
            if math.hypot(delta_x, delta_y) < board_geom.HOLE_KEEP:
                bad.append('%s(%s) at the hole (%g, %g)' % (part.ref, part.key, hole_x, hole_y))
    if bad:
        raise SystemExit('courtyard outside the board / on a hole: ' + ' '.join(bad))


def main():
    configure_project()
    do_placement(place)
    graft_parts()
    missing = [part.ref + '(' + part.key + ')' for part in design.PARTS if part.ref not in PLACE]
    if missing:
        raise SystemExit('unplaced: ' + ' '.join(missing))
    NET('GND')                                  # loads NETLIST / FULL / COMP_SHEET
    hdr = parse(open(os.path.join(HERE, 'pcb_header.sexpr')).read())
    find(find(hdr, 'general'), 'thickness')[1] = THICKNESS
    setup = find(hdr, 'setup')
    if not find(setup, 'solder_mask_min_width'):
        setup.insert(2, ['solder_mask_min_width', 0])
    layers = find(hdr, 'layers')
    rest = [layer2 for layer2 in layers[1:] if not str(layer2[1]).strip('"').endswith('.Cu')]
    layers[1:] = [['0', Q('F.Cu'), 'signal'], ['2', Q('B.Cu'), 'signal']] + rest
    board = hdr
    syms = gen_sch.load_symbols()
    for part in design.PARTS:
        xpos, ypos, rval = PLACE[part.ref]
        stem, unit = fp_sheet_unit(part, syms)
        path_ = '/%s/%s' % (gen_sch.uid('sheet', stem), gen_sch.uid(stem, part.ref, unit))
        datasheet = ''
        for prop in findall(syms[part.lib_id], 'property'):
            if prop[1] == 'Datasheet':
                datasheet = str(prop[2])
        inst = instance(part, xpos, ypos, rval, path_, '/%s/' % stem, stem + '.kicad_sch', part.ds or datasheet)
        if part.side == 'bottom':
            inst = flip_footprint(inst)
        board.append(inst)
    check_parts_inside(board)
    for idx, (xpos, ypos, dval) in enumerate(HOLES, 1):
        board.append(board_only('H%d' % idx, 'EjectorHole_2.67mm_NPTH', xpos, ypos, 'card ejector pin'))
    for name, xpos, ypos in FIDUCIALS:
        board.append(board_only(name, 'Fiducial_1mm_Mask2mm', xpos, ypos, 'assembly fiducial'))
    refs, rzones = rp_support(board)
    graft_cu, gzones = graft_copper()
    extra = graft_cu + refs + rp_fan_copper(board) + tp_dvdd_link(board, graft_cu) + mux_copper(board) \
        + supply_trunk(board) + power_fingers()
    board += extra
    if not os.environ.get('NO_FANOUT'):          # placement experiments: skip the slow plane fan-out
        add_fanout(board, extra)
    board += outline()
    board += rzones + gzones
    for idx, (xpos, ypos, dval) in enumerate(HOLES):
        for layer in ('F.Cu', 'B.Cu'):
            board.append(zone('hole_%d_%s' % (idx, layer.split('.')[0]), None, layer, circle_pts(xpos, ypos, HOLE_CU),
                              keepout={}))
    # (the GND pours and placement.POURS are route.py's: the router sees bare copper)
    for name, xpos, ypos in FIDUCIALS:
        board.append(zone('fid_' + name, None, 'F.Cu', circle_pts(xpos, ypos, 1.6), keepout={}))
    board += silk_texts()
    board.append(['embedded_fonts', 'no'])
    open(PCB, 'w').write(dump(board) + '\n')
    print('placed %d parts -> %s' % (len(design.PARTS), os.path.basename(PCB)))


if __name__ == '__main__':
    main()

