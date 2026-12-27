"""The RP2354B's escape on two layers: every pin's copper out of the package, drawn, locked, all of it on F.Cu.

RP-relative coordinates, the board's frame (x east, y south) with the RP at rotation 90: pins 1-20 on the south side west to
east, 21-40 up the east side, 41-60 along the north side east to west, 61-80 down the west side.  The three '245s stand in
a row south of the RP (placement.py: U_RD, U_RA, U_RS) with their B sides north and their channels in the RP's own pin
order, so DO0-7, A0-7 and the status lines run pad to pad with no crossing and no via, and DI0-7 run down past the
crystal to the bus driver the same way.  The solder side under the RP stays one GND plane but for DVDD's short link
(gen_pcb.rp_support).  Supplies: the +3V3_RP ring under the package is fed through the package's corners, on F.Cu, where
the siblings drop to a power plane; each supply pin's capacitor stands in the pin's own lane.

LANES: net -> list of points from the pad out.  VIAS: where a lane ends in a via (the slow lines on the north and east)."""

PITCH = 0.65
LANE_W = 0.15
RD_X, RA_X, RS_X = -8.45, -0.85, 6.75      # the '245s' centers, east of the RP's
BUF_Y = 17.0                               # and south of it
NORTH_PAD = BUF_Y - 2.8625                 # their B-side pads
b_x = lambda center, chan: round(center - 1.625 + PITCH * chan, 4)
DI_X = [round(11.0 + PITCH * idx, 4) for idx in range(8)]      # DI0-7's lanes down to U_DI
DI_DOWN = 20.0                             # their drawn end; the rest runs straight on to U_DI (gen_pcb.di_lanes)


def _south(pin_x, target, turn):
    """Out of a south pin, straight to y = turn, 45 degrees to the target column, down to the '245's pad."""
    return [(pin_x, 4.95), (pin_x, turn), (target, round(turn + abs(target - pin_x), 4)), (target, NORTH_PAD)]


def _corner(start, x_col, y_end, cut=0.5):
    """A west / east lane at height start[1] turning down into column x_col."""
    sgn = 1 if x_col > start[0] else -1
    return [start, (x_col - sgn * cut, start[1]), (x_col, start[1] + cut), (x_col, y_end)]


LANES = {}
# DO0-3: the west side's south end, nested corners into U_RD's columns 0-3; DO4-7: the south side, turned west
for _idx in range(4):
    LANES['RP_DO%d' % _idx] = _corner((-4.95, round(2.6 + 0.4 * _idx, 3)), b_x(RD_X, _idx), NORTH_PAD)
    LANES['RP_DO%d' % (4 + _idx)] = _south(round(-3.8 + 0.4 * _idx, 3), b_x(RD_X, 4 + _idx), 5.65 + 0.4 * _idx)
# A0-7: near straight down, a jog round pin 10's capacitor
for _idx in range(4):
    _pin = round(-1.8 + 0.4 * _idx, 3)
    _tgt, _mid, _turn = b_x(RA_X, _idx), round(_pin - 0.16, 3), 7.12 + 0.15 * _idx
    LANES['RP_A%d' % _idx] = [(_pin, 4.95), (_pin, _turn), (_mid, _turn + 0.16), (_mid, 9.6 + 0.3 * _idx),
                              (_tgt, round(9.6 + 0.3 * _idx + abs(_tgt - _mid), 4)), (_tgt, NORTH_PAD)]
    _pin = round(1.4 - 0.4 * _idx, 3)
    _tgt, _mid, _turn = b_x(RA_X, 7 - _idx), round(_pin + 0.16, 3), 7.57 + 0.15 * _idx
    LANES['RP_A%d' % (7 - _idx)] = [(_pin, 4.95), (_pin, _turn), (_mid, _turn + 0.16), (_mid, 10.2 + 0.3 * _idx),
                                    (_tgt, round(10.2 + 0.3 * _idx + abs(_tgt - _mid), 4)), (_tgt, NORTH_PAD)]
# sINP sOUT sMEMR WAITQ BLK0: the south side, turned east; BLK1 round the corner from the east side
for _idx, _net in enumerate(('RP_SINP', 'RP_SOUT', 'RP_SMEMR', 'RP_WAITQ', 'RP_BLK0')):
    LANES[_net] = _south(round(2.2 + 0.4 * _idx, 3), b_x(RS_X, _idx), 7.25 - 0.4 * _idx)


def _jog(pin_y, lane_y, x_jog):
    return [(4.95, pin_y), (x_jog, pin_y), (round(x_jog + abs(lane_y - pin_y), 4), lane_y)]


# the east side's south half, spread for the capacitors of pins 24 and 29, then nested corners down
_EAST = {'RP_BLK1': (3.8, 4.25, 5.45), 'RP_DI0': (3.4, 3.85, 5.65), 'RP_DI1': (3.0, 3.45, 5.85), 'RP_DI2': (2.2, 2.39, 6.25),
         'RP_DI3': (1.8, 2.03, 6.45), 'RP_DI4': (1.4, 1.67, 6.65), 'RP_DI5': (1.0, 1.31, 6.85)}
