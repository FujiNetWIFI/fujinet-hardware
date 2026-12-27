"""A small channel router for the drawn sheets whose signals fan between columns of parts (sch_layout.glue, .root).

The parts stand in columns; between two columns lies a channel.  A net has terminals (channel, y, side): side 'L' where it
enters the channel from the column on its left (an output, a sheet edge on the left), 'R' where it leaves to the column on
its right.  In each channel the net gets one vertical trunk on its own track; from channel to channel it crosses a column on
a lane: a free row between the parts.  Tracks and lanes are chosen to cross as few wires as possible (simulated annealing
from a fixed seed: the drawing is the same every run).  Everything stays on the 2.54 mm grid, wires only."""
import math, random
from sch_draw import snap

GRID = 2.54


def free_rows(page, x_lo, x_hi, y_lo, y_hi, extra=()):
    """Grid rows on which a wire from x_lo to x_hi meets no body, text or wire already drawn."""
    boxes = [box for _what, box in page.boxes()]
    for first, second in page.wires:
        boxes.append((min(first[0], second[0]), min(first[1], second[1]), max(first[0], second[0]), max(first[1], second[1])))
    boxes += list(extra)
    rows, ypos = [], snap(y_lo)
    while ypos <= y_hi:
        if all(box[2] < x_lo or box[0] > x_hi or box[3] < ypos - 0.9 or box[1] > ypos + 0.9 for box in boxes):
            rows.append(ypos)
        ypos = snap(ypos + GRID)
    return rows


def route(page, channels, nets, rows, seed=1, steps=60000, draw=None, label_side=None):
    """channels: [(x_left, x_right)]: a channel's edges, where terminals start.  nets: {name: [(channel, y, side)]}.
    rows: {column between channel i and i + 1: free rows}.  draw(net, points) draws one wire (default page.wire).
    Returns {net: {channel: track x}}."""
    rng = random.Random(seed)
    names = sorted(nets)
    span = {net: (min(term[0] for term in nets[net]), max(term[0] for term in nets[net])) for net in names}
    lanes = {(net, col): None for net in names for col in range(span[net][0], span[net][1])}
    used = {col: set() for col in rows}
    for (net, col) in sorted(lanes):
        want = sum(term[1] for term in nets[net]) / len(nets[net])
        pick = min((row for row in rows[col] if row not in used[col]), key=lambda row: abs(row - want))
        lanes[(net, col)] = pick
        used[col].add(pick)
    ends = lambda net, chan: ([term[1:] for term in nets[net] if term[0] == chan] +
                              ([(lanes[(net, chan - 1)], 'L')] if (net, chan - 1) in lanes else []) +
                              ([(lanes[(net, chan)], 'R')] if (net, chan) in lanes else []))
    count = [int(round((high - low) / GRID)) - 1 for low, high in channels]
    order = []
    for chan in range(len(channels)):
        members = [net for net in names if len({ypos for ypos, _side in ends(net, chan)}) > 1 or
                   len(ends(net, chan)) > 1]
        assert len(members) <= count[chan], ('channel %d: %d nets, %d tracks' % (chan, len(members), count[chan]))
        slots = members + [None] * (count[chan] - len(members))
        order.append(slots)

    def cost(chan):
        """Crossings in a channel; a shared stretch of a row counts as a clash."""
        info = []
        for slot, net in enumerate(order[chan]):
            if net is None:
                continue
            pts = ends(net, chan)
            info.append((slot, net, pts, min(pnt[0] for pnt in pts), max(pnt[0] for pnt in pts)))
        total = 0.0
        for slot, net, pts, y_lo, y_hi in info:
            total += 0.002 * (y_hi - y_lo) / GRID
            sides = {}
            for ypos, side in pts:
                sides.setdefault(ypos, set()).add(side)
            for ypos, both in sides.items():
                if len(both) == 2 and y_lo < ypos < y_hi:
                    total += 1000                                  # a 4-way junction
            for other, _onet, opts, o_lo, o_hi in info:
                if other == slot:
                    continue
                for ypos, side in pts:
                    if (other < slot) == (side == 'L'):
                        if o_lo < ypos < o_hi:
                            total += 1
                        elif o_lo == ypos or o_hi == ypos:
                            total += 30
                    for y_2, side2 in opts:
                        if y_2 == ypos and side != side2 and ((side == 'L' and slot > other) or (side == 'R' and slot < other)):
                            total += 1000
        return total

    costs = [cost(chan) for chan in range(len(channels))]
    best, best_state = sum(costs), None
    keys = sorted(lanes)
    for step in range(steps):
        temp = 3.0 * (1 - step / steps) ** 2 + 0.01
        if keys and rng.random() < 0.35:
            key = rng.choice(keys)
            col, old = key[1], lanes[key]
            new = rng.choice(rows[col])
            other = next((okey for okey in keys if okey[1] == col and lanes[okey] == new and okey != key), None)
            lanes[key] = new
            if other:
                lanes[other] = old
            touched = (col, col + 1)
            undo = lambda key=key, other=other, old=old, new=new: (lanes.__setitem__(key, old),
                                                                   other and lanes.__setitem__(other, new))
        else:
            chan = rng.randrange(len(channels))
            idx, jdx = rng.randrange(count[chan]), rng.randrange(count[chan])
            slots = order[chan]
            slots[idx], slots[jdx] = slots[jdx], slots[idx]
            touched = (chan,)
            undo = lambda slots=slots, idx=idx, jdx=jdx: (slots.__setitem__(idx, slots[jdx]),
                                                          None) if False else _swap(slots, idx, jdx)
        new_costs = {chan: cost(chan) for chan in touched}
        delta = sum(new_costs[chan] - costs[chan] for chan in touched)
        if delta <= 0 or rng.random() < math.exp(-delta / temp):
            for chan in touched:
                costs[chan] = new_costs[chan]
            if sum(costs) < best - 1e-9:
                best = sum(costs)
                best_state = ([list(slots) for slots in order], dict(lanes))
        else:
            undo()
    if best_state:
        for slots, saved in zip(order, best_state[0]):
            slots[:] = saved
        lanes.update(best_state[1])
    draw = draw or (lambda _net, pts: page.wire(*pts))
    out = {}
    for chan, (x_lo, x_hi) in enumerate(channels):
        for slot, net in enumerate(order[chan]):
            if net is None:
                continue
            x_t = snap(x_lo + GRID * (slot + 1))
            out.setdefault(net, {})[chan] = x_t
            pts = ends(net, chan)
            yvals = sorted({pnt[0] for pnt in pts})
            for first, second in zip(yvals, yvals[1:]):
                draw(net, [(x_t, first), (x_t, second)])
            for ypos, side in pts:
                draw(net, [(x_lo, ypos), (x_t, ypos)] if side == 'L' else [(x_t, ypos), (x_hi, ypos)])
    for (net, col), ypos in lanes.items():
        draw(net, [(channels[col][1], ypos), (channels[col + 1][0], ypos)])
    page.route_cost = best
    page.clashes = [net for chan in range(len(channels)) for net in order[chan] if net and len({side for ypos, side in ends(net, chan)}) == 2
                    and any({'L', 'R'} <= {side for y_2, side in ends(net, chan) if y_2 == ypos} and
                            min(ends(net, chan))[0] < ypos < max(ends(net, chan))[0] for ypos, _side in ends(net, chan))]
    return out, lanes


def _swap(slots, idx, jdx):
    slots[idx], slots[jdx] = slots[jdx], slots[idx]
