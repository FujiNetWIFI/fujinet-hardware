#!/usr/bin/env python3
"""The ZX Spectrum edge against four sources, model by model, the lines the card may touch, and J1 / J2 on the board.

Sources (each normalized to one set of signal names, NORM):
  1. design.EDGE                       this board's table, through BOARD_MODEL: what the card assumes each pad carries
                                       on a 48K, a 128K / +2 and a +2A / +3
  2. MAME src/devices/bus/spectrum/exp.h   its pinout comment (48K, 128K/+2, +2A/+2B/+3/3B), embedded below and
                                       checked line for line against the file when $MAME_SRC (default ~/Workspace/
                                       mame-zx) has it
  3. the +3 manual, chapter 10         datasheets/zx-plus3-manual-ch10-expansion.txt (pins 1-27 skip the slot; the
                                       overbars are read from the underscore lines above each row)
  4. k1's edge-connector table         datasheets/zx-edge-k1.txt: the zxsp (48K) column, and the +2A column where it
                                       differs (blank = "as the Spectrum", which this audit does not assume)
Sources disagree in one place, reported in a NOTE, not a failure: k1 writes the +2A's upper 28 as /RESET where MAME
and the +3 manual (no overbar) write RESET.  The board is safe either way: it passes upper 28 through and never
drives it (2026-12-14 audit: the first draft joined it to lower 20's /RESET, which would hold a +2A / +3 in reset
if upper 28 is the floppy controller's active-high RESET, as the +3 circuit diagram's inverter suggests).

Also checked:
  * every edge net reaches only the parts allowed on it (TOUCH): the lines the card never drives (upper 28, VIDEO /
    Y / V / U on a 48K, the rails, the bus-master lines) only J1 and J2; /RESET and /NMI only the open-drain 2G07,
    the button and their receivers; /ROMCS and the ROM OEs only their 1G126s; D0-D7 only their 33R
  * the schematic netlist (kicad-cli) carries design.EDGE on J1 through J1_PAD and the through-port's nets on J2
  * with a .kicad_pcb: J1 on the underside, its mouth to the south; each Spectrum position n's two J1 pads in line
    with J2's two fingers, pin 1 west and x rising with n; J1's front (odd) tail = the upper contact, J2's B row on
    F.Cu, A row on B.Cu; J2's key slot cut at position 5 in Edge.Cuts; the board's front edge 4.8 mm south of J1's
    front tail row (the socket's step, 0.4 mm clear)

Usage: python3 tools/audit/edge_pinout.py        exit 1 on any failure
"""
import math, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
PRJ = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
sys.dont_write_bytecode = True
import design as design               # noqa: E402
from sexpr import parse, find, findall   # noqa: E402

MAME = os.path.expanduser(os.environ.get('MAME_SRC', '~/Workspace/mame-zx'))
MODELS = ('48K', '128K', '+3')
fails = 0
count = 0


def chk(desc, good):
    global fails, count
    count += 1
    if not good:
        fails += 1
        print('FAIL:', desc)
    return good


# ---- names -------------------------------------------------------------------------------------------------------
NORM = {'+5v': '+5V', 'CK': 'CLK', 'CKEXT': 'CLK', '/CLK': 'CLK', 'nc': 'NC', 'not used': 'NC', 'NC': 'NC',
        '/OE ROM1': '/ROM1OE', 'ROM 1 OE': '/ROM1OE', '/ROM 1 OE': '/ROM1OE', '/ROM1OE': '/ROM1OE',
        '/OE ROM2': '/ROM2OE', 'ROM 2 OE': '/ROM2OE', '/ROM 2 OE': '/ROM2OE', '/ROM2OE': '/ROM2OE',
        '/IORQGE': 'IORQGE', 'IORQGE': 'IORQGE', '/IORQGE (+2 only)': 'IORQGE', '/IOULA': 'IORQGE',
        'VIDEO': 'VIDEO', 'FBAS': 'VIDEO', '/DRD': '/DRD', '/DISK RD': '/DRD', 'DISKRD': '/DRD',
        '/DWR': '/DWR', '/DISK WR': '/DWR', 'DISKWR': '/DWR', '/MTR': '/MTR', '/MOTOR ON': '/MTR', 'MOTORON': '/MTR',
        '/BUSRQ': '/BUSRQ', '/BUSREQ': '/BUSRQ', 'BUSACK': '/BUSACK', '/BUSACK': '/BUSACK', '12VAC': '12VAC',
        'U~': '12VAC', 'Uss': '+9V', 'U': 'U', 'V': 'V', '/Y': '/Y'}