for _net, (_pin, _lane, _jx) in _EAST.items():
    _head = _jog(_pin, _lane, _jx)
    if _net == 'RP_BLK1':
        LANES[_net] = _head + _corner(_head[-1], b_x(RS_X, 5), NORTH_PAD)[1:]
    else:
        LANES[_net] = _head + _corner(_head[-1], DI_X[int(_net[-1])], DI_DOWN)[1:]
# DI6 and DI7 round the crystal
LANES['RP_DI6'] = [(4.95, -2.2), (7.2, -2.2), (12.1, -7.1), (15.0, -7.1), (15.5, -6.6), (15.5, 2.4), (DI_X[6], 3.0), (DI_X[6], DI_DOWN)]
LANES['RP_DI7'] = [(4.95, -2.6), (6.8, -2.6), (11.75, -7.55), (15.65, -7.55), (16.15, -7.05), (16.15, 2.7), (DI_X[7], 3.3),
                   (DI_X[7], DI_DOWN)]
# the crystal
LANES['XIN'] = [(4.95, 0.2), (12.6, 0.2), (12.85, -0.05), (12.85, -1.1), (14.5, -1.1)]
LANES['XOUT'] = [(4.95, -0.2), (8.2, -0.2), (8.425, -0.425)]
LANES['XOUT_Y'] = [(9.375, -0.45), (9.7, -0.45), (10.1, -0.85), (10.1, -2.25), (11.15, -3.3), (11.15, -4.53), (11.72, -5.1)]
# the slow lines, each to a via
LANES['SWCLK'] = [(4.95, -1.0), (5.45, -1.0), (5.7, -0.75), (7.25, -0.75), (7.7, -1.2)]
LANES['SWDIO'] = [(4.95, -1.4), (5.5, -1.4), (5.75, -1.15), (6.55, -1.15), (6.9, -1.5)]
LANES['RUN'] = [(4.95, -1.8), (5.6, -1.8), (5.75, -1.65), (6.1, -1.65)]
LANES['WAITCLR_N'] = [(4.95, -3.0), (6.4, -3.0), (9.6, -6.2)]
LANES['PSYNC'] = [(4.95, -3.4), (6.0, -3.4), (8.7, -6.1)]
LANES['RST_N'] = [(4.95, -3.8), (5.6, -3.8), (7.5, -5.7)]
for _idx, _net in enumerate(('INT_PULL_N', 'POJCLR_N', 'ROMOFF_N', 'RP_DIPQ', 'DIP_CK', 'DIP_LD', 'RP_PINTE')):
    _pin, _lane, _turn = round(1.0 + 0.4 * _idx, 3), round(1.0 + 0.56 * _idx, 3), -(5.7 + 0.25 * (6 - _idx))
    LANES[_net] = [(_pin, -4.95), (_pin, _turn), (_lane, round(_turn - abs(_lane - _pin), 4)), (_lane, -(7.9 + 0.75 * _idx))]
LANES['DBG_TX'] = [(-1.8, -4.95), (-1.8, -5.7), (-1.9, -5.8), (-1.9, -7.4)]
LANES['DBG_RX'] = [(-2.2, -4.95), (-2.2, -5.7), (-2.5, -6.0), (-2.5, -8.2)]
LANES['RP_LED'] = [(-3.0, -4.95), (-3.0, -6.0), (-3.1, -6.1), (-3.1, -7.1)]
VIAS = ('SWCLK', 'SWDIO', 'RUN', 'WAITCLR_N', 'PSYNC', 'RST_N', 'INT_PULL_N', 'POJCLR_N', 'ROMOFF_N', 'RP_DIPQ', 'DIP_CK', 'DIP_LD',
        'DBG_TX', 'DBG_RX', 'RP_LED')

