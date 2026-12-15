#!/usr/bin/env python3
"""Fabrication + documentation outputs for FujiNet-ZX Rev0, for JLCPCB and for PCBWay.

Always (from the schematic / design.py):
  FujiNet-ZX-Rev0-BOM.csv            full BOM with MPN, manufacturer, LCSC and description (DNP flagged)
  exports/jlcpcb/BOM-JLCPCB.csv                Comment,Designator,Footprint,LCSC Part # (no DNP / no-BOM parts)
  exports/pcbway/BOM-PCBWay.csv                Line#,Qty,Designator,MPN,Manufacturer,Description,Package,Type
  docs/FujiNet-ZX-Rev0-schematic.pdf

Once FujiNet-ZX-Rev0.kicad_pcb exists:
  exports/jlcpcb/CPL-JLCPCB.csv                Designator,Mid X,Mid Y,Layer,Rotation (JLC-corrected)
  exports/jlcpcb/FujiNet-ZX-Rev0-gerbers.zip   gerbers + Excellon (no order-number text: JLCPCB dropped it in May 2026)
  exports/jlcpcb/ORDER-JLCPCB.md               the order, step by step, numbers from the board
  exports/pcbway/Centroid-PCBWay.csv           Designator,Mid X,Mid Y,Layer,Rotation (KiCad's own)
  exports/pcbway/FujiNet-ZX-Rev0-gerbers.zip   the same gerbers
  exports/pcbway/Assembly-top.pdf              F.Fab + F.Silkscreen + outline: references, pin 1
  exports/pcbway/ORDER-PCBWay.md
  docs/assembly-top.pdf, docs/layout-front.svg, docs/layout-back.svg, docs/board-top.png, docs/board-bottom.png

While tools/board_geom.VERIFIED is False the ORDER files open with DO NOT ORDER and
tools/audit/check_fab.py fails (it is True: tools/audit/edge_pinout.py checks J1 and J2 against the Spectrum's
edge from three sources, per model).

CPL rotations and origins: JLCPCB places each part by the EasyEDA footprint of its LCSC code.
tools/audit/jlc/jlc_rotations.json holds, per (footprint, LCSC code), the rotation correction and
the origin offset measured by comparing our footprint with that EasyEDA footprint pad by pad
(tools/audit/jlc/measure_rotations.py); the CPL applies them.  PCBWay places by our footprints and the
assembly drawing: its centroid file is KiCad's own.  Still check the placement preview before paying.

Usage: python3 tools/export.py
"""
import csv, json, math, os, re, shutil, subprocess, sys, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tmpdir import tmp
import design as design
import board_geom as board_geom
HG_TAB, HG_DEPTH = board_geom.TAB_W, board_geom.TAB_DEPTH

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.dirname(HERE)
PCB = os.path.join(PRJ, design.PROJECT + '.kicad_pcb')
SCH = os.path.join(PRJ, design.PROJECT + '.kicad_sch')
JOUT = os.path.join(PRJ, 'exports', 'jlcpcb')
POUT = os.path.join(PRJ, 'exports', 'pcbway')
DOCS = os.path.join(PRJ, 'docs')

JLC = {}     # (footprint, LCSC) -> (rotation correction deg, origin offset (dx, dy) mm in the footprint frame, confidence)
for _entry in json.load(open(os.path.join(HERE, 'audit', 'jlc', 'jlc_rotations.json'))):
    JLC[(_entry['footprint'], _entry['lcsc'])] = (_entry['rotation_correction_deg'], tuple(_entry['origin_offset_mm']),
                                                  _entry.get('confidence', ''))
ref_key = lambda rval: (re.sub(r'\d', '', rval), int(re.sub(r'\D', '', rval) or 0))


def run(*args):
    proc = subprocess.run(args, capture_output=True, text=True)
    if proc.returncode:
        sys.stderr.write(proc.stdout + proc.stderr)
        raise SystemExit('failed: ' + ' '.join(args))
    return proc.stdout


def groups(bom_only):
    gitem = {}
    for part in design.PARTS:
        if bom_only and (not part.bom or part.dnp):
            continue
        group_key = (part.value, part.footprint, part.mpn, part.lcsc, part.dnp)
        gitem.setdefault(group_key, []).append(part)
    return sorted(gitem.items(), key=lambda item: ref_key(min((pnt.ref for pnt in item[1]), key=ref_key)))


