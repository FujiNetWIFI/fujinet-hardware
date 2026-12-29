#!/usr/bin/env python3
"""Fabrication + documentation outputs for FujiNet-C1P Rev1, for JLCPCB and for PCBWay.

Always (from the schematic / design.py):
  FujiNet-C1P-Rev1-BOM.csv            full BOM with MPN, manufacturer, LCSC and description (DNP flagged)
  exports/jlcpcb/BOM-JLCPCB.csv                Comment,Designator,Footprint,LCSC Part # (no DNP / no-BOM parts)
  exports/pcbway/BOM-PCBWay.csv                Line#,Qty,Designator,MPN,Manufacturer,Description,Package,Type
  docs/FujiNet-C1P-Rev1-schematic.pdf

Once FujiNet-C1P-Rev1.kicad_pcb exists:
  exports/jlcpcb/CPL-JLCPCB.csv                Designator,Mid X,Mid Y,Layer,Rotation (JLC-corrected)
  exports/jlcpcb/FujiNet-C1P-Rev1-gerbers.zip   gerbers + Excellon (no order-number text: JLCPCB dropped it in May 2026)
  exports/jlcpcb/ORDER-JLCPCB.md               the order, step by step, numbers from the board
  exports/pcbway/Centroid-PCBWay.csv           Designator,Mid X,Mid Y,Layer,Rotation (KiCad's own)
  exports/pcbway/FujiNet-C1P-Rev1-gerbers.zip   the same gerbers
  exports/pcbway/Assembly-{top,bottom}.pdf     Fab + Silkscreen + outline: references, pin 1
  exports/pcbway/ORDER-PCBWay.md
  docs/assembly-{top,bottom}.pdf, docs/layout-front.svg, docs/layout-back.svg, docs/board-top.png, docs/board-bottom.png

While tools/board_geom.VERIFIED is False the ORDER files open with DO NOT ORDER and
tools/audit/check_fab.py fails (it is True: tools/audit/j1_pinout.py checks J1 / J2 against the
SAMS 600 / 610 schematics).

CPL rotations and origins: JLCPCB places each part by the EasyEDA footprint of its LCSC code.
tools/audit/jlc/jlc_rotations.json holds, per (footprint, LCSC code), the rotation correction and
the origin offset measured by comparing our footprint with that EasyEDA footprint pad by pad
(tools/audit/jlc/measure_rotations.py); the CPL applies them.  PCBWay places by our footprints and the
assembly drawing: its centroid file is KiCad's own.  Still check the placement preview before paying.
J1 is one footprint but two parts, a 1x20 pin strip per row, both on the bottom: the fab files call them J1A and
J1B (design.fab_refs), each at the middle of its row.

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


fab_list = lambda parts: [name for p in sorted(parts, key=lambda p: ref_key(p.ref)) for name in D.fab_refs(p)]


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
            w.writerow([len(fab_list(ps)), ' '.join(refs), val, fp.split(':')[-1], mpn, ps[0].mfr, lcsc, desc, note])
    with open(os.path.join(JOUT, 'BOM-JLCPCB.csv'), 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['Comment', 'Designator', 'Footprint', 'LCSC Part #'])
        for (val, fp, mpn, lcsc, dnp), ps in groups(True):
            if not lcsc:
                raise SystemExit('no LCSC code for ' + ps[0].ref)
            w.writerow([val, ','.join(fab_list(ps)), fp.split(':')[-1], lcsc])
    with open(os.path.join(POUT, 'BOM-PCBWay.csv'), 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['Line#', 'Qty', 'Designator', 'MPN', 'Manufacturer', 'Description', 'Package', 'Type',
                    'LCSC (reference)', 'Notes'])
        line = 0
        for (val, fp, mpn, lcsc, dnp), ps in groups(True):
            if not (mpn and ps[0].mfr):
                raise SystemExit('no MPN / manufacturer for ' + ps[0].ref)
            line += 1
            w.writerow([line, len(fab_list(ps)), ','.join(fab_list(ps)), mpn, ps[0].mfr,
                        pcbway_desc(val, fp, ps), fp.split(':')[-1], 'THT' if fp.split(':')[-1] in (D.HDR_FP, D.PINS_FP) else 'SMD',
                        lcsc, NOTES.get(mpn, '')])
    return {p.ref for p in D.PARTS if p.bom and not p.dnp}


KIND = {'R': 'Resistor', 'RN': 'Resistor array', 'C': 'Capacitor', 'L': 'Inductor', 'Y': 'Crystal',
        'SW': 'Tactile switch', 'J': 'Connector'}
# PCBWay BOM notes, by MPN
NOTES = {'RP2354B': 'Raspberry Pi RP2354B, QFN-80 10x10, 0.4 mm pitch (RP2350B + 2 MB flash in the package)',
         'SN74LVC245APWR': 'LVC required: 5 V-tolerant inputs at 3.3 V, Ioff (not HC / HCT)',
         'SN74LVC2G17DBVR': 'LVC Schmitt-trigger buffer required: 5 V-tolerant inputs at 3.3 V',
         'SN74LVC1G10DBVR': 'LVC required: 5 V-tolerant inputs at 3.3 V',
         'SN74LVC3G07DCTR': 'open-drain outputs, 5 V-tolerant, Ioff',
         'IC-40P': 'through-hole: 40-pin DIP socket, 15.24 mm (0.6 in) rows, 2.54 mm pitch, notch at the pin 1 end',
         'PZ254-1-20-Z-C': 'through-hole, on the BOTTOM: two 1x20 round machine-pin strips per board, body against the '
                           'bottom, the thin 0.5 mm ends pointing away from the board; hold them square (a DIP-40 plug)',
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


DO_NOT_ORDER = """> **DO NOT ORDER YET.** `tools/board_geom.VERIFIED` is False: J1 no longer matches the pinout
> `tools/audit/j1_pinout.py` checks it against. `tools/audit/check_fab.py` fails until it does.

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
    n_parts = len(fab_list([p for p in D.PARTS if p.bom and not p.dnp]))
    v = dict(prj=D.PROJECT, thick=f['thick'], stock=stock, w=f['w'], h=f['h'],
             track=f['track'], clear=f['clear'], vd=f['via'][1], vp=f['via'][0], n=n_parts, dnp=dnp,
             rp=k['U_RP'], ldo=k['U_LDO'], s3=k['U_S3'], buck=k['U_BUCK'], uart=k['U_UART'],
             esd=k['U_ESD'], auto=k['U_AUTOPROG'], rst=k['D_RST'], sd=k['J_SD'], ws=k['D_WS'],
             hdr=k['J_C1'], hdr2=k['J_C2'], la=k['J_LA'], dip=k['SW_DIP'], fuse=k['F_VBUS'],
             b245=rs('U_AH', 'U_AL', 'U_DB'), g17=k['U_ST'], od=k['U_OD'], oe=k['U_OE'], doe=k['U_DOE'],
             ntp=len([p for p in D.PARTS if p.prefix == 'TP']),
             usb=k['J_USB'], y=k['Y_RP'], led=k['D_LED'], l=k['L_RP'],
             corner=rs('C_VREGIN', 'C_DVBULK', 'C_AVDD', 'R_AVDD', 'R_USBP', 'R_USBM', 'C_OTP'))
    common = """## Before ordering (VERIFY)

1. **J1 / J2.** `tools/audit/j1_pinout.py` passes: every pin against the Challenger 1P's J1 as the SAMS
   600 / 610 schematics show it. `tools/audit/mate_600.py` passes: J1 lies on the 600's own J1, pin for pin.
2. **Stock** (`python3 tools/audit/sourcing.py` re-reads it; `docs/sourcing.md`, %(stock)s). The RP2350
   core inductor %(l)s, AOTA-B201610S3R3-101-T (C42411119), swings between in stock and none; its
   alternate is TDK VLS201610HBX-3R3M-1 (C695624; Raspberry Pi specifies the polarity-marked AOTA).
   %(hdr)s is two HCTL PZ254-1-20-Z-C strips (C5156447) a board. Only a ROUND machine-pin strip will do
   there: square 0.64 mm pins strain the 600's DIP socket. The DIP socket %(hdr2)s is BOOMELE IC-40P (C2332).
3. **No case.** The board has three M3 holes and two 3.8 mm holes over the 600's own.

## Board options

| Option | Value |
|---|---|
| Layers | 4 (stack-up JLC04161H-7628: F.Cu, In1 GND, In2 +5V with +3V3 / +3V3_RP islands, B.Cu) |
| Size | %(w).2f x %(h).2f mm, rounded corners, three 3.2 mm (M3) and two 3.8 mm (6-32) NPTH |
| Thickness | %(thick).1f mm |
| Surface finish | ENIG (the RP2354B's 0.4 mm-pitch QFN wants a flat finish) |
| Gold fingers | no |
| Minimum track / clearance | %(track).2f mm / %(clear).2f mm (the RP2354B's 0.4 mm pitch); smallest via %(vd).2f mm drill / %(vp).2f mm pad (Raspberry Pi's regulator corner) |
| Via in pad | the 3 x 3 vias in the RP2354B's and the CP2102N's exposed pads: plain, tented from B.Cu (no filling needed) |
| Solder mask / silkscreen | any colour; white silk on green or black |
| Edge rails | none needed (126 x 89 mm); if the fab adds them, any edge is clear |

""" % v
    look = """   - %(rp)s (RP2354B, QFN-80), %(b245)s (74LVC245A, TSSOP-20), %(g17)s (74LVC2G17, SOT-23-6),
     %(od)s (74LVC3G07, SSOP-8 / DCT), %(oe)s (74LVC1G10, SOT-23-6), %(doe)s (74LVC1G11, SOT-23-6, east of
     %(oe)s), %(s3)s (ESP32-S3-WROOM-1: the antenna at the
     east edge), %(ldo)s (AP2112K, SOT-23-5), %(buck)s (TLV62569, SOT-23-5), %(uart)s (CP2102N, QFN-28),
     %(esd)s (USBLC6, SOT-23-6), %(auto)s (UMH3N), %(rst)s (BAT54C), %(usb)s (USB-C, south edge), %(sd)s
     (microSD: the card slot in the south edge), %(dip)s (DIP switch: ON toward the RP), %(y)s (crystal): pin 1 /
     orientation against the silkscreen. %(od)s and %(doe)s are the two medium-confidence rotations
     (`tools/audit/jlc/jlc_rotations.json`): look at them first.
   - %(hdr2)s, the DIP-40 socket (through-hole, top): the notch at the north end, pin 1 (the square
     pad) at the north end of the west row.
   - %(hdr)sA and %(hdr)sB, the two pin strips (through-hole, BOTTOM): each on its own row of 20 holes, along the
     west edge. The strips have no pin 1; only the row matters. JLCPCB publishes no footprint for this part, so
     the rotation is by hand: look at them first.
   - %(led)s (red LED), %(ws)s (WS2812B-2020): polarity / pin 1.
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

""" % v + common + """## Assembly

**Both sides**: %(n)d parts per board, all on top but %(hdr)sA and %(hdr)sB, the pin strips on the bottom.
Three are through-hole: those two and the DIP socket %(hdr2)s. Not fitted
(DNP): %(dnp)s (%(la)s, the logic-analyser header: solder a 2x10 pin header there only to
probe). The %(ntp)d test pads are bare copper.

1. Upload the zip; set the options above.
2. **PCB Assembly: Standard** (Economic PCBA stops at 0.5 mm pitch; the RP2354B is 0.4 mm), **both sides**,
   **through-hole parts included** (%(hdr)sA, %(hdr)sB, %(hdr2)s: hand / selective soldering, a small extra fee). 2 or 5 of the 5 boards.
3. Upload `BOM-JLCPCB.csv` and `CPL-JLCPCB.csv`. Every line should match its LCSC part; the extended
   parts add JLC's per-part loading fee.
4. **Placement preview, before paying:**
""" % v + look + """
5. DFM: nothing past the board edge.
""" % v
    pcbway = ('' if EG.VERIFIED else DO_NOT_ORDER) + """# Ordering at PCBWay

Files in this folder, all from `tools/export.py`, checked by `tools/audit/check_fab.py`:

- `%(prj)s-gerbers.zip`: gerbers + Excellon drill (no order-number text).
- `BOM-PCBWay.csv`: Line#, Qty, Designator, MPN, Manufacturer, Description, Package, Type (SMD / THT),
  the LCSC code for reference, Notes.
- `Centroid-PCBWay.csv`: KiCad's own centres and rotations (PCBWay places by our footprints and
  the assembly drawing; never the JLC-corrected CPL).
- `Assembly-top.pdf`, `Assembly-bottom.pdf`: references and pin-1 marks on the outline.

""" % v + common + """### PCBWay specifics

1. PCB: the options above.
2. Assembly: **turnkey**, both sides, SMD + three THT parts (two of them on the bottom), the quantity you need. PCBWay sources every line
   by MPN.
3. Upload `BOM-PCBWay.csv`, `Centroid-PCBWay.csv` and both assembly PDFs.
4. In the order notes: "%(hdr2)s is a 40-pin DIP socket on top, notch at the north end, pin 1 at the north end of the west row.
   %(hdr)sA and %(hdr)sB are 1x20 round machine-pin strips on the BOTTOM, thin ends away from the board, square to
   each other: together they plug into a DIP-40 socket. Check the orientation of the ICs and the polarity of the LEDs
   against Assembly-top.pdf:
""" % v + look + """"
""" % v
    open(os.path.join(JOUT, 'ORDER-JLCPCB.md'), 'w').write(jlc)
    open(os.path.join(POUT, 'ORDER-PCBWay.md'), 'w').write(pcbway)


