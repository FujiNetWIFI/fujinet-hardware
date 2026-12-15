#!/usr/bin/env python3
"""Renders of the assembled card: the black shell closed round the routed board, J1 sawn, the plungers fitted.

KiCad's raytracer draws the board with every part's own 3D model; the shell goes into a scratch copy of the board
as extra VRML models on one added footprint, so the project's .kicad_pcb is never touched.
  1. case/FujiNet-ZX-Shell.scad's bottom_half(), top_half() (as fitted, not turned for printing) and
     plungers_fitted(), one STL each, in the shell's frame;
  2. J1 alone from the board (kicad-cli pcb export stl), its overhang sawn at |X| 35.56 as the fitted socket is;
  3. STL -> VRML 2.0 (KiCad's VRML unit is 0.1 inch);
  4. the scratch board: J1's own model hidden, a footprint CASE at J1's center / the south edge carrying the meshes;
  5. kicad-cli pcb render, one image per view.

Run after the board or the shell changes: python3 tools/render_case.py [--keep DIR]   (needs KiCad's pcbnew module)
Writes docs/case-assembled-front.png and docs/case-assembled-rear.png.
"""
import argparse, os, re, subprocess, sys
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import design as design  # noqa: E402
import placement as placement  # noqa: E402
from tmpdir import tmp  # noqa: E402

PCB = os.path.join(PRJ, design.PROJECT + '.kicad_pcb')
SHELL = os.path.join(PRJ, 'case', 'FujiNet-ZX-Shell.scad')
DOCS = os.path.join(PRJ, 'docs')
J1_SAW = 35.56        # the sawn ends' half-width (the shell's j1_saw)
J1_STEP = -0.4        # the rear section's front face: the overhang (sawn) is south of it (the shell's j1_step)
PCB_T = 1.6           # the shell's Z 0 is the board's underside; a top-side model's Z 0 is F.Cu

# satin black resin (a little lifted, or KiCad's lights leave the edges unreadable); J1's black plastic
BLACK = dict(diffuse=(0.07, 0.07, 0.075), specular=(0.35, 0.35, 0.37), shininess=0.3)
J1_BLACK = dict(diffuse=(0.04, 0.04, 0.045), specular=(0.2, 0.2, 0.2), shininess=0.2)
LIGHTS = ['--light-top', '0.5', '--light-side', '0.6', '--light-camera', '0.35']
PARTS = [   # (mesh, OpenSCAD call, material)
    ('bottom', 'bottom_half();', BLACK),
    ('top', 'top_half();', BLACK),
    ('plungers', 'plungers_fitted();', BLACK),
]
# view: (rotate X,Y,Z, zoom, pan)
VIEWS = {
    'front': ('-50,0,50', 0.66, ''),     # from the south-west: the roof, the west wall's ports, J1's sawn front
    'rear': ('-50,0,-130', 0.66, ''),    # from the north-east: the tab through the north notch, the microSD slot
}


def run(*cmd, cwd=None):
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if proc.returncode:
        sys.exit('%s failed:\n%s%s' % (cmd[0], proc.stdout[-2000:], proc.stderr[-2000:]))
    return proc.stdout + proc.stderr


def scad(name, body, work):
    src = os.path.join(work, name + '.scad')
    with open(src, 'w') as handle:
        handle.write('include <%s>\n%s\n' % (SHELL, body))
    out = os.path.join(work, name + '.stl')
    run('openscad', '-o', out, '-D', 'part="none"', src)   # "none": the shell file's own output branch stays silent
    return out


def j1_sawn(work):
    raw = os.path.join(work, 'j1.stl')
    run('kicad-cli', 'pcb', 'export', 'stl', '--no-board-body', '--component-filter', design.KEY['J_ZX'],
        '--user-origin', '%gx%gmm' % (placement.X_CENTER, placement.Y_SOUTH), '-f', '-o', raw, PCB)
    low, high = bbox(raw)
    # the shell's frame: the mouth 10.6 south of the edge, the body 9.25 below the board's underside
    assert abs(low[1] + 10.6) < 0.2 and abs(low[2] + 9.25) < 0.2, 'J1 export frame moved: %s %s' % (low, high)
    return scad('j1', 'difference() {\n  import("%s", convexity = 10);\n'
                '  for (x = [%g, %g]) translate([x, -30, -30]) cube([30, 30 + %g, 60]);\n}'
                % (raw, J1_SAW, -J1_SAW - 30, J1_STEP), work)


def facets(path):
    tri = []
    for line in open(path):
        width = line.split()
        if width and width[0] == 'vertex':
            tri.append((float(width[1]), float(width[2]), float(width[3])))
    return [tri[idx:idx + 3] for idx in range(0, len(tri), 3)]


