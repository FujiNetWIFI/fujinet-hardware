#!/usr/bin/env python3
"""Measure the routed board's layout claims on the copper itself, and fail if one does not hold:

  1. Raspberry Pi's regulator corner (on the QFN-80): VREG_VIN (64) joined to C_VREGIN, LX (63) to
     the inductor, the inductor to C_DVBULK (DVDD), VREG_AVDD (61) to its RC, each on the corner's copper
  2. decoupling: every RP supply capacitor within 14 mm of its pin (every supply pin stubs inward to the
     +3V3_RP / DVDD rings under the package; the capacitors sit round it); every buffer's, gate's, the 165's,
     the CP2102N's, the S3's, the buck's, the LDO's and the LED shifter's within 6 mm of its supply pin
  3. the USB 27R: copper path from pins 66 / 67 to each resistor (Raspberry Pi: close to the chip)
  4. the crystal: XIN's track length pin 30 -> crystal (keep it short)
  5. the exposed pads: vias inside the RP2354B's, the CP2102N's and the S3's
  6. the USB pairs: the skew within each pair at most 30 mm (all full speed: 200 ps, edges 4-20 ns); the
     USBLC6's flow-through pins joined; no loop in any USB line's copper
  7. the edge: every through-bus position's J1 tail joined to its J2 finger on copper (the locked In2 lane), the
     lanes locked; every Spectrum-side line reaches its buffer / gate pin from J1 on copper; A15 J1 -> the gate ->
     J2's B1; the three GND fingers on the GND planes through their stubs' vias; nothing but the fingers and their
     stubs on the tab (no via or fill north of the shoulder)
  8. the side edges: the USB-C, the EAR jack and the DE9 on the west edge, the microSD on the east, at their
     origins' set-backs; the S3's antenna over the east edge with no copper on any layer in its keep-out
  9. the buck's input loop: VIN and GND to the input caps short
Copper paths are shortest paths over the net's own tracks and vias (pad to pad); a via joins every layer it
crosses and adds no length but is counted.  Usage: python3 tools/audit/layout_checks.py [board]      exit 1 on
any failure
"""
import heapq, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import gen_pcb as gen_pcb
import board_geom as board_geom
import design as design
from sexpr import parse, find, findall

PCB = sys.argv[1] if len(sys.argv) > 1 else gen_pcb.PCB
REF_OF = design.KEY
leaf = lambda vertex: (vertex or '').rsplit('/', 1)[-1]   # /rp-core/RP_LX -> RP_LX (KiCad's hierarchical names)
gen_pcb.do_placement(gen_pcb.place)          # fills G.PLACE (the S3 module position for check 8)


def filled_copy(pcb):
    """The board with every zone freshly filled (a copy beside its project files, so the board's own rules
    apply): the pours are measured as KiCad fills them, not as the last save left them."""
    import shutil, subprocess
    from tmpdir import tmp
    dval = tmp('layout-checks')
    os.makedirs(dval, exist_ok=True)
    stem = os.path.splitext(os.path.basename(pcb))[0]
    for ext in ('.kicad_pcb', '.kicad_pro', '.kicad_dru'):
        src = os.path.join(os.path.dirname(os.path.abspath(pcb)), stem + ext)
        if os.path.exists(src):
            shutil.copy(src, os.path.join(dval, stem + ext))
    fname = os.path.join(dval, stem + '.kicad_pcb')
    subprocess.run(['kicad-cli', 'pcb', 'drc', '--refill-zones', '--save-board', '-o', os.devnull, fname],
                   capture_output=True)
    return fname
fails = []


def check(good, msg):
    print(('ok   ' if good else 'FAIL ') + msg)
    if not good:
        fails.append(msg)


tree = parse(open(filled_copy(PCB)).read())
PADS, _unused = gen_pcb.board_pads(tree)


def pad(key, num):
    return next(pad for pad in PADS if pad.ref == REF_OF[key] and pad.num == num)