def boms():
    with open(os.path.join(PRJ, design.PROJECT + '-BOM.csv'), 'w', newline='') as handle:
        width = csv.writer(handle)
        width.writerow(['Qty', 'References', 'Value', 'Footprint', 'MPN', 'Manufacturer', 'LCSC', 'Description',
                        'Notes'])
        for (val, footprint, mpn, lcsc, dnp), parts in groups(False):
            refs = sorted((pnt.ref for pnt in parts), key=ref_key)
            note = 'DNP' if dnp else ('not in BOM' if not parts[0].bom else '')
            descs = sorted({pnt.desc for pnt in parts})
            desc = descs[0] if len(descs) == 1 else {'C': 'capacitor', 'R': 'resistor', 'SW': 'push button',
                                                       'D': 'diode', 'TP': 'test pad'}.get(
                parts[0].prefix, parts[0].prefix) + ' (several uses: see schematic)'
            width.writerow([len(parts), ' '.join(refs), val, footprint.split(':')[-1], mpn, parts[0].mfr, lcsc, desc,
                            note])
    with open(os.path.join(JOUT, 'BOM-JLCPCB.csv'), 'w', newline='') as handle:
        width = csv.writer(handle)
        width.writerow(['Comment', 'Designator', 'Footprint', 'LCSC Part #'])
        for (val, footprint, mpn, lcsc, dnp), parts in groups(True):
            if not lcsc:
                raise SystemExit('no LCSC code for ' + parts[0].ref)
            width.writerow([val, ','.join(sorted((pnt.ref for pnt in parts), key=ref_key)), footprint.split(':')[-1],
                            lcsc])
    with open(os.path.join(POUT, 'BOM-PCBWay.csv'), 'w', newline='') as handle:
        width = csv.writer(handle)
        width.writerow(['Line#', 'Qty', 'Designator', 'MPN', 'Manufacturer', 'Description', 'Package', 'Type',
                        'LCSC (reference)', 'Notes'])
        line = 0
        for (val, footprint, mpn, lcsc, dnp), parts in groups(True):
            if not (mpn and parts[0].mfr):
                raise SystemExit('no MPN / manufacturer for ' + parts[0].ref)
            line += 1
            width.writerow([line, len(parts), ','.join(sorted((pnt.ref for pnt in parts), key=ref_key)), mpn,
                            parts[0].mfr,
                            pcbway_desc(val, footprint, parts), footprint.split(':')[-1], mount_type(footprint),
                            lcsc, NOTES.get(mpn, '')])
    return {part.ref for part in design.PARTS if part.bom and not part.dnp}


def mount_type(footprint):
    """PCBWay's Type column: THT for plated through-hole pads only, Hybrid for SMD pads plus plated legs (the USB-C's
    shell), SMD otherwise (a connector's NPTH locating pegs keep it SMD)."""
    lib, name = footprint.split(':')
    text = open(os.path.join(PRJ, lib + '.pretty', name + '.kicad_mod')).read()
    thru, smd = re.search(r'\(pad "[^"]*" thru_hole', text), re.search(r'\(pad "[^"]*" smd', text)
    return ('Hybrid' if smd else 'THT') if thru else 'SMD'


KIND = {'R': 'Resistor', 'RN': 'Resistor array', 'C': 'Capacitor', 'L': 'Inductor', 'Y': 'Crystal',
        'SW': 'Tactile switch', 'J': 'Connector'}
# PCBWay BOM notes, by MPN
NOTES = {'RP2354B': 'Raspberry Pi RP2354B, QFN-80 10x10, 0.4 mm pitch (RP2350B + 2 MB flash in the package)',
         'SN74LVC245APWR': 'LVC required: 5 V-tolerant inputs, Ioff (not HC / AHC)',
         'SN74LVC2G17DBVR': 'LVC Schmitt buffer, 5 V-tolerant inputs',
         'SN74AHCT1G32DBVR': 'AHCT required (TTL-level input at 5 V)',
         'ESP32-S3-WROOM-1-N16R8': 'the PCB-antenna version, 16 MB flash + 8 MB PSRAM',
         'ER60BGFBK': 'WingTAT 2 x 30 right-angle 0.1 in edge socket, through-hole, fitted on the BOTTOM side',
         'AOTA-B201610S3R3-101-T': 'the polarity-marked inductor the RP2350 datasheet specifies for its core '
                                   'regulator (6.3: "must be marked for polarity"); fit it the way the silkscreen dot shows'}


def pcbway_desc(val, footprint, parts):
    """A line's description for PCBWay's sourcing: what the part is (kind, value, package), and its
    function only when every designator on the line shares it."""
    pkg = re.sub(r'_\d+Metric$', '', footprint.split(':')[1])
    kind = KIND.get(parts[0].prefix)
    head = '%s %s %s' % (kind, val, pkg) if kind else '%s %s' % (val, pkg)
    descs = {pnt.desc for pnt in parts}
    return head + ('; ' + parts[0].desc if len(descs) == 1 and parts[0].desc else '')


