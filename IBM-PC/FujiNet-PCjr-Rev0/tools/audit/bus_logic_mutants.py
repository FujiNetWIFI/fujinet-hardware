#!/usr/bin/env python3
"""Run tools/audit/bus_logic.py on deliberately broken copies of the netlist: each must fail it.

  oe_high     the data switch's OE* on +3V3_RP (the bus never reaches D0-D7)
  vcc_s3      a switch's VCC on +3V3 (the S3's rail: it would pass 5 V to an unpowered RP)
  rdy_bridged the READY hook's switch channel wired straight to READY (no jumper: the hook on the bus)
  dec_i0      the RAM decoder's input 0 high (the RAM answers over the PCjr's own 128K)
  dec_i5      the RAM decoder's input 5 high (the RAM answers at A0000h-BFFFFh: video)
  ram_on_5v   the SRAM's VCC on +5V (the mux output: powered from USB with the PCjr off)
  ram_oe_we   the SRAM's OE* and WE* swapped (-MEMW on OE*: it answers writes)

Usage: python3 tools/audit/bus_logic_mutants.py      exit 1 unless every mutant fails the gate
"""
import os, subprocess, sys, tempfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.dirname(os.path.dirname(HERE))
GATE = os.path.join(HERE, 'bus_logic.py')


def mutate(src, dst, fn):
    tree = ET.parse(src)
    fn(tree)
    tree.write(dst)


def move_node(tree, ref, pin, to_net):
    root = tree.getroot()
    nets = {n.get('name'): n for n in root.iter('net')}
    for net in root.iter('net'):
        for nd in list(net.iter('node')):
            if nd.get('ref') == ref and nd.get('pin') == pin:
                net.remove(nd)
                target = next(n for name, n in nets.items() if name.rsplit('/', 1)[-1] == to_net)
                target.append(nd)
                return
    raise SystemExit('no %s.%s' % (ref, pin))


def main():
    work = tempfile.mkdtemp(prefix='fujinet-pcjr-mut-')
    base = os.path.join(work, 'base.xml')
    subprocess.run(['kicad-cli', 'sch', 'export', 'netlist', '--format', 'kicadxml', '-o', base,
                    os.path.join(PRJ, 'FujiNet-PCjr-Rev0.kicad_sch')], check=True, capture_output=True)
    comps = {c.get('ref'): c.findtext('value') for c in ET.parse(base).getroot().iter('comp')}
    sw = sorted(r for r, v in comps.items() if v == 'SN74CB3T3245')
    tree = ET.parse(base)
    data_sw = next(nd.get('ref') for net in tree.getroot().iter('net') if net.get('name').endswith('/RP_D0')
                   for nd in net.iter('node') if nd.get('ref') in sw)
    rdy = next((nd.get('ref'), nd.get('pin')) for net in tree.getroot().iter('net')
               if net.get('name').endswith('/HOOK_RDY') for nd in net.iter('node') if nd.get('ref') in sw)
    ram = next(r for r, v in comps.items() if v == 'CY62148ELL-45ZSXI')
    dec = next(r for r, v in comps.items() if v == '74HCT151')
    fn_pin = lambda ref, fnc: next(nd.get('pin') for net in tree.getroot().iter('net') for nd in net.iter('node')
                                   if nd.get('ref') == ref and (nd.get('pinfunction') or '').split('_')[0] == fnc)

    def swap_oe_we(t):
        move_node(t, ram, fn_pin(ram, '~{OE}'), 'JR_MEMW_N')
        move_node(t, ram, fn_pin(ram, '~{WE}'), 'JR_MEMR_N')
    mutants = {'oe_high': lambda t: move_node(t, data_sw, '19', '+3V3_RP'),
               'vcc_s3': lambda t: move_node(t, sw[0], '20', '+3V3'),
               'rdy_bridged': lambda t: move_node(t, rdy[0], rdy[1], 'JR_READY'),
               'dec_i0': lambda t: move_node(t, dec, fn_pin(dec, 'I0'), 'PCJR_5V'),
               'dec_i5': lambda t: move_node(t, dec, fn_pin(dec, 'I5'), 'PCJR_5V'),
               'ram_on_5v': lambda t: move_node(t, ram, fn_pin(ram, 'VCC'), '+5V'),
               'ram_oe_we': swap_oe_we}
    bad = 0
    for name, fn in mutants.items():
        path = os.path.join(work, name + '.xml')
        mutate(base, path, fn)
        res = subprocess.run([sys.executable, GATE], env=dict(os.environ, BUS_LOGIC_XML=path),
                             capture_output=True, text=True)
        last = res.stdout.strip().splitlines()[-1] if res.stdout.strip() else res.stderr[-200:]
        print('%-12s exit %d  %s' % (name, res.returncode, last))
        bad += res.returncode == 0
    print('bus_logic mutants: %d of %d caught' % (len(mutants) - bad, len(mutants)))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
