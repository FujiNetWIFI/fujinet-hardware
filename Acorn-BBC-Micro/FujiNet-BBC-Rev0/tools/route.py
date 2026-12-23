#!/usr/bin/env python3
"""Autoroute FujiNet-BBC-Rev0.kicad_pcb with Freerouting.

  1. pcbnew: export exports/FujiNet-BBC-Rev0.dsn (inner layers are
     'power' layers -> planes; the locked plane fan-out from gen_pcb.py is
     exported as fixed wiring)
  2. freerouting (headless) -> exports/FujiNet-BBC-Rev0.ses
  3. pcbnew: import the session, add GND pours on F.Cu and B.Cu over the
     body (the finger-strip rule areas keep the finger field clear), fill all zones, save
  4. ask KiCad's DRC how many connections are still open; if any, strip the
     pours and go round again from the routed board (--rounds)

Usage: python3 tools/route.py [--passes N] [--rounds N] [--jar PATH]
Default jar: ~/.local/share/freerouting/freerouting-2.4.1.jar
(https://github.com/freerouting/freerouting/releases, v2.4.1)
"""
import argparse, json, os, re, subprocess, sys, tempfile
import pcbnew
sys.path.insert(0, HERE := os.path.dirname(os.path.abspath(__file__)))
from sexpr import parse, dump, find

PRJ = os.path.dirname(HERE)
import design as design
NAME = design.PROJECT
PCB = os.path.join(PRJ, NAME + '.kicad_pcb')
EXP = os.path.join(PRJ, 'exports')


def pour(board, layer, net, name, hole=None):
    zpos = pcbnew.ZONE(board)
    zpos.SetLayer(layer)
    zpos.SetNetCode(board.GetNetInfo().GetNetItem(net).GetNetCode())
    zpos.SetZoneName(name)
    zpos.SetAssignedPriority(0)
    zpos.SetLocalClearance(pcbnew.FromMM(0.15))   # net-class/DRU clearances still apply
    zpos.SetMinThickness(pcbnew.FromMM(0.25))
    zpos.SetThermalReliefGap(pcbnew.FromMM(0.3))
    zpos.SetThermalReliefSpokeWidth(pcbnew.FromMM(0.4))
    zpos.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    outline = zpos.Outline()
    outline.NewOutline()
    import gen_pcb as gen_pcb
    for xpos, ypos in gen_pcb.BODY:
        outline.Append(pcbnew.FromMM(xpos), pcbnew.FromMM(ypos))
    if hole:
        height = outline.NewHole()
        for xpos, ypos in hole:                         # outline 0, hole h (the default -1 / -1 is the outline)
            outline.Append(pcbnew.FromMM(xpos), pcbnew.FromMM(ypos), 0, height)
        assert outline.HoleCount(0) == 1
    board.Add(zpos)


def reg_cut():
    """Raspberry Pi's regulator corner (gen_pcb.REG_CUT), turned with the RP: no F.Cu GND pour there --
    the graft's PGND pour meets main GND only through its own vias, and nothing but its pads lies under
    the inductor (RP2350 datasheet 6.3.8.1; FujiNet-StudioII Rev0's)."""
    import gen_pcb as gen_pcb
    if not gen_pcb.PLACE:
        gen_pcb.do_placement(gen_pcb.place)
    return [gen_pcb.rp_xy(xpos, ypos) for xpos, ypos in gen_pcb.REG_CUT]