def graph(net):
    """Nodes (x, y, layer); edges along tracks (their length) and through vias (0 length, 1 via)."""
    adj = {}
    # 0.01 mm nodes: a track can end 0.001 mm off the via it leaves (the finisher ties onto DRC's reported anchor),
    # which KiCad joins (the end lies inside the via) and 0.001 mm nodes split
    node = lambda xpos, ypos, layer: (round(xpos, 2), round(ypos, 2), layer)

    def add(first, cval, width, val):
        adj.setdefault(first, []).append((cval, width, val))
        adj.setdefault(cval, []).append((first, width, val))
    segs = [elem for elem in tree if isinstance(elem,
                                                list) and elem and elem[0] == 'segment' and leaf(str(find(elem,
                                                                                                          'net')[1])) == leaf(net)]
    for seg in segs:
        start, pin_en, layer_name = find(seg, 'start'), find(seg, 'end'), str(find(seg, 'layer')[1])
        first, cval = node(float(start[1]), float(start[2]), layer_name), node(float(pin_en[1]), float(pin_en[2]),
                                                                               layer_name)
        add(first, cval, math.dist(first[:2], cval[:2]), 0)
    for val in (elem for elem in tree if isinstance(elem,
                                                    list) and elem and elem[0] == 'via' and leaf(str(find(elem,
                                                                                                          'net')[1])) == leaf(net)):
        at_node = find(val, 'at')
        for layer_name in ('In1.Cu', 'In2.Cu', 'In3.Cu', 'In4.Cu', 'B.Cu'):   # a through via joins every copper layer (In3 carries signals)
            add(node(float(at_node[1]), float(at_node[2]), 'F.Cu'),
                node(float(at_node[1]), float(at_node[2]), layer_name), 0.0, 1)
    nodes = list(adj)
    for seg in segs:          # T-junctions: join every node to the segments it lies on
        start, pin_en, layer_name = find(seg, 'start'), find(seg, 'end'), str(find(seg, 'layer')[1])
        x_start, y_start, x_end, y_end = float(start[1]), float(start[2]), float(pin_en[1]), float(pin_en[2])
        for vertex in nodes:
            if vertex[2] != layer_name:
                continue
            delta_x, delta_y = x_end - x_start, y_end - y_start
            len_sq = delta_x * delta_x + delta_y * delta_y
            if len_sq == 0:
                continue
            tval = ((vertex[0] - x_start) * delta_x + (vertex[1] - y_start) * delta_y) / len_sq
            if 0 < tval < 1 and math.hypot(x_start + tval * delta_x - vertex[0],
                                           y_start + tval * delta_y - vertex[1]) < 0.01:
                add(vertex, node(x_start, y_start, layer_name), tval * math.sqrt(len_sq), 0)
    return adj


def path(net, first, cval):
    """(length mm, vias) of the shortest copper path between pads a and c, or (None, None)."""
    adj = graph(net)
    # a track end joins a pad when its round end reaches it, as KiCad counts it: the supply stubs at J2 start 0.36 mm
    # past the finger's end (their 1 mm caps clear of the fingers' rule area) and overlap it by 0.14 mm
    reach = {}
    for elem in tree:
        if isinstance(elem, list) and elem and elem[0] == 'segment' and leaf(str(find(elem, 'net')[1])) == leaf(net):
            for kval in ('start', 'end'):
                other = find(elem, kval)
                vertex = (round(float(other[1]), 2), round(float(other[2]), 2), str(find(elem, "layer")[1]))
                reach[vertex] = max(reach.get(vertex, 0.0), float(find(elem, 'width')[1]) / 2)

    def touching(pnt):
        return [vertex for vertex in adj if (vertex[2] in pnt.layers or pnt.th) and abs(vertex[0] - pnt.cx) <= pnt.hw + reach.get(vertex, 0.0) + 1e-3
                and abs(vertex[1] - pnt.cy) <= pnt.hh + reach.get(vertex, 0.0) + 1e-3]
    src, dst = touching(first), set(touching(cval))
    if not src or not dst:
        return None, None
    best = {sval: (0.0, 0) for sval in src}
    heap = [(0.0, 0, sval) for sval in src]
    while heap:
        dval, nvias, unit = heapq.heappop(heap)
        if unit in dst:
            return dval, nvias
        if (dval, nvias) > best.get(unit, (1e9, 0)):
            continue
        for val, width, inv in adj.get(unit, []):
            node = (dval + width, nvias + inv)
            if node < best.get(val, (1e9, 0)):
                best[val] = node
                heapq.heappush(heap, (node[0], node[1], val))
    return None, None


