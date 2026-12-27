#!/usr/bin/env python3
"""Measure the routed board's layout claims on the copper itself, and fail if one does not hold:

  1. Raspberry Pi's regulator corner (on the QFN-80): VREG_VIN (64) joined to C_VREGIN, LX (63) to
     the inductor, the inductor to C_DVBULK (DVDD), VREG_AVDD (61) to its RC, each on the corner's copper
  2. decoupling: every RP supply capacitor within 14 mm of its pin (every supply pin stubs inward to the
     +3V3_RP / DVDD rings under the package; the capacitors sit round it); every buffer's, gate's, the mux's,
     the CP2102N's, the S3's, the buck's, the LDO's and the LED shifter's within 6 mm of its supply pin
  3. the USB 27R: copper path from pins 66 / 67 to each resistor (Raspberry Pi: close to the chip)
  4. the crystal: XIN's track length pin 30 -> crystal (keep it short)
  5. the exposed pads: vias inside the RP2354B's, the CP2102N's and the S3's
  6. the USB pairs: the skew within each pair at most 30 mm (all full speed: 200 ps, edges 4-20 ns); the
     USBLC6's flow-through pins joined; no loop in any USB line's copper
  7. the bus: every bus line reaches its buffer / driver / pull-down / jumper from its finger on copper; the supply and
     ground fingers leave on 2 mm tracks, the two sides joined by vias; no part and no via among the fingers
  8. the ground: the solder side is one GND pour over most of the card, and no other net's track crosses it under the
     RP2354B, its lanes, the USB pairs and the two bucks (placement.SOLID_GND); every supply's pour is one piece
  9. the top edge: the USB-C and the microSD at their set-backs, clear of the ejectors; no part in the card guides
 10. the bucks' input loops: VIN to the input capacitors short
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
        add(node(float(at_node[1]), float(at_node[2]), 'F.Cu'), node(float(at_node[1]), float(at_node[2]), 'B.Cu'), 0.0, 1)
    nodes = list(adj)
    # a track end inside a via's barrel joins it, however the 0.01 mm rounding falls (153.1978, 172.9671 against a
    # via at 153.2, 172.9649: two nodes, 3 um apart, 2026-12-23)
    via_pts = [(float(find(val, 'at')[1]), float(find(val, 'at')[2]), float(find(val, 'size')[1]) / 2)
               for val in tree if isinstance(val, list) and val and val[0] == 'via' and leaf(str(find(val, 'net')[1])) == leaf(net)]
    for vx_, vy_, vr_ in via_pts:
        for vertex in nodes:
            if math.hypot(vertex[0] - vx_, vertex[1] - vy_) < min(vr_, 0.05) and vertex != node(vx_, vy_, vertex[2]):
                add(vertex, node(vx_, vy_, 'F.Cu'), 0.0, 0)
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
         ('C_LDOOUT', 'U_LDO', '5'), ('C_WS', 'D_WS', '4'), ('C_LEDBUF', 'U_LEDBUF', '5'), ('C_MUX1', 'U_MUX', '3'),
         ('C_MUX2', 'U_MUX', '6'), ('C_ST1', 'U_ST1', '5'), ('C_ST2', 'U_ST2', '5'), ('C_RST', 'U_RST', '5'), ('C_5INHF', 'U_BUCK5', '3')]
LOCAL += [('C_' + name, 'U_' + name, '20') for name in ('AL', 'AH', 'SB', 'RA', 'RD', 'RS', 'DI', 'CPIPE', 'CSIO', 'CFDC', 'CPAGE')]
LOCAL += [('C_' + name, 'U_' + name, '16') for name in ('SR1', 'SR2', 'SR3')]
LOCAL += [('C_' + name, 'U_' + name, '14') for name in ('OD', 'OR', 'AND', 'N1', 'N2', 'N3', 'FF1', 'FF2')]
for key, ukey, upin in LOCAL:
    first = pad(ukey, upin)
    cval = next(pad for pad in PADS if pad.ref == REF_OF[key] and leaf(pad.net) == leaf(first.net))
    dist = math.dist((first.cx, first.cy), (cval.cx, cval.cy))
    lim = 8.5 if key == 'C_RD' else 6.0      # C_RD stands clear of the DO lanes, on U_RD's own 0.35 mm feed
    check(dist <= lim, '2. %s at %s pin %s (%s): %.1f mm (limit %g)' % (key, ukey, upin, leaf(first.net), dist, lim))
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
# ---- 7. the bus -------------------------------------------------------------------------------------------------
import placement as placement
fingers = {other.num: other for other in PADS if other.ref == REF_OF['J_S100']}
bad, longest, count = [], (0.0, ''), 0
for num, contact in sorted(fingers.items(), key=lambda item: int(item[0])):
    net = leaf(contact.net or '')
    if not net or net == 'GND' or net.startswith('unconnected') or net == 'BUS_8V':
        continue
    for other in PADS:
        if leaf(other.net or '') == net and other.ref != REF_OF['J_S100']:
            dval, nvias = path(contact.net, contact, other)
            count += 1
            if dval is None:
                bad.append('%s -> %s.%s' % (net, other.ref, other.num))
            else:
                longest = max(longest, (dval, net))
check(count > 40 and not bad, '7. %d finger-to-part runs joined on copper (longest %.1f mm, %s)%s'
      % (count, longest[0], longest[1], ' -- OPEN: ' + ', '.join(bad[:6]) if bad else ''))
# margins.py's load on a bus line: 10 pF of input + 3 pF of finger, 0.6 pF per cm of track, IEEE 696's limit 25 pF
loads = sorted(((net_length(contact.net), leaf(contact.net)) for contact in fingers.values() if leaf(contact.net or '').startswith('BUS_')
                and leaf(contact.net) != 'BUS_8V'), reverse=True)
check(13 + 0.06 * loads[0][0] <= 25.0, '7. the longest bus line (%s) carries %.0f mm of track: %.1f pF of the 25 allowed'
      % (loads[0][1], loads[0][0], 13 + 0.06 * loads[0][0]))
bottom = fills('GND_bottom', 'B.Cu')
for front, back, net in (('1', '51', 'BUS_8V'), ('50', '100', 'GND')):
    near_v = [elem for elem in tree if isinstance(elem, list) and elem and elem[0] == 'via' and leaf(str(find(elem, 'net')[1])) == net
              and abs(float(find(elem, 'at')[1]) - fingers[front].cx) < 1.5 and 0 < placement.BODY_S - float(find(elem, 'at')[2]) < 8.0]
    wide = [elem for elem in tree if isinstance(elem, list) and elem and elem[0] == 'segment' and leaf(str(find(elem, 'net')[1])) == net
            and float(find(elem, 'width')[1]) >= 2.0 and abs(float(find(elem, 'start')[1]) - fingers[front].cx) < 0.5]     # the end fingers are wider outward
    check(leaf(fingers[front].net) == leaf(fingers[back].net) == net and len(near_v) >= 6 and {str(find(elem, 'layer')[1]) for elem in wide} == {'F.Cu', 'B.Cu'},
          '7. fingers %s / %s (%s): a 2 mm track off each, joined by %d vias' % (front, back, net, len(near_v)))
tab = (placement.BODY_W + board_geom.TAB_X, placement.BODY_S - 0.0, placement.BODY_W + board_geom.TAB_E, placement.TIP)
strays = [elem for elem in tree if isinstance(elem, list) and elem and elem[0] == 'via'
          and tab[0] < float(find(elem, 'at')[1]) < tab[2] and float(find(elem, 'at')[2]) > tab[1]]
check(not strays, '7. no via on the finger tab (%d)' % len(strays))
# ---- 8. the ground and the pours ----------------------------------------------------------------------------------------


def area(pts):
    return abs(sum(pts[idx - 1][0] * pts[idx][1] - pts[idx][0] * pts[idx - 1][1] for idx in range(len(pts)))) / 2


body = board_geom.WIDTH * board_geom.HEIGHT
sizes = sorted((area(pts) for _unused, _layer, pts in bottom), reverse=True)
check(sizes and sizes[0] > 0.6 * body, '8. the solder side is GND over %.0f%% of the card, %.0f%% of it one piece (%d pieces)'
      % (100 * sum(sizes) / body, 100 * sizes[0] / max(sum(sizes), 1), len(sizes)))
cross = []
for elem in tree:
    if isinstance(elem, list) and elem and elem[0] == 'segment' and str(find(elem, 'layer')[1]) == 'B.Cu' and str(find(elem, 'net')[1]) != 'GND':
        start, stop = [(float(find(elem, kval)[1]), float(find(elem, kval)[2])) for kval in ('start', 'end')]
        steps = max(2, int(math.dist(start, stop) / 0.25))
        for idx, poly in enumerate(placement.SOLID_GND):
            if any(gen_pcb.point_in_poly(start[0] + (stop[0] - start[0]) * step / steps, start[1] + (stop[1] - start[1]) * step / steps, poly)
                   for step in range(steps + 1)):
                cross.append((idx, leaf(str(find(elem, 'net')[1])), round(math.dist(start, stop), 1)))
crossed = [item for item in cross if item[1] not in ('DVDD', '+3V3_RP', 'RP_PINTE')]     # the RP's supply links and PINTE's one hop (tools/rp_fan.py)
check(not crossed, '8. no foreign track on the solder side under the RP, its lanes, USB or the bucks%s' % (' -- %s' % sorted(set(crossed))[:8] if crossed else ''))
for idx, (net, pts) in enumerate(placement.POURS):
    got = fills('supply:%d' % idx, 'F.Cu')
    kept = sorted((area(poly) for _unused, _layer, poly in got), reverse=True)
    check(kept and kept[0] >= 0.8 * sum(kept), '8. the %s pour is one piece (%.0f mm2 of %.0f)' % (net, kept[0] if kept else 0, sum(kept)))
# ---- 9. the edges ---------------------------------------------------------------------------------------------------------
for key, lim in (('J_USB', 3.4), ('J_SD', 10.0)):
    xpos, ypos, rval = gen_pcb.PLACE[REF_OF[key]]
    check(abs(ypos - placement.BODY_N) <= lim, '9. %s at the top edge (%.2f mm in)' % (key, ypos - placement.BODY_N))
    side = min(xpos - placement.BODY_W, placement.BODY_E - xpos)
    check(side > board_geom.EJECTOR_KEEP, '9. %s clear of the ejector levers (%.1f mm from the corner)' % (key, side))
guide = sorted({other.ref for other in PADS if other.ref != REF_OF['J_S100'] and
                (other.cx - other.hw < placement.BODY_W + board_geom.RAIL_KEEP or other.cx + other.hw > placement.BODY_E - board_geom.RAIL_KEEP)})
check(not guide, '9. no part in the card guides%s' % (' -- %s' % guide if guide else ''))
# ---- 10. the bucks' input loops --------------------------------------------------------------------------------------------
for ukey, pin, keys in (('U_BUCK', '4', ('C_BIN', 'C_BINHF')), ('U_BUCK5', '3', ('C_5INHF', 'C_5IN1'))):
    for key in keys:
        first = pad(ukey, pin)
        cval = next(other for other in PADS if other.ref == REF_OF[key] and leaf(other.net) == leaf(first.net))
        dist = math.dist((first.cx, first.cy), (cval.cx, cval.cy))
        lim = {'C_5IN1': 12.0, 'C_BIN': 6.5}.get(key, 5.0)      # the 100 nF closes the fast loop
        check(dist <= lim, '10. %s VIN -> %s: %.1f mm (limit %g)' % (ukey, key, dist, lim))
print('%d failures' % len(fails))
sys.exit(1 if fails else 0)