def fab_numbers():
    """What the fab needs to know, read from the board itself: outline size, the narrowest track,
    the smallest via."""
    from sexpr import parse, find, findall
    tree = parse(open(PCB).read())
    xvals, yvals = [], []
    for gitem in findall(tree, 'gr_line') + findall(tree, 'gr_rect') + findall(tree, 'gr_arc'):
        if find(gitem, 'layer')[1] in ('Edge.Cuts', '"Edge.Cuts"'):
            for kval in ('start', 'end', 'mid'):
                elem = find(gitem, kval)
                if elem:
                    xvals.append(float(elem[1]))
                    yvals.append(float(elem[2]))
    widths = [float(find(segment, 'width')[1]) for segment in findall(tree, 'segment')]
    vias = [(float(find(via, 'size')[1]), float(find(via, 'drill')[1])) for via in findall(tree, 'via')]
    rules = json.load(open(os.path.join(PRJ, design.PROJECT + '.kicad_pro')))['board']['design_settings']['rules']
    # vias inside a pad of their own net: the exposed pads' (planned) and the In2 taps / supply vias gen_pcb drops
    # into a small pad at its own height; all of them want the filled-and-capped process
    import gen_pcb as gen_pcb
    pads, _unused = gen_pcb.board_pads(tree)
    exp_pad, small = set(), []
    for via in findall(tree, 'via'):
        xpos, ypos, net = float(find(via, 'at')[1]), float(find(via, 'at')[2]), str(find(via, 'net')[1])
        for pad in pads:
            if not pad.th and pad.net == net and pad.dist(xpos, ypos) == 0:
                if pad.hw * pad.hh * 4 > 4.0:
                    exp_pad.add(pad.ref)
                else:
                    small.append(pad.ref)
                break
    return dict(track=min(widths), via=min(vias), w=max(xvals) - min(xvals), h=max(yvals) - min(yvals),
                nvia=len(vias), clear=rules['min_clearance'], thick=board_geom.THICKNESS,
                vip_ep=', '.join(sorted(exp_pad, key=ref_key)), vip_n=len(small),
                vip_small=', '.join(sorted(set(small), key=ref_key)))


DO_NOT_ORDER = """> **DO NOT ORDER YET.** `tools/board_geom.VERIFIED` is False: the edge no longer matches the pinout
> `tools/audit/edge_pinout.py` checks it against. `tools/audit/check_fab.py` fails until it does.

"""

BUY = """## Not on the board: order or make these with it

| Part | What | Notes |
|---|---|---|
| Shell | `case/FujiNet-ZX-Shell-bottom.stl`, `-top.stl`, 2 x `-plunger.stl` | JLC3DP (resin, e.g. 9600 / 8001), or any FDM printer; `case/case-spec.md` |
| J1 key | `case/FujiNet-ZX-Shell-key.stl` (1.2 x 1.6 x 6.5 mm web), or a 1.2 x 1.5 mm styrene strip 6.5 mm long | pushed to the back of J1's position-5 slot |
| Fit gauge | `case/FujiNet-ZX-Shell-gauge.stl` | print it at home first: it is J1's sawn front and the shell's south face |
| Screws | 4 x M3 x 16 countersunk (ISO 7046 / DIN 965), self-tapping into the top half | from the bottom |
"""

AFTER = """## After delivery: J1 (before the card ever meets a Spectrum)

J1 is a stock 2 x 30 right-angle socket: the Spectrum's edge is a straight board edge 213 mm wide, so the socket's
ends must go before it can slide on, and it needs a key at position 5.

1. **Saw the two end walls off the socket's front overhang**, at the SAW lines (the board's Dwgs.User layer;
   |x| = 35.56 mm from the socket's center, the boundary of positions 0 / 1 and 28 / 29): a razor saw, the board
   held in a vice by its long edges, the cut stopping at the board's south edge (the socket's rear section stays
   whole). The overhang is off the board: the saw never touches the PCB.
2. File the cut faces flat; blow out the swarf; look into the slot with a light: no chip between contacts.
3. **Fit the key**: `FujiNet-ZX-Shell-key.stl` (or a 1.2 x 1.5 mm styrene strip 6.5 mm long), pushed with a
   pin to the back of position 5's slot (the gap between the 4th and 5th contact pairs from the west end, seen
   from the front with the board on top). The Spectrum's key notch is 6.99 mm deep: the key fills the slot's back
   6.5 mm and leaves the mouth clear.
4. Test-fit on the fit gauge's twin, a spare Spectrum edge, or the Spectrum itself **switched off**: it slides on
   only one way round, upper row (B) on top.

**Never plug the card in or out with the Spectrum switched on, and never without the key.**
"""


