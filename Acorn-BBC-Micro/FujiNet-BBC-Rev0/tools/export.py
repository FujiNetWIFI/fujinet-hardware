#!/usr/bin/env python3
"""Fabrication + documentation outputs for FujiNet-BBC Rev0, for JLCPCB and for PCBWay.

Always (from the schematic / design.py):
  FujiNet-BBC-Rev0-BOM.csv            full BOM with MPN, manufacturer, LCSC and description (DNP flagged)
  exports/jlcpcb/BOM-JLCPCB.csv                Comment,Designator,Footprint,LCSC Part # (no DNP / no-BOM parts)
  exports/pcbway/BOM-PCBWay.csv                Line#,Qty,Designator,MPN,Manufacturer,Description,Package,Type
  docs/FujiNet-BBC-Rev0-schematic.pdf

Once FujiNet-BBC-Rev0.kicad_pcb exists:
  exports/jlcpcb/CPL-JLCPCB.csv                Designator,Mid X,Mid Y,Layer,Rotation (JLC-corrected)
  exports/jlcpcb/FujiNet-BBC-Rev0-gerbers.zip   gerbers + Excellon (no order-number text: JLCPCB dropped it in May 2026)
  exports/jlcpcb/ORDER-JLCPCB.md               the order, step by step, numbers from the board
  exports/pcbway/Centroid-PCBWay.csv           Designator,Mid X,Mid Y,Layer,Rotation (KiCad's own)
  exports/pcbway/FujiNet-BBC-Rev0-gerbers.zip   the same gerbers
  exports/pcbway/Assembly-top.pdf              F.Fab + F.Silkscreen + outline: references, pin 1
  exports/pcbway/ORDER-PCBWay.md
  docs/assembly-top.pdf, docs/layout-front.svg, docs/layout-back.svg, docs/board-top.png, docs/board-bottom.png

While tools/board_geom.VERIFIED is False the ORDER files open with DO NOT ORDER and
tools/audit/check_fab.py fails (it is True: tools/audit/bus_pinout.py checks J1 and J2 against the 1MHz bus from
three sources).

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
         'SN74LVC1G14DBVR': 'LVC Schmitt inverter, 5 V-tolerant input',
         'CL10C560JB8NNNC': 'C0G required (it times the data buffer\'s release)',
         'ESP32-S3-WROOM-1-N16R8': 'the PCB-antenna version, 16 MB flash + 8 MB PSRAM',
         'BH254V-34P': 'XFCN 2 x 17 shrouded box header, 2.54 mm, vertical, keyed, through-hole',
         'B2B-XH-A(LF)(SN)': 'JST XH 2-pin header, vertical, through-hole',
         'TPS2116DRLR': 'TI power mux, SOT-583 (0.5 mm pitch)',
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


DO_NOT_ORDER = """> **DO NOT ORDER YET.** `tools/board_geom.VERIFIED` is False: J1 / J2 no longer match the 1MHz bus
> pinout `tools/audit/bus_pinout.py` checks them against. `tools/audit/check_fab.py` fails until they do.

"""

BUY = """## Not on the board: order or make these with it