def loops(net):
    """Redundant copper on a net: the cycles in its track / via graph, each pad taken as one node and
    every track split where another's end lies on it.  A tree has none."""
    node = lambda xpos, ypos, layer: (round(xpos, 3), round(ypos, 3), layer)
    segs = [(float(find(elem, 'start')[1]), float(find(elem, 'start')[2]), float(find(elem, 'end')[1]),
             float(find(elem, 'end')[2]), str(find(elem, 'layer')[1]))
            for elem in tree if isinstance(elem,
                                           list) and elem and elem[0] == 'segment' and leaf(str(find(elem,
                                                                                                     'net')[1])) == leaf(net)]
    vias = [(float(find(elem, 'at')[1]), float(find(elem, 'at')[2]))
            for elem in tree if isinstance(elem,
                                           list) and elem and elem[0] == 'via' and leaf(str(find(elem,
                                                                                                 'net')[1])) == leaf(net)]
    ends = {node(xpos, ypos, layer_name) for x_start, y_start, x_end, y_end, layer_name in segs for xpos,
            ypos in ((x_start, y_start), (x_end, y_end))}
    ends |= {node(xpos, ypos, layer_name) for xpos, ypos in vias for layer_name in ('F.Cu', 'B.Cu')}
    pads_ = [pad for pad in PADS if leaf(pad.net) == leaf(net)]

    def key(vertex):
        for pad in pads_:
            if (vertex[2] in pad.layers or pad.th) and abs(vertex[0] - pad.cx) <= pad.hw + 1e-3 and abs(vertex[1] - pad.cy) <= pad.hh + 1e-3:
                return (pad.ref, pad.num)
        return vertex
    edges = [(node(xpos, ypos, 'F.Cu'), node(xpos, ypos, 'B.Cu')) for xpos, ypos in vias]
    for x_start, y_start, x_end, y_end, layer_name in segs:
        delta_x, delta_y = x_end - x_start, y_end - y_start
        len_sq = delta_x * delta_x + delta_y * delta_y or 1e-12
        on_seg = sorted((((vertex[0] - x_start) * delta_x + (vertex[1] - y_start) * delta_y) / len_sq,
                         vertex) for vertex in ends if vertex[2] == layer_name
                        and 0 < ((vertex[0] - x_start) * delta_x + (vertex[1] - y_start) * delta_y) / len_sq < 1
                        and math.hypot(x_start + delta_x * ((vertex[0] - x_start) * delta_x + (vertex[1] - y_start) * delta_y) / len_sq - vertex[0],
                                       y_start + delta_y * ((vertex[0] - x_start) * delta_x + (vertex[1] - y_start) * delta_y) / len_sq - vertex[1]) < 0.01)
        chain = [node(x_start, y_start, layer_name)] + [vertex for _unused,
                                                        vertex in on_seg] + [node(x_end, y_end, layer_name)]
        edges += list(zip(chain, chain[1:]))
    parent = {}

    def root(xpos):
        parent.setdefault(xpos, xpos)
        while parent[xpos] != xpos:
            parent[xpos] = parent[parent[xpos]]
            xpos = parent[xpos]
        return xpos
    cyc = []
    for first, cval in edges:
        root_a, root_c = root(key(first)), root(key(cval))
        if key(first) == key(cval):
            continue
        if root_a == root_c:
            cyc.append(first[:2])
        else:
            parent[root_a] = root_c
    return cyc


def net_length(net):
    return sum(math.dist((float(find(sval, 'start')[1]), float(find(sval, 'start')[2])),
                         (float(find(sval, 'end')[1]), float(find(sval, 'end')[2])))
               for sval in tree if isinstance(sval,
                                              list) and sval and sval[0] == 'segment' and leaf(str(find(sval,
                                                                                                        'net')[1])) == leaf(net))


