#!/usr/bin/env python3
"""Write .kicad-happy.json (kicad-happy project config) with its component suppressions resolved
from tools/design.py keys, so a reference renumbering can never point a suppression at the wrong
part.  Net patterns are fnmatch globs written to match both bare names (VSENSE) and the
hierarchy-prefixed names (/power/MUX_PR1).

kicad-happy 2.2.1 applies suppressions in the EMC and thermal analyzers only: the schematic and
PCB analyzers report suppressed rules anyway.  Every finding, suppressed or not, is triaged in
docs/design-review-rev0.md.

Usage: python3 tools/audit/make_happy_config.py
"""
import json, os, sys
PRJ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(PRJ, 'tools'))
import design as design
import placement as placement

refs_of = lambda *keys: [design.KEY[key] for key in keys]
GRID = lambda *args: [pnt for num in args for pnt in (num, '*/' + num)]
HOLES = ['H%d' % (idx + 1) for idx in range(len(placement.HOLES))]

cfg = {
    'version': 1,
    'project': {'name': 'FujiNet-ZX Rev0', 'revision': '0', 'company': 'FujiNet', 'market': 'us',
                'emc_standard': 'fcc-class-b', 'pdn_transient_current_a': 0.2},
    'preferred_suppliers': ['lcsc'],
    'bom': {'field_priority': ['MPN', 'LCSC'], 'group_by': 'value+footprint'},
    'design_intent': {'product_class': 'prototype', 'target_market': 'hobby', 'ipc_class': 2,
                      'preferred_passive_size': '0603', 'operating_temp_range': [0, 70]},
    'analysis': {
        'output_dir': 'analysis', 'retention': 5, 'auto_diff': True, 'track_in_git': False,
        'power_rails': {
            # divider / filter nodes that only look like rails by name
            'ignore': GRID('VREG_AVDD', 'VBUS_SNS', 'BUCK_FB', 'ZX_5V_SNS'),
            'voltage_overrides': {'+3V3': 3.3, '+3V3_RP': 3.3, '+5V': 5.0, 'VBUS': 5.0, 'DVDD': 1.1,
                                  'ZX_5V': 5.0, 'JOY_5V': 5.0}}},
    'suppressions': [
        {'rule_id': 'LB-001',
         'reason': "Hierarchical label + sheet pin of the same net on two sheets (the root block diagram's wiring); "
                   'KiCad joins them by design.'},
        {'rule_id': 'CG-AUD', 'components': refs_of('J_ZX', 'J_TP'),
         'reason': "The ZX Spectrum's expansion edge as Sinclair defined it: three grounds (lower 6, 7, 14) among 56 "
                   "contacts.  The card's own copper has two full GND planes (In1, In4) under every line."},
        {'rule_id': 'EP-AUD', 'components': refs_of('J_ZX', 'J_TP'),
         'reason': "The Spectrum's edge is a backplane, not a user port: every line the card listens to meets a "
                   "74LVC buffer / Schmitt gate behind a 100k pull-down (and the data lines a 33R series resistor); "
                   "no Spectrum interface carries ESD parts on the bus."},
        {'rule_id': 'EP-AUD', 'components': refs_of('J_USB'),
         'reason': 'USB-C: the USBLC6-2SC6 clamps D+, D- and VBUS; CC1 / CC2 carry only the 5.1k Rd.'},
        {'rule_id': 'EP-AUD', 'components': refs_of('J_JOY'),
         'reason': "DE9 (Kempston): 1k series resistors into the 74LVC165A, 10k pull-ups, its 5 V on a 0.2 A PTC; "
                   "a joystick's switches to ground, as on every Spectrum joystick interface."},
        {'rule_id': 'DC-002', 'components': refs_of('U_AUTOPROG'),
         'reason': 'UMH3N is a dual pre-biased transistor (auto-program); it has no supply pin to decouple.'},
        {'rule_id': 'PU-001', 'components': refs_of('U_UART'),
         'reason': "CP2102N CHREN / CHR0 / CHR1 are the battery-charger detection outputs; unused here (no battery), "
                   "left open as on FujiNet-ChannelF Rev0."},
        {'rule_id': 'KO-001', 'components': HOLES + ['FID1', 'FID2', 'FID3'] + refs_of('U_S3'),
         'reason': "Deliberate rule areas: each shell hole and fiducial sits in its own clear circle (the analyzer "
                   "checks the circle's bounding box; KiCad DRC checks the circle and passes); the finger tab's "
                   "keep-outs are the gold fingers'; the S3's is Espressif's antenna keep-out in its own footprint."},
        {'rule_id': 'PM-002', 'components': refs_of('J_USB', 'J_SD', 'J_EAR', 'J_JOY', 'U_S3'),
         'reason': "At the board's side edges by design: the USB-C, the EAR jack and the DE9 on the west edge behind "
                   "the 48K's MIC / EAR plugs, the microSD on the east, the S3's antenna over the east edge."},
        {'rule_id': 'CC-002',
         'reason': "0.12 mm only where the geometry needs it: Raspberry Pi's own regulator-corner copper, the In2 "
                   "through-bus lanes' gaps (a 0.6 mm via between two 0.2 mm lanes 1.27 mm apart), the USB-C's "
                   "0.5 mm-pitch joins and finish_route --neck links between fine-pitch pins.  Nothing is below "
                   "JLCPCB's 0.09 mm multilayer minimum."},
        {'rule_id': 'TS-003', 'components': refs_of('U_LDO'),
         'reason': 'The thermal analyzer assumes 168 mA out of the AP2112K.  Its loads are the RP2354B (~60 mA at '
                   '200 MHz, flash in package), three 74LVC245A, nine single gates and the 74LVC165A (~5 mA '
                   'switching at Z80 rates) and pull-ups: ~70 mA, so (5.25 - 3.3) V x 70 mA = 137 mW; at the '
                   "datasheet's SOT25 theta-JA of 184 C/W (AP2112K p3) Tj = 25 + 25 = 50 C, 75 C at 50 C ambient "
                   'inside the shell.  The S3, microSD and CP2102N run from the TLV62569 buck (+3V3), not from it '
                   '(tools/audit/margins.py).'},
    ],
}
hdr = ('// kicad-happy project config for FujiNet-ZX Rev0 (JSONC) -- GENERATED by tools/audit/make_happy_config.py\n'
       '// from tools/design.py keys; do not edit.  kicad-happy 2.2.1 applies suppressions in the EMC and thermal\n'
       '// analyzers only.  Triage of every finding: docs/design-review-rev0.md.\n')
open(os.path.join(PRJ, '.kicad-happy.json'), 'w').write(hdr + json.dumps(cfg, indent=2) + '\n')
print('.kicad-happy.json: %d suppressions' % len(cfg['suppressions']))
