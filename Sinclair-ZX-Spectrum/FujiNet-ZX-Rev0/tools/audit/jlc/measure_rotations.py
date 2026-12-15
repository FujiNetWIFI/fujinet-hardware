#!/usr/bin/env python3
"""Measure JLCPCB CPL rotation corrections and origin offsets for FujiNet-ZX Rev0.

JLCPCB places every part by the EasyEDA footprint behind its LCSC code, not by
our KiCad footprint.  For each (footprint, LCSC) pair in tools/design.py this
script compares our .kicad_mod pad by pad with that EasyEDA footprint and
writes jlc_rotations.json (same schema as the Fujiversal-Atari2600 Rev1 table):

  rotation_correction_deg  add to the KiCad rotation in the CPL (EasyEDA
                           footprint rotated CCW by this lands on ours)
  origin_offset_mm         where the EasyEDA placement origin sits in OUR
                           footprint frame (KiCad, +y down), in mm

Method (per pair):
  * EasyEDA: https://easyeda.com/api/products/<LCSC>/components (the endpoint
    easyeda2kicad uses), cached in easyeda_cache/<LCSC>.json so reruns are
    offline.  Units are 10 mil (0.254 mm), +y down like KiCad, origin =
    dataStr.head.x/y (the footprint origin EasyEDA / JLC place by).
  * Pads are matched by number: identity, EasyEDA merged numbers ('A1B12' ->
    our A1 and B12), diode/LED polarity by symbol pin NAME (K/C vs A, so an
    EasyEDA LED whose pad 2 is the cathode is matched cathode-to-cathode),
    then leftovers (shell tabs, switch contacts) by geometry.  If the numbers
    do not fit at all (e.g. a 4-pad switch numbered 1,1,2,2 vs 1,2,3,4) the
    pads are matched by geometry only and the entry says so.  Pads sharing a
    number (EP + thermal vias, shell tabs) are compared together (copper
    bbox center).  Unnumbered pads (paste windows) are ignored.
  * Rotation: the one of 0/90/180/270 that minimizes the RMS pad-group error
    after centering.  The number-agnostic pattern RMS is also computed to
    detect symmetric patterns (where only the numbering decides).
  * Offset: copper-bbox center difference (robust to SOT-23-style 2+1 pad
    layouts, where a least-squares fit is biased); if both footprints have
    NPTH pegs, the mechanical features (pegs + plated THT pads) are aligned
    instead, because the pegs physically locate the part.  Components below
    0.02 mm are reported as 0.
  * Sanity: pin-1 angle about the pad-pattern center in both footprints
    (their difference must agree with the correction), EasyEDA's layer-101
    pin-1 marker, polarity by symbol pin names, the package-name pin-1
    suffix (-TL/-BL/-BR/...).

Footprint data: EasyEDA / JLCEDA official library (https://easyeda.com,
https://lceda.cn), fetched through the public component API.

Usage:
  python3 tools/audit/jlc/measure_rotations.py            # cache-first
  python3 tools/audit/jlc/measure_rotations.py --refresh  # re-fetch everything
  python3 tools/audit/jlc/measure_rotations.py --offline  # never touch the network
"""
import argparse, json, math, os, re, sys, time
import urllib.request, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(os.path.dirname(HERE))
PRJ = os.path.dirname(TOOLS)
CACHE = os.path.join(HERE, 'easyeda_cache')
OUT = os.path.join(HERE, 'jlc_rotations.json')
sys.path.insert(0, TOOLS)
sys.dont_write_bytecode = True
import design as design  # noqa: E402

PRETTY = os.path.join(PRJ, design.LIB + '.pretty')
SYMCACHE = os.path.join(TOOLS, 'symcache.sexpr')
PROJECT_SYMLIB = os.path.join(PRJ, design.LIB + '.kicad_sym')

API = 'https://easyeda.com/api/products/%s/components?version=6.4.19.5'
# easyeda.com sits behind CloudFront, which answers 403 to non-browser
# User-Agents (including easyeda2kicad's) and also when rate limited.
USER_AGENT = ('Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) '
              'Chrome/120.0 Safari/537.36')
MIL10 = 0.254           # EasyEDA unit -> mm
DEADBAND = 0.02         # offsets below this (mm) are reported as 0
ROTS = (0, 90, 180, 270)

# LCSC codes with no EasyEDA component: measure against EasyEDA footprints of the same package on other LCSC
# codes and say so (confidence 'low').  None on this board.
PROXIES = {}

CATHODE = {'K', 'C', 'CATHODE', '-', 'KA'}
ANODE = {'A', 'ANODE', '+', 'AK'}


# ---------------------------------------------------------------- utilities
def r3(val):
    return round(val + 0.0, 3) + 0.0


def wrap180(first):
    first = (first + 180.0) % 360.0 - 180.0
    return 180.0 if first == -180.0 else first


def rot_pt(pnt, rval):
    """Rotate (x, y) [y down] CCW-on-screen by r degrees (r multiple of 90 or any)."""
    tval = math.radians(rval)
    cval, sval = round(math.cos(tval), 12), round(math.sin(tval), 12)
    xpos, ypos = pnt
    return (xpos * cval + ypos * sval, -xpos * sval + ypos * cval)


def rect_corners(xpos, ypos, width, height, first):
    """Corners of a w x h rectangle centered on (x, y), rotated by a deg (sign irrelevant for bbox)."""
    tval = math.radians(first)
    cval, sval = math.cos(tval), math.sin(tval)
    out = []
    for delta_x, delta_y in ((-width / 2, -height / 2), (width / 2, -height / 2), (width / 2, height / 2),
                             (-width / 2, height / 2)):
        out.append((xpos + delta_x * cval + delta_y * sval, ypos - delta_x * sval + delta_y * cval))
    return out