| Part | What | Notes |
|---|---|---|
| Bus cable | a 34-way ribbon, up to 600 mm (Acorn AN003), an IDC socket at each end crimped the same way round | the BBC's 1MHz bus header to J1; a straight cable joins pin 1 to pin 1 |
| Aux power lead (optional) | an AMP 6-way plug (housing 1-350234-9, pins 350664-1, as the BBC Service Manual's Fig. 10 names them) to a JST XH 2-pin housing (XHP-2 + SXH-001T-P0.6) | the BBC's auxiliary power output to J_AUX: +5V to pin 1, 0V to pin 2 (README, Power); USB-C alone is enough |
| Shell | `case/FujiNet-BBC-Shell-bottom.stl`, `-top.stl`, 2 x `-plunger.stl` | JLC3DP (resin, e.g. 9600 / 8001), or any FDM printer; `case/case-spec.md` |
| Screws | 4 x M3 x 16 countersunk (ISO 7046 / DIN 965), self-tapping into the top half | from the bottom |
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
    l_st = rows.get(ref_of['L_RP'], ('?', '?'))
    n_parts = len([part for part in design.PARTS if part.bom and not part.dnp])
    tht = refs('J_BBC', 'J_THRU', 'J_AUX')
    val = dict(prj=design.PROJECT, thick=fab['thick'], stock=stock, w=fab['w'], h=fab['h'],
               track=fab['track'], clear=fab['clear'], vd=fab['via'][1], vp=fab['via'][0], n=n_parts, dnp=dnp,
               vip_ep=fab['vip_ep'] or 'none', vip_n=fab['vip_n'], short='; '.join(short) or 'none',
               l_jlc=l_st[0], l_lcsc=l_st[1],
               ldo=ref_of['U_LDO'], rp=ref_of['U_RP'], s3=ref_of['U_S3'], buck=ref_of['U_BUCK'], uart=ref_of['U_UART'],
               esd=ref_of['U_ESD'], auto=ref_of['U_AUTOPROG'], rst=ref_of['D_RST'], sd=ref_of['J_SD'], ws=ref_of['D_WS'],
               hdr_in=ref_of['J_BBC'], hdr_out=ref_of['J_THRU'], aux=ref_of['J_AUX'], la=ref_of['J_LA'], mux=ref_of['U_MUX'],
               buf=refs('U_AB', 'U_DB'), st=refs('U_CT1', 'U_CT2', 'U_CT3'),
               gates=refs('U_E', 'U_DOE', 'U_IRQ', 'U_LEDBUF'), jp=refs('JP_IRQ', 'JP_NMI', 'JP_AUD'),
               ntp=len([part for part in design.PARTS if part.prefix == 'TP']), tht=tht,
               usb=ref_of['J_USB'], y=ref_of['Y_RP'], led=refs('D_LED', 'D_WIFI', 'D_BUS'), l=ref_of['L_RP'],
               corner=refs('C_VREGIN', 'C_DVBULK', 'C_AVDD', 'R_AVDD', 'R_USBP', 'R_USBM', 'C_OTP'))
    common = """## Before ordering (VERIFY)

1. **The bus.** `tools/audit/bus_pinout.py` passes: J1 and J2 against the 1MHz bus (Acorn AN003, the Master Service
   Manual's PL5 table, MAME's 1mhzbus.h), J2 pin for pin J1, both headers keyed the same way.
2. **Stock** (`python3 tools/audit/sourcing.py` re-reads it; `docs/sourcing.md`, %(stock)s). Short at JLCPCB
   for 5 boards: %(short)s. A short line: buy it into your JLC parts inventory from LCSC's stock (JLC's parts
   library orders it), consign it, or let JLC Global Sourcing buy it. The RP2350 core inductor %(l)s,
   AOTA-B201610S3R3-101-T (C42411119), swings between in stock and none (JLC %(l_jlc)s, LCSC %(l_lcsc)s on
   %(stock)s). TDK VLS201610HBX-3R3M-1 (C695624) is the same 2016 size, but the RP2350 datasheet (6.3) asks for a
   polarity-marked inductor and names only the AOTA: a swap is the owner's call.

## Board options

| Option | Value |
|---|---|
| Layers | 4 (stack-up JLC04161H-7628: F.Cu, In1 GND, In2 +3V3 with +3V3_RP and +5V islands, B.Cu) |
| Size | %(w).2f x %(h).2f mm, four 3.2 mm NPTH (stand-offs) |
| Thickness | %(thick).1f mm |
| Surface finish | ENIG (the RP2354B's 0.4 mm-pitch QFN and the TPS2116's 0.5 mm SOT-583 want a flat finish) |
| Minimum track / clearance | %(track).2f mm / %(clear).2f mm (the RP2354B's 0.4 mm pitch); smallest via %(vd).2f mm drill / %(vp).2f mm pad |
| Via in pad | vias sit in the exposed pads of %(vip_ep)s, and %(vip_n)d vias in small pads of their own net: epoxy filled and capped if offered. JLCPCB had epoxy filling unavailable on 4-layer boards in December 2026 and copper-paste filling cost about $340 for 5, so its 2026-12-23 quote used Plugged, the default |
| Solder mask / silkscreen | any color; white silk on green or black |
| Edge rails | none needed: the board is a plain rectangle. JLCPCB's Standard PCBA adds two 5 mm rails on the 100 mm sides (94 x 100 on its 2026-12-23 quote), and the east one would meet the USB-C and the microSD, which overhang that edge: ask in the PCB remark for rails on the north and south edges instead, and check the DFM report |

""" % val + BUY + "\n"
    look = """   - %(rp)s (RP2354B, QFN-80), %(buf)s (74LVC245A, TSSOP-20), %(st)s (74LVC2G17, SOT-23-6), %(gates)s
     (SOT-23-5 / SC-70-6), %(mux)s (TPS2116, SOT-583), %(s3)s (ESP32-S3-WROOM-1: its antenna on the north edge),
     %(ldo)s (AP2112K), %(buck)s (TLV62569), %(uart)s (CP2102N, QFN-28), %(esd)s (USBLC6, SOT-23-6),
     %(auto)s (UMH3N), %(rst)s (BAT54C), %(usb)s (USB-C, its mouth on the east edge), %(sd)s (microSD: its slot
     on the east edge), %(y)s (crystal): pin 1 / orientation against the silkscreen.
   - %(led)s (LEDs), %(ws)s (WS2812B-2020): polarity / pin 1.
   - The regulator corner beside the RP2354B: %(l)s (AOTA 2016), %(corner)s (0402, Raspberry Pi's
     minimal-design land pattern).
   - Through-hole, all on the top side: %(hdr_in)s and %(hdr_out)s (2 x 17 box headers: their key slots facing NORTH, toward
     the chips, pin 1's square pad at the EAST end), %(aux)s (JST XH: its latch side as the silkscreen shows).""" % val
    jlc = ('' if board_geom.VERIFIED else DO_NOT_ORDER) + """# Ordering at JLCPCB

Files in this folder, all from `tools/export.py`, checked by `tools/audit/check_fab.py` and
`tools/audit/check_gerbers.py`:

- `%(prj)s-gerbers.zip`: gerbers (4 copper layers) + Excellon drill. No order-number text: JLCPCB stopped printing
  order numbers in May 2026, so leave **Mark on PCB** at its default, **Remove Mark**.
- `BOM-JLCPCB.csv`: Comment, Designator, Footprint, LCSC Part #.
- `CPL-JLCPCB.csv`: positions and rotations corrected to each LCSC part's EasyEDA footprint
  (`tools/audit/jlc/`, measured pad by pad).

""" % val + common + """## Assembly

%(n)d parts per board, all on the top side: SMD plus three through-hole parts, %(tht)s. Not fitted (DNP): %(dnp)s
(%(la)s, the logic-analyser header: solder a 2 x 10 SMD header there only to probe). The solder jumpers %(jp)s are
bare pads that ship OPEN; the %(ntp)d test pads are bare copper.

1. Upload the zip; set the options above (**4 layers**).
2. **PCB Assembly: Standard** (0.4 mm pitch), SMD top side plus **THT assembly** for %(tht)s. 2 or 5 of the 5 boards.
3. Upload `BOM-JLCPCB.csv` and `CPL-JLCPCB.csv`. Every line should match its LCSC part; the extended parts add
   JLC's per-part loading fee.
4. **Placement preview, before paying:**
""" % val + look + """
5. DFM: the USB-C shell and the microSD reach past the east edge on purpose (0.6-1.2 mm); the ESP32-S3's antenna
   sits on the north edge.

""" % val
    pcbway = ('' if board_geom.VERIFIED else DO_NOT_ORDER) + """# Ordering at PCBWay

Files in this folder, all from `tools/export.py`, checked by `tools/audit/check_fab.py`:

- `%(prj)s-gerbers.zip`: gerbers + Excellon drill (no order-number text).
- `BOM-PCBWay.csv`: Line#, Qty, Designator, MPN, Manufacturer, Description, Package, Type,
  the LCSC code for reference, Notes.
- `Centroid-PCBWay.csv`: KiCad's own centers and rotations (PCBWay places by our footprints and
  the assembly drawing; never the JLC-corrected CPL).
- `Assembly-top.pdf`: references and pin-1 marks on the outline.

""" % val + common + """### PCBWay specifics

1. PCB: the options above, 4 layers.
2. Assembly: **turnkey**, SMD top side plus three through-hole parts (%(tht)s), the quantity you need. PCBWay sources
   every line by MPN.
3. Upload `BOM-PCBWay.csv` (its Type column marks the through-hole lines and the USB-C as Hybrid),
   `Centroid-PCBWay.csv` and `Assembly-top.pdf`.
4. In the order notes: "Do not fit the DNP parts (%(dnp)s); leave the solder jumpers %(jp)s open. Check the
   orientation of the ICs and connectors and the polarity of the LEDs against Assembly-top.pdf:
""" % val + look + """"
""" % val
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
                raise SystemExit('%s is on the bottom: every part of this board sits on the top' % ref)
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


GERBER_LAYERS = 'F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts'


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
        '' if board_geom.VERIFIED else '  [J1 / J2 not verified: DO NOT ORDER]'))


if __name__ == '__main__':
    main()
