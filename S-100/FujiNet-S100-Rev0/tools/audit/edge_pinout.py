#!/usr/bin/env python3
"""The card edge against the S-100 bus, from three sources that do not import design.py.

  IEEE696   the standard's pin list (datasheets/IEEE696-pins.txt)
  ALTAIR    MITS 8800b manual, table 4-2 (below as read by eye; datasheets/Altair-8800b-bus-excerpt.txt is the scan's text)
  IMSAI     the IMSAI 8080 MPU and front panel schematics (datasheets/IMSAI-8080-bus-excerpt.txt)

Checks: every signal the card uses is on the same pin in all three; the schematic's J1 has each used signal on that pin and
every other pin open; the pins that differ between machines (20, 53, 70) meet nothing but one solder jumper to GND; the
footprint has fingers 1-50 on the component side, 1 at the west with the fingers down, 0.125 inch apart, and 51-100 behind
them, 51 behind 1; the board file's finger nets are the schematic's.

Usage: python3 tools/audit/edge_pinout.py      exit 1 on any failure
"""
import os, re, subprocess, sys, tempfile
import xml.etree.ElementTree as ElementTree

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.dirname(os.path.dirname(HERE))
DS_DIR = os.path.join(PRJ, 'datasheets')

ADDR = {79: 0, 80: 1, 81: 2, 31: 3, 30: 4, 29: 5, 82: 6, 83: 7, 84: 8, 34: 9, 37: 10, 87: 11, 33: 12, 85: 13, 86: 14, 32: 15}
ALTAIR = {pin: 'A%d' % num for pin, num in ADDR.items()}
ALTAIR.update({36: 'DO0', 35: 'DO1', 88: 'DO2', 89: 'DO3', 38: 'DO4', 39: 'DO5', 40: 'DO6', 90: 'DO7',
               95: 'DI0', 94: 'DI1', 41: 'DI2', 42: 'DI3', 91: 'DI4', 92: 'DI5', 93: 'DI6', 43: 'DI7'})
ALTAIR.update({1: '+8', 51: '+8', 50: 'GND', 100: 'GND', 2: '+16', 52: '-16', 45: 'SOUT', 46: 'SINP', 47: 'SMEMR',
               96: 'SINTA', 28: 'PINTE', 76: 'PSYNC', 78: 'PDBIN', 75: 'RESET', 99: 'POC', 72: 'RDY', 73: 'INT',
               20: 'UNPROT', 53: 'SSWDSB', 70: 'PROT', 21: 'SS', 57: 'DIG1', 58: 'FRDY', 69: 'PS', 71: 'RUN'})
ALIAS = {'PRDY': 'RDY', 'PINT': 'INT', '+8V': '+8', '+16V': '+16', '-16V': '-16'}
# signal -> the schematic's net
NET_OF = {'A%d' % kdx: 'BUS_A%d' % kdx for kdx in range(16)}
NET_OF.update({'DO%d' % kdx: 'BUS_DO%d' % kdx for kdx in range(8)})
NET_OF.update({'DI%d' % kdx: 'BUS_DI%d' % kdx for kdx in range(8)})
NET_OF.update({'+8': 'BUS_8V', 'GND': 'GND', 'SOUT': 'BUS_SOUT', 'SINP': 'BUS_SINP', 'SMEMR': 'BUS_SMEMR',
               'SINTA': 'BUS_SINTA', 'PINTE': 'BUS_PINTE', 'PSYNC': 'BUS_PSYNC', 'PDBIN': 'BUS_PDBIN',
               'RESET': 'BUS_RESET_N', 'POC': 'BUS_POC_N', 'RDY': 'BUS_PRDY', 'INT': 'BUS_INT_N', 'PHANTOM': 'BUS_PHANTOM_N'})
VARIES = (20, 53, 70)
fails = count = 0


def chk(desc, passed):
    global fails, count
    count += 1
    if not passed:
        fails += 1
        print('FAIL:', desc)
    return passed


def canon(name):
    name = re.sub(r'[~{}*\s]', '', name).upper()
    return ALIAS.get(name, name)


def table(fname):
    out = {}
    for line in open(os.path.join(DS_DIR, fname)):
        found = re.match(r'(\d+) (.+)$', line)
        if found:
            assert int(found.group(1)) not in out, line
            out[int(found.group(1))] = canon(found.group(2))
    return out


def pads(text):
    """Every edge finger of a footprint's text: {number: (x, y, layer, net, width)}."""
    out = {}
    for block in re.split(r'\n\s*\(pad ', text)[1:]:
        num = re.match(r'"(\d+)"', block)
        if not num or ' smd rect' not in block[:20]:
            continue
        xpos, ypos = re.search(r'\(at (-?[\d.]+) (-?[\d.]+)', block).groups()
        width = float(re.search(r'\(size (-?[\d.]+)', block).group(1))
        side = 'F.Cu' if '"F.Cu"' in block else 'B.Cu'
        net = re.search(r'\(net (?:\d+ )?"([^"]*)"\)', block)
        out[int(num.group(1))] = (float(xpos), float(ypos), side, net.group(1) if net else '', width)
    return out