def norm(sval):
    sval = sval.strip()
    return NORM.get(sval, sval)


# ---- 1. the board's model: what each edge net carries, per model --------------------------------------------------
def board_model(net):
    fixed = {'ZX_ROM1OE_N': ('NC', 'NC', '/ROM1OE'), 'ZX_9V': ('+9V', '+9V', 'NC'),
             'ZX_IORQGE': ('IORQGE', 'IORQGE', 'NC'), 'ZX_ROM2OE_N': ('VIDEO', 'NC', '/ROM2OE'),
             'ZX_L16': ('/Y', 'NC', '/DRD'), 'ZX_L17': ('V', 'NC', '/DWR'), 'ZX_L18': ('U', 'NC', '/MTR'),
             'ZX_N5V': ('-5V', '-5V', 'NC'), 'ZX_P12V': ('+12V', '+12V', '+12V'), 'ZX_12VAC': ('12VAC', '12VAC', '-12V'),
             'ZX_ROMCS_N': ('/ROMCS', '/ROMCS', 'NC'), 'ZX_RESET_U28': ('NC', 'NC', 'RESET'),
             'ZX_5V': ('+5V',) * 3, 'GND': ('GND',) * 3, 'ZX_CLK': ('CLK',) * 3}
    if net in fixed:
        return dict(zip(MODELS, fixed[net]))
    found = re.match(r'ZX_([AD]\d+)$', net)
    if found:
        return dict.fromkeys(MODELS, found.group(1))
    found = re.match(r'ZX_(\w+)_N$', net)
    if found:
        return dict.fromkeys(MODELS, '/' + found.group(1))
    raise SystemExit('board_model: no model for %s' % net)


BOARD = {}                                   # (pos, 'U' / 'L') -> {model: signal}
for _pos, (_net, _nm) in design.EDGE.items():
    BOARD[(int(_pos[1:]), 'U' if _pos[0] == 'B' else 'L')] = board_model(_net)

# ---- 2. MAME exp.h -----------------------------------------------------------------------------------------------
MAME_TABLE = '''\
        A15   1   A14                  A15   1   A14                       A15   1   A14
        A13   2   A12                  A13   2   A12                       A13   2   A12
         D7   3   +5V                   D7   3   +5v                        D7   3   +5v
         NC   4   +9V                   NC   4   +9V                  /OE ROM1   4   NC
       SLOT   5   SLOT                SLOT   5   SLOT                     SLOT   5   SLOT
         D0   6   GND                   D0   6   GND                        D0   6   GND
         D1   7   GND                   D1   7   GND                        D1   7   GND
         D2   8   CLK                   D2   8   CLK                        D2   8   CKEXT
         D6   9   A0                    D6   9   A0                         D6   9   A0
         D5  10   A1                    D5  10   A1                         D5  10   A1
         D3  11   A2                    D3  11   A2                         D3  11   A2
         D4  12   A3                    D4  12   A3                         D4  12   A3
       /INT  13   /IORQGE             /INT  13   /IORQGE (+2 only)        /INT  13   NC
       /NMI  14   GND                 /NMI  14   GND                      /NMI  14   GND
      /HALT  15   VIDEO              /HALT  15   NC                      /HALT  15   /OE ROM2
      /MREQ  16   /Y                 /MREQ  16   NC                      /MREQ  16   /DRD
      /IORQ  17   V                  /IORQ  17   NC                      /IORQ  17   /DWR
        /RD  18   U                    /RD  18   NC                        /RD  18   /MTR
        /WR  19   /BUSRQ               /WR  19   /BUSRQ                    /WR  19   /BUSRQ
        -5V  20   /RESET               -5V  20   /RESET                     NC  20   /RESET
      /WAIT  21   A7                 /WAIT  21   A7                      /WAIT  21   A7
       +12V  22   A6                  +12V  22   A6                       +12V  22   A6
      12VAC  23   A5                 12VAC  23   A5                       -12V  23   A5
        /M1  24   A4                   /M1  24   A4                        /M1  24   A4
      /RFSH  25   /ROMCS             /RFSH  25   /ROMCS                  /RFSH  25   NC
         A8  26   /BUSACK               A8  26   /BUSACK                    A8  26   /BUSACK
        A10  27   A9                   A10  27   A9                        A10  27   A9
         NC  28   A11                   NC  28   A11                     RESET  28   A11'''


