#!/usr/bin/env python3
"""The PCjr I/O channel connector against its pinout, from three sources, and the connector's rows on the board.

Sources (each normalised to the Technical Reference's signal names):
  1. design.SLOT_SIGNAL                       this board's table (IBM PCjr Technical Reference p.2-22)
  2. the PCjr adapter Rev0's table (fujiversal-pcb-prototype PCjr-adapter/tools/gen.py PCJR_A / PCJR_B), itself
     checked against the jr-IDE's EAGLE library and BackBit's PCjr 512KB sidecar
  3. the Technical Reference's Parallel Printer Attachment connector table (p.3-104, "Connector Specifications
     (Part 2 of 2)"), read from the local scan's text (its OCR slips mapped below)
and tools/check_nets.SLOT, the firmware check's own copy.

Checks: every pin's signal agrees across 1-3 and check_nets; the netlist (kicad-cli) puts design.EDGE_NET on every pin;
the footprint has the A row at y 0 and the B row 2.54 below it, pin 1 at the west (the adapter's); on the board the A
row sits 11.43 mm and the B row 8.89 mm above the bottom edge (the adapter's / the jr-IDE's), pin 1 west.

Usage: python3 tools/audit/edge_pinout.py        exit 1 on any failure
"""
import os, re, subprocess, sys, tempfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
PRJ = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
sys.dont_write_bytecode = True
import design as D               # noqa: E402
import board_geom as HG          # noqa: E402
import placement as PL           # noqa: E402
import check_nets                # noqa: E402
from sexpr import parse, find, findall   # noqa: E402

ADAPTER = os.path.expanduser(os.environ.get('PCJR_ADAPTER', '~/Workspace/fpp-pcjr/PCjr-adapter/tools/gen.py'))
TECHREF = os.path.expanduser(os.environ.get('PCJR_TECHREF', '~/Documents/IBM Manuals/IBM PCjr Technical Reference '
                                                            '(indexed).pdf'))
fails = 0
count = 0


def chk(desc, ok):
    global fails, count
    count += 1
    if not ok:
        fails += 1
        print('FAIL:', desc)


def norm(name):
    name = name.strip().replace('~{', '-').replace('}', '').replace('_', ' ')
    return {'Reserved': 'RESERVED', 'AUDIO IN': 'AUDIO IN', 'CARD SLCTD': '-CARD SLCTD'}.get(name, name).upper()


def adapter_table():
    txt = open(ADAPTER).read()
    out = {}
    for row in ('A', 'B'):
        m = re.search(r'PCJR_%s = \[(.*?)\]' % row, txt, re.S)
        for n, nm in enumerate(re.findall(r"'([^']*)'", m.group(1)), 1):
            out['%s%d' % (row, n)] = norm(nm)
    return out


# the scan's OCR slips in the p.3-104 table -> the real names
OCR = {'DO': 'D0', '04': 'D4', '05': 'D5', 'A1 1': 'A11', 'A1 2': 'A12', 'A1 3': 'A13', 'A1 4': 'A14', 'A1 5': 'A15',
       'A1 6': 'A16', 'A1 7': 'A17', 'A1 8': 'A18', 'A1 9': 'A19', 'A1 0': 'A10', '-DACKO': '-DACK0', 'DRQO': 'DRQ0',
       '-LOW': '-IOW', 'HDLA': 'HLDA', 'C LK': 'CLK', 'LRQL': 'IRQ1', '1RQ2': 'IRQ2', '-CARDSLCTD': '-CARD SLCTD',
       '+12 VDC': '+12V', '+5 VDC': '+5V'}


def techref_table():
    """The p.3-104 table: 30 lines 'B signal [B pin] [A pin] A signal' between its header and its caption."""
    if not os.path.exists(TECHREF):
        return None
    txt = subprocess.run(['pdftotext', '-layout', TECHREF, '-'], capture_output=True, text=True).stdout
    last = re.search(r'^.*AUDIO IN\s+B30\s+A30\s+Reserved.*$', txt, re.M)        # the table's last row (pin 30)
    end = last.end()
    start = txt.rindex('Signal Name', 0, end)
    lines = [ln for ln in txt[start:end].splitlines()[1:] if ln.strip()]
    rows = []
    for ln in lines:
        cells = [c.strip() for c in re.split(r'\s{3,}', ln.strip()) if c.strip()]
        if len(cells) >= 2:                          # the B signal first, the A signal last (pin numbers between)
            rows.append((cells[0], cells[-1]))
    out = {}
    for n, (b, a) in enumerate(rows[:30], 1):
        out['B%d' % n] = norm(OCR.get(b.upper(), b))
        out['A%d' % n] = norm(OCR.get(a.upper(), a))
    return out


