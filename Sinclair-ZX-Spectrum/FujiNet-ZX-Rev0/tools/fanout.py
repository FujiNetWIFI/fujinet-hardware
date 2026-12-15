"""Plane fan-out for gen_pcb.py (FujiNet-ZX Rev0; FujiNet-ISA Rev0's, with a via snap for the through-bus lanes).

Every SMD pad on a plane net (GND -> In1.Cu / In4.Cu; +5V, +3V3, +3V3_RP -> the
In3 plane and its islands, where gen_pcb.py has checked the island
under the pad carries that net) gets a short stub and a via, placed here
geometrically with explicit clearance checks, and written LOCKED so the
autorouter keeps them.  QFN exposed pads get a via array.  Freerouting is
then left with signal nets only -- it is poor at plane fan-out on its own.
"""
import math

PLANE_NETS = ('GND', '+5V', '+3V3', '+3V3_RP', 'DVDD')
VIA_D, VIA_DRILL = 0.6, 0.3
STUB_W = 0.3
CLR = 0.16          # copper clearance kept by the fan-out (rules say 0.15)
EDGE_CLR = 0.6
import design as design
# exposed-pad via grid (n x n): the RP2354B's QFN-80 (3.4 mm EP) and the CP2102N's QFN-28 (3.35 mm
# EP); the S3 module's EP pads get ordinary fan-out vias
EP_ARRAYS = {design.KEY['U_RP']: 3, design.KEY['U_UART']: 3}
ESCAPE = 1.2        # length of the via-free lane kept in front of fine-pitch signal pins
FAR_VIA = set()     # supply pins whose plane via sits ~3 mm out (see plan())


class Pad:
    def __init__(self, ref, num, net, ctr_x, ctr_y, half_w, half_h, layers, thru, fp_xy):
        self.ref, self.num, self.net = ref, num, net
        self.cx, self.cy, self.hw, self.hh = ctr_x, ctr_y, half_w, half_h
        self.layers, self.th, self.fp_xy = layers, thru, fp_xy

    def dist(self, xpos, ypos):
        """distance from point to the pad rectangle (0 inside)."""
        delta_x = max(abs(xpos - self.cx) - self.hw, 0)
        delta_y = max(abs(ypos - self.cy) - self.hh, 0)
        return math.hypot(delta_x, delta_y)


def _seg_ok(x_start, y_start, x_end, y_end, pads, own, net, half):
    num = max(2, int(math.hypot(x_end - x_start, y_end - y_start) / 0.05))
    for idx in range(num + 1):
        tval = idx / num
        xpos, ypos = x_start + (x_end - x_start) * tval, y_start + (y_end - y_start) * tval
        for pad in pads:
            if pad is own or ('F.Cu' not in pad.layers and not pad.th):
                continue
            if pad.net == net and pad.dist(xpos, ypos) < 1e-6:
                continue
            if pad.net != net and pad.dist(xpos, ypos) < half + CLR:
                return False
    return True