def main():
    ieee, imsai = table('IEEE696-pins.txt'), table('IMSAI-8080-bus-excerpt.txt')
    chk('IEEE 696 list has pins 1-100', sorted(ieee) == list(range(1, 101)))
    where = lambda tab, sig: sorted(pin for pin, name in tab.items() if name == sig)
    for sig in sorted(NET_OF):
        want = where(ieee, sig)
        if sig == 'GND':
            want = [pin for pin in want if pin not in VARIES]
        if sig != 'PINTE':
            chk('%s is in the IEEE 696 list' % sig, bool(want))
        if sig == 'PINTE':                         # IEEE 696 dropped it: reserved there (the card reads 0)
            continue
        if sig != 'PHANTOM':                       # later than both machines; pin 67 was unused on them
            chk('%s: Altair pins %s, IEEE 696 %s' % (sig, where(ALTAIR, sig), want), where(ALTAIR, sig) == want)
            chk('%s: IMSAI pins %s, IEEE 696 %s' % (sig, where(imsai, sig), want), where(imsai, sig) == want)
    chk('pin 67 is unused on an Altair and an IMSAI', 67 not in ALTAIR and 67 not in imsai)
    chk('PINTE: pin 28 on both machines, reserved in IEEE 696',
        where(ALTAIR, 'PINTE') == where(imsai, 'PINTE') == [28] and ieee[28] == 'RFU')
    for pin in VARIES:
        chk('pin %d: ground in IEEE 696, a signal on the Altair' % pin, ieee[pin] == 'GND' and ALTAIR[pin] != 'GND')
    path = os.path.join(tempfile.mkdtemp(prefix='fujinet-s100-'), 'edge.xml')
    subprocess.run(['kicad-cli', 'sch', 'export', 'netlist', '--format', 'kicadxml', '-o', path,
                    os.path.join(PRJ, 'FujiNet-S100-Rev0.kicad_sch')], check=True, capture_output=True)
    tree = ElementTree.parse(path)
    parts = {comp.get('ref'): comp.findtext('value') for comp in tree.iter('comp')}
    edge = next(ref for ref, val in parts.items() if val == 'S-100')
    node_net, on_net = {}, {}
    for net in tree.iter('net'):
        name = net.get('name').rsplit('/', 1)[-1]
        for node in net.iter('node'):
            node_net[(node.get('ref'), node.get('pin'))] = name
            on_net.setdefault(name, []).append(node.get('ref'))
    used = {}
    for pin in range(1, 101):
        name = node_net.get((edge, str(pin)), 'unconnected')
        sig = ieee[pin] if pin != 28 else 'PINTE'
        if pin in VARIES:
            refs = [ref for ref in on_net[name] if ref != edge]
            others = [node_net[(refs[0], num)] for num in '12'] if len(refs) == 1 else []
            chk('pin %d reaches GND only through one solder jumper' % pin,
                len(refs) == 1 and refs[0].startswith('JP') and sorted(others) == sorted([name, 'GND']))
        elif sig in NET_OF:
            chk('J1 pin %d (%s) is on %s, found %s' % (pin, sig, NET_OF[sig], name), name == NET_OF[sig])
            used[pin] = name
        else:
            chk('J1 pin %d (%s) is open, found %s' % (pin, sig, name), name.startswith('unconnected'))
    foot = pads(open(os.path.join(PRJ, 'FujiNet-S100.pretty', 'S100_CardEdge.kicad_mod')).read())
    chk('the footprint has fingers 1-100', sorted(foot) == list(range(1, 101)))
    # contacts 0.125 inch apart: 2.0 mm of every finger lies about its contact's center (1 / 50 / 51 / 100 are wider)
    for pin in range(1, 51):
        want = 3.175 * (pin - 25.5)
        for num, side in ((pin, 'F.Cu'), (pin + 50, 'B.Cu')):
            xpos, _ypos, layer, _net, width = foot[num]
            chk('finger %d on %s, round x %.4f' % (num, side, want),
                layer == side and xpos - width / 2 <= want - 1.0 + 1e-3 and xpos + width / 2 >= want + 1.0 - 1e-3)
        chk('finger %d behind %d' % (pin + 50, pin), foot[pin + 50][:2] == foot[pin][:2])
    board = open(os.path.join(PRJ, 'FujiNet-S100-Rev0.kicad_pcb')).read()
    block = next(part for part in re.split(r'\n\t\(footprint ', board)[1:] if part.startswith('"FujiNet-S100:S100_CardEdge"'))
    angle = re.search(r'\n\t\t\(at (-?[\d.]+) (-?[\d.]+)( -?[\d.]+)?\)', block)
    chk('the edge footprint is not turned or flipped', not (angle.group(3) or '').strip() and '(layer "F.Cu")' in block[:200])
    fingers = pads(block)
    for pin, name in used.items():
        chk('board finger %d is on %s, found %s' % (pin, name, fingers[pin][3]), fingers[pin][3].rsplit('/', 1)[-1] == name)
    print('edge_pinout: %d checks, %d failed' % (count, fails))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
