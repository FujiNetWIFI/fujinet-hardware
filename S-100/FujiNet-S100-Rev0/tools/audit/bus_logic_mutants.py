#!/usr/bin/env python3
"""Run tools/audit/bus_logic.py on deliberately broken copies of the netlist: each must fail it.

Each mutant moves one pin to another net, or makes one part another: a stuck enable, a missing qualifier, two gate inputs
taken from the wrong net, a flip-flop cleared by the wrong line, a chain wired out of order, a push-pull bus driver.

Usage: python3 tools/audit/bus_logic_mutants.py      exit 1 unless every mutant fails the gate
"""
import concurrent.futures, os, subprocess, sys, tempfile
import xml.etree.ElementTree as ElementTree

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.dirname(os.path.dirname(HERE))
GATE = os.path.join(HERE, 'bus_logic.py')
# name: (a net the part drives, its pin on that net, the pin to move, the net to move it to)
MOVES = {
    'di_oe1_low': ('BUS_DI0', None, '1', 'GND'),              # DI on in every pDBIN
    'di_oe2_low': ('BUS_DI0', None, '19', 'GND'),             # DI on before pDBIN, and with the machine off
    'dbin_only': ('DI_OE2_N', '8', '10', 'DBIN'),             # DI not held off by the missing bus power
    'rdq_no_mem': ('RDQ', '6', '5', 'GND'),                   # the boot page never reaches DI
    'ioq_no_out': ('IOQ', '3', '2', 'GND'),                   # OUT never decoded
    'pipe_no_inta': ('PIPE_N', '19', '17', 'GND'),            # an interrupt acknowledge decoded as I/O
    'pipe_no_ioq': ('PIPE_N', '19', '15', '+5V'),             # memory cycles decoded as I/O
    'pipe_a_swap': ('PIPE_N', '19', '2', 'B_A3'),             # A2 compared with A3's line
    'fdc_base': ('FDC_N', '19', '5', 'GND'),                  # the FDC at 00h
    'fdc_always': ('FDC_N', '19', '1', 'GND'),                # the FDC switch ignored
    'page_always': ('PGEQ_N', '19', '1', 'GND'),              # ROM_ON ignored
    'mem_no_inta': ('MEMQ', '3', '2', 'B_SMEMR'),             # sMEMR + sINTA reads the page
    'blk0_fixed': ('BLK0', '8', '10', '+5V'),                 # FDC and pipe told apart from the 2SIO only by BLK1
    'blk1_fdc': ('BLK1', '3', '2', '+5V'),                    # the FDC's block code
    'arm_no_reset': ('ARMCLR_N', '11', '13', '+5V'),          # reset does not end a wait
    'arm_no_clear': ('ARMCLR_N', '11', '12', '+5V'),          # the RP cannot end a wait
    'arm_dbin': ('ARM', '5', '3', 'DBIN'),                    # armed by pDBIN, not pSYNC
    'wait_no_arm': ('WAIT_N', '11', '12', '+5V'),             # PRDY from the decode alone
    'phan_always': ('PHAN_DIS', '11', '13', 'GND'),           # the PHANTOM switch ignored (one input)
    'rom_no_reset': ('ROMON_N', '6', '3', 'GND'),             # ROM_ON never set again
    'poj_by_romoff': ('POJ_N', '8', '13', 'ROMOFF_N'),        # the wrong pulse clears POJ
    'poc_ignored': ('RST_N', '4', '2', '+3V3_RP'),            # POC* does not reset the card
    'chain_order': ('DIP_Q', '9', '10', 'DIP_Q3'),            # the read-back chain skips a part
    'chain_bits': ('DIP_Q', '9', '6', 'PIPE_A3'),             # A2 and A3 swapped at one end
    'waitq_swap': ('RP_WAITQ', '15', '5', 'BLK0'),            # the RP's WAITQ from the block code
}


def main():
    work = tempfile.mkdtemp(prefix='fujinet-s100-mut-')
    base = os.path.join(work, 'base.xml')
    subprocess.run(['kicad-cli', 'sch', 'export', 'netlist', '--format', 'kicadxml', '-o', base,
                    os.path.join(PRJ, 'FujiNet-S100-Rev0.kicad_sch')], check=True, capture_output=True)
    short = lambda net: net.get('name').rsplit('/', 1)[-1]

    def mutate(name):
        tree = ElementTree.parse(base)
        nets = {short(net): net for net in tree.getroot().iter('net')}
        values = {comp.get('ref'): comp for comp in tree.getroot().iter('comp')}
        if name == 'prdy_push_pull':
            ref = next(ref for ref, comp in values.items() if comp.findtext('value') == '74LVC07A')
            for comp_pin, out in (('1', '2'),):          # PRDY from a gate that also drives high
                node = next(node for node in nets['BUS_PRDY'] if node.get('ref') == ref and node.get('pin') == out)
                nets['BUS_PRDY'].remove(node)
                gate = next(node for node in nets['WAIT_N'] if node.get('pin') == '11')
                nets['WAIT_N'].remove(gate)
                nets['BUS_PRDY'].append(gate)
        else:
            net, out, pin, target = MOVES[name]
            logic = lambda ref: values[ref].findtext('value').startswith('74') and values[ref].findtext('value') != '74AHCT1G32'
            ref = next(node.get('ref') for node in nets[net] if logic(node.get('ref')) and out in (None, node.get('pin')))
            for item in nets.values():
                for node in list(item):
                    if node.get('ref') == ref and node.get('pin') == pin:
                        item.remove(node)
                        moved = node
            nets[target].append(moved)
        path = os.path.join(work, name + '.xml')
        tree.write(path)
        res = subprocess.run([sys.executable, '-B', GATE, path], capture_output=True, text=True)
        last = res.stdout.strip().splitlines()[-1] if res.stdout.strip() else res.stderr[-200:]
        return name, res.returncode == 1 and last.startswith('bus_logic:'), last

    names = list(MOVES) + ['prdy_push_pull']
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        results = list(pool.map(mutate, names))
    for name, caught, last in results:
        print('%-15s %-8s %s' % (name, 'caught' if caught else 'MISSED', last))
    missed = sum(not caught for _name, caught, _last in results)
    print('bus_logic mutants: %d of %d caught' % (len(names) - missed, len(names)))
    return 1 if missed else 0


if __name__ == '__main__':
    sys.exit(main())