def mame_rows():
    out = {}
    for line in MAME_TABLE.split('\n'):
        groups = re.findall(r'(\S+(?: \S+)*?)\s+(\d+)\s+(\S+(?: \S+)*?(?: \(\+2 only\))?)(?=\s{2,}|$)', line.strip())
        assert len(groups) == 3, line
        for model, (upper, pos, low) in zip(MODELS, groups):
            if upper == 'SLOT':
                continue
            out[(int(pos), 'U', model)] = norm(upper)
            out[(int(pos), 'L', model)] = norm(low)
    return out


# ---- 3. the +3 manual --------------------------------------------------------------------------------------------
def plus3_rows():
    text = open(os.path.join(PRJ, 'datasheets', 'zx-plus3-manual-ch10-expansion.txt')).read().expandtabs(8)
    out, bar = {}, set()
    for line in text.split('\n'):
        found = re.match(r'(\d+)\s', line)
        marks = {('U' if kval.start() < 24 else 'L') for kval in re.finditer(r'(?<![\w/])_+(?![\w/])', line)}
        if found:
            num = int(found.group(1))
            upper, low = line[8:24].strip(), line[24:].strip()
            upper = re.sub(r'\s+_+$', '', upper)
            pos = num if num < 5 else num + 1          # the manual skips the slot
            out[(pos, 'U', '+3')] = norm(('/' if 'U' in bar else '') + upper if upper not in ('not used',) else upper)
            out[(pos, 'L', '+3')] = norm(('/' if 'L' in bar else '') + low if low not in ('not used',) else low)
            bar = {mark for mark in marks if mark == 'U'} if re.search(r'\S\s+_+', line[8:24]) else set()
        else:
            bar = marks
    return out


# ---- 4. k1 -------------------------------------------------------------------------------------------------------
K1_COLS = [('p2a_b', 0, 8), ('zxsp_b', 8, 17), ('zx81_b', 17, 25), ('num', 25, 30), ('num81', 30, 36),
           ('zx81_a', 36, 43), ('zxsp_a', 43, 53), ('p2a_a', 53, 70)]


def k1_rows():
    out = {}
    for line in open(os.path.join(PRJ, 'datasheets', 'zx-edge-k1.txt')).read().expandtabs(8).split('\n'):
        fobj = {kval: line[first:second].strip() for kval, first, second in K1_COLS}
        if not re.fullmatch(r'\d+', fobj['num']):
            continue
        num = int(fobj['num'])
        out[(num, 'U', '48K')] = norm(fobj['zxsp_b'])
        out[(num, 'L', '48K')] = norm(fobj['zxsp_a'])
        if fobj['p2a_b']:
            out[(num, 'U', '+3')] = norm(fobj['p2a_b'])
        if fobj['p2a_a']:
            out[(num, 'L', '+3')] = norm(fobj['p2a_a'])
    return out


def compare(name, rows, known=()):
    for (pos, side, model), sig in sorted(rows.items()):
        want = BOARD.get((pos, side), {}).get(model)
        if (pos, side, model) in known:
            print('NOTE: %s says %s %s on a %s is %s; the board assumes %s (%s)' % (
                name, 'upper' if side == 'U' else 'lower', pos, model, sig, want, known[(pos, side, model)]))
            continue
        chk('%s: %s %d on a %s is %s, the board assumes %s' % (name, 'upper' if side == 'U' else 'lower', pos,
                                                                  model, sig, want), sig == want)


