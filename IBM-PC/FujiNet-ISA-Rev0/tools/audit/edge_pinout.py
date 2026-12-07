#!/usr/bin/env python3
"""The card edge against the 8-bit ISA pinout, from four sources, and the fingers' order and sides on the board.

Sources (each normalised to the IBM Technical Reference's signal names):
  1. design.ISA_SIGNAL                          this board's table (IBM 5150 / 5160 Technical Reference)
  2. KiCad Connector:Bus_ISA_8bit               the stock symbol (pins 1-31 = B1-B31, 32-62 = A1-A31)
  3. Universal-proto-v1 (fujiversal-pcb-prototype/Bus-proto), the bring-up's own card: its J1 pads' nets,
     their copper sides and positions
  4. PicoGUS 2.0 (hw-chipdown, CERN-OHL-P), thousands built: its BUS_PC_chamfer pads' sides and order
and tools/check_nets.SLOT, the firmware check's own copy.

Checks: every pad's signal agrees across 1-3 and check_nets; the netlist (kicad-cli) puts design.EDGE_NET on every
pad; the footprint has the A row on F.Cu (the component side, where every part sits) and the B row on B.Cu, finger 1
at the bracket end (+x) as on the proto and on PicoGUS; on the board, A1 / B1 sit 24.13 mm (0.95 in) from the rear
edge, the tab is 81.28 mm wide, 21.59 mm from the rear edge, and the fingers end 0.5 mm short of the tips.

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

PROTO = os.path.expanduser(os.environ.get('UNIVERSAL_PROTO', '~/Workspace/fujiversal-pcb-prototype/Bus-proto/'
                                                             'Universal-proto-v1.kicad_pcb'))
PICOGUS = os.path.expanduser(os.environ.get('PICOGUS', '~/Workspace/picogus/hw-chipdown/PicoGUS chipdown.kicad_pcb'))
KICAD_SYMS = os.environ.get('KICAD_SYMBOL_DIR', '/usr/share/kicad/symbols')
fails = 0
count = 0


def chk(desc, ok):
    global fails, count
    count += 1
    if not ok:
        fails += 1
        print('FAIL:', desc)


ALIAS = {'IO': '-I/O CH CK', 'IO_READY': 'I/O CH RDY', 'RESET': 'RESET DRV', 'VCC': '+5V', 'UNUSED': '-CARD SLCTD',
         'TC': 'T/C', 'ISA_-5V': '-5V', 'ISA_-12V': '-12V', 'ISA_+12V': '+12V'}


def norm(name):
    name = name.lstrip('/')
    name = re.sub(r'~\{S?(\w+)\}', r'-\1', name)        # ~{SMEMW} -> -MEMW, ~{IOR} -> -IOR
    m = re.match(r'DB(\d)$', name)
    if m:
        return 'D' + m.group(1)
    m = re.match(r'BA(\d\d)$', name)
    if m:
        return 'A%d' % int(m.group(1))
    return ALIAS.get(name, name)


def pad_name(num):
    """The KiCad / Fozz numbering: 1-31 = B1-B31, 32-62 = A1-A31."""
    num = int(num)
    return 'B%d' % num if num <= 31 else 'A%d' % (num - 31)


def kicad_symbol():
    txt = open(os.path.join(KICAD_SYMS, 'Connector.kicad_sym')).read()
    start = txt.index('(symbol "Bus_ISA_8bit"')
    end = txt.index('\n\t(symbol "', start + 10)
    return {pad_name(num): norm(name) for name, num in
            re.findall(r'\(name "([^"]*)".*?\(number "([^"]*)"', txt[start:end], re.S)}


def footprint_pads(path, match):
    tree = parse(open(path).read())
    for fpr in tree[1:]:
        if isinstance(fpr, list) and fpr and fpr[0] == 'footprint' and match in str(fpr[1]):
            out = {}
            for pad in findall(fpr, 'pad'):
                net = find(pad, 'net')
                out[str(pad[1])] = (str(net[-1]) if net else None, str(find(pad, 'layers')[1]),
                                    float(find(pad, 'at')[1]))
            return [e for e in tree[1:] if isinstance(e, list) and e and e[0] == 'footprint' and e is fpr][0], out
    raise SystemExit('%s: no %s footprint' % (path, match))


def main():
    mine = dict(D.ISA_SIGNAL)
    chk('design.ISA_SIGNAL == check_nets.SLOT (the firmware check\'s copy)', mine == check_nets.SLOT)
    sym = kicad_symbol()
    chk('KiCad Connector:Bus_ISA_8bit has 62 pins', len(sym) == 62)
    for pad, sig in sorted(mine.items()):
        chk('%s: KiCad symbol says %s, design %s' % (pad, sym.get(pad), sig), sym.get(pad) == sig)
    # the bring-up's card
    _, proto = footprint_pads(PROTO, 'ISA_8bit')
    for num, (net, layer, x) in proto.items():
        pad = pad_name(num)
        chk('%s: Universal-proto-v1 net %s, design %s' % (pad, net, mine[pad]), norm(net or '') == mine[pad])
        chk('%s: Universal-proto-v1 on %s' % (pad, layer), layer == ('F.Cu' if pad[0] == 'A' else 'B.Cu'))
    xs = {pad_name(n): x for n, (_, _, x) in proto.items()}
    chk('Universal-proto-v1: finger 1 at the +x end (its card\'s right edge)', xs['B1'] > xs['B31'] and xs['A1'] > xs['A31'])
    # PicoGUS: component side F.Cu, the B row on B.Cu, pad 1 nearest the bracket (+x)
    pg, pgp = footprint_pads(PICOGUS, 'BUS_PC')
    chk('PicoGUS: pad 1 (B1) on B.Cu, pad 62 (A31) on F.Cu', pgp['1'][1] == 'B.Cu' and pgp['62'][1] == 'F.Cu')
    chk('PicoGUS: pad 1 at +x (the bracket end)', pgp['1'][2] > pgp['31'][2])
    # this card's footprint
    lib = parse(open(os.path.join(PRJ, D.LIB + '.pretty', D.EDGE_FP + '.kicad_mod')).read())
    fp_pads = {str(p[1]): (str(find(p, 'layers')[1]), float(find(p, 'at')[1]), float(find(p, 'at')[2]),
                           float(find(p, 'size')[2])) for p in findall(lib, 'pad')}
    chk('footprint: 62 fingers', sorted(fp_pads) == sorted(mine))
    for pad, (layer, x, y, h) in fp_pads.items():
        chk('footprint %s on %s' % (pad, layer), layer == ('F.Cu' if pad[0] == 'A' else 'B.Cu'))
        chk('footprint %s at x %+.2f (finger 1 at +38.1, pitch 2.54)' % (pad, x),
            abs(x - (16 - int(pad[1:])) * HG.PITCH) < 1e-6)
        chk('footprint %s ends 0.5 mm short of the edge' % pad, abs((y + h / 2) + 0.5) < 1e-6)
    # the netlist
    fn = os.path.join(tempfile.gettempdir(), 'fujinet-isa-edge.xml')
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
        chk('board: the edge footprint unrotated, on F.Cu', len(at) < 4 or float(at[3]) == 0)
        chk('board: A1 / B1 24.13 mm (0.95 in) from the rear edge', abs(PL.X1 - (ox + bp['A1'][2]) - 24.13) < 0.01)
        chk('board: the finger row centred on the tab', abs(ox - (PL.TAB_X0 + PL.TAB_X1) / 2) < 1e-6)
        chk('board: the tab 81.28 mm wide, 21.59 mm from the rear edge',
            abs(PL.TAB_X1 - PL.TAB_X0 - 81.28) < 1e-6 and abs(PL.X1 - PL.TAB_X1 - 21.59) < 1e-6)
        chk('board: the footprint on the finger tips', abs(oy - PL.YT) < 1e-6)
        sides = {str(find(e, 'layer')[1]) for e in parse(open(pcb).read())[1:]
                 if isinstance(e, list) and e and e[0] == 'footprint'}
        chk('board: every part on F.Cu, the component side (A row)', sides == {'F.Cu'})
    print('edge_pinout: %d checks, %d failures' % (count, fails))
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