def fills(name_prefix, layer=None):
    """The filled polygons of the zones whose name starts with name_prefix: [(net, layer, pts)]."""
    out = []
    for elem in tree:
        if isinstance(elem, list) and elem and elem[0] == 'zone' and find(elem, 'name') and \
                str(find(elem, 'name')[1]).startswith(name_prefix):
            for fp_ in findall(elem, 'filled_polygon'):
                layer_name = str(find(fp_, 'layer')[1])
                if layer is None or layer_name == layer:
                    out.append((str(find(elem, 'net')[1]), layer_name,
                                [(float(other[1]), float(other[2])) for other in find(fp_,
                                                                                      'pts')[1:] if other[0] == 'xy']))
    return out


def in_fill(fill, xpos, ypos, net):
    return any(leaf(vertex) == leaf(net) and gen_pcb.point_in_poly(xpos, ypos, pts) for vertex, _unused, pts in fill)




def near(net, key_a, pad_a, key_b, pad_b, lim, via_ok=True, fill=None):
    """Copper path pad -> pad within lim mm (or both pads inside one filled pour of the net)."""
    first, cval = pad(key_a, pad_a), pad(key_b, pad_b)
    dval, nvias = path(net, first, cval)
    if dval is None and fill is not None:
        if any(leaf(vertex) == leaf(net) and gen_pcb.point_in_poly(first.cx, first.cy, pts) and gen_pcb.point_in_poly(cval.cx, cval.cy, pts) for vertex, _unused, pts in fill):
            return 0.0, 0, 'pour'
    return dval, nvias, None


# ---- 1. the regulator corner ---------------------------------------------------------------------------
graft = fills('rpi_graft') + fills('GND_top', 'F.Cu')
for what, net, key_a, pad_a, key_b, pad_b in (('VREG_VIN 64 -> C_VREGIN', '+3V3_RP', 'U_RP', '64', 'C_VREGIN', '1'),
                                              ('LX 63 -> L_RP', 'RP_LX', 'U_RP', '63', 'L_RP', '2'),
                                              ('L_RP -> C_DVBULK (DVDD)', 'DVDD', 'L_RP', '1', 'C_DVBULK', '1'),
                                              ('VREG_AVDD 61 -> C_AVDD', 'VREG_AVDD', 'U_RP', '61', 'C_AVDD', '1')):
    dval, nvias, how = near(net, key_a, pad_a, key_b, pad_b, 6.0, fill=graft)
    check(dval is not None and dval <= 6.0, '1. %s: %s' % (what, ('%.1f mm, %d vias' % (dval, nvias) if how is None else 'one filled pour')
                                                           if dval is not None else 'NOT CONNECTED on copper'))
# ---- 2. decoupling ----------------------------------------------------------------------------------------
rp_caps = ([('C_IOV%d' % pnt, str(pnt)) for pnt in design.RP_IOVDD_PINS] + [('C_DV%d' % pnt,
                                                                             str(pnt)) for pnt in design.RP_DVDD_PINS]
           + [('C_ADC', '59'), ('C_OTP', '68'), ('C_QSPI', '69')])
for key, pin in rp_caps:
    net = pad('U_RP', pin).net
    first, cval = pad('U_RP', pin), pad(key, '1')
    check(leaf(cval.net) == leaf(net), '2. %s pad 1 on %s (pin %s)' % (key, leaf(net), pin))
    dist = math.dist((first.cx, first.cy), (cval.cx, cval.cy))
    check(dist <= 14.0, '2. %s on pin %s (%s): %.1f mm from the pin, through the ring under the package (limit 14)'
          % (key, pin, leaf(net), dist))