# ---- which parts may sit on each edge net ------------------------------------------------------------------------
def touch_rules():
    thru = {'J_ZX', 'J_TP'}
    rules = {}
    for net in ('ZX_RESET_U28', 'ZX_L16', 'ZX_L17', 'ZX_L18', 'ZX_9V', 'ZX_N5V', 'ZX_P12V', 'ZX_12VAC', 'ZX_IORQGE',
                'ZX_HALT_N', 'ZX_BUSRQ_N', 'ZX_WAIT_N', 'ZX_RFSH_N', 'ZX_BUSACK_N'):
        rules[net] = thru
    rules['ZX_ROMCS_N'] = thru | {'U_ROMCS'}
    rules['ZX_ROM1OE_N'] = thru | {'U_ROM1'}
    rules['ZX_ROM2OE_N'] = thru | {'U_ROM2'}
    rules['ZX_RESET_N'] = thru | {'U_RS', 'SW_ZXRST', 'RN_ST2', 'U_ST4'}
    rules['ZX_NMI_N'] = thru | {'U_RS'}
    rules['ZX_5V'] = thru | {'R_5VSH', 'U_A15', 'C_A15'}
    for num in design.DATA:
        rules[num] = thru | {'RS_D1', 'RS_D2', 'RN_D1', 'RN_D2'}   # 33R in line, 100k pull-down on the lane
    return rules


def check_touch():
    nets = design.nets()
    for net, allowed in touch_rules().items():
        keys = {design.BY_REF[rval].key for rval, _unused in nets[net]}
        chk('%s reaches %s (allowed: %s)' % (net, sorted(keys - allowed), sorted(allowed)), keys <= allowed)
    # the drivers on /RESET and /NMI are open drain (the 74LVC2G07), on /ROMCS / ROM OEs the 3-state 1G126
    chk('/RESET and /NMI driver is the open-drain 74LVC2G07', design.BY_KEY['U_RS'].value == '74LVC2G07')
    for kval in ('U_ROMCS', 'U_ROM1', 'U_ROM2'):
        chk('%s is a 74LVC1G126 (high or Z, never low)' % kval, design.BY_KEY[kval].value == '74LVC1G126')
    # upper 28 and lower 20 are different nets
    chk('upper 28 (+2A/+3 RESET) is not lower 20 (/RESET)', design.EDGE['B28'][0] != design.EDGE['A20'][0])
    # J1's spare and key positions are not connected
    socket = design.BY_KEY['J_ZX'].pins
    for pnt in design.J1_SPARE_PADS + design.J1_KEY_PADS:
        chk('J1 pad %s (spare / key) is not connected' % pnt, socket.get(pnt) is None)


def check_netlist():
    from tmpdir import tmp
    fname = tmp('edge.net')
    subprocess.run(['kicad-cli', 'sch', 'export', 'netlist', '--format', 'kicadsexpr', '-o', fname,
                    os.path.join(PRJ, design.PROJECT + '.kicad_sch')], check=True, capture_output=True)
    tree = parse(open(fname).read())
    got = {}
    for num in findall(find(tree, 'nets'), 'net'):
        name = str(find(num, 'name')[1]).rsplit('/', 1)[-1]
        for node in findall(num, 'node'):
            got[(str(find(node, 'ref')[1]), str(find(node, 'pin')[1]))] = name
    socket, fingers = design.KEY['J_ZX'], design.KEY['J_TP']
    for pad, (net, _unused) in design.EDGE.items():
        chk('netlist: J1 pad %s (%s) is %s' % (design.J1_PAD[pad], pad, net),
            got.get((socket, design.J1_PAD[pad])) == net)
        chk('netlist: J2 %s is %s' % (pad, design.TP_NET[pad]), got.get((fingers, pad)) == design.TP_NET[pad])


# ---- the board ---------------------------------------------------------------------------------------------------
def rot_pt(xpos, ypos, first):
    rval = math.radians(first)
    return xpos * math.cos(rval) + ypos * math.sin(rval), -xpos * math.sin(rval) + ypos * math.cos(rval)


