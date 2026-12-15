#!/usr/bin/env python3
"""Run tools/audit/bus_logic.py on deliberately broken copies of the netlist: each must fail it.

  oe_rail      the data '245's OE* on +3V3_RP (it never listens: the C1P Rev0 blocker, 2026-12-03)
  oe_rd        the data '245's OE* straight from /RD (no DRIVE term: deaf to every write)
  dir_gnd      the data '245's DIR on GND (the card can never answer a read)
  rom_low      a 74LVC1G126's A input on GND (it would pull /ROMCS LOW while "holding the ROM off")
  a15_on_rp    the through-port's A15 gate on +3V3_RP (the device behind loses A15 with the card unpowered)
  reset_pp     the /RESET / /NMI driver a push-pull 74LVC2G17 instead of the open-drain 74LVC2G07
  addr_dir     an address '245's DIR on GND (the RP never sees those address lines)

Usage: python3 tools/audit/bus_logic_mutants.py      exit 1 unless every mutant fails the gate
"""
import os, subprocess, sys, tempfile
import xml.etree.ElementTree as ElementTree

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.dirname(os.path.dirname(HERE))
GATE = os.path.join(HERE, 'bus_logic.py')


def move_node(tree, ref, pin, to_net):
    root = tree.getroot()
    nets = {num.get('name'): num for num in root.iter('net')}
    for net in root.iter('net'):
        for node in list(net.iter('node')):
            if node.get('ref') == ref and node.get('pin') == pin:
                net.remove(node)
                target = next(val for name, val in nets.items() if name.rsplit('/', 1)[-1] == to_net)
                target.append(node)
                return
    raise SystemExit('no %s.%s' % (ref, pin))


def set_value(tree, ref, value):
    for cval in tree.getroot().iter('comp'):
        if cval.get('ref') == ref:
            cval.find('value').text = value
            return
    raise SystemExit('no %s' % ref)


def main():
    work = tempfile.mkdtemp(prefix='fujinet-zx-mut-')
    base = os.path.join(work, 'base.xml')
    subprocess.run(['kicad-cli', 'sch', 'export', 'netlist', '--format', 'kicadxml', '-o', base,
                    os.path.join(PRJ, 'FujiNet-ZX-Rev0.kicad_sch')], check=True, capture_output=True)
    tree = ElementTree.parse(base)
    comps = {cval.get('ref'): cval.findtext('value') for cval in tree.getroot().iter('comp')}
    node_net = {(node.get('ref'), node.get('pin')): net.get('name').rsplit('/', 1)[-1]
                for net in tree.getroot().iter('net') for node in net.iter('node')}
    bufs = sorted(key for key, val in comps.items() if val == '74LVC245A')
    data = next(buf for buf in bufs if node_net[(buf, '1')] == 'DRIVE')
    addr = next(buf for buf in bufs if buf != data)
    g126 = sorted(key for key, val in comps.items() if val == '74LVC1G126')[0]
    g32 = next(key for key, val in comps.items() if val == '74AHCT1G32' and 'A15_DENY' in (node_net[(key, '1')], node_net[(key, '2')]))
    g07 = next(key for key, val in comps.items() if val == '74LVC2G07')
    mutants = {'oe_rail': lambda tval: move_node(tval, data, '19', '+3V3_RP'),
               'oe_rd': lambda tval: move_node(tval, data, '19', 'RP_RD_N'),
               'dir_gnd': lambda tval: move_node(tval, data, '1', 'GND'),
               'rom_low': lambda tval: move_node(tval, g126, '2', 'GND'),
               'a15_on_rp': lambda tval: move_node(tval, g32, '5', '+3V3_RP'),
               'reset_pp': lambda tval: set_value(tval, g07, '74LVC2G17'),
               'addr_dir': lambda tval: move_node(tval, addr, '1', 'GND')}
    bad = 0
    for name, val in mutants.items():
        tval = ElementTree.parse(base)
        val(tval)
        path = os.path.join(work, name + '.xml')
        tval.write(path)
        res = subprocess.run([sys.executable, GATE, path], capture_output=True, text=True)
        last = res.stdout.strip().splitlines()[-1] if res.stdout.strip() else res.stderr[-200:]
        print('%-10s exit %d  %s' % (name, res.returncode, last))
        bad += res.returncode == 0
    print('bus_logic mutants: %d of %d caught' % (len(mutants) - bad, len(mutants)))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
