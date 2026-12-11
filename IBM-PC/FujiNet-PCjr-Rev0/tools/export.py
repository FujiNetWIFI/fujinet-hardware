#!/usr/bin/env python3
"""Fabrication + documentation outputs for FujiNet-PCjr Rev0, for JLCPCB and for PCBWay.

Always (from the schematic / design.py):
  FujiNet-PCjr-Rev0-BOM.csv            full BOM with MPN, manufacturer, LCSC and description (DNP flagged)
  exports/jlcpcb/BOM-JLCPCB.csv                Comment,Designator,Footprint,LCSC Part # (no DNP / no-BOM parts;
                                               the consigned J1 pair by MPN)
  exports/pcbway/BOM-PCBWay.csv                Line#,Qty,Designator,MPN,Manufacturer,Description,Package,Type
  docs/FujiNet-PCjr-Rev0-schematic.pdf

Once FujiNet-PCjr-Rev0.kicad_pcb exists:
  exports/jlcpcb/CPL-JLCPCB.csv                Designator,Mid X,Mid Y,Layer,Rotation (JLC-corrected;
                                               the consigned J1 pair at J1's pins)
  exports/jlcpcb/FujiNet-PCjr-Rev0-gerbers.zip   gerbers + Excellon (no order-number text: JLCPCB dropped it in May 2026)
  exports/jlcpcb/ORDER-JLCPCB.md               the order, step by step, numbers from the board
  exports/pcbway/Centroid-PCBWay.csv           Designator,Mid X,Mid Y,Layer,Rotation (KiCad's own)
  exports/pcbway/FujiNet-PCjr-Rev0-gerbers.zip   the same gerbers
  exports/pcbway/Assembly-top.pdf              F.Fab + F.Silkscreen + outline: references, pin 1
  exports/pcbway/ORDER-PCBWay.md
  docs/assembly-top.pdf, docs/layout-front.svg, docs/layout-back.svg, docs/board-top.png, docs/board-bottom.png

While tools/board_geom.VERIFIED is False the ORDER files open with DO NOT ORDER and
tools/audit/check_fab.py fails (it is True: tools/audit/edge_pinout.py checks the I/O channel against the
PCjr pinout from three sources).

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
import design as D
import board_geom as EG

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.dirname(HERE)
PCB = os.path.join(PRJ, D.PROJECT + '.kicad_pcb')
SCH = os.path.join(PRJ, D.PROJECT + '.kicad_sch')
JOUT = os.path.join(PRJ, 'exports', 'jlcpcb')
POUT = os.path.join(PRJ, 'exports', 'pcbway')
DOCS = os.path.join(PRJ, 'docs')

JLC = {}     # (footprint, LCSC) -> (rotation correction deg, origin offset (dx, dy) mm in the footprint frame, confidence)
for _e in json.load(open(os.path.join(HERE, 'audit', 'jlc', 'jlc_rotations.json'))):
    JLC[(_e['footprint'], _e['lcsc'])] = (_e['rotation_correction_deg'], tuple(_e['origin_offset_mm']),
                                          _e.get('confidence', ''))
ref_key = lambda r: (re.sub(r'\d', '', r), int(re.sub(r'\D', '', r) or 0))


def run(*a):
    r = subprocess.run(a, capture_output=True, text=True)
    if r.returncode:
        sys.stderr.write(r.stdout + r.stderr)
        raise SystemExit('failed: ' + ' '.join(a))
    return r.stdout


def groups(bom_only):
    g = {}
    for p in D.PARTS:
        if bom_only and (not p.bom or p.dnp):
            continue
        k = (p.value, p.footprint, p.mpn, p.lcsc, p.dnp)
        g.setdefault(k, []).append(p)
    return sorted(g.items(), key=lambda kv: ref_key(min((p.ref for p in kv[1]), key=ref_key)))


def boms():
    with open(os.path.join(PRJ, D.PROJECT + '-BOM.csv'), 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['Qty', 'References', 'Value', 'Footprint', 'MPN', 'Manufacturer', 'LCSC', 'Description', 'Notes'])
        for (val, fp, mpn, lcsc, dnp), ps in groups(False):
            refs = sorted((p.ref for p in ps), key=ref_key)
            note = 'DNP' if dnp else ('not in BOM' if not ps[0].bom else '')
            descs = sorted({p.desc for p in ps})
            desc = descs[0] if len(descs) == 1 else {'C': 'capacitor', 'R': 'resistor', 'SW': 'push button',
                                                       'D': 'diode', 'TP': 'test pad'}.get(
                ps[0].prefix, ps[0].prefix) + ' (several uses: see schematic)'
            w.writerow([len(ps), ' '.join(refs), val, fp.split(':')[-1], mpn, ps[0].mfr, lcsc, desc, note])
    with open(os.path.join(JOUT, 'BOM-JLCPCB.csv'), 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['Comment', 'Designator', 'Footprint', 'LCSC Part #'])
        for (val, fp, mpn, lcsc, dnp), ps in groups(True):
            if not lcsc:
                raise SystemExit('no LCSC code for ' + ps[0].ref)
            w.writerow([val, ','.join(sorted((p.ref for p in ps), key=ref_key)), fp.split(':')[-1], lcsc])
        # the consigned J1 pair: JLCPCB matches these by MPN (the Comment), there is no LCSC code
        edge = D.BY_KEY['J_ISA']
        for suffix, mpn, side, what in D.CONSIGNED:
            w.writerow([mpn, edge.ref + suffix, edge.footprint.split(':')[-1], ''])
    with open(os.path.join(POUT, 'BOM-PCBWay.csv'), 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['Line#', 'Qty', 'Designator', 'MPN', 'Manufacturer', 'Description', 'Package', 'Type',
                    'LCSC (reference)', 'Notes'])
        line = 0
        for (val, fp, mpn, lcsc, dnp), ps in groups(True):
            if not (mpn and ps[0].mfr):
                raise SystemExit('no MPN / manufacturer for ' + ps[0].ref)
            line += 1
            w.writerow([line, len(ps), ','.join(sorted((p.ref for p in ps), key=ref_key)), mpn, ps[0].mfr,
                        pcbway_desc(val, fp, ps), fp.split(':')[-1], 'SMD',
                        lcsc, NOTES.get(mpn, '')])
    return {p.ref for p in D.PARTS if p.bom and not p.dnp}


KIND = {'R': 'Resistor', 'RN': 'Resistor array', 'C': 'Capacitor', 'L': 'Inductor', 'Y': 'Crystal',
        'SW': 'Tactile switch', 'J': 'Connector'}
# PCBWay BOM notes, by MPN
NOTES = {'RP2354B': 'Raspberry Pi RP2354B, QFN-80 10x10, 0.4 mm pitch (RP2350B + 2 MB flash in the package)',
         'SN74CB3T3245PWR': 'CB3T required: FET bus switch with 5 V-tolerant level shifting and Ioff (not CBT / CBTLV)',
         'SN74AHCT1G125DBVR': 'AHCT required (TTL-level input at 5 V)',
         'ESP32-S3-WROOM-1-N16R8': 'the PCB-antenna version, 16 MB flash + 8 MB PSRAM',
         'AOTA-B201610S3R3-101-T': 'the inductor the RP2350 datasheet specifies for its core regulator; '
                                   'TDK VLS201610HBX-3R3M-1 is the only accepted alternate'}


def pcbway_desc(val, fp, ps):
    """A line's description for PCBWay's sourcing: what the part is (kind, value, package), and its
    function only when every designator on the line shares it."""
    pkg = re.sub(r'_\d+Metric$', '', fp.split(':')[1])
    kind = KIND.get(ps[0].prefix)
    head = '%s %s %s' % (kind, val, pkg) if kind else '%s %s' % (val, pkg)
    descs = {p.desc for p in ps}
    return head + ('; ' + ps[0].desc if len(descs) == 1 and ps[0].desc else '')


def fab_numbers():
    """What the fab needs to know, read from the board itself: outline size, the narrowest track,
    the smallest via."""
    from sexpr import parse, find, findall
    t = parse(open(PCB).read())
    xs, ys = [], []
    for g in findall(t, 'gr_line') + findall(t, 'gr_rect') + findall(t, 'gr_arc'):
        if find(g, 'layer')[1] in ('Edge.Cuts', '"Edge.Cuts"'):
            for k in ('start', 'end', 'mid'):
                e = find(g, k)
                if e:
                    xs.append(float(e[1]))
                    ys.append(float(e[2]))
    widths = [float(find(s_, 'width')[1]) for s_ in findall(t, 'segment')]
    vias = [(float(find(v, 'size')[1]), float(find(v, 'drill')[1])) for v in findall(t, 'via')]
    rules = json.load(open(os.path.join(PRJ, D.PROJECT + '.kicad_pro')))['board']['design_settings']['rules']
    return dict(w=max(xs) - min(xs), h=max(ys) - min(ys), track=min(widths), via=min(vias),
                nvia=len(vias), clear=rules['min_clearance'], thick=EG.THICKNESS)


DO_NOT_ORDER = """> **DO NOT ORDER YET.** `tools/board_geom.VERIFIED` is False: the card edge no longer matches the pinout
> `tools/audit/edge_pinout.py` checks it against. `tools/audit/check_fab.py` fails until it does.