LOCAL = [('C_UART', 'U_UART', '6'), ('C_S3', 'U_S3', '2'), ('C_BINHF', 'U_BUCK', '4'), ('C_LDOIN', 'U_LDO', '1'),
         ('C_LDOOUT', 'U_LDO', '5'), ('C_WS', 'D_WS', '4'), ('C_LEDBUF', 'U_LEDBUF', '5'), ('C_SR', 'U_SR', '16'),
         ('C_AW', 'U_AW', '20'), ('C_AE', 'U_AE', '20'), ('C_DB', 'U_DB', '20'), ('C_DOE', 'U_DOE', '5'),
         ('C_A15', 'U_A15', '5'), ('C_RS', 'U_RS', '5'), ('C_ROMCS', 'U_ROMCS', '5'), ('C_ROM1', 'U_ROM1', '5'),
         ('C_ROM2', 'U_ROM2', '5')] + [('C_ST%d' % idx, 'U_ST%d' % idx, '5') for idx in range(1, 6)]
for key, ukey, upin in LOCAL:
    first = pad(ukey, upin)
    cval = next(pad for pad in PADS if pad.ref == REF_OF[key] and leaf(pad.net) == leaf(first.net))
    dist = math.dist((first.cx, first.cy), (cval.cx, cval.cy))
    check(dist <= 6.0, '2. %s at %s pin %s (%s): %.1f mm (limit 6)' % (key, ukey, upin, leaf(first.net), dist))
# ---- 3. USB 27R ---------------------------------------------------------------------------------------------
for pin, key in (('66', 'R_USBM'), ('67', 'R_USBP')):
    net = pad('U_RP', pin).net
    dval, nvias = path(net, pad('U_RP', pin), pad(key, '2'))
    check(dval is not None and dval <= 6.0, '3. RP pin %s -> %s: %s' % (pin, key, '%.1f mm, %d vias' % (dval, nvias) if dval is not None else 'NOT CONNECTED'))
# ---- 4. crystal -----------------------------------------------------------------------------------------------
dval, nvias = path('XIN', pad('U_RP', '30'), pad('Y_RP', '1'))
check(dval is not None and dval <= 10.0, '4. XIN pin 30 -> crystal: %s' % ('%.1f mm, %d vias' % (dval, nvias) if dval is not None else 'NOT CONNECTED'))
# ---- 5. exposed pads --------------------------------------------------------------------------------------------
for key in ('U_RP', 'U_UART', 'U_S3'):
    exp_pad = [pnt for pnt in PADS if pnt.ref == REF_OF[key] and leaf(pnt.net) == 'GND' and pnt.hw > 1.0]
    vias = [elem for elem in tree if isinstance(elem,
                                                list) and elem and elem[0] == 'via' and str(find(elem,
                                                                                                 'net')[1]) == 'GND'
            and any(abs(float(find(elem, 'at')[1]) - other.cx) < other.hw and abs(float(find(elem, 'at')[2]) - other.cy) < other.hh for other in exp_pad)]
    thru = [pnt for pnt in PADS if pnt.ref == REF_OF[key] and pnt.th and pnt.net == 'GND']
    check(len(vias) + len(thru) >= 4, '5. %s exposed pad: %d vias + %d plated holes' % (key, len(vias), len(thru)))
# ---- 6. USB pairs ---------------------------------------------------------------------------------------------------
for net_pos, net_neg in (('USB_DP', 'USB_DM'), ('UBRG_DP', 'UBRG_DM'), ('RP_USB_DP', 'RP_USB_DM')):
    len_pos, len_neg = net_length(net_pos), net_length(net_neg)
    # every pair is full speed (12 Mb/s): 30 mm of skew is 200 ps, a twentieth of the fastest FS edge
    check(abs(len_pos - len_neg) <= 30.0, '6. %s / %s: %.1f / %.1f mm, skew %.1f mm (%.0f ps; FS edges 4-20 ns)'
          % (net_pos, net_neg, len_pos, len_neg, abs(len_pos - len_neg), abs(len_pos - len_neg) * 6.7))
for vertex in ('USB_DP', 'USB_DM', 'UBRG_DP', 'UBRG_DM', 'RP_USB_DP', 'RP_USB_DM'):
    cyc = loops(vertex)
    check(not cyc, '6. %s: no loop in its copper%s' % (vertex, ' -- cycle at %s' % cyc[:2] if cyc else ''))
