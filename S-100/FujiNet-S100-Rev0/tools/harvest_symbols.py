#!/usr/bin/env python3
"""Refresh tools/symcache.sexpr: the flattened stock KiCad symbols gen_sch.py
embeds in the sheets, so the generator never depends on another project or
on the KiCad version installed when the sheets are next opened.

Every symbol comes from the installed KiCad symbol libraries
(/usr/share/kicad/symbols, or $KICAD_SYMBOL_DIR).  Derived symbols
("extends", e.g. RP2354B extends RP2350B) are flattened the way eeschema
does it: the parent's units and drawings under the derived name, the derived
symbol's own properties on top.

Usage: python3 tools/harvest_symbols.py        (rewrites tools/symcache.sexpr)
"""
import copy, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexpr import parse, dump, find, findall, Q

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, 'symcache.sexpr')
KICAD_SYMS = os.environ.get('KICAD_SYMBOL_DIR', '/usr/share/kicad/symbols')

# lib -> symbols to flatten from the stock libraries
STOCK = {
    'MCU_RaspberryPi': ['RP2354B'],
    '74xx': ['74HC245', '74LS541', '74HC688', '74HC165', '74HC00', '74LS08', '74LS32', '74HC74', '74LS07'],
    '74xGxx': ['74LVC2G17', '74LVC1G08', '74AHCT1G32'],
    'RF_Module': ['ESP32-S3-WROOM-1'],
    'Interface_USB': ['CP2102N-Axx-xQFN28'],
    'Connector': ['USB_C_Receptacle_USB2.0_16P', 'TestPoint'],
    'Jumper': ['SolderJumper_2_Open'],
    'Power_Management': ['TPS2116DRL'],
    'Device': ['R', 'C', 'L', 'LED', 'R_Pack04_Split', 'Crystal_GND24', 'Polyfuse', 'D_Zener'],
    'Diode': ['BAT54C'],
    'LED': ['WS2812B-2020'],
    'Regulator_Linear': ['AP2112K-3.3'],
    'Regulator_Switching': ['TLV62569DBV', 'AP63205WU'],
    'Switch': ['SW_Push'],
    'Transistor_BJT': ['UMH3N'],
    'Power_Protection': ['USBLC6-2SC6'],
    'power': ['GND', '+5V', '+3V3', '+1V1', 'VBUS', 'PWR_FLAG'],   # rail symbols (Value = net name)
}


def flatten(lib, name, syms):
    sval = syms[name]
    ext = find(sval, 'extends')
    if not ext:
        out = copy.deepcopy(sval)
    else:
        out = flatten(lib, str(ext[1]), syms)
        parent = out[1].split(':', 1)[1]
        # the derived symbol's properties replace the parent's of the same name
        mine = {str(pnt[1]): pnt for pnt in findall(sval, 'property')}
        for idx, elem in enumerate(out):
            if isinstance(elem, list) and elem and elem[0] == 'property' and str(elem[1]) in mine:
                out[idx] = copy.deepcopy(mine.pop(str(elem[1])))
        first_sub = next(idx for idx, elem in enumerate(out) if isinstance(elem, list) and elem and elem[0] == 'symbol')
        for pnt in mine.values():
            out.insert(first_sub, copy.deepcopy(pnt)); first_sub += 1
        for sub in findall(out, 'symbol'):
            sub[1] = Q(name + str(sub[1])[len(parent):])
    out[1] = Q(lib + ':' + name)
    return out


def main():
    got = {}
    for lib, names in STOCK.items():
        tree = parse(open(os.path.join(KICAD_SYMS, lib + '.kicad_sym')).read())
        syms = {str(sval[1]): sval for sval in tree[1:] if isinstance(sval, list) and sval[0] == 'symbol'}
        for name in names:
            fobj = flatten(lib, name, syms)
            got[fobj[1]] = fobj
    out = ['symcache'] + [got[kval] for kval in sorted(got)]
    open(CACHE, 'w').write(dump(out) + '\n')
    print('\n'.join(sorted(got)))


if __name__ == '__main__':
    main()
