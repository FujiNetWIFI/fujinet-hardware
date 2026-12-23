#!/usr/bin/env python3
"""J1 and J2 against the BBC Micro's 1MHz bus, from three sources that do not import design.py.

  AN003      Acorn Application Note 003 "1MHz Bus", Issue 1, 1992 (BBC B, B+, Master 128), section 2: each signal
             with its pins (datasheets/AN003-1MHz-bus-excerpt.txt)
  MASTER_SM  the BBC Master Service Manual's connector appendix, PL5 1MHz bus, 34-way IDC
             (datasheets/Master-Service-Manual-PL5-excerpt.txt): pin 16 is "audio in/out (see LK1)" there
  MAME       src/devices/bus/bbc/1mhzbus/1mhzbus.h's pinout comment, read from ~/Workspace/mame when it is there, else
             from datasheets/MAME-1mhzbus-pinout.txt

Checks: the three agree pin for pin (names aliased); J1's every pin carries its AN003 signal (by the net's name, BBC_
plus the signal, or GND for 0V); J2 is J1 pin for pin; no pin of either is on a supply (the bus carries none); both
headers are the same footprint at the same rotation, with IDC numbering (pins 2k-1 and 2k side by side, odd pins on the
row by the key slot), so a straight 34-way ribbon with its two IDC sockets crimped the same way joins pin n to pin n --
the BBC's header to J1, and J2 to the next device (the TRS-80 Rev0 lesson: a mirrored header joins pin 1 to pin 2).

Usage: python3 tools/audit/bus_pinout.py      exit 1 on any failure
"""
import os, re, subprocess, sys, tempfile
import xml.etree.ElementTree as ElementTree

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.dirname(os.path.dirname(HERE))
DS_DIR = os.path.join(PRJ, 'datasheets')
MAME_H = os.path.expanduser('~/Workspace/mame/src/devices/bus/bbc/1mhzbus/1mhzbus.h')

AN003 = {pin: '0V' for pin in (1, 3, 5, 7, 9, 11, 13, 15, 17, 26)}
AN003.update({2: 'R/W', 4: '1MHzE', 6: 'NNMI', 8: 'NIRQ', 10: 'NPGFC', 12: 'NPGFD', 14: 'NRST', 16: 'Analogue In'})
AN003.update({18 + kdx: 'D%d' % kdx for kdx in range(8)})
AN003.update({27 + kdx: 'A%d' % kdx for kdx in range(8)})
# the net each AN003 signal is on, by the schematic's naming
NET_OF = {'R/W': 'BBC_RNW', '1MHzE': 'BBC_E', 'NNMI': 'BBC_NNMI', 'NIRQ': 'BBC_NIRQ', 'NPGFC': 'BBC_NPGFC',
          'NPGFD': 'BBC_NPGFD', 'NRST': 'BBC_NRST', 'Analogue In': 'BBC_AIN', '0V': 'GND'}
NET_OF.update({'D%d' % kdx: 'BBC_D%d' % kdx for kdx in range(8)})
NET_OF.update({'A%d' % kdx: 'BBC_A%d' % kdx for kdx in range(8)})
ALIAS = {'R/NOTW': 'R/W', '1E': '1MHzE', 'NOTNMI': 'NNMI', 'NOTIRQ': 'NIRQ', 'NOTPGFC': 'NPGFC', 'NOTPGFD': 'NPGFD',
         'NOTRS': 'NRST', 'AUDIO IN/OUT (SEE LK1)': 'Analogue In', 'AL': 'A1', 'ANALOG IN': 'Analogue In',
         'NPGGFD': 'NPGFD'}
fails = 0
count = 0


def chk(desc, passed):
    global fails, count
    count += 1
    if not passed:
        fails += 1
        print('FAIL:', desc)
    return passed


def canon(sig):
    sig = sig.strip()
    upper_sig = sig.upper()
    if upper_sig in ALIAS:
        return ALIAS[upper_sig]
    for name in set(AN003.values()):
        if upper_sig == name.upper():
            return name
    return sig


def an003_text():
    """AN003's own words, re-read from the saved excerpt: '<signal> (pins ...)' lines."""
    text = open(os.path.join(DS_DIR, 'AN003-1MHz-bus-excerpt.txt')).read()
    out = {}
    for sig, pins in re.findall(r'^(\S[^\n(]*?)\s*\(pins? ([\d,\s&-]+)\)', text, re.M):
        sig = sig.strip().replace('IMHzE', '1MHzE')
        nums = []
        for part in re.split(r'[,&]', pins):
            part = part.strip()
            if '-' in part:
                low_pin, high_pin = (int(val) for val in part.split('-'))
                nums += list(range(low_pin, high_pin + 1))
            elif part:
                nums.append(int(part))
        if sig.startswith('A0 - A7'):
            out.update({num: 'A%d' % (num - 27) for num in nums})
        elif sig.startswith('D0 - D7'):
            out.update({num: 'D%d' % (num - 18) for num in nums})
        elif sig.startswith('NPGFC & NPGFD'):
            out.update({nums[0]: 'NPGFC', nums[1]: 'NPGFD'})
        else:
            out.update({num: canon(sig) for num in nums})
    return out


def mame_table():
    src = MAME_H if os.path.exists(MAME_H) else os.path.join(DS_DIR, 'MAME-1mhzbus-pinout.txt')
    block = open(src).read().split('Pinout:', 1)[1].split('Signal Definitions', 1)[0]
    out = {}
    for line in block.splitlines():
        found = re.match(r'\s*(\S.*?)\s+(\d+)\s+(\d+)\s+(\S.*?)\s*$', line)
        if found:
            out[int(found.group(2))] = canon(found.group(1))
            out[int(found.group(3))] = canon(found.group(4))
    return out