def order_docs():
    """exports/jlcpcb/ORDER-JLCPCB.md and exports/pcbway/ORDER-PCBWay.md: the order, step by step, with the
    references from design.py and the numbers from the board."""
    ref_of = design.KEY
    refs = lambda *keys: ', '.join(sorted((ref_of[key] for key in keys), key=ref_key))
    dnp = ', '.join(sorted((part.ref for part in design.PARTS if part.bom and part.dnp), key=ref_key)) or 'none'
    fab = fab_numbers()
    src = os.path.join(DOCS, 'sourcing.md')
    stock = (open(src).readline().strip('# \n').split('(')[-1].rstrip(')') if os.path.exists(src) else 'build day')
    # docs/sourcing.md's table: designators -> (JLC stock, LCSC stock); its "Short at JLCPCB" list
    rows, short = {}, []
    if os.path.exists(src):
        txt = open(src).read()
        for splitline in txt.splitlines():
            cval = [xpos.strip() for xpos in splitline.strip().strip('|').split('|')]
            if len(cval) == 11 and cval[2].startswith('C') and cval[4].isdigit():
                rows[cval[0]] = (cval[4], cval[6])
        if '## Short at JLCPCB' in txt:
            for splitline in txt.split('## Short at JLCPCB', 1)[1].splitlines():
                if splitline.startswith('## ') or splitline.startswith('For a short line'):
                    break
                if splitline.startswith('- '):
                    short.append(splitline[2:].replace('**', '').strip().rstrip('.'))
    l_st, j1_st = rows.get(ref_of['L_RP'], ('?', '?')), rows.get(ref_of['J_ZX'], ('?', '?'))
    n_parts = len([part for part in design.PARTS if part.bom and not part.dnp])
    tht = refs('J_ZX', 'J_JOY', 'J_EAR')
    val = dict(prj=design.PROJECT, thick=fab['thick'], stock=stock, w=fab['w'], h=fab['h'],
               track=fab['track'], clear=fab['clear'], vd=fab['via'][1], vp=fab['via'][0], n=n_parts, dnp=dnp,
               vip_ep=fab['vip_ep'], vip_n=fab['vip_n'], vip_small=fab['vip_small'],
               short='; '.join(short) or 'none', l_jlc=l_st[0], l_lcsc=l_st[1], j1_jlc=j1_st[0],
               ldo=ref_of['U_LDO'], rp=ref_of['U_RP'], s3=ref_of['U_S3'], buck=ref_of['U_BUCK'], uart=ref_of['U_UART'],
               esd=ref_of['U_ESD'], auto=ref_of['U_AUTOPROG'], rst=ref_of['D_RST'], sd=ref_of['J_SD'], ws=ref_of['D_WS'], lbuf=ref_of['U_LEDBUF'],
               dip=ref_of['SW_DIP'], j1=ref_of['J_ZX'], j2=ref_of['J_TP'], la=ref_of['J_LA'], joy=ref_of['J_JOY'], ear=ref_of['J_EAR'],
               buf=refs('U_AW', 'U_AE', 'U_DB'), st=refs('U_ST1', 'U_ST2', 'U_ST3', 'U_ST4', 'U_ST5'),
               gates=refs('U_ROMCS', 'U_ROM1', 'U_ROM2', 'U_A15', 'U_DOE', 'U_RS', 'U_LEDBUF'), sr=ref_of['U_SR'],
               ntp=len([part for part in design.PARTS if part.prefix == 'TP']), tab=HG_TAB, depth=HG_DEPTH, tht=tht,
               usb=ref_of['J_USB'], y=ref_of['Y_RP'], led=ref_of['D_LED'], l=ref_of['L_RP'],
               corner=refs('C_VREGIN', 'C_DVBULK', 'C_AVDD', 'R_AVDD', 'R_USBP', 'R_USBM', 'C_OTP'))
    common = """## Before ordering (VERIFY)

1. **The edge.** `tools/audit/edge_pinout.py` passes: J1's tails and J2's fingers against the Spectrum's edge
   (MAME's exp.h, the +3 manual ch. 10, the k1 table), per model; J1 on the underside, pin 1 west, upper row (B)
   on top once flipped.
2. **The fit.** Print `case/FujiNet-ZX-Shell-gauge.stl` (any FDM printer) and push it onto the Spectrum's edge
   (switched off). It must seat fully, with its key in the edge's notch, before the shell's face meets the case,
   and clear the desk under J1. Order the shell only after the gauge fits (`case/case-spec.md`).
3. **Stock** (`python3 tools/audit/sourcing.py` re-reads it; `docs/sourcing.md`, %(stock)s). Short at JLCPCB
   for 5 boards: %(short)s. A short line: buy it into your JLC parts inventory from LCSC's stock (JLC's parts
   library orders it), consign it, or let JLC Global Sourcing buy it. The RP2350 core inductor %(l)s,
   AOTA-B201610S3R3-101-T (C42411119), swings between in stock and none (JLC %(l_jlc)s, LCSC %(l_lcsc)s on
   %(stock)s). TDK VLS201610HBX-3R3M-1 (C695624) is the same 2016 size, but the RP2350 datasheet (6.3) asks for a
   polarity-marked inductor and names only the AOTA: a swap is the owner's call. J1, WingTAT ER60BGFBK
   (C5173348): JLC %(j1_jlc)s.

## Board options

| Option | Value |
|---|---|
| Layers | 6 (stack-up JLC06161H-2116: F.Cu, In1 GND, In2 the through-bus lanes, In3 signals, In4 +3V3 with a +3V3_RP island, B.Cu) |
| Size | %(w).2f x %(h).2f mm (the card with its finger tab), four 3.2 mm NPTH (the shell's screws) |
| Thickness | %(thick).1f mm (the Spectrum's edge connector takes 1.6) |
| Surface finish | ENIG (the RP2354B's 0.4 mm-pitch QFN wants a flat finish) |
| Gold fingers | **Yes**: hard gold, **45 degree bevel** on the finger tab's insertion edge only (the %(tab).2f mm north edge of the tab, %(depth).2f mm deep) |
| Minimum track / clearance | %(track).2f mm / %(clear).2f mm (the RP2354B's 0.4 mm pitch; 0.6 mm vias between the In2 lanes); smallest via %(vd).2f mm drill / %(vp).2f mm pad |
| Via in pad | **epoxy filled and capped** (JLCPCB includes it on 6-layer boards): the exposed pads of %(vip_ep)s, and %(vip_n)d vias in small pads of their own net (the In2 taps and supply vias of %(vip_small)s) |
| Solder mask / silkscreen | any color; white silk on green or black |
| Edge rails | **none**: every edge has a part or the fingers on it (the tab's beveled fingers north, J1's mouth south, the DE9 / EAR jack / USB-C west, the S3 and microSD east, 0.6 mm over). No SMD part is within 5 mm of the south edge or the tab, so the conveyor holds those two. If the fab insists: the south edge only, mouse bites over a 2 mm milled gap, never V-cut |

""" % val + BUY + "\n"
    look = """   - %(rp)s (RP2354B, QFN-80), %(buf)s (74LVC245A, TSSOP-20), %(st)s (74LVC2G17, SOT-23-6), %(gates)s
     (SOT-23-5 / SC-70-6), %(sr)s (74LVC165A, TSSOP-16), %(s3)s (ESP32-S3-WROOM-1: its antenna over the east
     edge), %(ldo)s (AP2112K), %(buck)s (TLV62569), %(uart)s (CP2102N, QFN-28), %(esd)s (USBLC6, SOT-23-6),
     %(auto)s (UMH3N), %(rst)s (BAT54C), %(usb)s (USB-C, its mouth on the west edge), %(sd)s (microSD: its slot
     on the east edge), %(dip)s (3-way DIP switch: ON toward its pin-1 mark), %(y)s (crystal): pin 1 /
     orientation against the silkscreen.
   - %(led)s (red LED), %(ws)s (WS2812B-2020): polarity / pin 1.
   - The regulator corner beside the RP2354B: %(l)s (AOTA 2016), %(corner)s (0402, Raspberry Pi's
     minimal-design land pattern).
   - Through-hole: %(j1)s (**on the BOTTOM side**: its mouth over the south edge, its square pad 1 at the WEST
     end seen from the top, the east end seen from the bottom), %(joy)s (DE9, its D over the west edge), %(ear)s
     (EAR jack, its nose over the west edge).""" % val
    jlc = ('' if board_geom.VERIFIED else DO_NOT_ORDER) + """# Ordering at JLCPCB

Files in this folder, all from `tools/export.py`, checked by `tools/audit/check_fab.py` and
`tools/audit/check_gerbers.py`:

- `%(prj)s-gerbers.zip`: gerbers (6 copper layers) + Excellon drill. No order-number text: JLCPCB stopped printing
  order numbers in May 2026, so leave **Mark on PCB** at its default, **Remove Mark**.
- `BOM-JLCPCB.csv`: Comment, Designator, Footprint, LCSC Part #.
- `CPL-JLCPCB.csv`: positions and rotations corrected to each LCSC part's EasyEDA footprint
  (`tools/audit/jlc/`, measured pad by pad); J1 on the Bottom layer.

""" % val + common + """## Assembly

%(n)d parts per board. SMD on the top side; three through-hole parts, %(tht)s: the DE9 and the EAR jack on the top
side, **J1 on the bottom** (its tails through the board, soldered on the top). Not fitted (DNP): %(dnp)s (%(la)s,
the logic-analyser header: solder a 2 x 10 SMD header there only to probe). The %(ntp)d test pads are bare copper.

1. Upload the zip; set the options above (**6 layers, Gold fingers: Yes, 45 degree bevel**).
2. **PCB Assembly: Standard** (Economic PCBA refuses gold fingers, 6 layers and 0.4 mm pitch), SMD top side plus
   **THT assembly** for %(tht)s. 2 or 5 of the 5 boards.
3. Upload `BOM-JLCPCB.csv` and `CPL-JLCPCB.csv`. Every line should match its LCSC part; the extended parts add
   JLC's per-part loading fee.
4. **Placement preview, before paying:**
""" % val + look + """
5. DFM: JLCPCB's DFM viewer flags the bevel and the gold fingers. Nothing but the fingers on the tab; J1's front
   (10.2 mm), the USB-C shell, the DE9's D, the EAR jack's nose and the ESP32-S3's antenna reach past the board's
   edges on purpose.

""" % val + AFTER
    pcbway = ('' if board_geom.VERIFIED else DO_NOT_ORDER) + """# Ordering at PCBWay

Files in this folder, all from `tools/export.py`, checked by `tools/audit/check_fab.py`:

- `%(prj)s-gerbers.zip`: gerbers + Excellon drill (no order-number text).
- `BOM-PCBWay.csv`: Line#, Qty, Designator, MPN, Manufacturer, Description, Package, Type,
  the LCSC code for reference, Notes.
- `Centroid-PCBWay.csv`: KiCad's own centers and rotations (PCBWay places by our footprints and
  the assembly drawing; never the JLC-corrected CPL).
- `Assembly-top.pdf`, `Assembly-bottom.pdf`: references and pin-1 marks on the outline; the bottom drawing (seen
  from below) is J1's.

""" % val + common + """### PCBWay specifics

1. PCB: the options above; ask for **hard gold fingers with a 45 degree bevel** on the tab's edge only, 6 layers,
   via-in-pad filled and capped.
2. Assembly: **turnkey**, SMD top side plus three through-hole parts (%(tht)s; J1 on the bottom side), the quantity
   you need. PCBWay sources every line by MPN.
3. Upload `BOM-PCBWay.csv` (its Type column marks the three through-hole lines and the USB-C as Hybrid), `Centroid-PCBWay.csv`,
   `Assembly-top.pdf` and `Assembly-bottom.pdf`.
4. In the order notes: "ZX Spectrum expansion card: hard gold fingers, 45 degree bevel on the finger tab's edge
   only. J1 (ER60BGFBK) goes on the BOTTOM side. Do not fit the DNP parts (%(dnp)s). Check the orientation of
   the ICs and the polarity of the LEDs against Assembly-top.pdf:
""" % val + look + """"

""" % val + AFTER
    open(os.path.join(JOUT, 'ORDER-JLCPCB.md'), 'w').write(jlc)
    open(os.path.join(POUT, 'ORDER-PCBWay.md'), 'w').write(pcbway)


