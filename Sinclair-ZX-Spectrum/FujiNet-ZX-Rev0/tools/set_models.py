#!/usr/bin/env python3
"""Point every footprint at a 3D model bundled in 3d/ (${KIPRJMOD}/3d/...),
in the library AND in the board (without touching routing), so the 3D
viewer / `kicad-cli pcb render` works on any machine -- no dependency on
KiCad's optional 3D-model package.

Model sources (see 3d/README.md): KiCad's own kicad-packages3D for stock
footprints (copied from Astrocade/rev0/3d or fetched from the library
repository); LCSC/EasyEDA models (easyeda2kicad) for the parts KiCad has
none for (Abracon AOTA inductor, HRO USB-C, RP2354B QFN-80); simple STEP stand-ins
(tools/make_models.py) for the SK6812SIDE-A and the ESP32-S3-WROOM-1U (no model published).  Footprints without a model in
3d/ are left without one (the board still renders).

Usage: python3 tools/set_models.py
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexpr import parse, dump, find, Q

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.dirname(HERE)
LIB = os.path.join(PRJ, 'FujiNet-ZX.pretty')
PCB = os.environ.get('SET_MODELS_PCB') or os.path.join(PRJ, 'FujiNet-ZX-Rev0.kicad_pcb')

# footprint -> (model file in 3d/, offset xyz mm (KiCad 3D: +y is up), rotate xyz deg)
# KiCad places a model as  footprint * T(offset) * R(rotate) * v : the offset is applied
# AFTER the rotation, in the footprint frame (3D +y = footprint -y).
MODELS = {
    'TSSOP-20_4.4x6.5mm_P0.65mm': ('TSSOP-20_4.4x6.5mm_P0.65mm.step', (0, 0, 0), (0, 0, 0)),
    'PinHeader_2x10_P2.54mm_Vertical': ('PinHeader_2x10_P2.54mm_Vertical.step', (0, 0, 0), (0, 0, 0)),
    'Fuse_1206_3216Metric': ('Fuse_1206_3216Metric.step', (0, 0, 0), (0, 0, 0)),
    # the EasyEDA-derived DIP switch: KiCad's generic model, centered, lying along x: turned -90 onto the footprint's
    # columns (as the C1P / TRS-80 cards' 2- and 3-way)
    'SW_DIP_SPSTx03_SMD_P2.54mm_HX': ('SW_DIP_SPSTx03_Slide_6.7x9.18mm_W8.61mm_P2.54mm_LowProfile.step',
                                      (0, 0, 0), (0, 0, -90)),
    # the antenna jack and its U.FL feed: the vendors' models via LCSC / EasyEDA (C2874825, C88374)
    'RP-SMA_HJ-SMA858_Horizontal': ('RP-SMA_HJ-SMA858.step', (0, 0, 0), (0, 0, 0)),
    'U.FL_Hirose_U.FL-R-SMT-1': ('U.FL_Hirose_U.FL-R-SMT-1.step', (0, 0, 0), (0, 0, 0)),
    'C_0603_1608Metric': ('C_0603_1608Metric.step', (0, 0, 0), (0, 0, 0)),
    'C_0805_2012Metric': ('C_0805_2012Metric.step', (0, 0, 0), (0, 0, 0)),
    'R_0603_1608Metric': ('R_0603_1608Metric.step', (0, 0, 0), (0, 0, 0)),
    'R_Array_Convex_4x0603': ('R_Array_Convex_4x0603.step', (0, 0, 0), (0, 0, 0)),
    'LED_0603_1608Metric': ('LED_0603_1608Metric.step', (0, 0, 0), (0, 0, 0)),
    'LED_SK6812SIDE-A_4x1.6mm': ('LED_SK6812SIDE-A.step', (0, 0, 0), (0, 0, 0)),
    'D_SMA': ('D_SMA.step', (0, 0, 0), (0, 0, 0)),
    'D_SOD-523': ('D_SOD-523.step', (0, 0, 0), (0, 0, 0)),
    'SOT-23': ('SOT-23.step', (0, 0, 0), (0, 0, 0)),
    'SOT-363_SC-70-6': ('SOT-363_SC-70-6.step', (0, 0, 0), (0, 0, 0)),
    'TSOT-23-6': ('TSOT-23-6.step', (0, 0, 0), (0, 0, 0)),
    'SOT-23-6': ('SOT-23-6.step', (0, 0, 0), (0, 0, 0)),
    'SOT-583-8': ('SOT-583-8.step', (0, 0, 0), (0, 0, 0)),
    # TS-1187A (5.1 x 5.1 x 1.5 mm): the TL3342's model (5.2 x 5.2 x 1.5) stands in -- no KiCad or
    # LCSC model (as FujiNet-StudioII / 7800 Rev0)
    'SW_SPST_TS-1187A': ('SW_SPST_TL3342.step', (0, 0, 0), (0, 0, 0)),
    'Crystal_SMD_3225-4Pin_3.2x2.5mm': ('Crystal_SMD_3225-4Pin_3.2x2.5mm.step', (0, 0, 0), (0, 0, 0)),
    'L_Sunlord_SWPA4030S': ('L_Sunlord_SWPA4030S.step', (0, 0, 0), (0, 0, 0)),
    'RPI_L_AOTA-B201610S3R3': ('AOTA-B201610S3R3.step', (0, 0, 0), (0, 0, 0)),
    'QFN-28-1EP_5x5mm_P0.5mm_EP3.35x3.35mm': ('QFN-28-1EP_5x5mm_P0.5mm_EP3.35x3.35mm.step', (0, 0, 0), (0, 0, 0)),
    'QFN-80-1EP_10x10mm_P0.4mm_EP3.4x3.4mm': ('RP2354B_QFN-80_10x10.step', (0, 0, 0), (0, 0, 0)),
    'RPI_C0402': ('C_0402_1005Metric.step', (0, 0, 0), (0, 0, 0)),
    'RPI_C0402_wide': ('C_0402_1005Metric.step', (0, 0, 0), (0, 0, 0)),
    'RPI_R0402': ('R_0402_1005Metric.step', (0, 0, 0), (0, 0, 0)),
    'SOT-23-5': ('SOT-23-5.step', (0, 0, 0), (0, 0, 0)),
    'ESP32-S3-WROOM-1': ('ESP32-S3-WROOM-1.step', (0, 0, 0), (0, 0, 0)),
    'ESP32-S3-WROOM-1U': ('ESP32-S3-WROOM-1U.step', (0, 0, 0), (0, 0, 0)),
    'SW_SPST_TL3342': ('SW_SPST_TL3342.step', (0, 0, 0), (0, 0, 0)),
    # LCSC model origin is on the front shell legs, mouth toward model +y: turned 180 the legs
    # sit at the footprint origin, so move them 1.045 mm toward the mouth (footprint +y) onto
    # the front SH slots (fp y +1.05); rear legs -> -3.13 slots, pegs -> -2.6 NPTH, tails over the pads
    'USB_C_Receptacle_HRO_TYPE-C-31-M-12': ('USB-C_HRO_TYPE-C-31-M-12.step', (0, -1.045, 0), (0, 0, 180)),
    # LCSC model origin is the card center on the locating-peg line (pegs at model (+/-4, 0));
    # the EasyEDA footprint has the pegs at (-4.9, 5.5) / (3.1, 5.5)
    'TF-SMD_TF-015': ('TF-015.step', (-0.9, -5.5, 0), (0, 0, 0)),
    # the vendors' models via LCSC / EasyEDA (tools/fetch_models.py, normalized: box centered, bottom at z 0), placed
    # with EasyEDA's own offsets: c_origin less the footprint's origin (3D +y = footprint -y) and z
    'ZX_Socket_ER60BGFBK': ('ZX_Socket_ER60BGFBK.step', (0, -7.6, -5.0), (0, 0, 0)),
    'DE9_Male_RA_CONNFLY_DS1037': ('DE9_Male_RA_CONNFLY_DS1037.step', (0, -6.35, -4.0), (0, 0, 0)),
    'AudioJack3_PJ-307C': ('AudioJack3_PJ-307C.step', (0, 1.9, -3.0), (0, 0, 180)),
    'TSSOP-16_4.4x5mm_P0.65mm': ('TSSOP-16_4.4x5mm_P0.65mm.step', (0, 0, 0), (0, 0, 90)),
    'LED_WS2812B-2020_PLCC4_2.0x2.0mm': ('LED_WS2812B-2020.wrl', (0, 0, 0), (0, 0, 0)),
}


def model(name):
    fobj, off, rot = MODELS[name]
    return ['model', Q('${KIPRJMOD}/3d/' + fobj), ['offset', ['xyz'] + list(off)],
            ['scale', ['xyz', 1, 1, 1]], ['rotate', ['xyz'] + list(rot)]]


def set_model(footprint, name):
    footprint[:] = [elem for elem in footprint if not (isinstance(elem, list) and elem and elem[0] == 'model')]
    if name in MODELS:
        kval = next((idx for idx,
                     elem in enumerate(footprint) if isinstance(elem, list) and elem and elem[0] == 'embedded_fonts'),
                    len(footprint))
        footprint.insert(kval, model(name))


for fname in sorted(os.listdir(LIB)):
    name = fname[:-len('.kicad_mod')]
    tree = parse(open(os.path.join(LIB, fname)).read())
    set_model(tree, name)
    open(os.path.join(LIB, fname), 'w').write(dump(tree) + '\n')
    for fobj, *_unused in [MODELS[name]] if name in MODELS else []:
        if not os.path.exists(os.path.join(PRJ, '3d', fobj)):
            print('no model file for %s (%s)' % (name, fobj))

second = parse(open(PCB).read())
num = 0
for elem in second:
    if isinstance(elem, list) and elem and elem[0] == 'footprint':
        set_model(elem, str(elem[1]).split(':')[1])
        num += 1
open(PCB, 'w').write(dump(second) + '\n')
missing = sorted({fname[:-10] for fname in os.listdir(LIB)} - set(MODELS))
print('models set on %d board footprints; no model (by design): %s' % (num, ', '.join(missing)))