def bbox(path):
    pts = [pnt for facet in facets(path) for pnt in facet]
    return [min(pnt[idx] for pnt in pts) for idx in range(3)], [max(pnt[idx] for pnt in pts) for idx in range(3)]


def to_wrl(stl, wrl, mat):
    index, pts, faces = {}, [], []
    for facet in facets(stl):
        handle = []
        for pnt in facet:
            kval = tuple(round(cval, 4) for cval in pnt)
            if kval not in index:
                index[kval] = len(pts)
                pts.append(kval)
            handle.append(index[kval])
        if len(set(handle)) == 3:
            faces.append(handle)
    c3_val = lambda val: '%g %g %g' % val
    with open(wrl, 'w') as handle:
        handle.write('#VRML V2.0 utf8\nShape {\n appearance Appearance { material Material {\n'
                     '  diffuseColor %s\n  specularColor %s\n  shininess %g\n  transparency 0\n } }\n'
                     ' geometry IndexedFaceSet {\n  creaseAngle 0.5\n  coord Coordinate { point [\n'
                     % (c3_val(mat['diffuse']), c3_val(mat['specular']), mat['shininess']))
        handle.write(',\n'.join('%.5f %.5f %.5f' % (xpos / 2.54, ypos / 2.54, zpos / 2.54) for xpos, ypos, zpos in pts))
        handle.write(' ] }\n  coordIndex [\n')
        handle.write(',\n'.join('%d,%d,%d,-1' % tuple(face) for face in faces))
        handle.write(' ]\n }\n}\n')
    return len(faces)


def scratch_board(work, wrls):
    with open(PCB) as handle:
        text = handle.read().replace('${KIPRJMOD}', PRJ)
    src = os.path.join(work, 'scene.kicad_pcb')
    with open(src, 'w') as handle:
        handle.write(text)
    with open(os.path.join(PRJ, design.PROJECT + '.kicad_pro')) as handle:
        pro = handle.read()
    with open(os.path.join(work, 'scene.kicad_pro'), 'w') as handle:
        handle.write(pro)
    board = pcbnew.LoadBoard(src)
    footprint = board.FindFootprintByReference(design.KEY['J_ZX'])
    for model in footprint.Models():
        model.m_Show = False                     # the sawn mesh stands in for it
    footprint2 = pcbnew.FOOTPRINT(board)
    footprint2.SetReference('CASE')
    footprint2.SetValue('shell')
    footprint2.Reference().SetVisible(False)
    footprint2.Value().SetVisible(False)
    footprint2.SetAttributes(pcbnew.FP_SMD | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
    footprint2.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(placement.X_CENTER), pcbnew.FromMM(placement.Y_SOUTH)))
    for wrl in wrls:
        model = pcbnew.FP_3DMODEL()
        model.m_Filename = wrl
        model.m_Offset = pcbnew.VECTOR3D(0, 0, -PCB_T)
        footprint2.Add3DModel(model)
    board.Add(footprint2)
    board.Save(src)
    return src


def render(board, out, rotate=None, zoom=1.0, pan='', side=None, quality='high', size=(2000, 1400)):
    cmd = ['kicad-cli', 'pcb', 'render', '-w', str(size[0]), '-h', str(size[1]), '--quality', quality,
           '--background', 'opaque', '-o', out]
    if side:
        cmd += ['--side', side]
    else:
        cmd += ['--perspective', '--floor', '--rotate', rotate, '--zoom', str(zoom)] + LIGHTS
        if pan:
            cmd += ['--pan', pan]
    run(*cmd, board)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--keep', help='build the scene in this directory and leave it (for trying views)')
    parser.add_argument('--check', action='store_true', help='orthographic top / front / left renders, not the views')
    first = parser.parse_args()
    work = first.keep or os.path.dirname(tmp('x'))
    os.makedirs(work, exist_ok=True)
    stls = [(scad(num, call, work), mat) for num, call, mat in PARTS] + [(j1_sawn(work), J1_BLACK)]
    wrls = []
    for stl, mat in stls:
        wrl = os.path.splitext(stl)[0] + '.wrl'
        to_wrl(stl, wrl, mat)
        wrls.append(wrl)
    board = scratch_board(work, wrls)
    if first.check:
        for side in ('top', 'front', 'left'):
            out = os.path.join(work, 'check-%s.png' % side)
            render(board, out, side=side, quality='basic', size=(1600, 1200))
            print(out)
        return
    for name, (rot, zoom, pan) in VIEWS.items():
        out = os.path.join(DOCS, 'case-assembled-%s.png' % name)
        render(board, out, rot, zoom, pan)
        print(os.path.relpath(out, PRJ))


if __name__ == '__main__':
    main()