def positions():
    pos = tmp('pos.csv')
    run('kicad-cli', 'pcb', 'export', 'pos', '--format', 'csv', '--units', 'mm', '--side', 'both',
        '--exclude-dnp', '-o', pos, PCB)
    return list(csv.DictReader(open(pos)))


def cpl(bom_refs, rows):
    seen, low = set(), set()
    with open(os.path.join(JOUT, 'CPL-JLCPCB.csv'), 'w', newline='') as handle:
        width = csv.writer(handle)
        width.writerow(['Designator', 'Mid X', 'Mid Y', 'Layer', 'Rotation'])
        for row in rows:
            ref = row['Ref']
            if ref not in bom_refs:
                continue
            rot = float(row['Rot'])
            part = design.BY_REF[ref]
            fpname = part.footprint.split(':')[1]
            if (fpname, part.lcsc) not in JLC:
                raise SystemExit('no JLC rotation/offset measured for %s %s' % (fpname, part.lcsc))
            corr, (delta_x, delta_y), conf = JLC[(fpname, part.lcsc)]
            if conf.startswith('low'):
                low.add(ref)
            if row['Side'] != 'top':
                # J1 only: a through-hole socket under the board, hand-fitted (THT assembly) by its pin-1 mark; its
                # lands are its EasyEDA footprint's own (no correction), so KiCad's bottom-side placement goes as is
                if part.key != 'J_ZX' or corr or delta_x or delta_y:
                    raise SystemExit('%s is on the bottom: only J1 (no correction) may be' % ref)
                width.writerow([ref, '%.4fmm' % float(row['PosX']), '%.4fmm' % float(row['PosY']), 'Bottom', '%g' % (rot % 360)])
                seen.add(ref)
                continue
            tval = math.radians(rot)
            # the EasyEDA origin, in the .pos frame (Y up): footprint frame +y is down
            xpos = float(row['PosX']) + delta_x * math.cos(tval) + delta_y * math.sin(tval)
            ypos = float(row['PosY']) + delta_x * math.sin(tval) - delta_y * math.cos(tval)
            width.writerow([ref, '%.4fmm' % xpos, '%.4fmm' % ypos, 'Top', '%g' % ((rot + corr) % 360)])
            seen.add(ref)
    missing = bom_refs - seen
    if missing:
        raise SystemExit('BOM parts missing from the placement file: ' + ' '.join(sorted(missing)))
    if low:
        print('CPL: low-confidence rotation for %s (no EasyEDA footprint for its LCSC part): '
              'check it in JLCPCB\'s placement preview' % ' '.join(sorted(low)))
    return len(seen)