def check_board(pcb):
    tree = parse(open(pcb).read())
    fps = {}
    for footprint in findall(tree, 'footprint'):
        ref = next(str(pnt[2]) for pnt in findall(footprint, 'property') if pnt[1] == 'Reference')
        fps[ref] = footprint

    def pads(ref):
        footprint = fps[ref]
        at_node = find(footprint, 'at')
        fp_x, fp_y, rot = float(at_node[1]), float(at_node[2]), float(at_node[3]) if len(at_node) > 3 else 0.0
        out = {}
        for pad in findall(footprint, 'pad'):
            pad_a = find(pad, 'at')
            delta_x, delta_y = rot_pt(float(pad_a[1]), float(pad_a[2]), rot)
            out[str(pad[1])] = (round(fp_x + delta_x, 3), round(fp_y + delta_y, 3),
                                [str(layer) for layer in find(pad, 'layers')[1:]])
        return out, str(find(footprint, 'layer')[1])
    j1p, j1l = pads(design.KEY['J_ZX'])
    j2p, j2l = pads(design.KEY['J_TP'])
    chk('J1 is on the underside (B.Cu), got %s' % j1l, j1l == 'B.Cu')
    x_end = None
    for position in design.POSITIONS:
        pad_up, pad_low = j1p[design.J1_PAD['B%d' % position]], j1p[design.J1_PAD['A%d' % position]]
        pad_up2, fill = j2p['B%d' % position], j2p['A%d' % position]
        chk('position %d: J1 pads in line (%.3f / %.3f)' % (position, pad_up[0], pad_low[0]),
            abs(pad_up[0] - pad_low[0]) < 0.01)
        chk('position %d: J1 upper (odd) pad is the front row, south of the lower' % position, pad_up[1] > pad_low[1])
        chk('position %d: J2 fingers in line with J1 (%.3f / %.3f / %.3f)' % (position, pad_up[0], pad_up2[0], fill[0]),
            abs(pad_up2[0] - pad_up[0]) < 0.01 and abs(fill[0] - pad_up[0]) < 0.01)
        chk('position %d: J2 B on F.Cu, A on B.Cu' % position, 'F.Cu' in pad_up2[2] and 'B.Cu' in fill[2])
        if x_end is None:
            x_end = pad_up[0]
        chk('position %d at x1 + (n - 1) * 2.54 (pin 1 west)' % position,
            abs(pad_up[0] - (x_end + (position - 1) * 2.54)) < 0.01)
    for pnt in design.J1_SPARE_PADS + design.J1_KEY_PADS:     # no net, or KiCad's own unconnected-(...) net of a no-connect pin
        net_node = find(next(pad for pad in findall(fps[design.KEY['J_ZX']], 'pad') if str(pad[1]) == pnt), 'net')
        chk('J1 pad %s on no net' % pnt, net_node is None or str(net_node[1]).strip('"').startswith('unconnected-'))
    # the outline: J2's key slot at position 5, the front edge 4.8 mm south of J1's front tail row
    edges = []
    for gr_line in findall(tree, 'gr_line'):
        if str(find(gr_line, 'layer')[1]) == 'Edge.Cuts':
            sval, elem = find(gr_line, 'start'), find(gr_line, 'end')
            edges.append(((float(sval[1]), float(sval[2])), (float(elem[1]), float(elem[2]))))
    x_5v = j2p['B4'][0] + 2.54
    near = [edge for edge in edges if all(abs(pnt[0] - x_5v) < 1.2 for pnt in edge) and abs(edge[0][1] - edge[1][1]) > 5.0]
    chk('J2 key slot: two Edge.Cuts walls within 1.2 mm of position 5 (x %.2f), %d found' % (x_5v, len(near)),
        len(near) >= 2)
    front_row = j1p[design.J1_PAD['B1']][1]
    yvals = max(max(first[1], second[1]) for first, second in edges)
    chk('board front edge (y %.3f) 4.8 mm south of J1\'s front tail row (y %.3f)' % (yvals, front_row),
        abs(yvals - (front_row + 4.8)) < 0.05)


def main():
    if os.path.exists(os.path.join(MAME, 'src/devices/bus/spectrum/exp.h')):
        src = open(os.path.join(MAME, 'src/devices/bus/spectrum/exp.h')).read()
        for line in MAME_TABLE.split('\n'):
            chk('MAME exp.h still has: %s' % line.strip(), line.rstrip() in src)
    else:
        print('note: no MAME source at %s: the embedded exp.h table is used as is' % MAME)
    compare('MAME exp.h', mame_rows())
    compare('+3 manual ch.10', plus3_rows())
    compare('k1', k1_rows(), known={(28, 'U', '+3'): 'never touched by the card: passed through'})
    check_touch()
    check_netlist()
    pcb = os.path.join(PRJ, design.PROJECT + '.kicad_pcb')
    if os.path.exists(pcb):
        check_board(pcb)
    print('edge_pinout: %d checks, %d failed' % (count, fails))
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