def rp_keepout(dsn):
    """Freerouting only (FujiNet-StudioII Rev0's): a keep-out on F.Cu (no wires, no vias) over the square
    inside the RP2354B's pin rows, where gen_pcb.rp_support's +3V3_RP / DVDD rings, their stubs and vias
    and the exposed pad's vias lie.  KiCad exports those F.Cu rings to the DSN as conduction 'planes',
    which Freerouting will drop vias into (the first route put three there and cut the +3V3_RP ring
    into islands); a KiCad rule area would flag the locked copper itself, so the keep-out exists for
    the router alone."""
    import gen_pcb as gen_pcb
    if not gen_pcb.PLACE:
        gen_pcb.do_placement(gen_pcb.place)
    height = gen_pcb.RP_KEEP
    pts = [gen_pcb.rp_xy(xpos, ypos) for xpos,
           ypos in ((-height, -height), (height, -height), (height, height), (-height, height), (-height, -height))]
    shape = '    (keepout "rp_under" (polygon F.Cu 0  %s))\n' % '  '.join(
        '%d %d' % (round(xpos * 1000), round(-ypos * 1000)) for xpos, ypos in pts)
    # and no via within RP_FAN of its center, about 1 mm past the pad ends: Freerouting's fan-out otherwise drops a
    # via beside a 0.4 mm-pitch pin and walls its neighbors in; here every pin leaves on F.Cu first (wires allowed)
    fobj = float(os.environ.get('RP_FAN', '6.4'))
    if fobj > 0:
        footprint = [gen_pcb.rp_xy(xpos, ypos) for xpos,
                     ypos in ((-fobj, -fobj), (fobj, -fobj), (fobj, fobj), (-fobj, fobj), (-fobj, -fobj))]
        shape += '    (via_keepout "rp_fan" (polygon F.Cu 0  %s))\n' % '  '.join(
            '%d %d' % (round(xpos * 1000), round(-ypos * 1000)) for xpos, ypos in footprint)
    txt = open(dsn).read()
    kval = txt.index('    (keepout ')
    open(dsn, 'w').write(txt[:kval] + shape + txt[kval:])


POURS = ('GND_top', 'GND_bottom')


def strip_pours():
    """Remove the outer-layer GND pours (text edit: the SWIG zone iterators
    are unusable under Python 3.14) so the router sees bare copper."""
    tree = parse(open(PCB).read())
    tree = [elem for elem in tree if not (isinstance(elem, list) and elem and elem[0] == 'zone'
                                          and find(elem, 'name') and find(elem, 'name')[1] in POURS)]
    open(PCB, 'w').write(dump(tree) + '\n')


def unconnected():
    fname = os.path.join(tempfile.gettempdir(), 'fujinet-bbc-rev0-route-drc-%d.json' % os.getpid())
    subprocess.run(['kicad-cli', 'pcb', 'drc', '--refill-zones', '--format', 'json', '-o', fname, PCB], capture_output=True)
    return len(json.load(open(fname)).get('unconnected_items', []))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--passes', type=int, default=60)
    parser.add_argument('--rounds', type=int, default=1)
    parser.add_argument('--jar', default=os.path.expanduser('~/.local/share/freerouting/freerouting-2.4.1.jar'))
    parser.add_argument('--timeout', type=int, default=7200)
    parser.add_argument('--strategy', default=None, help='freerouting -us (greedy|global|hybrid)')
    first = parser.parse_args()
    os.makedirs(EXP, exist_ok=True)
    dsn, ses = os.path.join(EXP, NAME + '.dsn'), os.path.join(EXP, NAME + '.ses')
    for rnd in range(1, first.rounds + 1):
        strip_pours()
        board = pcbnew.LoadBoard(PCB)
        assert pcbnew.ExportSpecctraDSN(board, dsn)
        rp_keepout(dsn)
        if os.path.exists(ses):
            os.remove(ses)
        log = open(os.path.join(EXP, 'freerouting.log'), 'w')
        subprocess.run(['java', '-jar', first.jar, '-de', dsn, '-do', ses, '-mp', str(first.passes)]
                       + (['-us', first.strategy] if first.strategy else []) + ['--gui.enabled=false']
                       # FR_SETTINGS: extra Freerouting settings, e.g. --router.fanout.enabled=false (its fan-out drops a via
                       # beside each pad, which at the RP2354B's 0.4 mm pitch walls the neighboring pins in)
                       + os.environ.get('FR_SETTINGS', '').split(), stdout=log, stderr=subprocess.STDOUT, timeout=first.timeout, check=True)
        txt = open(os.path.join(EXP, 'freerouting.log')).read()
        found = re.findall(r'final score: ([\d.]+) \((\d+) unrouted and (\d+) violations\)', txt)
        board = pcbnew.LoadBoard(PCB)
        assert pcbnew.ImportSpecctraSES(board, ses)
        pour(board, pcbnew.F_Cu, 'GND', 'GND_top', reg_cut())
        pour(board, pcbnew.B_Cu, 'GND', 'GND_bottom')
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        pcbnew.SaveBoard(PCB, board)
        left = unconnected()
        print('round %d: freerouting %s; KiCad unconnected: %d' % (rnd, found[-1] if found else '?', left))
        if left == 0:
            break
    print('routed board saved')


if __name__ == '__main__':
    main()