def centroid(bom_refs, rows):
    """PCBWay: KiCad's footprint centers and rotations, unmodified (they place by our footprints
    and the assembly drawing)."""
    num = 0
    with open(os.path.join(POUT, 'Centroid-PCBWay.csv'), 'w', newline='') as handle:
        width = csv.writer(handle)
        width.writerow(['Designator', 'Mid X', 'Mid Y', 'Layer', 'Rotation', 'Footprint', 'Value'])
        for row in rows:
            if row['Ref'] not in bom_refs:
                continue
            width.writerow([row['Ref'], '%.4fmm' % float(row['PosX']), '%.4fmm' % float(row['PosY']),
                            'Top' if row['Side'] == 'top' else 'Bottom', '%g' % float(row['Rot']),
                            row['Package'], row['Val']])
            num += 1
    return num


JLC_TEXT = 'JLCJLCJLCJLC'      # JLCPCB prints its order number here ("specify a location" on the order page)


def jlc_board():
    """A copy of the board with the order-number text on the silkscreen of placement.JLC_ORDER's side
    (a clear spot: tools/audit/check_fab.py checks it), for the JLCPCB zip; the board itself while
    placement.JLC_ORDER is None (JLCPCB prints no order numbers since May 2026)."""
    import placement as placement
    from sexpr import parse, dump, Q
    if placement.JLC_ORDER is None:
        return PCB
    (xpos, ypos), height, side = placement.JLC_ORDER
    tree = parse(open(PCB).read())
    eff = ['effects',
           ['font', ['size', height, height], ['thickness', 0.15]]] + ([['justify', 'mirror']] if side == 'B' else [])
    tree.append(['gr_text', Q(JLC_TEXT), ['at', xpos, ypos, 0], ['layer', Q('%s.SilkS' % side)],
                 ['uuid', Q('6a1c0000-0000-4000-8000-0000000a2001')], eff])
    dval = tmp('jlc-board')                      # same file name as the board, so the plot names match
    os.makedirs(dval, exist_ok=True)
    fname = os.path.join(dval, design.PROJECT + '.kicad_pcb')
    open(fname, 'w').write(dump(tree) + '\n')
    for ext in ('.kicad_pro', '.kicad_dru'):     # the board's own rules travel with the copy
        shutil.copy(os.path.join(PRJ, design.PROJECT + ext), os.path.join(dval, design.PROJECT + ext))
    return fname