def positions():
    pos = tmp('pos.csv')
    run('kicad-cli', 'pcb', 'export', 'pos', '--format', 'csv', '--units', 'mm', '--side', 'both',
        '--exclude-dnp', '-o', pos, PCB)
    return list(csv.DictReader(open(pos)))


def strips(part):
    """J1's two pin strips: (name, x, y) of the middle of each row, in the .pos frame (y up)."""
    from sexpr import parse, find, findall
    fp = next(f for f in findall(parse(open(PCB).read()), 'footprint')
              if any(str(q[1]) == 'Reference' and str(q[2]) == part.ref for q in findall(f, 'property')))
    at = find(fp, 'at')
    if str(find(fp, 'layer')[1]) != 'B.Cu' or (len(at) > 3 and float(at[3]) % 360):
        raise SystemExit('%s: expected on the bottom, unturned' % part.ref)
    out = []
    for side, pins in D.STRIPS.items():
        spots = [find(q, 'at') for q in findall(fp, 'pad') if int(str(q[1])) in pins]
        out.append((part.ref + side, float(at[1]) + sum(float(s[1]) for s in spots) / len(spots),
                    -(float(at[2]) + sum(float(s[2]) for s in spots) / len(spots))))
    return out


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
            if part.key == 'J_C1':
                for name, x, y in strips(part):
                    w.writerow([name, '%.4fmm' % x, '%.4fmm' % y, 'Bottom', '%g' % corr])
                seen.add(ref)
                continue
            if r['Side'] != 'top':
                raise SystemExit('%s is on the bottom: the measured corrections are for top-side parts' % ref)
            t = math.radians(rot)
            # the EasyEDA origin, in the .pos frame (Y up): footprint frame +y is down
            x = float(r['PosX']) + dx * math.cos(t) + dy * math.sin(t)
            y = float(r['PosY']) + dx * math.sin(t) - dy * math.cos(t)
            w.writerow([ref, '%.4fmm' % x, '%.4fmm' % y, 'Top', '%g' % ((rot + corr) % 360)])
            seen.add(ref)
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
            if D.BY_REF[r['Ref']].key == 'J_C1':
                for name, x, y in strips(D.BY_REF[r['Ref']]):
                    w.writerow([name, '%.4fmm' % x, '%.4fmm' % y, 'Bottom', '90', r['Package'], r['Val']])
                n += 1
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
    for side, layers, extra in (('top', 'F.Fab,F.SilkS,Edge.Cuts', []), ('bottom', 'B.Fab,B.SilkS,Edge.Cuts', ['--mirror'])):
        for out in (os.path.join(DOCS, 'assembly-%s.pdf' % side), os.path.join(POUT, 'Assembly-%s.pdf' % side)):
            run('kicad-cli', 'pcb', 'export', 'pdf', '--layers', layers, '--mode-single', *extra,
                '--include-border-title', '-o', out, PCB)


def sch_docs():
    os.makedirs(DOCS, exist_ok=True)
    run('kicad-cli', 'sch', 'export', 'pdf', '-o', os.path.join(DOCS, D.PROJECT + '-schematic.pdf'), SCH)


def pcb_docs():
    run('kicad-cli', 'pcb', 'export', 'svg', '--layers', 'F.Cu,F.SilkS,F.Mask,Edge.Cuts', '--mode-single',
        '--fit-page-to-board', '-o', os.path.join(DOCS, 'layout-front.svg'), PCB)
    run('kicad-cli', 'pcb', 'export', 'svg', '--layers', 'B.Cu,B.SilkS,B.Mask,Edge.Cuts', '--mode-single',
        '--mirror', '--fit-page-to-board', '-o', os.path.join(DOCS, 'layout-back.svg'), PCB)
    # turned 180: as the card lies on the 600, the keyboard in front
    for side in ('top', 'bottom'):
        run('kicad-cli', 'pcb', 'render', '--side', side, '--width', '1600', '--height', '1250', '--rotate', '0,0,180',
            '--quality', 'high', '--background', 'opaque', '-o', os.path.join(DOCS, 'board-%s.png' % side), PCB)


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