def footprint_pads(path, match):
    tree = parse(open(path).read())
    for fpr in tree[1:]:
        if isinstance(fpr, list) and fpr and fpr[0] == 'footprint' and match in str(fpr[1]):
            out = {}
            for pad in findall(fpr, 'pad'):
                net = find(pad, 'net')
                at = find(pad, 'at')
                out[str(pad[1])] = (str(net[-1]) if net else None, float(at[1]), float(at[2]))
            return fpr, out
    raise SystemExit('%s: no %s footprint' % (path, match))


def main():
    mine = {k: norm(v) for k, v in D.SLOT_SIGNAL.items()}
    chk('design.SLOT_SIGNAL == check_nets.SLOT (the firmware check\'s copy)',
        mine == {k: norm(v) for k, v in check_nets.SLOT.items()})
    ada = adapter_table()
    chk('the PCjr adapter\'s table has 60 pins', len(ada) == 60)
    for pad, sig in sorted(mine.items()):
        chk('%s: the PCjr adapter says %s, design %s' % (pad, ada.get(pad), sig), ada.get(pad) == sig)
    tr = techref_table()
    if tr is None:
        print('NOTE: no local Technical Reference scan (%s): source 3 skipped' % TECHREF)
    else:
        chk('the Technical Reference p.3-104 table: 60 pins read', len(tr) == 60)
        for pad, sig in sorted(mine.items()):
            chk('%s: the Technical Reference (p.3-104) says %s, design %s' % (pad, tr.get(pad), sig), tr.get(pad) == sig)
    # the footprint
    lib = parse(open(os.path.join(PRJ, D.LIB + '.pretty', D.EDGE_FP + '.kicad_mod')).read())
    fp_pads = {str(p[1]): (float(find(p, 'at')[1]), float(find(p, 'at')[2]), str(p[2])) for p in findall(lib, 'pad')
               if str(p[1])}
    chk('footprint: 60 plated pins', sorted(k for k, v in fp_pads.items() if v[2] == 'thru_hole') == sorted(mine))
    for pad, (x, y, kind) in fp_pads.items():
        if pad not in mine:
            continue
        chk('footprint %s at (%.2f, %.2f): pin n at 2.54 (n - 1), A row y 0, B row y 2.54' % (pad, x, y),
            abs(x - (int(pad[1:]) - 1) * HG.PITCH) < 1e-6 and abs(y - (0 if pad[0] == 'A' else HG.PITCH)) < 1e-6)
    # the netlist
    fn = os.path.join(tempfile.gettempdir(), 'fujinet-pcjr-edge.xml')
    subprocess.run(['kicad-cli', 'sch', 'export', 'netlist', '--format', 'kicadxml', '-o', fn,
                    os.path.join(PRJ, D.PROJECT + '.kicad_sch')], check=True, capture_output=True)
    ref = D.KEY['J_ISA']
    got = {}
    for net in ET.parse(fn).iter('net'):
        for nd in net.iter('node'):
            if nd.get('ref') == ref:
                name = net.get('name')
                got[nd.get('pin')] = name if name.startswith('unconnected') else name.rsplit('/', 1)[-1]
    for pad in mine:
        want = D.EDGE_NET.get(pad)
        chk('netlist %s on %s (want %s)' % (pad, got.get(pad), want),
            got.get(pad) == want if want else (got.get(pad) or '').startswith('unconnected'))
    # the board
    pcb = os.path.join(PRJ, D.PROJECT + '.kicad_pcb')
    if os.path.exists(pcb):
        fpr, bp = footprint_pads(pcb, D.EDGE_FP)
        at = find(fpr, 'at')
        ox, oy = float(at[1]), float(at[2])
        chk('board: the connector unrotated', len(at) < 4 or float(at[3]) == 0)
        chk('board: the A row 11.43 mm above the bottom edge', abs(PL.Y1 - oy - HG.ROW_A_UP) < 1e-6)
        chk('board: the B row 8.89 mm above the bottom edge', abs(PL.Y1 - (oy + HG.PITCH) - HG.ROW_B_UP) < 1e-6)
        chk('board: pin 1 at the west end, %.2f mm from the west edge (the adapter\'s)' % HG.CONN_PIN1_X,
            abs((ox - PL.X0) - HG.CONN_PIN1_X) < 1e-6)
    print('edge_pinout: %d checks, %d failures' % (count, fails))
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