GERBER_LAYERS = 'F.Cu,In1.Cu,In2.Cu,In3.Cu,In4.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts'


def gerbers():
    gitem = tmp('gerbers')
    shutil.rmtree(gitem, ignore_errors=True)
    os.makedirs(gitem)
    jlc_board2 = jlc_board()
    # --check-zones: refill if the saved fills are stale (tools/fill_zones.py should already have)
    run('kicad-cli', 'pcb', 'export', 'gerbers', '--layers', GERBER_LAYERS, '--subtract-soldermask',
        '--no-protel-ext', '--check-zones', '-o', gitem + '/', jlc_board2)
    run('kicad-cli', 'pcb', 'export', 'drill', '--format', 'excellon', '--excellon-separate-th',
        '--generate-map', '--map-format', 'gerberx2', '-o', gitem + '/', jlc_board2)
    zipf = os.path.join(JOUT, design.PROJECT + '-gerbers.zip')
    with zipfile.ZipFile(zipf, 'w', zipfile.ZIP_DEFLATED) as zpos:
        for fname in sorted(os.listdir(gitem)):
            zpos.writestr(fname, open(os.path.join(gitem, fname), 'rb').read())
    shutil.rmtree(gitem)
    # the PCBWay set: the board itself (no order-number text)
    run('kicad-cli', 'pcb', 'export', 'gerbers', '--layers', GERBER_LAYERS, '--subtract-soldermask',
        '--no-protel-ext', '--check-zones', '-o', gitem + '/', PCB)
    run('kicad-cli', 'pcb', 'export', 'drill', '--format', 'excellon', '--excellon-separate-th',
        '--generate-map', '--map-format', 'gerberx2', '-o', gitem + '/', PCB)
    zip_path = os.path.join(POUT, design.PROJECT + '-gerbers.zip')
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zpos:
        for fname in sorted(os.listdir(gitem)):
            zpos.writestr(fname, open(os.path.join(gitem, fname), 'rb').read())
    shutil.rmtree(gitem)
    if jlc_board2 != PCB:
        shutil.rmtree(os.path.dirname(jlc_board2))
    return zipf