# the supplies: (net, points, width); the ring's corners at 3.6, 0.919 mm between the corner pads: 0.5 mm copper
RAIL = '+3V3_RP'
FEEDS = [
    # pin 5 -> C_IOV5 -> C_RA -> U_RA VCC;  pin 15 -> C_IOV15 -> C_RS -> U_RS VCC
    (RAIL, [(-2.2, 4.95), (-2.2, 7.0), (-3.3, 8.1), (-3.3, 8.6)], 0.2),
    (RAIL, [(-3.3, 8.6), (-4.1, 9.4), (-4.6, 9.9), (-4.6, 10.67)], 0.3),
    (RAIL, [(-4.6, 10.67), (RA_X - 2.925, 11.525), (RA_X - 2.925, NORTH_PAD)], 0.3),
    (RAIL, [(1.8, 4.95), (1.8, 7.45), (2.6, 8.25), (2.6, 8.6)], 0.2),
    (RAIL, [(2.6, 8.6), (3.5, 9.5), (3.5, 10.32)], 0.3),
    (RAIL, [(3.5, 10.32), (4.1, 10.32), (4.4, 10.62), (4.4, 12.7), (RS_X - 2.925, 13.275), (RS_X - 2.925, NORTH_PAD)], 0.3),
    # pin 24, pin 29: in lane
    (RAIL, [(4.95, 2.6), (6.05, 2.6), (6.37, 2.92), (8.0, 2.92)], 0.2),
    (RAIL, [(4.95, 0.6), (7.2, 0.6), (7.35, 0.75), (7.75, 0.75)], 0.2),
    # pins 41 and 50; 59 and 60 with the regulator's R_AVDD
    (RAIL, [(3.8, -4.95), (3.8, -5.55), (4.9, -6.65)], 0.2),
    (RAIL, [(0.2, -4.95), (0.2, -5.8), (0.3, -5.9), (0.3, -6.6)], 0.2),
    (RAIL, [(-3.4, -4.95), (-3.4, -5.6), (-3.8, -6.0)], 0.2),
    (RAIL, [(-3.8, -4.95), (-3.8, -6.0), (-4.0, -6.2), (-8.3, -6.2), (-8.875, -5.625), (-8.875, -5.2)], 0.2),
    # the package's corners: south-west (C_IOV76), south-east (the ring's second capacitor), north-east (the LDO's feed)
    (RAIL, [(-3.6, 3.6), (-6.2, 6.2), (-6.4, 6.5)], 0.5),
    (RAIL, [(3.6, 3.6), (6.1, 6.1), (6.4, 6.5)], 0.5),
    (RAIL, [(3.6, -3.6), (4.6, -4.6), (5.3, -5.3), (5.3, -6.65)], 0.5),
    # pin 76 west, then down the outside of DO0 to U_RD's VCC
    (RAIL, [(-4.95, 2.2), (-10.9, 2.2)], 0.2),
    (RAIL, [(-10.9, 2.2), (RD_X - 2.925, 2.7), (RD_X - 2.925, NORTH_PAD)], 0.35),
    ('DVDD', [(-0.2, 4.95), (-0.2, 8.52)], 0.2),
    ('DVDD', [(-0.2, -4.95), (-0.2, -5.7), (-0.45, -5.95), (-0.45, -6.6)], 0.2),
    ('DVDD', [(-0.45, -6.6), (-1.15, -6.6)], 0.2),
    (RAIL, [(RD_X - 2.925, 6.0), (-12.22, 6.0)], 0.3),
    ('GND', [(11.15, -1.1), (12.85, -3.3)], 0.25),            # the crystal's boxed-in case pad, across to the other
]

# PINTE comes from U_RS, on the far side of DI0-7: one hop under them, up between DI7 and the test pads, west below RUN
PINTE = ([(b_x(RS_X, 6), NORTH_PAD), (b_x(RS_X, 6), 12.7), (9.7, 12.0)], [(9.7, 12.0), (16.9, 12.0)],
         [(16.9, 12.0), (16.9, 3.4), (16.5, 3.0), (16.5, -8.9), (15.9, -9.5), (7.3, -9.5), (4.4, -12.4), (4.36, -12.4)])

# The rail on the solder side, each piece between two vias.  The LDO's feed crosses under the slow lines north of the RP;
# the ring under the package is closed under the three DVDD spokes that cut it (pins 51, 10 and 32).
LDO_FEED = [([(5.3, -6.65), (6.1, -7.3), (6.1, -8.6)], [(6.1, -8.6), (6.1, -15.6)], [(6.1, -15.6), (6.1, -16.2)])]
HOPS = [([(-0.95, -3.4), (0.55, -3.4)], 0.3), ([(-0.95, 3.4), (0.55, 3.4)], 0.3), ([(3.4, -1.35), (3.4, 0.15)], 0.3)]

# GND: capacitors boxed in by the lanes, each to its own via
GND_VIAS = [[(8.955, 2.92), (9.75, 2.92)], [(8.705, 0.75), (9.45, 0.75)], [(-0.2, 9.48), (-0.2, 10.25)], [(-3.3, 9.555), (-3.3, 10.35)],
            [(2.6, 9.555), (2.6, 10.35)]]

# the parts that belong to the fan: key -> (x, y, rotation); 0402 capacitors with pad 1 toward the RP
PARTS = {
    'C_IOV5': (-3.3, 9.075, 270), 'C_IOV15': (2.6, 9.075, 270), 'C_DV10': (-0.2, 9.0, 270), 'C_RA': (-4.6, 11.15, 270),
    'C_RS': (3.5, 11.1, 270), 'C_IOV24': (8.475, 2.92, 0), 'C_IOV29': (8.225, 0.75, 0), 'C_IOV76': (-6.875, 6.5, 180),
    'C_QSPI': (6.875, 6.5, 0), 'C_IOV41': (5.1, -7.125, 90), 'C_IOV50': (0.3, -7.075, 90), 'C_DV51': (-0.45, -7.075, 90),
    'C_DV32': (-1.15, -7.075, 90), 'C_IOV60': (-5.2, -7.35, 90), 'C_ADC': (-6.9, -7.35, 90), 'C_IOBULK': (-8.6, -7.35, 90),
    'C_RD': (-12.7, 6.0, 180), 'R_XOUT': (8.9, -0.45, 0), 'Y_RP': (12.0, -2.2, 90), 'C_XIN': (14.5, -1.875, 90),
    'C_XOUT': (12.2, -5.1, 0),
}