def master_table():
    text = open(os.path.join(DS_DIR, 'Master-Service-Manual-PL5-excerpt.txt')).read().split('34-way IDC', 1)[1]
    out = {}
    for line in text.splitlines():
        for found in re.finditer(r'(\d+)\s+(.+?)(?=\s{3,}\d+\s|\s*$)', line):
            out[int(found.group(1))] = canon(found.group(2))
    return out


def main():
    tables = {'AN003 text': an003_text(), 'Master SM PL5': master_table(), 'MAME 1mhzbus.h': mame_table()}
    for name, table in tables.items():
        chk('%s lists all 34 pins' % name, sorted(table) == list(range(1, 35)))
        bad = [(pin, table.get(pin), AN003[pin]) for pin in range(1, 35) if table.get(pin) != AN003[pin]]
        chk('%s agrees with AN003 pin for pin %s' % (name, bad), not bad)
    path = os.path.join(tempfile.mkdtemp(prefix='fujinet-bbc-pin-'), 'bus.xml')
    subprocess.run(['kicad-cli', 'sch', 'export', 'netlist', '--format', 'kicadxml', '-o', path,
                    os.path.join(PRJ, 'FujiNet-BBC-Rev0.kicad_sch')], check=True, capture_output=True)
    tree = ElementTree.parse(path)
    parts = {comp.get('ref'): (comp.findtext('value'), comp.findtext('footprint')) for comp in tree.iter('comp')}
    node_net = {}
    for net in tree.iter('net'):
        for node in net.iter('node'):
            node_net[(node.get('ref'), node.get('pin'))] = net.get('name').rsplit('/', 1)[-1]
    j_in = next(ref for ref, (val, _fp) in parts.items() if val == '1MHz bus')
    j_out = next(ref for ref, (val, _fp) in parts.items() if val == '1MHz bus out')
    for pin in range(1, 35):
        sig = AN003[pin]
        got = node_net.get((j_in, str(pin)))
        chk('J1 pin %d is %s (net %s, got %s)' % (pin, sig, NET_OF[sig], got), got == NET_OF[sig])
        chk('J2 pin %d is J1 pin %d' % (pin, pin), node_net.get((j_out, str(pin))) == got)
        chk('J1 pin %d on no supply' % pin, got not in ('+5V', '+3V3', '+3V3_RP', 'VBUS', 'AUX_5V'))
    chk('J1 and J2 are the same footprint', parts[j_in][1] == parts[j_out][1])
    # the footprint's numbering: IDC (pins 2k-1 and 2k side by side, odd on the key's row), pin 1 square
    sys.path.insert(0, os.path.join(PRJ, 'tools'))
    from sexpr import parse, find, findall
    fp_name = parts[j_in][1].split(':')[1]
    fpr = parse(open(os.path.join(PRJ, 'FujiNet-BBC.pretty', fp_name + '.kicad_mod')).read())
    pads = {str(pad[1]).strip('"'): (float(find(pad, 'at')[1]), float(find(pad, 'at')[2]), str(pad[3]))
            for pad in findall(fpr, 'pad')}
    chk('the header has pads 1-34', sorted(pads, key=int) == [str(num) for num in range(1, 35)])
    idc = all(abs(pads[str(2 * kdx - 1)][0] - pads[str(2 * kdx)][0]) < 1e-6 and
              abs(abs(pads[str(2 * kdx - 1)][1] - pads[str(2 * kdx)][1]) - 2.54) < 1e-6 for kdx in range(1, 18))
    chk('IDC numbering: pins 2k-1 and 2k side by side across the rows', idc)
    chk('consecutive pairs 2.54 mm apart along the header',
        all(abs(abs(pads[str(2 * kdx + 1)][0] - pads[str(2 * kdx - 1)][0]) - 2.54) < 1e-6 for kdx in range(1, 17)))
    chk('pin 1 square', pads['1'][2] == 'rect')
    silk = [(float(find(elem, 'start')[1]), float(find(elem, 'start')[2]), float(find(elem, 'end')[1]),
             float(find(elem, 'end')[2])) for elem in findall(fpr, 'fp_line')
            if str(find(elem, 'layer')[1]).strip('"') == 'F.SilkS']
    odd_y = pads['1'][1]
    key_walls = [seg for seg in silk if abs(seg[0] - seg[2]) < 1e-6 and abs(seg[0]) == 3.0]
    chk('the key slot in the odd row\'s wall (%s)' % key_walls,
        bool(key_walls) and all((seg[1] > 0) == (odd_y > 0) for seg in key_walls))
    board = os.path.join(PRJ, 'FujiNet-BBC-Rev0.kicad_pcb')
    if os.path.exists(board):
        text = open(board).read()
        rots = []
        for ref in (j_in, j_out):
            found = re.search(r'\(footprint "[^"]+"\s*\(layer "F\.Cu"\)\s*\(uuid "[^"]+"\)\s*\(at ([\d.\- ]+)\)'
                              r'(?:(?!\(footprint ).)*?\(property "Reference" "%s"' % ref, text, re.S)
            rots.append(found.group(1).split()[2:] if found else None)
        chk('J1 and J2 at the same rotation on the board (%s)' % rots, rots[0] is not None and rots[0] == rots[1])
    print('bus_pinout: %d checks, %d failed' % (count, fails))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