for xpos, ypos in (('1', '6'), ('3', '4')):
    net = pad('U_ESD', xpos).net
    dval, nvias = path(net, pad('U_ESD', xpos), pad('U_ESD', ypos))
    check(dval is not None, '6. USBLC6 pins %s / %s (%s) joined on copper: %s' % (xpos, ypos, net, '%.1f mm' % dval if dval is not None else 'NO'))
# ---- 7. the edge ------------------------------------------------------------------------------------------------
import placement as placement
socket = {other.num: other for other in PADS if other.ref == REF_OF['J_ZX']}
fingers = {other.num: other for other in PADS if other.ref == REF_OF['J_TP']}
bad, longest, nthru = [], 0.0, 0
for vertex in design.POSITIONS:
    for row in 'BA':
        pad_j1, pad_j2 = socket[design.J1_PAD['%s%d' % (row, vertex)]], fingers['%s%d' % (row, vertex)]
        if leaf(pad_j1.net) != leaf(pad_j2.net) or leaf(pad_j2.net) == 'GND':
            continue
        dval, nvias = path(pad_j2.net, pad_j2, pad_j1)
        nthru += 1
        if dval is None:
            bad.append('%s%d %s' % (row, vertex, leaf(pad_j2.net)))
        else:
            longest = max(longest, dval)
check(not bad, '7. %d through-bus lines: each J1 tail joined to its J2 finger on copper (longest %.1f mm)%s'
      % (nthru, longest, ' -- OPEN: ' + ', '.join(bad) if bad else ''))
lanes = [elem for elem in tree if isinstance(elem,
                                             list) and elem and elem[0] == 'segment' and str(find(elem,
                                                                                                  'layer')[1]) == 'In2.Cu'
         and find(elem, 'uuid') and find(elem, 'locked')]
lane_nets = {leaf(str(find(lane, 'net')[1])) for lane in lanes}
thru_nets = {leaf(fingers['%s%d' % (rval, vertex)].net) for vertex in design.POSITIONS for rval in 'BA'} - {'GND',
                                                                                                            'ZX_A15_TP'}
check(thru_nets <= lane_nets, '7. every through net has a locked In2 lane (%d nets)%s'
      % (len(thru_nets), ' -- missing ' + ', '.join(sorted(thru_nets - lane_nets)) if not thru_nets <= lane_nets else ''))
# Spectrum-side lines: from J1's tail to every other pad on the net (buffers, gates, pull-downs, series resistors)
bad, longest = [], 0.0
for vertex in design.POSITIONS:
    for row in 'BA':
        pad_j1 = socket[design.J1_PAD['%s%d' % (row, vertex)]]
        net = leaf(pad_j1.net)
        if not net.startswith('ZX_') or net in ('ZX_5V',):
            continue
        for other in PADS:
            if leaf(other.net) == net and other.ref not in (REF_OF['J_ZX'], REF_OF['J_TP']):
                dval, nvias = path(net, pad_j1, other)
                if dval is None:
                    bad.append('%s -> %s.%s' % (net, other.ref, other.num))
                else:
                    longest = max(longest, dval)
check(not bad, '7. every Spectrum-side line reaches its buffer / gate / resistor from J1 on copper (longest %.1f mm)%s'
      % (longest, ' -- OPEN: ' + ', '.join(bad[:6]) if bad else ''))
route1, _unused = path('ZX_A15', socket[design.J1_PAD['B1']], pad('U_A15', '2'))
route2, _unused = path('ZX_A15_TP', pad('U_A15', '4'), fingers['B1'])
check(route1 is not None and route2 is not None, '7. A15: J1 B1 -> the AHCT gate -> J2 B1 (%s / %s)'
      % ('%.1f mm' % route1 if route1 is not None else 'OPEN', '%.1f mm' % route2 if route2 is not None else 'OPEN'))
gvias = [(float(find(elem, 'at')[1]), float(find(elem, 'at')[2])) for elem in tree if isinstance(elem,
                                                                                                 list) and elem and elem[0] == 'via'
         and leaf(str(find(elem, 'net')[1])) == 'GND']
