#!/usr/bin/env python3
"""The bracket against the board: the board's STEP (kicad-cli, the parts within 25 mm of the rear edge) moved into
the bracket's frame, then

  1. nothing of the board or its parts inside the bracket's steel (or the printed bracket's 1.6 mm)
  2. USB-C: a plug's overmold (12.35 x 6.5 mm, the USB-C spec's maximum) centred on the receptacle's mouth passes
     the notch with 0.2 mm all round
  3. microSD: the card's 11 x 1.0 mm section centred on the socket's slot passes the slot with 0.4 mm all round
  4. status LED: the lens's centre within 0.6 mm of the hole's centre
  5. RP-SMA (J_ANT, soldered): its barrel's axis on the hole's centre, and its 3.1 mm of thread wholly outside the
     plate (the antenna's coupling nut takes it; the shank passes the hole, check 1)

Frames: the STEP's (x = KiCad x, y = -KiCad y, z = 0 at B.Cu, the parts above 1.6) to the bracket's (make_bracket.py):
X = 36.433 + y, Y = x - X1 - 3.387, Z = 20.80 - z (B.Cu on the bracket's tabs, whose face is at Z 20.803): a proper
rotation (180 degrees about (1, 1, 0)) and a shift.

Usage: <a Python with CadQuery> tools/audit/bracket_fit.py        exit 1 on any failure
"""
import os, subprocess, sys, tempfile


def kicad_step(args):
    r = subprocess.run(['kicad-cli', 'pcb', 'export', 'step', '--force', '--subst-models', '--user-origin', '0x0mm'] + args,
                       capture_output=True, text=True)
    if r.returncode and 'created.' not in r.stdout + r.stderr:     # exit 2 = written with warnings (a model's own)
        raise SystemExit('kicad-cli: %s' % [ln for ln in (r.stdout + r.stderr).splitlines() if 'Debug' not in ln][-4:])

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
PRJ = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
import design as D            # noqa: E402
import placement as PL        # noqa: E402
import make_bracket as MB     # noqa: E402
import cadquery as cq         # noqa: E402
from OCP.gp import gp_Trsf, gp_Ax1, gp_Pnt, gp_Dir, gp_Vec   # noqa: E402

fails = 0


def check(ok, desc):
    global fails
    print('%s  %s' % ('ok  ' if ok else 'FAIL', desc))
    if not ok:
        fails += 1


def to_bracket(shape):
    t = gp_Trsf()
    t.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(1, 1, 0)), 3.141592653589793)    # (x, y, z) -> (y, x, -z)
    s = gp_Trsf()
    s.SetTranslation(gp_Vec(36.433, -PL.X1 - 3.387, 20.80))
    s.Multiply(t)
    return shape.moved(cq.Location(s))


_PLACE = {}
PL.do_placement(lambda k, x, y, r=0: _PLACE.__setitem__(k, (x, y, r)))


def _x(key):
    return _PLACE[key][0] if key in _PLACE else None


def main():
    pcb = os.path.join(PRJ, D.PROJECT + '.kicad_pcb')
    K = D.KEY
    dnp = {p.ref for p in D.PARTS if p.dnp}
    near = sorted(K[k] for k in K if K[k] not in dnp and _x(k) is not None and _x(k) > PL.X1 - 25)
    step = os.path.join(tempfile.gettempdir(), 'fujinet-isa-bracket-fit.step')
    kicad_step(['--no-dnp', '--component-filter', ','.join(near), '-o', step, pcb])
    brd = to_bracket(cq.importers.importStep(step).val())

    def part_bb(key):
        sub = os.path.join(tempfile.gettempdir(), 'fujinet-isa-fit-%s.step' % key)
        kicad_step(['--no-board-body', '--component-filter', K[key], '-o', sub, pcb])
        return to_bracket(cq.importers.importStep(sub).val()).BoundingBox()

    for name, thick in (('sheet metal', MB.T), ('printed', 1.6)):
        br = MB.build(thick).val()
        vol = br.intersect(brd).Volume()
        check(vol < 0.01, '1. %s bracket: the board and its %d rear parts clear the steel (overlap %.3f mm3)'
              % (name, len(near), vol))
    ops = {o[0]: o for o in MB.openings()}
    # 2. USB-C: the receptacle's mouth (its Y max) and axis (its X / Z centre)
    bb = part_bb('J_USB')
    _, xc, zc, w, _h, _r, _e = ops['usb-c']
    ax, az = (bb.xmin + bb.xmax) / 2, MB.Z_COMP - 1.63          # the axis 1.63 above F.Cu (HRO's drawing)
    om = (12.35 / 2 + 0.2, 6.5 / 2 + 0.2)
    check(abs(ax - xc) + om[0] <= w / 2 + 1e-6 and az - om[1] >= zc - MB.USB_DROP - 1e-6,
          '2. USB-C: the overmold (axis X %.2f Z %.2f) inside the notch (X %.2f +- %.2f, Z from %.2f)'
          % (ax, az, xc, w / 2, zc - MB.USB_DROP))
    print('      the receptacle\'s mouth sits %.2f mm inside the plate\'s outer face' % (0 - bb.ymax))
    # 3. microSD
    bb = part_bb('J_SD')
    _, xc, zc, w, h, _r, _e = ops['microsd']
    sx = (bb.xmin + bb.xmax) / 2
    check(abs(sx - xc) + 5.5 + 0.4 <= w / 2 and abs(zc - (MB.Z_COMP - 0.93)) + 0.5 + 0.4 <= h / 2,
          '3. microSD: the card (X %.2f) inside the slot (X %.2f +- %.2f, Z %.2f +- %.2f)' % (sx, xc, w / 2, zc, h / 2))
    print('      the socket\'s face sits %.2f mm inside the plate\'s outer face' % (0 - bb.ymax))
    # 4. LED
    bb = part_bb('D_WS')
    _, xc, zc, w, _h, _r, _e = ops['led']
    lx, lz = (bb.xmin + bb.xmax) / 2, MB.Z_COMP - 1.0                 # the lens's centre 1.0 above F.Cu
    check(((lx - xc) ** 2 + (lz - zc) ** 2) ** 0.5 <= 0.6, '4. LED: the lens (X %.2f Z %.2f) at the hole (X %.2f Z %.2f)'
          % (lx, lz, xc, zc))
    # 5. RP-SMA: the jack's barrel through the hole, its thread outside (HJ-SMA858: tip 9.5 mm from the body's face,
    # the thread the last 4.2 mm of it, to 0.9 mm short of the tip)
    bb = part_bb('J_ANT')
    _, xc, zc, w, _h, _r, _e = ops['rp-sma']
    ax = (bb.xmin + bb.xmax) / 2
    thread_from = bb.ymax - 4.2
    check(abs(ax - xc) <= 0.3 and thread_from >= 0.3,
          '5. RP-SMA: axis X %.2f on the hole (X %.2f); the thread from %.2f to %.2f mm outside the plate'
          % (ax, xc, thread_from, bb.ymax - 0.9))
    print('bracket_fit: %d failures' % fails)
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