def plan(pads, keepouts, board_box, blade_y, holes, skip_refs=(), extra_segs=(), extra_vias=(), skip_pads=(),
         outline=None, snap=None, via_segs=()):
    """Return (vias, segments, failed): new vias [(x, y, net)] and stubs
    [(x0, y0, x1, y1, net, width)].  extra_* is existing copper to respect.  snap(x, y) -> (x, y) moves a candidate
    via onto the nearest spot the board allows (the ZX card: the gaps between its In2 through-bus lanes); via_segs
    is copper on an inner signal layer: a via keeps clear of it, a stub on F.Cu does not care."""
    vias, segs = list(extra_vias), list(extra_segs)
    n_vias0, n_segs0 = len(vias), len(segs)
    BODY_W, BODY_N, BODY_E, BODY_S = board_box

    # Escape corridors: in front of every fine-pitch signal pin keep a lane
    # (pad width + clearance each side, ESCAPE mm long) free of fan-out vias,
    # or a power pin's via walls off its neighbors' only way out.
    corridors = []
    for pad in pads:
        if pad.th or pad.net in PLANE_NETS or pad.net is None or min(pad.hw, pad.hh) > 0.15:
            continue
        fp_x, fp_y = pad.fp_xy
        esc = ESCAPE
        if pad.hh > pad.hw:      # pin on a top/bottom side: escapes along y
            sgn = 1 if pad.cy > fp_y else -1
            y_a, y_b = sorted((pad.cy + sgn * pad.hh, pad.cy + sgn * (pad.hh + esc)))
            corridors.append((pad.cx - pad.hw - 0.12, y_a, pad.cx + pad.hw + 0.12, y_b))
        else:
            sgn = 1 if pad.cx > fp_x else -1
            x_a, x_b = sorted((pad.cx + sgn * pad.hw, pad.cx + sgn * (pad.hw + esc)))
            corridors.append((x_a, pad.cy - pad.hh - 0.12, x_b, pad.cy + pad.hh + 0.12))

    def via_ok(xpos, ypos, net, own=None):
        for (cx0, cy0, cx1, cy1) in corridors:
            delta_x = max(cx0 - xpos, 0, xpos - cx1)
            delta_y = max(cy0 - ypos, 0, ypos - cy1)
            if math.hypot(delta_x, delta_y) < VIA_D / 2 + 0.05:
                return False
        if not (BODY_W + EDGE_CLR < xpos < BODY_E - EDGE_CLR and BODY_N + EDGE_CLR < ypos < BODY_S - EDGE_CLR):
            return False
        if outline and not _inside(xpos, ypos, outline, EDGE_CLR + VIA_D / 2):
            return False
        if ypos > blade_y - VIA_D / 2 - 0.2:
            return False
        for (hole_x, hole_y, hole_r) in holes:
            if math.hypot(xpos - hole_x, ypos - hole_y) < hole_r + VIA_D / 2 + 0.3:
                return False
        for (kx0, ky0, kx1, ky1) in keepouts:
            if kx0 - VIA_D / 2 < xpos < kx1 + VIA_D / 2 and ky0 - VIA_D / 2 < ypos < ky1 + VIA_D / 2:
                return False
        for pad in pads:
            if pad is own:
                continue
            dval = pad.dist(xpos, ypos)
            need = VIA_D / 2 + (0.3 if pad.th else CLR)
            if pad.net == net and not pad.th:
                need = VIA_D / 2 + 0.1   # not inside a same-net pad either (no via-in-pad)
            if dval < need:
                return False
        for (via_x, via_y, via_net) in vias:
            if math.hypot(xpos - via_x, ypos - via_y) < VIA_D + (0.25 if via_net == net else CLR + 0.05):
                return False
        for (sx0, sy0, sx1, sy1, sch_net, sw_) in list(segs) + list(via_segs):
            if sch_net != net and _pt_seg(xpos, ypos, sx0, sy0, sx1, sy1) < VIA_D / 2 + sw_ / 2 + CLR:
                return False
        return True

    by_ref = {}
    for pnt in pads:
        by_ref.setdefault(pnt.ref, []).append(pnt)

    # exposed-pad via arrays
    for ref, val in EP_ARRAYS.items():
        exp_pad = max(by_ref.get(ref, []), key=lambda pnt: pnt.hw * pnt.hh)
        pitch = min(exp_pad.hw, exp_pad.hh) * 2 / (val + 0.5)
        for idx in range(val):
            for jdx in range(val):
                vias.append((exp_pad.cx + (idx - (val - 1) / 2) * pitch, exp_pad.cy + (jdx - (val - 1) / 2) * pitch,
                             exp_pad.net))

    todo = [pnt for pnt in pads if pnt.net in PLANE_NETS and not pnt.th and 'F.Cu' in pnt.layers
            and pnt.ref not in EP_ARRAYS.keys() | set(skip_refs)]
    todo += [pnt for pnt in pads if pnt.ref in EP_ARRAYS and pnt.net in PLANE_NETS and not pnt.th
             and pnt is not max(by_ref[pnt.ref], key=lambda other: other.hw * other.hh)]
    failed = []
    todo = [pnt for pnt in todo if id(pnt) not in set(skip_pads)]
    for pnt in todo:
        # a pad already touching a same-net via (e.g. shared) is done
        if any(pnt.dist(via_x, via_y) < 1e-6 for (via_x, via_y, via_net) in vias if via_net == pnt.net):
            continue
        if any(other.th and other.ref == pnt.ref and other.num == pnt.num for other in by_ref[pnt.ref]):
            continue   # joined to the planes by its own plated holes
        sw_node = min(STUB_W, 2 * min(pnt.hw, pnt.hh))
        fp_x, fp_y = pnt.fp_xy
        if pnt.ref in EP_ARRAYS:   # perimeter pin on the exposed pad's net: stub onto the EP
            exp_pad = max(by_ref[pnt.ref], key=lambda other: other.hw * other.hh)
            if exp_pad.net == pnt.net:
                # straight in past the pad row first, then onto the nearest EP point
                if pnt.hh > pnt.hw:
                    mid_x, mid_y = pnt.cx, pnt.cy + math.copysign(pnt.hh + 0.3, exp_pad.cy - pnt.cy)
                else:
                    mid_x, mid_y = pnt.cx + math.copysign(pnt.hw + 0.3, exp_pad.cx - pnt.cx), pnt.cy
                end_x = min(max(mid_x, exp_pad.cx - exp_pad.hw + 0.05), exp_pad.cx + exp_pad.hw - 0.05)
                end_y = min(max(mid_y, exp_pad.cy - exp_pad.hh + 0.05), exp_pad.cy + exp_pad.hh - 0.05)
                others = [pad for pad in pads if pad is not exp_pad]
                def via_clear(x0_, y0_, x1_, y1_):
                    return not any(_pt_seg(off_x, off_y, x0_, y0_, x1_, y1_) < VIA_D / 2 + sw_node / 2 + CLR
                                   for (off_x, off_y, on_seg) in vias if on_seg != pnt.net)
                if (_seg_ok(pnt.cx, pnt.cy, mid_x, mid_y, others, pnt, pnt.net, sw_node / 2)
                        and _seg_ok(mid_x, mid_y, end_x, end_y, others, pnt, pnt.net, sw_node / 2)
                        and via_clear(pnt.cx, pnt.cy, mid_x, mid_y) and via_clear(mid_x, mid_y, end_x, end_y)):
                    segs.append((pnt.cx, pnt.cy, mid_x, mid_y, pnt.net, sw_node))
                    segs.append((mid_x, mid_y, end_x, end_y, pnt.net, sw_node))
                    continue
        base = math.atan2(pnt.cy - fp_y, pnt.cx - fp_x) if (abs(pnt.cx - fp_x) + abs(pnt.cy - fp_y)) > 1e-3 else 0.0
        if min(pnt.hw, pnt.hh) <= 0.15:   # fine-pitch pin: straight out along its own axis, not radially
            if pnt.hh > pnt.hw:
                base = math.pi / 2 if pnt.cy > fp_y else -math.pi / 2
            else:
                base = 0.0 if pnt.cx > fp_x else math.pi
        done = False
        for dang in (0, 45, -45, 90, -90, 135, -135, 180, 22.5, -22.5, 67.5, -67.5):
            first = base + math.radians(dang)
            origin_x, origin_y = math.cos(first), math.sin(first)
            # distance from pad center to its edge along (ux, uy)
            edge = min(pnt.hw / abs(origin_x) if abs(origin_x) > 1e-9 else 1e9,
                       pnt.hh / abs(origin_y) if abs(origin_y) > 1e-9 else 1e9)
            # FAR_VIA pins put their via ~3 mm out (four 0.4 mm-pitch escapes between two supply
            # vias at the lane ends need 1.55 mm and would get 1.4)
            far = (pnt.ref, pnt.num) in FAR_VIA
            for extra in ([2.4 + 0.1 * kdx for kdx in range(0, 6)] if far else []) + [0.1 * kdx for kdx in range(0,
                                                                                                                 26)]:
                reach = edge + VIA_D / 2 + 0.15 + extra
                via_x, via_y = round(pnt.cx + origin_x * reach, 3), round(pnt.cy + origin_y * reach, 3)
                if snap:
                    via_x, via_y = snap(via_x, via_y)
                if not via_ok(via_x, via_y, pnt.net, own=pnt):
                    continue
                if not _seg_ok(pnt.cx, pnt.cy, via_x, via_y, pads, pnt, pnt.net, sw_node / 2):
                    continue
                # nor may it cross drawn copper of another net (gen_pcb's links are laid down first)
                if any(sch_net != pnt.net and min(_pt_seg(pnt.cx + (via_x - pnt.cx) * tval / 8,
                                                          pnt.cy + (via_y - pnt.cy) * tval / 8,
                                                          sx0, sy0, sx1, sy1) for tval in range(9)) < sw_node / 2 + sw_ / 2 + CLR
                       for (sx0, sy0, sx1, sy1, sch_net, sw_) in segs):
                    continue
                # the stub keeps the board-edge clearance too (a diagonal past a side notch's corner)
                if outline and not all(_inside(pnt.cx + (via_x - pnt.cx) * tval / 8,
                                               pnt.cy + (via_y - pnt.cy) * tval / 8, outline,
                                               0.25 + sw_node / 2 + 0.05) for tval in range(9)):
                    continue
                if any(_pt_seg(off_x, off_y, pnt.cx, pnt.cy, via_x, via_y) < VIA_D / 2 + sw_node / 2 + CLR
                       for (off_x, off_y, on_seg) in vias if on_seg != pnt.net):
                    continue
                vias.append((via_x, via_y, pnt.net))
                segs.append((pnt.cx, pnt.cy, via_x, via_y, pnt.net, sw_node))
                done = True
                break
            if done:
                break
        if not done:   # fall back to a straight stub onto a nearby same-net pad of another part
            for pad in sorted((pad for pad in pads if pad.net == pnt.net and pad.ref != pnt.ref and not pad.th
                               and 'F.Cu' in pad.layers), key=lambda other: math.hypot(other.cx - pnt.cx,
                                                                                       other.cy - pnt.cy)):
                if math.hypot(pad.cx - pnt.cx, pad.cy - pnt.cy) > 4.0:
                    break
                if _seg_ok(pnt.cx, pnt.cy, pad.cx, pad.cy, pads, pnt, pnt.net, sw_node / 2) and not any(
                        _pt_seg(off_x, off_y, pnt.cx, pnt.cy, pad.cx, pad.cy) < VIA_D / 2 + sw_node / 2 + CLR
                        for (off_x, off_y, on_seg) in vias if on_seg != pnt.net):
                    segs.append((pnt.cx, pnt.cy, pad.cx, pad.cy, pnt.net, sw_node))
                    done = True
                    break
        if not done:
            failed.append('%s.%s' % (pnt.ref, pnt.num))
    return vias[n_vias0:], segs[n_segs0:], failed


def _inside(xpos, ypos, poly, margin):
    """point inside the polygon and at least margin from every edge."""
    num, inside = len(poly), False
    for idx in range(num):
        (x_a, y_a), (x_b, y_b) = poly[idx], poly[(idx + 1) % num]
        if (y_a > ypos) != (y_b > ypos) and xpos < x_a + (ypos - y_a) * (x_b - x_a) / (y_b - y_a):
            inside = not inside
        if _pt_seg(xpos, ypos, x_a, y_a, x_b, y_b) < margin:
            return False
    return inside


def _pt_seg(pnt_x, pnt_y, x_start, y_start, x_end, y_end):
    delta_x, delta_y = x_end - x_start, y_end - y_start
    len_sq = delta_x * delta_x + delta_y * delta_y
    tval = 0 if len_sq == 0 else max(0, min(1, ((pnt_x - x_start) * delta_x + (pnt_y - y_start) * delta_y) / len_sq))
    return math.hypot(pnt_x - (x_start + tval * delta_x), pnt_y - (y_start + tval * delta_y))