"""

BUY = """## Not assembled: fit or buy these

| Part | What | Notes |
|---|---|---|
| J1, the I/O channel | AMP **532771-2** (receptacle, on the back: toward the PCjr) + AMP **532773-2** (pin shroud, on the front: the next sidecar), pressed together through the board | obsolete: State Electronics / connectorpeople.com stock (the jr-IDE's source); hand-solder after assembly; the receptacle's key faces the bottom edge |
| Case | `case/` (two printed halves, M3 x 8 screws) | JLC3DP / any FDM printer |
"""

BUY_JLC = """## Not assembled: buy these

| Part | What | Notes |
|---|---|---|
| Case | `case/` (two printed halves, M3 x 8 screws) | JLC3DP / any FDM printer |

## Consigned: %(edge)s, the I/O channel

JLCPCB stocks neither AMP part (both obsolete), but it fits them if you send them (a consignment, JLCPCB's
[overseas consignment guide](https://jlcpcb.com/help/article/How-to-consign-parts-to-JLCPCB)). The BOM and CPL
carry them as two rows on %(edge)s's 60 pins:

| Row | Part | Side |
|---|---|---|
%(rows)s
1. **Buy** six of each from The Connector People (connectorpeople.com): 532771-2 sells in sixes, and JLCPCB wants
   spares for attrition. Ask them to ship straight to the address JLCPCB gives in step 2 (their listing does not
   say whether they ship abroad).
2. **Consign:** JLCPCB, My Parts Lib, Consign Parts. JLCPCB approves the shipment, then shows its Hong Kong
   warehouse address; enter the tracking number. Fees: 2%% handling (USD 10 minimum per shipment); the import duty
   and VAT are a deposit, refunded once the parts are used. Order the PCBA after both parts show In Warehouse.
3. **BOM step:** %(cons)s have no LCSC code: match each to its consigned part by MPN (the Comment column).
4. **Order remark:** "%(cons)s are one AMP pass-through pair at %(edge)s, consigned: the 532771-2 receptacle on the
   bottom side, its key toward the bottom edge; the 532773-2 shroud on the top side, pressed onto the receptacle's
   pins through the board; hand-soldered."
"""


def order_docs():
    """exports/jlcpcb/ORDER-JLCPCB.md and exports/pcbway/ORDER-PCBWay.md: the order, step by step, with the
    references from design.py and the numbers from the board."""
    k = D.KEY
    rs = lambda *keys: ', '.join(sorted((k[x] for x in keys), key=ref_key))
    dnp = ', '.join(sorted((p.ref for p in D.PARTS if p.bom and p.dnp), key=ref_key)) or 'none'
    f = fab_numbers()
    src = os.path.join(DOCS, 'sourcing.md')
    stock = (open(src).readline().strip('# \n').split('(')[-1].rstrip(')') if os.path.exists(src) else 'build day')
    n_parts = len([p for p in D.PARTS if p.bom and not p.dnp])
    v = dict(prj=D.PROJECT, thick=f['thick'], stock=stock, w=f['w'], h=f['h'],
             track=f['track'], clear=f['clear'], vd=f['via'][1], vp=f['via'][0], n=n_parts, dnp=dnp,
             rp=k['U_RP'], ldo=k['U_LDO'], s3=k['U_S3'], buck=k['U_BUCK'], uart=k['U_UART'], mux=k['U_MUX'],
             esd=k['U_ESD'], auto=k['U_AUTOPROG'], rst=k['D_RST'], sd=k['J_SD'], ws=k['D_WS'], lbuf=k['U_LEDBUF'],
             edge=k['J_ISA'], dip=k['SW_DIP'], sw=rs('U_SWD', 'U_SWC', 'U_SWH', 'U_SWM', 'U_SWL'),
             jp=rs('JP_RDY', 'JP_IRQ2', 'JP_IRQ7'),
             ntp=len([p for p in D.PARTS if p.prefix == 'TP']),
             usb=k['J_USB'], y=k['Y_RP'], led=k['D_LED'], l=k['L_RP'],
             corner=rs('C_VREGIN', 'C_DVBULK', 'C_AVDD', 'R_AVDD', 'R_USBP', 'R_USBM', 'C_OTP'))
    common = """## Before ordering (VERIFY)

1. **The I/O channel.** `tools/audit/edge_pinout.py` passes: every pin against the PCjr Technical Reference (p.2-22
   and p.3-104), the PCjr adapter Rev0's table, the rows 11.43 / 8.89 mm above the bottom edge (the adapter's,
   the jr-IDE's).
2. **Stock** (`python3 tools/audit/sourcing.py` re-reads it; `docs/sourcing.md`, %(stock)s). The RP2350 core
   inductor %(l)s, AOTA-B201610S3R3-101-T (C42411119), swings between in stock and none; its alternate is TDK
   VLS201610HBX-3R3M-1 (C695624). The bus switches %(sw)s, SN74CB3T3245PWR (C15298): five per card.
3. **The hooks** %(jp)s are solder jumpers that ship OPEN: leave them open (the firmware drives neither).
4. **The AMP pair's names.** The Connector People lists 532771-2 as "box w/actn pin shroud" and 532773-2 as
   "stacking box 60 pos assy", the reverse of the receptacle / shroud roles given here: check TE's drawings, and
   fit one pair to a PCjr and the case, before buying more.

## Board options

| Option | Value |
|---|---|
| Layers | 4 (stack-up JLC04161H-7628: F.Cu, In1 GND, In2 +3V3 with +3V3_RP / +5V islands, B.Cu) |
| Size | %(w).2f x %(h).2f mm, rounded corners, four 3.2 mm NPTH (M3, the case) |
| Thickness | %(thick).1f mm |
| Surface finish | ENIG (the RP2354B's 0.4 mm-pitch QFN wants a flat finish) |
| Gold fingers | no |
| Minimum track / clearance | %(track).2f mm / %(clear).2f mm (the RP2354B's 0.4 mm pitch); smallest via %(vd).2f mm drill / %(vp).2f mm pad (Raspberry Pi's regulator corner) |
| Via in pad | the 3 x 3 vias in the RP2354B's and the CP2102N's exposed pads: plain, tented from B.Cu (no filling needed) |
| Solder mask / silkscreen | any colour; white silk on green or black |
| Edge rails | if the fab adds them: on the bottom edge only, never on the top (the antenna) or the east / west edges |

""" % v
    cons_rows = consigned()
    v['cons'] = ' and '.join(row['ref'] for row in cons_rows)
    v['rows'] = ''.join('| %s | AMP %s, %s | %s |\n' % (row['ref'], row['mpn'], row['what'], row['side'])
                        for row in cons_rows)
    look = """   - %(rp)s (RP2354B, QFN-80), %(sw)s (SN74CB3T3245, TSSOP-20, pin 1 to the lower left: the A side faces the
     I/O channel), %(s3)s (ESP32-S3-WROOM-1: the antenna at the top edge), %(mux)s (TPS2116, SOT-583), %(ldo)s
     (AP2112K, SOT-23-5), %(buck)s (TLV62569, SOT-23-5), %(lbuf)s (74AHCT1G125, SOT-23-5), %(uart)s (CP2102N,
     QFN-28), %(esd)s (USBLC6, SOT-23-6), %(auto)s (UMH3N), %(rst)s (BAT54C), %(usb)s (USB-C, its mouth at the
     east edge), %(sd)s (microSD: the card slot at the east edge), %(dip)s (6-way DIP switch: its ON mark
     east, toward pins 7-12), %(y)s (crystal): pin 1 / orientation against the silkscreen.
   - %(led)s (red LED), %(ws)s (SK6812SIDE-A: the lens flush with the west edge): polarity / pin 1.
   - The regulator corner beside the RP2354B: %(l)s (AOTA 2016), %(corner)s (0402, Raspberry Pi's
     minimal-design land pattern).""" % v
    jlc = ('' if EG.VERIFIED else DO_NOT_ORDER) + """# Ordering at JLCPCB

Files in this folder, all from `tools/export.py`, checked by `tools/audit/check_fab.py` and
`tools/audit/check_gerbers.py`:

- `%(prj)s-gerbers.zip`: gerbers + Excellon drill. No order-number text: JLCPCB stopped printing order
  numbers in May 2026, so leave **Mark on PCB** at its default, **Remove Mark**.
- `BOM-JLCPCB.csv`: Comment, Designator, Footprint, LCSC Part #.
- `CPL-JLCPCB.csv`: positions and rotations corrected to each LCSC part's EasyEDA footprint
  (`tools/audit/jlc/`, measured pad by pad).

""" % v + common + BUY_JLC % v + """
## Assembly

Top side SMD: %(n)d parts per board. Plus %(edge)s, the AMP pass-through pair, consigned and hand-soldered as
%(cons)s (above). The %(ntp)d test pads and the three solder jumpers are bare copper. (No logic-analyser header:
probe the bus at the pass-through shroud.)

1. Upload the zip; set the options above.
2. **PCB Assembly: Standard** (Economic PCBA stops at 0.5 mm pitch; the RP2354B is 0.4 mm), top side. 2 or 5 of
   the 5 boards. The CPL's one Bottom row is the hand-soldered receptacle, not bottom-side SMT: if the page asks
   for double-sided assembly because of it, keep top side and say so in the remark.
3. Upload `BOM-JLCPCB.csv` and `CPL-JLCPCB.csv`. Every line should match its LCSC part, and %(cons)s their
   consigned parts; the extended parts add JLC's per-part loading fee.
4. **Placement preview, before paying:**
""" % v + look + """
   - %(cons)s have no EasyEDA footprint, so the preview shows nothing there: the remark places them.
5. DFM: the USB-C shell and the side LED's lens reach the board edge on purpose.
""" % v
    pcbway = ('' if EG.VERIFIED else DO_NOT_ORDER) + """# Ordering at PCBWay

Files in this folder, all from `tools/export.py`, checked by `tools/audit/check_fab.py`:

- `%(prj)s-gerbers.zip`: gerbers + Excellon drill (no order-number text).
- `BOM-PCBWay.csv`: Line#, Qty, Designator, MPN, Manufacturer, Description, Package, Type,
  the LCSC code for reference, Notes.
- `Centroid-PCBWay.csv`: KiCad's own centres and rotations (PCBWay places by our footprints and
  the assembly drawing; never the JLC-corrected CPL).
- `Assembly-top.pdf`: references and pin-1 marks on the outline.

""" % v + common + BUY + "\n" + """### PCBWay specifics

1. PCB: the options above.
2. Assembly: **turnkey**, top side, SMD only, the quantity you need. PCBWay sources every line by MPN. Leave %(edge)s
   (the AMP pair) unfitted unless PCBWay can source 532771-2 and 532773-2.
3. Upload `BOM-PCBWay.csv`, `Centroid-PCBWay.csv` and `Assembly-top.pdf`.
4. In the order notes: "Do not fit J1 (the AMP pair, fitted by hand); leave the solder jumpers (%(jp)s) open.
   Check the orientation of the ICs and the polarity of the LEDs against Assembly-top.pdf:
""" % v + look + """"
""" % v
    open(os.path.join(JOUT, 'ORDER-JLCPCB.md'), 'w').write(jlc)
    open(os.path.join(POUT, 'ORDER-PCBWay.md'), 'w').write(pcbway)


def positions():
    pos = tmp('pos.csv')
    run('kicad-cli', 'pcb', 'export', 'pos', '--format', 'csv', '--units', 'mm', '--side', 'both',
        '--exclude-dnp', '-o', pos, PCB)
    return list(csv.DictReader(open(pos)))


def consigned():
    """design.CONSIGNED as JLC CPL rows: J1's reference plus the suffix, at the centre of J1's 60 pins in the .pos
    frame (y up), at J1's rotation, on the part's side."""
    from sexpr import parse, find, findall
    edge = D.BY_KEY['J_ISA']
    node = next(item for item in findall(parse(open(PCB).read()), 'footprint')
                if any(str(prop[1]) == 'Reference' and str(prop[2]) == edge.ref for prop in findall(item, 'property')))
    anchor = find(node, 'at')
    origin_x, origin_y = float(anchor[1]), float(anchor[2])
    rot = float(anchor[3]) if len(anchor) > 3 else 0.0
    turn = math.radians(-rot)
    spots = [find(pad, 'at') for pad in findall(node, 'pad') if str(pad[1]) in edge.pins]
    if len(spots) != len(edge.pins):
        raise SystemExit('%s: %d of its %d pins found on the board' % (edge.ref, len(spots), len(edge.pins)))
    pin_xs = [origin_x + float(spot[1]) * math.cos(turn) - float(spot[2]) * math.sin(turn) for spot in spots]
    pin_ys = [origin_y + float(spot[1]) * math.sin(turn) + float(spot[2]) * math.cos(turn) for spot in spots]
    mid_x, mid_y = (min(pin_xs) + max(pin_xs)) / 2, (min(pin_ys) + max(pin_ys)) / 2
    return [dict(ref=edge.ref + suffix, mpn=mpn, side=side, what=what, x=mid_x, y=-mid_y, rot=rot)
            for suffix, mpn, side, what in D.CONSIGNED]


def cpl(bom_refs, rows):
    seen, low = set(), set()
    with open(os.path.join(JOUT, 'CPL-JLCPCB.csv'), 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['Designator', 'Mid X', 'Mid Y', 'Layer', 'Rotation'])
        for r in rows:
            ref = r['Ref']
            if ref not in bom_refs:
                continue
            rot = float(r['Rot'])
            part = D.BY_REF[ref]
            fpname = part.footprint.split(':')[1]
            if (fpname, part.lcsc) not in JLC:
                raise SystemExit('no JLC rotation/offset measured for %s %s' % (fpname, part.lcsc))
            corr, (dx, dy), conf = JLC[(fpname, part.lcsc)]
            if conf.startswith('low'):
                low.add(ref)
            if r['Side'] != 'top':
                raise SystemExit('%s is on the bottom: the measured corrections are for top-side parts' % ref)
            t = math.radians(rot)
            # the EasyEDA origin, in the .pos frame (Y up): footprint frame +y is down
            x = float(r['PosX']) + dx * math.cos(t) + dy * math.sin(t)
            y = float(r['PosY']) + dx * math.sin(t) - dy * math.cos(t)
            w.writerow([ref, '%.4fmm' % x, '%.4fmm' % y, 'Top', '%g' % ((rot + corr) % 360)])
            seen.add(ref)
        # the consigned J1 pair: no EasyEDA footprint to correct to, so the centre of J1's pins, J1's rotation
        for row in consigned():
            w.writerow([row['ref'], '%.4fmm' % row['x'], '%.4fmm' % row['y'], row['side'], '%g' % row['rot']])
            seen.add(row['ref'])
    missing = bom_refs - seen
    if missing:
        raise SystemExit('BOM parts missing from the placement file: ' + ' '.join(sorted(missing)))
    if low:
        print('CPL: low-confidence rotation for %s (no EasyEDA footprint for its LCSC part): '
              'check it in JLCPCB\'s placement preview' % ' '.join(sorted(low)))
    return len(seen)


def centroid(bom_refs, rows):
    """PCBWay: KiCad's footprint centres and rotations, unmodified (they place by our footprints
    and the assembly drawing)."""
    n = 0
    with open(os.path.join(POUT, 'Centroid-PCBWay.csv'), 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['Designator', 'Mid X', 'Mid Y', 'Layer', 'Rotation', 'Footprint', 'Value'])
        for r in rows:
            if r['Ref'] not in bom_refs:
                continue
            w.writerow([r['Ref'], '%.4fmm' % float(r['PosX']), '%.4fmm' % float(r['PosY']),
                        'Top' if r['Side'] == 'top' else 'Bottom', '%g' % float(r['Rot']),
                        r['Package'], r['Val']])
            n += 1
    return n


JLC_TEXT = 'JLCJLCJLCJLC'      # JLCPCB prints its order number here ("specify a location" on the order page)


def jlc_board():
    """A copy of the board with the order-number text on the silkscreen of placement.JLC_ORDER's side
    (a clear spot: tools/audit/check_fab.py checks it), for the JLCPCB zip; the board itself while
    placement.JLC_ORDER is None (JLCPCB prints no order numbers since May 2026)."""
    import placement as PL
    from sexpr import parse, dump, Q
    if PL.JLC_ORDER is None:
        return PCB
    (x, y), h, side = PL.JLC_ORDER
    t = parse(open(PCB).read())
    eff = ['effects', ['font', ['size', h, h], ['thickness', 0.15]]] + ([['justify', 'mirror']] if side == 'B' else [])
    t.append(['gr_text', Q(JLC_TEXT), ['at', x, y, 0], ['layer', Q('%s.SilkS' % side)],
              ['uuid', Q('6a1c0000-0000-4000-8000-0000000a2001')], eff])
    d = tmp('jlc-board')                      # same file name as the board, so the plot names match
    os.makedirs(d, exist_ok=True)
    fn = os.path.join(d, D.PROJECT + '.kicad_pcb')
    open(fn, 'w').write(dump(t) + '\n')
    for ext in ('.kicad_pro', '.kicad_dru'):     # the board's own rules travel with the copy
        shutil.copy(os.path.join(PRJ, D.PROJECT + ext), os.path.join(d, D.PROJECT + ext))
    return fn


GERBER_LAYERS = 'F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts'


def gerbers():
    g = tmp('gerbers')
    shutil.rmtree(g, ignore_errors=True)
    os.makedirs(g)
    jb = jlc_board()
    # --check-zones: refill if the saved fills are stale (tools/fill_zones.py should already have)
    run('kicad-cli', 'pcb', 'export', 'gerbers', '--layers', GERBER_LAYERS, '--subtract-soldermask',
        '--no-protel-ext', '--check-zones', '-o', g + '/', jb)
    run('kicad-cli', 'pcb', 'export', 'drill', '--format', 'excellon', '--excellon-separate-th',
        '--generate-map', '--map-format', 'gerberx2', '-o', g + '/', jb)
    zf = os.path.join(JOUT, D.PROJECT + '-gerbers.zip')
    with zipfile.ZipFile(zf, 'w', zipfile.ZIP_DEFLATED) as z:
        for fn in sorted(os.listdir(g)):
            z.writestr(fn, open(os.path.join(g, fn), 'rb').read())
    shutil.rmtree(g)
    # the PCBWay set: the board itself (no order-number text)
    run('kicad-cli', 'pcb', 'export', 'gerbers', '--layers', GERBER_LAYERS, '--subtract-soldermask',
        '--no-protel-ext', '--check-zones', '-o', g + '/', PCB)
    run('kicad-cli', 'pcb', 'export', 'drill', '--format', 'excellon', '--excellon-separate-th',
        '--generate-map', '--map-format', 'gerberx2', '-o', g + '/', PCB)
    zp = os.path.join(POUT, D.PROJECT + '-gerbers.zip')
    with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED) as z:
        for fn in sorted(os.listdir(g)):
            z.writestr(fn, open(os.path.join(g, fn), 'rb').read())
    shutil.rmtree(g)
    if jb != PCB:
        shutil.rmtree(os.path.dirname(jb))
    return zf


def assembly():
    for out in (os.path.join(DOCS, 'assembly-top.pdf'), os.path.join(POUT, 'Assembly-top.pdf')):
        run('kicad-cli', 'pcb', 'export', 'pdf', '--layers', 'F.Fab,F.SilkS,Edge.Cuts', '--mode-single',
            '--include-border-title', '-o', out, PCB)


def sch_docs():
    os.makedirs(DOCS, exist_ok=True)
    run('kicad-cli', 'sch', 'export', 'pdf', '-o', os.path.join(DOCS, D.PROJECT + '-schematic.pdf'), SCH)


def pcb_docs():
    run('kicad-cli', 'pcb', 'export', 'svg', '--layers', 'F.Cu,F.SilkS,F.Mask,Edge.Cuts', '--mode-single',
        '--fit-page-to-board', '-o', os.path.join(DOCS, 'layout-front.svg'), PCB)
    run('kicad-cli', 'pcb', 'export', 'svg', '--layers', 'B.Cu,B.SilkS,B.Mask,Edge.Cuts', '--mode-single',
        '--mirror', '--fit-page-to-board', '-o', os.path.join(DOCS, 'layout-back.svg'), PCB)
    for side, fn in (('top', 'board-top.png'), ('bottom', 'board-bottom.png')):
        run('kicad-cli', 'pcb', 'render', '--side', side, '--width', '1600', '--height', '1250',
            '--quality', 'high', '--background', 'opaque', '-o', os.path.join(DOCS, fn), PCB)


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
    n = cpl(refs, rows)
    centroid(refs, rows)
    zf = gerbers()
    assembly()
    pcb_docs()
    print('BOM (%d lines): %d placed refs; JLC CPL: %d rows; %s%s' % (
        len(groups(False)), len(refs), n, os.path.relpath(zf, PRJ),
        '' if EG.VERIFIED else '  [J1 not verified: DO NOT ORDER]'))


if __name__ == '__main__':
    main()