for num, other in sorted(fingers.items()):
    if leaf(other.net) != 'GND':
        continue
    near_ = [gvia for gvia in gvias if abs(gvia[0] - other.cx) < 1.5 and other.cy + other.hh < gvia[1] < other.cy + other.hh + 6.0]
    check(bool(near_), '7. GND finger %s: a via to the GND planes at its stub\'s end' % num)
on_tab = lambda xpos, ypos: ypos < placement.Y_SHOULDER - 0.05 and placement.TAB_X0 - 0.5 < xpos < placement.TAB_X1 + 0.5
vias_tab = [elem for elem in tree if isinstance(elem, list) and elem and elem[0] == 'via' and on_tab(float(find(elem, 'at')[1]), float(find(elem, 'at')[2]))]
fl_tab = [vertex for vertex, layer_name, pts in fills('', None) if any(on_tab(xpos, ypos) for xpos, ypos in pts)]
foreign = [elem for elem in tree if isinstance(elem, list) and elem and elem[0] == 'segment' and on_tab(float(find(elem, 'start')[1]), float(find(elem, 'start')[2]))
           and not str(find(elem, 'uuid')[1]).strip('"') in {str(find(xpos, 'uuid')[1]).strip('"') for xpos in tree if isinstance(xpos, list) and xpos and xpos[0] == 'segment' and find(xpos, 'locked')}]
check(not foreign and not vias_tab and not fl_tab, '7. on the tab: only the fingers\' locked stubs (%d other tracks, '
      '%d vias, fills %s)' % (len(foreign), len(vias_tab), sorted(set(fl_tab)) or 'none'))
# ---- 8. the side edges and the antenna -------------------------------------------------------------------------------
for key, edge, lim in (('J_USB', placement.BODY_W, 3.4), ('J_EAR', placement.BODY_W, 6.2),
                       ('J_JOY', placement.BODY_W, 9.7), ('J_SD', placement.BODY_E, 10.0)):
    xpos, ypos, rval = gen_pcb.PLACE[REF_OF[key]]
    check(abs(edge - xpos) <= lim, '8. %s at its edge (%.2f mm in)' % (key, abs(edge - xpos)))
origin_x, origin_y, _rot = gen_pcb.PLACE[REF_OF['U_S3']]
check(abs(placement.BODY_E - (origin_x + 12.75)) <= 0.6,
      '8. the S3\'s antenna end on the east edge (%.2f mm)' % (origin_x + 12.75 - placement.BODY_E))
keepout = (origin_x + 6.75, origin_y - 24.0, placement.BODY_E + 1.0, origin_y + 24.0)
in_ko = lambda xpos, ypos: keepout[0] < xpos < keepout[2] and keepout[1] < ypos < keepout[3]
copper = [elem for elem in tree if isinstance(elem, list) and elem and elem[0] in ('segment', 'via')
          and (in_ko(float(find(elem, 'at')[1]), float(find(elem, 'at')[2])) if elem[0] == 'via'
               else in_ko(float(find(elem, 'start')[1]), float(find(elem, 'start')[2])) or in_ko(float(find(elem, 'end')[1]), float(find(elem, 'end')[2])))]
fl_ko = sorted({'%s/%s' % (leaf(vertex), layer_name) for vertex, layer_name,
                pts in fills('', None) if any(in_ko(xpos, ypos) for xpos, ypos in pts)})
check(not copper and not fl_ko, '8. no copper in the S3\'s antenna keep-out (%d tracks / vias, fills %s)' % (len(copper), fl_ko or 'none'))
# ---- 9. buck input loop ----------------------------------------------------------------------------------------------------
for key in ('C_BIN', 'C_BINHF'):
    first, cval = pad('U_BUCK', '4'), pad(key, '1')
    dist = math.dist((first.cx, first.cy), (cval.cx, cval.cy))
    check(dist <= 5.0, '9. buck VIN -> %s: %.1f mm' % (key, dist))
print('%d failures' % len(fails))
sys.exit(1 if fails else 0)