def assembly():
    for out in (os.path.join(DOCS, 'assembly-top.pdf'), os.path.join(POUT, 'Assembly-top.pdf')):
        run('kicad-cli', 'pcb', 'export', 'pdf', '--layers', 'F.Fab,F.SilkS,Edge.Cuts', '--mode-single',
            '--include-border-title', '-o', out, PCB)
    # J1 sits on the underside: its own drawing, seen from below (mirrored)
    for out in (os.path.join(DOCS, 'assembly-bottom.pdf'), os.path.join(POUT, 'Assembly-bottom.pdf')):
        run('kicad-cli', 'pcb', 'export', 'pdf', '--layers', 'B.Fab,B.SilkS,Edge.Cuts', '--mode-single', '--mirror',
            '--include-border-title', '-o', out, PCB)


def sch_docs():
    os.makedirs(DOCS, exist_ok=True)
    run('kicad-cli', 'sch', 'export', 'pdf', '-o', os.path.join(DOCS, design.PROJECT + '-schematic.pdf'), SCH)


def pcb_docs():
    run('kicad-cli', 'pcb', 'export', 'svg', '--layers', 'F.Cu,F.SilkS,F.Mask,Edge.Cuts', '--mode-single',
        '--fit-page-to-board', '-o', os.path.join(DOCS, 'layout-front.svg'), PCB)
    run('kicad-cli', 'pcb', 'export', 'svg', '--layers', 'B.Cu,B.SilkS,B.Mask,Edge.Cuts', '--mode-single',
        '--mirror', '--fit-page-to-board', '-o', os.path.join(DOCS, 'layout-back.svg'), PCB)
    for side, fname in (('top', 'board-top.png'), ('bottom', 'board-bottom.png')):
        run('kicad-cli', 'pcb', 'render', '--side', side, '--width', '1600', '--height', '1250',
            '--quality', 'high', '--background', 'opaque', '-o', os.path.join(DOCS, fname), PCB)


def main():
    os.makedirs(JOUT, exist_ok=True)
    os.makedirs(POUT, exist_ok=True)
    refs = boms()
    sch_docs()
    if not os.path.exists(PCB):
        print('BOM (%d lines), JLCPCB BOM, schematic PDF written; no %s yet: CPL, gerbers and layout '
              'renders skipped' % (len(groups(False)), os.path.basename(PCB)))
        return
    order_docs()
    rows = positions()
    num = cpl(refs, rows)
    centroid(refs, rows)
    zipf = gerbers()
    assembly()
    pcb_docs()
    print('BOM (%d lines): %d placed refs; JLC CPL: %d rows; %s%s' % (
        len(groups(False)), len(refs), num, os.path.relpath(zipf, PRJ),
        '' if board_geom.VERIFIED else '  [J1 not verified: DO NOT ORDER]'))


if __name__ == '__main__':
    main()