def bbox(pts):
    xvals, yvals = [pnt[0] for pnt in pts], [pnt[1] for pnt in pts]
    return min(xvals), min(yvals), max(xvals), max(yvals)


def bbox_center(pts):
    x_start, y_start, x_end, y_end = bbox(pts)
    return ((x_start + x_end) / 2, (y_start + y_end) / 2)


def centroid(pts):
    return (sum(pnt[0] for pnt in pts) / len(pts), sum(pnt[1] for pnt in pts) / len(pts))


def dist(first, second):
    return math.hypot(first[0] - second[0], first[1] - second[1])


def sub(first, second):
    return (first[0] - second[0], first[1] - second[1])


def add(first, second):
    return (first[0] + second[0], first[1] + second[1])


# ---------------------------------------------------------------- s-expressions
def sexpr(text):
    toks = re.findall(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()"]+', text)
    stack, cur = [], []
    for tok in toks:
        if tok == '(':
            stack.append(cur)
            cur = []
        elif tok == ')':
            done = cur
            cur = stack.pop()
            cur.append(done)
        else:
            cur.append(tok[1:-1].replace('\\"', '"') if tok.startswith('"') else tok)
    return cur[0]


def find(node, key):
    for cval in node:
        if isinstance(cval, list) and cval and cval[0] == key:
            return cval
    return None


def find_all(node, key):
    return [cval for cval in node if isinstance(cval, list) and cval and cval[0] == key]


# ---------------------------------------------------------------- KiCad side
class Pad:
    def __init__(self, num, xpos, ypos, extents, kind, drill=0.0):
        self.num, self.pos, self.ext, self.kind, self.drill = num, (xpos, ypos), extents, kind, drill

    def moved(self, fobj):
        return Pad(self.num, *fobj(self.pos), [fobj(pnt) for pnt in self.ext], self.kind, self.drill)


def kicad_footprint(name):
    footprint = sexpr(open(os.path.join(PRETTY, name + '.kicad_mod')).read())
    pads, npth = [], []
    for pnt in find_all(footprint, 'pad'):
        num, kind, shape = pnt[1], pnt[2], pnt[3]
        at_node = [float(val) for val in find(pnt, 'at')[1:]]
        xpos, ypos, first = at_node[0], at_node[1], (at_node[2] if len(at_node) > 2 else 0.0)
        width, height = [float(val) for val in find(pnt, 'size')[1:3]]
        layers = find(pnt, 'layers')[1:] if find(pnt, 'layers') else []
        drill = find(pnt, 'drill')
        dval = 0.0
        if drill:
            nums = [float(val) for val in drill[1:] if not isinstance(val, list) and re.match(r'^-?[\d.]+$', val)]
            dval = min(nums) if nums else 0.0
        if kind == 'np_thru_hole':
            npth.append(((xpos, ypos), dval or width))
            continue
        if not num:
            continue                      # paste windows, unnumbered copper
        if not any(layer.endswith('.Cu') or layer == '*.Cu' for layer in layers):
            continue
        ext = rect_corners(xpos, ypos, width, height, first)
        prim = find(pnt, 'primitives')
        if shape == 'custom' and prim:
            for gitem in prim[1:]:
                if not isinstance(gitem, list):
                    continue
                pts = []
                if gitem[0] == 'gr_poly' and find(gitem, 'pts'):
                    pts = [(float(other[1]), float(other[2])) for other in find(gitem, 'pts')[1:] if other[0] == 'xy']
                elif gitem[0] in ('gr_rect', 'gr_line'):
                    pts = [tuple(float(val) for val in find(gitem, 'start')[1:3]),
                           tuple(float(val) for val in find(gitem, 'end')[1:3])]
                elif gitem[0] == 'gr_circle':
                    cval = [float(val) for val in find(gitem, 'center')[1:3]]
                    elem = [float(val) for val in find(gitem, 'end')[1:3]]
                    radius = math.hypot(elem[0] - cval[0], elem[1] - cval[1])
                    pts = [(cval[0] - radius, cval[1] - radius), (cval[0] + radius, cval[1] + radius)]
                # primitives are relative to the pad, in the pad's rotated frame
                for other in pts:
                    rot_x, rot_y = rot_pt(other, first)
                    ext.append((xpos + rot_x, ypos + rot_y))
        pads.append(Pad(num, xpos, ypos, ext, 'tht' if kind == 'thru_hole' else 'smd', dval))
    return pads, npth


def kicad_pin_names(lib_id):
    """pin number -> name from the harvested stock symbols (or the project library)."""
    out = {}
    lib, _unused, name = lib_id.partition(':')
    for path in (SYMCACHE, PROJECT_SYMLIB):
        if not os.path.exists(path):
            continue
        text = open(path).read()
        key = '(symbol "%s"' % (lib_id if path == SYMCACHE else name)
        idx = text.find(key)
        if idx < 0:
            continue
        # cut this symbol's s-expression out by paren matching
        depth, jdx = 0, idx
        while True:
            chan = text[jdx]
            if chan == '"':
                jdx = text.index('"', jdx + 1)
            elif chan == '(':
                depth += 1
            elif chan == ')':
                depth -= 1
                if depth == 0:
                    break
            jdx += 1
        for found in re.finditer(r'\(name "([^"]*)".*?\(number "([^"]*)"', text[idx:jdx + 1], re.S):
            out[found.group(2)] = found.group(1)
        if out:
            return out
    return out


# ---------------------------------------------------------------- EasyEDA side
def fetch(lcsc, refresh=False, offline=False):
    fname = os.path.join(CACHE, lcsc + '.json')
    if os.path.exists(fname) and not refresh:
        return json.load(open(fname))
    if offline:
        return None
    os.makedirs(CACHE, exist_ok=True)
    req = urllib.request.Request(API % lcsc, headers={
        'User-Agent': USER_AGENT, 'Accept': 'application/json, text/javascript, */*; q=0.01'})
    last = None
    for attempt in range(6):
        try:
            data = json.load(urllib.request.urlopen(req, timeout=30))
            break
        except urllib.error.HTTPError as elem:      # 403 = CloudFront rate limit / UA block
            last = elem
            time.sleep(10 * (attempt + 1))
        except (urllib.error.URLError, TimeoutError, OSError) as elem:
            last = elem
            time.sleep(5)
    else:
        print('  fetch %s failed: %s' % (lcsc, last), file=sys.stderr)
        return None
    with open(fname, 'w') as handle:
        json.dump(data, handle, indent=1, ensure_ascii=False)
    time.sleep(2)                                # stay under the rate limit
    return data


class EasyEDA:
    def __init__(self, data):
        res = data['result']
        self.part = res.get('title', '')
        pkg = res['packageDetail']
        self.package = pkg.get('title', '')
        datasheet = pkg['dataStr']
        off_x, off_y = float(datasheet['head']['x']), float(datasheet['head']['y'])
        conv = lambda xpos, ypos: ((float(xpos) - off_x) * MIL10, (float(ypos) - off_y) * MIL10)
        self.pads, self.holes, self.markers = [], [], []
        for sval in datasheet['shape']:
            fobj = sval.split('~')
            if fobj[0] == 'PAD':
                shape, xpos, ypos, width, height, layer, num = fobj[1], fobj[2], fobj[3], float(fobj[4]), float(fobj[5]), fobj[6], fobj[8]
                hole_r = float(fobj[9] or 0) * MIL10
                rot = float(fobj[11] or 0)
                plated = (fobj[15] if len(fobj) > 15 else 'Y') != 'N'
                cval = conv(xpos, ypos)
                if shape == 'POLYGON' and fobj[10].strip():
                    val = [float(tval) for tval in fobj[10].split()]
                    ext = [conv(val[idx], val[idx + 1]) for idx in range(0, len(val) - 1, 2)]
                else:
                    ext = rect_corners(cval[0], cval[1], width * MIL10, height * MIL10, rot)
                if not plated:
                    self.holes.append((cval, 2 * hole_r))
                    continue
                kind = 'tht' if (layer == '11' and hole_r > 0) else 'smd'
                self.pads.append(Pad(num, cval[0], cval[1], ext, kind, 2 * hole_r))
            elif fobj[0] == 'HOLE':
                self.holes.append((conv(fobj[1], fobj[2]), 2 * float(fobj[3]) * MIL10))
            elif fobj[0] == 'CIRCLE' and fobj[5] == '101':          # component-marking layer: pin-1 dot
                self.markers.append(conv(fobj[1], fobj[2]))
        self.pins = {}
        shapes = list(res['dataStr'].get('shape', []))
        for subpart in res.get('subparts', []) or []:
            shapes += subpart.get('dataStr', {}).get('shape', [])
        for sval in shapes:
            if sval.startswith('P~'):
                segs = sval.split('^^')
                num = segs[0].split('~')[3]
                name = segs[3].split('~')[4] if len(segs) > 3 and len(segs[3].split('~')) > 4 else ''
                self.pins[num] = name


# ---------------------------------------------------------------- matching
def groups_of(pads, key=lambda pnt: pnt.num):
    gitem = {}
    for pad in pads:
        gitem.setdefault(key(pad), []).append(pad)
    return gitem


def group_rep(pads):
    return bbox_center([other for pad in pads for other in pad.ext])


def polarity(names):
    kval = [key for key, val in names.items() if val.strip().upper() in CATHODE]
    first = [key for key, val in names.items() if val.strip().upper() in ANODE]
    return (kval[0], first[0]) if len(kval) == 1 and len(first) == 1 else None


def number_map(e_pads, k_nums, e_pins, k_pins):
    """EasyEDA pad number -> list of our pad numbers; plus notes and the leftovers."""
    e_nums = sorted({pad.num for pad in e_pads})
    found, notes = {}, []
    pol_easy, pol_kicad = polarity(e_pins), polarity(k_pins)
    if len(e_nums) == 2 and len(k_nums) == 2 and pol_easy and pol_kicad and set(pol_easy) == set(e_nums) and set(pol_kicad) <= set(k_nums):
        found = {pol_easy[0]: [pol_kicad[0]], pol_easy[1]: [pol_kicad[1]]}
        notes.append('POLARITY by symbol pin names: EasyEDA cathode = pad %s (%s), ours = pad %s (%s)'
                     % (pol_easy[0], e_pins[pol_easy[0]], pol_kicad[0], k_pins[pol_kicad[0]]))
        if pol_easy[0] != pol_kicad[0]:
            notes.append('EasyEDA numbers the cathode %s, ours %s: matched cathode-to-cathode; a pad-number '
                         'match would give the opposite rotation and reverse the part' % (pol_easy[0], pol_kicad[0]))
        return found, notes, (pol_easy[0], pol_kicad[0])
    for num in e_nums:
        if num in k_nums:
            found[num] = [num]
            continue
        # merged numbers such as 'A1B12' = our A1 + B12
        for idx in range(1, len(num)):
            if num[:idx] in k_nums and num[idx:] in k_nums:
                found[num] = [num[:idx], num[idx:]]
                notes.append("EasyEDA merged pad '%s' = our %s + %s" % (num, num[:idx], num[idx:]))
                break
    return found, notes, None


SYNONYMS = [{'GND', 'VSS', 'EP', 'G', 'PGND'}, {'VDD', 'VCC', 'VIN', 'IN', '3V3'}, {'DOUT', 'DO'}, {'DIN', 'DI'},
            {'DP', 'D+', 'USBD+'}, {'DN', 'DM', 'D-', 'USBD-'}, {'SH', 'SHIELD', 'EH', 'SHELL', 'MP', 'GND'},
            {'K', 'C', 'CATHODE'}, {'A', 'ANODE'}, {'DQ', 'IO'}]


def _tokens(sval):
    sval = sval.upper().replace('~{', '').replace('}', '').replace('I/O', 'IO').replace('#', '').replace('~', '')
    return {tval for tval in re.split(r'[/()_,\s]+', sval) if tval}


def _syn(first, second):
    """same name up to a synonym, keeping any trailing index (DQ3 ~ IO3, VSS ~ GND)."""
    match_a, match_b = re.match(r'^(.*?)(\d*)$', first), re.match(r'^(.*?)(\d*)$', second)
    if match_a.group(2) and match_b.group(2) and match_a.group(2) != match_b.group(2):
        return False
    if match_a.group(1) == match_b.group(1) and len(match_a.group(1)) >= 2:      # CE ~ CE1
        return True
    return any(match_a.group(1) in syn and match_b.group(1) in syn for syn in SYNONYMS) or any(
        first in syn and second in syn for syn in SYNONYMS)


def names_agree(first, second):
    toks_a, toks_b = _tokens(first), _tokens(second)
    if toks_a & toks_b:
        return True
    for xpos in toks_a:
        for ypos in toks_b:
            if _syn(xpos, ypos) or (len(xpos) > 2 and len(ypos) > 2 and (xpos in ypos or ypos in xpos)):
                return True
            if len(xpos) == 1 and ypos[:1] == xpos and ypos[1:].isdigit() or len(ypos) == 1 and xpos[:1] == ypos and xpos[1:].isdigit():
                return True                                           # E vs E1 (dual transistors)
    return False


def index_shifted(first, second):
    """EasyEDA name a and our name b differ only in the index base: KiCad's 74xx symbols number
    the '541's channels A0-A7 / Y0-Y7 and its enables G1 / G2 where TI (and EasyEDA) use
    A1-A8 / Y1-Y8 and OE1# / OE2# -- the same pads, the same functions."""
    match_a, match_b = re.match(r'^([A-Z]+)(\d+)$', first.upper()), re.match(r'^([A-Z]+)(\d+)$', second.upper())
    if match_a and match_b and match_a.group(1) == match_b.group(1) and int(match_a.group(2)) == int(match_b.group(2)) + 1:
        return True
    return re.sub(r'[#~{}_/]', '', first.upper()) == {'G1': 'OE1', 'G2': 'OE2'}.get(second.upper())


def pin_name_check(nmap, e_pins, k_pins):
    """Compare symbol pin names pad by pad (EasyEDA symbol vs our KiCad symbol).  Returns
    (same, differences, how many of `same` agree only through index_shifted)."""
    meaningful = lambda num2, num: num2 and num2 != num and not re.match(r'^(PIN_?\d+|R\d+\.\d|~)$', num2.upper())
    same, diff, shifted = 0, [], 0
    for key, kns in nmap.items():
        for pad_no in kns:
            first, second = e_pins.get(key, ''), k_pins.get(pad_no, '')
            if not (meaningful(first, key) and meaningful(second, pad_no)):
                continue
            if names_agree(first, second):
                same += 1
            elif index_shifted(first, second):
                same += 1
                shifted += 1
            else:
                diff.append('pad %s ours "%s" vs EasyEDA "%s"' % (pad_no, second, first))
    return same, diff, shifted


def fit(e_groups, k_groups, pairs, rval):
    """RMS of matched group reps after rotation r, both patterns centered on their bbox center
    (the 2600 table's convention); + the least-squares (centroid) translation."""
    esd_pin = [rot_pt(group_rep(e_groups[first]), rval) for first, second in pairs]
    KEYS = [group_rep(k_groups[second]) for first, second in pairs]
    ctr_easy, ctr_kicad = bbox_center(esd_pin), bbox_center(KEYS)
    err = [dist(sub(elem, ctr_easy), sub(kval, ctr_kicad)) for elem, kval in zip(esd_pin, KEYS)]
    return math.sqrt(sum(val * val for val in err) / len(err)), sub(centroid(KEYS), centroid(esd_pin))


def nn_rms(e_pts, k_pts, rval):
    """Number-agnostic pattern error: rotate, align bbox centers, greedy nearest-neighbor."""
    esd_pin = [rot_pt(pnt, rval) for pnt in e_pts]
    tval = sub(bbox_center(k_pts), bbox_center(esd_pin))
    esd_pin = [add(pnt, tval) for pnt in esd_pin]
    cand = sorted((dist(elem, pnt), idx, jdx) for idx, elem in enumerate(esd_pin) for jdx, pnt in enumerate(k_pts))
    seen_i, seen_j, err = set(), set(), []
    for dval, idx, jdx in cand:
        if idx in seen_i or jdx in seen_j:
            continue
        seen_i.add(idx)
        seen_j.add(jdx)
        err.append(dval)
    err += [5.0] * (max(len(esd_pin), len(k_pts)) - len(err))   # unmatched points: penalty
    return math.sqrt(sum(val * val for val in err) / len(err))


def assign_by_geometry(e_pads, k_pads, rval, tval):
    """Map each EasyEDA pad to the number of the nearest of our pads after rotation r + t."""
    out = {}
    for pad in e_pads:
        other = add(rot_pt(pad.pos, rval), tval)
        best = min(k_pads, key=lambda kval: dist(kval.pos, other))
        out.setdefault(pad.num, set()).add(best.num)
    return {key: sorted(val) for key, val in out.items()}


def pin1_angle(point, center):
    return math.degrees(math.atan2(-(point[1] - center[1]), point[0] - center[0]))


def natural(num):
    return [int(tval) if tval.isdigit() else tval for tval in re.split(r'(\d+)', num)]


def where(angle):
    """Pin-1 angle (deg, y up, about the pad-pattern center) -> 'top-left' etc."""
    first = angle % 360
    for low, high, name in ((-10, 10, 'right'), (10, 80, 'top-right'), (80, 100, 'top'), (100, 170, 'top-left'),
                            (170, 190, 'left'), (190, 260, 'bottom-left'), (260, 280, 'bottom'),
                            (280, 350, 'bottom-right'), (350, 370, 'right')):
        if low <= first < high:
            return name
    return '%.0f deg' % angle


def measure(fpname, lcsc, easy, k_pads, npth, k_pins):
    """Compare one KiCad footprint with one EasyEDA footprint."""
    notes, flags = [], []
    k_groups = groups_of(k_pads)
    k_nums = set(k_groups)
    e_pads = easy.pads
    nmap, mnotes, polar = number_map(e_pads, k_nums, easy.pins, k_pins)
    notes += mnotes

    def build(nmap):
        """matched (E group key, our number) pairs with E groups keyed by our number."""
        easy_group = {}
        for pad in e_pads:
            for pad_no in nmap.get(pad.num, []):
                easy_group.setdefault(pad_no, []).append(pad)
        return easy_group, [(pad_no, pad_no) for pad_no in sorted(easy_group, key=natural) if pad_no in k_groups]

    e_groups, pairs = build(nmap)
    by_rot = {}
    if len(pairs) >= 2 and len({tuple(map(lambda val: round(val, 3), group_rep(k_groups[second]))) for first,
                                second in pairs}) >= 2:
        by_rot = {rval: fit(e_groups, k_groups, pairs, rval) for rval in ROTS}
    geometric = not by_rot or min(val[0] for val in by_rot.values()) > 0.5
    if geometric:
        # numbers do not describe the same pads: match on geometry alone
        e_pts, k_pts = [pad.pos for pad in e_pads], [pad.pos for pad in k_pads]
        g_rms = {rval: nn_rms(e_pts, k_pts, rval) for rval in ROTS}
        rbest = min(ROTS, key=lambda rval: g_rms[rval])
        tval = sub(bbox_center(k_pts), bbox_center([rot_pt(pnt, rbest) for pnt in e_pts]))
        nmap = assign_by_geometry(e_pads, k_pads, rbest, tval)
        notes.append('pad numbers not comparable (EasyEDA %s vs ours %s): matched by geometry, EasyEDA %s'
                     % (','.join(sorted({pad.num for pad in e_pads}, key=natural)),
                        ','.join(sorted(k_nums, key=natural)),
                        ', '.join('%s->%s' % (first, '/'.join(second)) for first, second in sorted(nmap.items(), key=lambda item: natural(item[0])))))
        flags.append('geometric-match')
        e_groups, pairs = build(nmap)
        by_rot = {rval: fit(e_groups, k_groups, pairs, rval) for rval in ROTS}
    rot = min(ROTS, key=lambda rval: by_rot[rval][0])

    # leftover EasyEDA pads (shell tabs, mounting pads): geometric at the chosen rotation
    left_e = [pad for pad in e_pads if pad.num not in nmap]
    if left_e:
        used = {pad_no for val in nmap.values() for pad_no in val}
        left_k = [pad for pad in k_pads if pad.num not in used]
        tval = by_rot[rot][1]
        if left_k:
            extra = assign_by_geometry(left_e, left_k, rot, tval)
            nmap.update(extra)
            notes.append('EasyEDA %s matched by geometry to our %s'
                         % (','.join(sorted(extra, key=natural)), ','.join(sorted({val for verts in extra.values() for val in verts}, key=natural))))
            e_groups, pairs = build(nmap)
            by_rot = {rval: fit(e_groups, k_groups, pairs, rval) for rval in ROTS}
            rot = min(ROTS, key=lambda rval: by_rot[rval][0])
    un_e = sorted({pad.num for pad in e_pads if pad.num not in nmap}, key=natural)
    un_k = sorted(k_nums - {pad_no for val in nmap.values() for pad_no in val}, key=natural)
    if un_e or un_k:
        flags.append('pad-count-mismatch')
        notes.append('UNMATCHED pad numbers: EasyEDA %s, ours %s' % (un_e or '-', un_k or '-'))

    # number-agnostic pattern symmetry
    g_rms = {rval: nn_rms([pad.pos for pad in e_pads], [pad.pos for pad in k_pads], rval) for rval in ROTS}
    sym = [rval for rval in ROTS if rval != rot and g_rms[rval] <= g_rms[rot] + 0.05]

    # ---- offsets
    easy_pts = [group for pad_no, _unused in pairs for group in e_groups[pad_no]]
    easy_pts = list({id(pnt): pnt for pnt in easy_pts}.values())
    kicad_pts = [group for pad_no, _unused in pairs for group in k_groups[pad_no]]
    easy_rot = [pnt.moved(lambda other: rot_pt(other, rot)) for pnt in easy_pts]
    t_bbox = sub(bbox_center([other for pnt in kicad_pts for other in pnt.ext]),
                 bbox_center([other for pnt in easy_rot for other in pnt.ext]))
    t_pc = sub(bbox_center([pnt.pos for pnt in kicad_pts]), bbox_center([pnt.pos for pnt in easy_rot]))
    t_ls = by_rot[rot][1]
    res = {}
    # mechanical features: NPTH pegs + plated THT pads present on both sides
    mech_e = [(rot_pt(cval, rot), 'hole') for cval, dval in easy.holes]
    mech_k = [(cval, 'hole') for cval, dval in npth]
    for pad_no, _unused in pairs:
        end_e = [group for group in k_groups[pad_no] if group.kind == 'tht']
        ee_ = [group for group in e_groups[pad_no] if group.kind == 'tht']
        if end_e and ee_:
            mech_k += [(pnt.pos, pad_no) for pnt in end_e]
            mech_e += [(rot_pt(pnt.pos, rot), pad_no) for pnt in ee_]
    t_mech = None
    if easy.holes and npth and len(mech_e) >= 2:
        # pair each EasyEDA feature with the nearest same-kind feature of ours at the bbox offset
        prs = []
        for other, kind in mech_e:
            cands = [cval for cval, key2 in mech_k if key2 == kind]
            if cands:
                cval = min(cands, key=lambda cval: dist(cval, add(other, t_bbox)))
                prs.append((other, cval))
        if len(prs) >= 2:
            t_mech = centroid([sub(cval, other) for other, cval in prs])
            err_at = lambda tval: max(dist(add(other, tval), cval) for other, cval in prs)
            res['mech_origin_offset_mm'] = [r3(t_mech[0]), r3(t_mech[1])]
            res['mech_feature_err_at_bbox_offset_mm'] = r3(err_at(t_bbox))
            res['mech_feature_err_at_mech_offset_mm'] = r3(err_at(t_mech))
    t_use = t_mech if t_mech is not None else t_bbox
    offset = [0.0 if abs(val) < DEADBAND else r3(val) for val in t_use]

    def pad_err(tval):
        """Pad-by-pad where a number has the same pad count on both sides (each EasyEDA pad to the
        nearest of ours); group center where it does not (EP split differently, thermal vias)."""
        elem = 0.0
        for pad_no, _unused in pairs:
            easy_group, kicad_group = e_groups[pad_no], k_groups[pad_no]
            if len(easy_group) == len(kicad_group):
                for pnt in easy_group:
                    other = add(rot_pt(pnt.pos, rot), tval)
                    elem = max(elem, min(dist(other, kval.pos) for kval in kicad_group))
            else:
                elem = max(elem, dist(add(rot_pt(group_rep(easy_group), rot), tval), group_rep(kicad_group)))
        return elem

    def group_err(tval):
        return max(dist(add(rot_pt(group_rep(e_groups[pad_no]), rot), tval), group_rep(k_groups[pad_no])) for pad_no,
                   _unused in pairs)

    t_off = tuple(offset)
    if t_mech is not None:
        res['smd_pad_err_at_mech_offset_mm'] = r3(max(
            [dist(add(rot_pt(group.pos, rot), t_mech), min((group.pos for group in k_groups[pad_no]), key=lambda cval: dist(cval, add(rot_pt(group.pos, rot), t_mech))))
             for pad_no, _unused in pairs for group in e_groups[pad_no] if group.kind == 'smd'] or [0.0]))
    perr, gerr = pad_err(t_off), group_err(t_off)

    # ---- pin 1
    k_first = '1' if '1' in k_groups and '1' in e_groups else (sorted((second for first, second in pairs),
                                                                      key=natural)[0])
    ctr_kicad = bbox_center([group_rep(k_groups[second]) for first, second in pairs])
    ctr_easy = bbox_center([group_rep(e_groups[first]) for first, second in pairs])
    a_k = pin1_angle(group_rep(k_groups[k_first]), ctr_kicad)
    a_e = pin1_angle(group_rep(e_groups[k_first]), ctr_easy)
    raw = wrap180(a_k - a_e)
    if 'geometric-match' not in flags and abs(wrap180(raw - rot)) > 20:
        flags.append('pin1-angle-disagrees')
        notes.append('pin-1 angle difference %.1f deg does not agree with the pad-fit rotation %d' % (raw, rot))
    same, diff, shifted = pin_name_check(nmap, easy.pins, k_pins)
    if shifted:
        res['symbol_pin_names_index_shifted'] = shifted
        notes.append('%d pin names agree once our 0-based A0-A7 / Y0-Y7 and G1 / G2 are read as '
                     "EasyEDA's 1-based A1-A8 / Y1-Y8 and OE1# / OE2#" % shifted)
    if same + len(diff):
        res['symbol_pin_names_agree'] = '%d/%d' % (same, same + len(diff))
        if diff:
            res['symbol_pin_name_differences'] = diff
        if same + len(diff) >= 3 and same < 0.7 * (same + len(diff)):
            flags.append('pin-names-disagree')
            notes.append('symbol pin names agree on only %d/%d pads (ours/EasyEDA: %s)'
                         % (same, same + len(diff), ', '.join(diff[:6])))
        elif same + len(diff) >= 3:
            notes.append('symbol pin names agree on %d/%d pads' % (same, same + len(diff)))
    suffix = re.search(r'-(TL|BL|BR|TR|LT|LB|RT|RB|RD|LD|L|R)(?:[-_]|$)', easy.package)
    if suffix:
        res['easyeda_package_pin1_suffix'] = suffix.group(1)
    if len(pairs) > 2 and 'geometric-match' not in flags:
        notes.insert(0, 'pin %s: ours %s, EasyEDA %s%s -> %d deg' % (
            k_first, where(a_k), where(a_e), " ('-%s')" % suffix.group(1) if suffix else '', rot))
    # EasyEDA pin-1 marker (component-marking layer 101): must sit on the pin-1 side
    if easy.markers and e_pads:
        marker = easy.markers[0]
        res['easyeda_pin1_marker_nearest_pad'] = min(e_pads, key=lambda pnt: dist(pnt.pos, marker)).num
        e_first = sorted({pad.num for pad in e_pads}, key=natural)[0]
        ep1 = group_rep([pad for pad in e_pads if pad.num == e_first])
        a_mk = pin1_angle(marker, ctr_easy)
        res['easyeda_pin1_marker_ok'] = abs(wrap180(a_mk - pin1_angle(ep1, ctr_easy))) <= 45
        if not res['easyeda_pin1_marker_ok'] and 'geometric-match' not in flags:
            notes.append("EasyEDA pin-1 marker (layer 101) is not on the side of its pad %s" % e_first)
        if polar and res['easyeda_pin1_marker_nearest_pad'] != polar[0]:
            notes.append("EasyEDA's layer-101 pin-1 dot is at pad %s, which is NOT the cathode (pad %s): "
                         "the dot marks pin 1, not polarity" % (res['easyeda_pin1_marker_nearest_pad'], polar[0]))

    # ---- confidence
    rms = by_rot[rot][0]
    others = sorted(by_rot[rval][0] for rval in ROTS if rval != rot)
    margin_ok = others[0] >= max(3 * rms, rms + 0.2)
    lsq_vs_bbox = dist(t_ls, t_bbox)
    level = 'high'
    why = []
    if ('pad-count-mismatch' in flags or 'pin1-angle-disagrees' in flags or 'pin-names-disagree' in flags
            or not margin_ok):
        level = 'low'
        why.append('pad numbers' if 'pad-count-mismatch' in flags else
                   'pin-1 angle' if 'pin1-angle-disagrees' in flags else
                   'symbol pin names' if 'pin-names-disagree' in flags else 'rotation not separated')
    elif perr > 0.35:
        level = 'low'
        why.append('pad residual %.2f mm' % perr)
    elif perr > 0.2:
        level = 'medium'
        why.append('pad residual %.2f mm > 0.2' % perr)
    if t_mech is not None and dist(t_mech, t_bbox) > 0.1:
        level = 'medium' if level == 'high' else level
        why.append('mechanical vs pad-bbox offset differ by %.2f mm (mechanical used)' % dist(t_mech, t_bbox))
    if 'geometric-match' in flags and level == 'high':
        level = 'medium'
        why.append('matched by geometry')
    if perr > 0.2 and dist(t_pc, t_bbox) < 0.02:
        notes.append('residual %.3f mm is a land-pattern size difference symmetric about the center '
                     '(pad-center and copper bbox centers agree), so rotation and offset are unaffected' % perr)
    if lsq_vs_bbox > 0.05 and t_mech is None:
        notes.append('least-squares offset (%.3f, %.3f) is biased by the unequal pad count per side; the '
                     'bbox method (%.3f, %.3f) is used' % (t_ls[0], t_ls[1], t_bbox[0], t_bbox[1]))
    qual = []
    if polar:
        qual.append('cathode-matched')
    if sym:
        equiv = '/'.join(str(rval) for rval in sorted([rot] + sym))
        if 'geometric-match' in flags:
            qual.append('symmetric: %s equivalent' % equiv)
            notes.append('pad pattern alone fits equally at %s: equivalent for this part (no pin 1)' % equiv)
        elif polar:
            notes.append('pad pattern alone fits equally at %s: polarity decided by the symbol pin names' % equiv)
        elif len(k_nums) == 2:
            qual.append('symmetric: %s equivalent, convention pad 1 -> pad 1' % equiv)
            notes.append('symmetric 2-terminal part: %s are equivalent (convention: EasyEDA pad 1 on our pad 1)'
                         % ' and '.join(str(rval) for rval in sorted([rot] + sym)))
        else:
            notes.append('pad pattern alone fits equally at %s: pin 1 decided by the pad numbers' % equiv)
    conf = level + (' (' + '; '.join(qual + why) + ')' if qual or why else '')

    out = {
        'rotation_correction_deg': rot,
        'raw_angle_deg': round(raw, 2) + 0.0,
        'origin_offset_mm': offset,
        'pad_match_max_err_mm': r3(perr),
        'notes': '; '.join(notes),
        'confidence': conf,
        'easyeda_part': easy.part,
        'easyeda_package': easy.package,
        'origin_offset_bbox_method_mm': [r3(val) for val in t_bbox],
        'origin_offset_padcenter_bbox_mm': [r3(val) for val in t_pc],
        'origin_offset_lsq_mm': [r3(val) for val in t_ls],
        'pad_group_center_max_err_mm': r3(gerr),
        'pad_numbers_ours': len(k_nums),
        'pad_numbers_easyeda': len({pad.num for pad in e_pads}),
        'pads_ours': len(k_pads),
        'pads_easyeda': len(e_pads),
        'unique_positions_ours': len({(round(pad.pos[0], 3), round(pad.pos[1], 3)) for pad in k_pads}),
        'unique_positions_easyeda': len({(round(pad.pos[0], 3), round(pad.pos[1], 3)) for pad in e_pads}),
        'npth_ours': len(npth),
        'holes_easyeda': len(easy.holes),
        'pin1_pad_ours': k_first,
        'pin1_pad_easyeda': '/'.join(sorted({group.num for group in e_groups[k_first]}, key=natural)),
        'pin1_angle_ours_deg': round(a_k, 2) + 0.0,
        'pin1_angle_easyeda_deg': round(a_e, 2) + 0.0,
        'pattern_rms_err_by_rotation_mm': {str(rval): r3(by_rot[rval][0]) for rval in ROTS},
        'best_rotation_by_pattern': rot,
        'geometric_rms_err_by_rotation_mm': {str(rval): r3(g_rms[rval]) for rval in ROTS},
        'flags': flags,
    }
    out.update(res)
    return out


# ---------------------------------------------------------------- main
def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--refresh', action='store_true', help='re-fetch every EasyEDA component')
    parser.add_argument('--offline', action='store_true', help='use the cache only')
    parser.add_argument('-o', '--output', default=OUT)
    parser.add_argument('--markdown', action='store_true', help='also print the results as a Markdown table')
    args = parser.parse_args()

    combos = {}
    for part in design.PARTS:
        if not part.lcsc:
            continue
        key = (part.footprint.split(':')[1], part.lcsc)
        val = combos.setdefault(key, {'values': [], 'refs': [], 'dnp': [], 'lib_id': part.lib_id})
        if part.value not in val['values']:
            val['values'].append(part.value)
        val['refs'].append(part.ref)
        if part.dnp:
            val['dnp'].append(part.ref)

    table, problems = [], []
    for (fpname, lcsc), val in combos.items():
        entry = {'footprint': fpname, 'lcsc': lcsc, 'value': ' / '.join(val['values']), 'refs': val['refs']}
        if val['dnp']:
            entry['dnp_refs'] = val['dnp']
        k_pads, npth = kicad_footprint(fpname)
        k_pins = kicad_pin_names(val['lib_id'])
        data = fetch(lcsc, args.refresh, args.offline)
        candidates = []
        if data and data.get('success') and data.get('result'):
            candidates.append((lcsc, data))
        else:
            for pnt_x in PROXIES.get(lcsc, []):
                pulldown = fetch(pnt_x, args.refresh, args.offline)
                if pulldown and pulldown.get('success') and pulldown.get('result'):
                    candidates.append((pnt_x, pulldown))
        if not candidates:
            entry.update({'rotation_correction_deg': None, 'origin_offset_mm': None, 'confidence': 'UNMEASURED',
                          'notes': 'no EasyEDA footprint for %s (API: %s) and no proxy' %
                          (lcsc, (data or {}).get('message', 'fetch failed'))})
            problems.append(entry)
            table.append(entry)
            continue
        results = [(code, measure(fpname, lcsc, EasyEDA(dval), k_pads, npth, k_pins)) for code, dval in candidates]
        code, found = results[0]
        entry.update(found)
        if code != lcsc:
            entry['measured_against_lcsc'] = code
            entry['confidence'] = 'low (PROXY: %s has no EasyEDA footprint; measured against %s %s)' % (
                lcsc, code, found['easyeda_package'])
            alts = ['%s %s -> %d deg, offset %s' % (pin_c2, radius2['easyeda_package'],
                                                    radius2['rotation_correction_deg'],
                                                     radius2['origin_offset_mm']) for pin_c2, radius2 in results]
            entry['proxy_results'] = {pin_c2: {'easyeda_package': radius2['easyeda_package'],
                                               'rotation_correction_deg': radius2['rotation_correction_deg'],
                                               'origin_offset_mm': radius2['origin_offset_mm'],
                                               'pad_match_max_err_mm': radius2['pad_match_max_err_mm']} for pin_c2, radius2 in results}
            entry['notes'] = ('NO EasyEDA FOOTPRINT for %s: JLC has no library placement data for it, so the '
                              'rotation below is a proxy and must be confirmed in the JLC placement preview / DFM. '
                              'Proxies: %s. ' % (lcsc, '; '.join(alts))) + entry['notes']
            problems.append(entry)
        elif not entry['confidence'].startswith('high'):
            problems.append(entry)
        table.append(entry)

    with open(args.output, 'w') as handle:
        json.dump(table, handle, indent=1, ensure_ascii=False)
        handle.write('\n')

    # ---- human summary
    print('%-40s %-10s %4s %-16s %6s  %s' % ('footprint', 'lcsc', 'rot', 'offset mm', 'err', 'confidence'))
    for problem in table:
        if problem.get('rotation_correction_deg') is None:
            print('%-40s %-10s  --  %-16s %6s  %s' % (problem['footprint'][:40], problem['lcsc'], '-', '-',
                                                      problem['confidence']))
            continue
        print('%-40s %-10s %4d %-16s %6.3f  %s' % (
            problem['footprint'][:40], problem['lcsc'], problem['rotation_correction_deg'],
            '(%g, %g)' % tuple(problem['origin_offset_mm']), problem['pad_match_max_err_mm'], problem['confidence']))
    # same footprint, different corrections: a footprint-keyed lookup would be wrong
    byfp = {}
    for problem in table:
        if problem.get('rotation_correction_deg') is not None:
            byfp.setdefault(problem['footprint'],
                            set()).add((problem['rotation_correction_deg'], tuple(problem['origin_offset_mm'])))
    clash = {kval: val2 for kval, val2 in byfp.items() if len(val2) > 1}
    if clash:
        print('\nWARNING: footprints whose LCSC parts need different corrections (key the CPL lookup by '
              '(footprint, lcsc)):')
        for kval, val2 in clash.items():
            print('  %s: %s' % (kval, sorted(val2)))
    if problems:
        print('\nNot high confidence:')
        for problem in problems:
            print('  %s %s (%s): %s' % (problem['footprint'], problem['lcsc'], ','.join(problem['refs']),
                                        problem['confidence']))
    if args.markdown:
        print('\n| Footprint | LCSC | Part | Refs | Rot | Offset (mm) | Max err (mm) | Confidence | Notes |')
        print('|---|---|---|---|---|---|---|---|---|')
        for problem in table:
            rot = '-' if problem.get('rotation_correction_deg') is None else '%d' % problem['rotation_correction_deg']
            off = '-' if problem.get('origin_offset_mm') is None else '(%g, %g)' % tuple(problem['origin_offset_mm'])
            print('| %s | %s | %s | %s | %s | %s | %s | %s | %s |' % (
                problem['footprint'], problem['lcsc'], problem['value'], ', '.join(problem['refs']), rot, off,
                problem.get('pad_match_max_err_mm', '-'), problem['confidence'], problem.get('notes', '').replace('|',
                                                                                                                  '/')))
    print('\nwrote %s (%d entries)' % (args.output, len(table)))


if __name__ == '__main__':
    main()
