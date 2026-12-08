#!/usr/bin/env python3
"""A STEP stand-in for the part no vendor or KiCad model exists for, into 3d/ (so the board's STEP and the bracket
fit check carry them):

  LED_SK6812SIDE-A.step     SK6812SIDE-A-RVS: a 4.0 x 1.6 x 2.0 mm white body, its lens on the footprint's +y face

STEP in mm, x right, y up (= the footprint's -y), z up off the board; coloured (a CadQuery assembly).

Usage: <a Python with CadQuery> tools/make_models.py
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), '3d')
import cadquery as cq    # noqa: E402


def box(x0, y0, z0, x1, y1, z1, rgb):
    """An axis-aligned box from footprint coordinates (mm, y down)."""
    return (cq.Workplane('XY').box(abs(x1 - x0), abs(y1 - y0), abs(z1 - z0))
            .translate(((x0 + x1) / 2, -(y0 + y1) / 2, (z0 + z1) / 2)), rgb)


def write(name, shapes):
    asm = cq.Assembly(name=os.path.splitext(name)[0])
    for k, (wp, rgb) in enumerate(shapes):
        asm.add(wp, name='p%d' % k, color=cq.Color(*rgb))
    asm.save(os.path.join(OUT, name), exportType='STEP')
    print('wrote', name)


WHITE, LENS = (0.92, 0.92, 0.90), (0.85, 0.85, 1.0)
write('LED_SK6812SIDE-A.step', [box(-2.0, -0.8, 0.0, 2.0, 0.7, 2.0, WHITE), box(-1.4, 0.7, 0.35, 1.4, 0.8, 1.65, LENS)])
