"""Component placement for gen_pcb.py: ref -> (x, y, rot).  Board x 52..148,
y 28.2..88 (y=28.2 trailing edge, y=88 insertion edge / contact lands on B.Cu).
Both trailing corners are notched for the shell's latch pockets (gen_pcb.NOTCHES).

Regions (top view):
  north-west  ESP32-S3 module, antenna over a notch in the trailing edge
  north-mid   microSD (slot at the trailing edge), SD pull-ups, WS2812 status
  north-east  USB-C (trailing edge), ESD, CP2102N + auto-program, VBUS OR diode
  east        top-face RESET / BOOTSEL buttons, test pads
  west        S3 EN/BOOT buttons, buck regulator + console-5V OR diode, RP LDO
  centre      RP2354A with its decoupling ring, crystal, core SMPS
  south       contact lands (B.Cu) and their plated escapes at y=70.6
"""


def do_placement(place):
    # ---------------- edge ----------------
    place('J1', 100, 88, 180)

    # ---------------- RP2354A ----------------
    # QFN-60 at rot 0: west side GP0-GP11 (address), south side GP12,/CCS,
    # D0-D4 + crystal/SWD/RUN, east side D5-D7 + LED/VSENSE, north side the
    # regulator/USB/QSPI pins.  The bus leaves west and south, so decoupling
    # sits north, east and at the corners, leaving escape channels open.
    rx, ry = 100, 55
    place('U1', rx, ry, 0)
    # north side: the regulator corner (L1, C10, C15, C16, R1) and the USB
    # series resistors R11/R12 + C8 are placed by the Raspberry Pi graft
    # (tools/rpi_core_graft.sexpr, relative to U1) -- not here.  QSPI_SS parts:
    place('R7', rx - 10.6, ry - 2.1, 0)      # S3 IO5 -> QSPI_SS
    place('R5', rx - 13.6, ry - 2.1, 0)      # QSPI_SS -> BOOTSEL button
    place('R4', rx - 7.6, ry - 2.1, 0)       # QSPI_SS pull-up
    place('C7', rx - 6.0, ry - 5.5, 0)       # QSPI_IOVDD extra
    # east columns
    place('C6', rx + 6.8, ry - 2.7, 0)       # IOVDD 45
    place('C9', rx + 10.0, ry - 2.7, 0)      # ADC_AVDD 44
    place('C14', 109.4, 45.2, 0)           # DVDD 39
    place('C5', 113.2, 50.6, 0)           # IOVDD 38
    # corners
    place('C1', rx - 6.0, ry - 3.8, 0)       # IOVDD 1 (NW)
    place('C12', 106.4, 46.8, 0)           # DVDD 6  (NE, next to the regulator's DVDD pour)
    place('C2', rx - 12.1, ry - 3.8, 0)      # IOVDD 11
    place('C11', 82.5, 56.5, 0)              # 3V3 bulk (below U2: U2 moved right for the latch pocket)
    place('C3', rx - 9.1, ry - 3.8, 0)    # IOVDD 20 (NW cap row)
    place('C4', 113.2, 52.3, 0)           # IOVDD 30 (E cap row)
    # DVDD 23, the pin furthest from the regulator: 4.7 uF just south of the crystal escape
    # (XIN / XOUT leave pins 21-22 south; a cap straight under pin 23 walled them in), fed from
    # pin 23's DVDD via by a locked B.Cu link (gen_pcb.dvdd_far_link); pad 1 (DVDD) north
    place('C13', 101.2, 62.6, 270)
    # crystal south
    place('Y1', 93.0, 62.6, 180)          # crystal SW of the RP; XIN pad top-right
    place('C17', 95.6, 66.2, 90)           # XIN load
    place('C18', 90.4, 66.2, 90)           # XOUT_Y load
    place('R2', 97.8, 62.0, 270)          # XOUT series: pad 1 (XOUT) north, pad 2 (XOUT_Y) south
    # RUN, VSENSE, LED, /CCS
    place('R3', rx + 12.4, ry + 5.6, 90)     # RUN pull-up
    place('R6', rx + 14.2, ry + 5.6, 90)     # S3 IO4 -> RUN
    place('R9', 76.2, 65.4, 90)              # VSENSE divider, next to the +5V source
    place('R10', 78.0, 65.4, 90)
    place('R13', rx + 13.0, ry + 0.4, 0)     # LED
    place('R8', 87.6, 62.4, 90)           # /CCS pull-up
    place('D1', rx + 13.0, ry + 2.2, 180)
    # test pads (F.Cu): SWD + GND, SELFTEST / DBG_TX, RUN / BOOTSEL, the three rails
    place('TP1', 134.0, 60.0, 0)
    place('TP2', 136.8, 60.0, 0)
    place('TP3', 139.6, 60.0, 0)
    place('TP4', 134.0, 63.0, 0)
    place('TP5', 136.8, 63.0, 0)
    place('TP6', 139.6, 63.0, 0)             # RUN
    place('TP7', 142.4, 63.0, 0)             # BOOTSEL (QSPI_SS)
    place('TP9', 142.4, 60.0, 0)             # +3V3
    place('TP8', 63.2, 67.4, 0)              # +5V, by the OR diodes
    place('TP10', 120.6, 67.6, 0)            # +3V3_RP (inside the RP island)

    # ---------------- east: top-face buttons ----------------
    place('SW4', 141, 46.5, 0)               # top-face RESET (its plunger guide clears H2's boss)
    place('D2', 133.8, 45.0, 0)              # BAT54C
    place('SW1', 141, 54.0, 0)               # BOOTSEL (pinhole)

    # ---------------- north-west: ESP32-S3 ----------------
    # Rev1: the module's antenna end sits on the trailing edge, over the left notch
    # (gen_pcb.NOTCHES), and its left edge clears the left latch pocket's wall (gen_pcb.U2_X).
    # Rev0 had it 6.45 mm past the edge, under a hood the console's cassette well cannot take.
    place('U2', 73.7, 41.0, 0)
    place('C19', 62.0, 36.8, 90)
    place('C20', 62.0, 40.4, 90)
    place('R14', 62.0, 43.6, 90)
    place('C21', 62.0, 47.0, 90)
    place('SW2', 56.75, 59.6, 0)
    place('SW3', 56.75, 66.3, 0)

    # ---------------- north-mid: microSD + status LED ----------------
    place('J2', 92.3, 37.75, 180)
    place('RN1', 85.5, 48.6, 90)
    place('R15', 95.0, 47.0, 0)
    place('C22', 89.0, 47.9, 270)
    place('D3', 104.6, 44.5, 0)
    place('C23', 104.6, 42.2, 0)
    place('R16', 101.85, 44.5, 90)

    # ---------------- north-east: USB-C, ESD, CP2102N ----------------
    # HRO's recommended layout puts the PCB edge 5.79 mm in front of the locating pegs
    # (fp y -2.6 -> edge at fp y +3.19): the face (fp y +3.65) overhangs the top edge by
    # 0.45 mm, so the plug's overmold clears the board edge (at y 35 it sat 1.35 mm inside)
    place('J3', 124, 31.4, 180)
    place('R17', 117.4, 37.5, 90)
    place('R18', 130.6, 37.5, 90)
    place('D4', 120.6, 43.0, 0)
    place('D5', 127.6, 43.0, 0)
    place('D6', 117.4, 41.6, 90)
    place('C24', 109.6, 39.0, 0)             # VBUS 1 uF (by the OR diode)
    place('C25', 109.6, 41.0, 0)             # VBUS 100 nF
    place('D8', 113.0, 40.0, 90)
    place('R22', 109.6, 42.9, 0)             # VBUS pull-down (SS34 reverse leakage)
    place('U3', 124.2, 48.8, 270)           # D+/D- face J3, RTS/DTR face U4
    place('C26', 119.8, 46.4, 90)
    place('C27', 118.0, 46.4, 90)
    place('R19', 118.8, 49.8, 0)
    place('R20', 118.8, 51.5, 0)
    place('R21', 118.8, 53.2, 0)
    place('U4', 130.4, 48.8, 0)

    # ---------------- west: power ----------------
    place('D7', 71.5, 67.0, 0)
    # RP2354A LDO (+3V3_RP): next to the console OR diode's +5V, its output in the RP island
    place('U6', 84.5, 66.5, 0)
    place('C36', 81.0, 66.5, 90)             # LDO in
    place('C37', 88.0, 66.5, 90)             # LDO out
    place('C28', 66.0, 69.0, 0)
    place('U5', 70.0, 60.0, 0)
    place('C29', 65.8, 58.2, 90)
    place('C30', 65.8, 61.9, 90)
    place('C31', 65.8, 65.9, 90)
    place('C32', 68.6, 63.7, 0)
    place('C33', 70.0, 57.1, 0)
    place('L2', 75.0, 60.0, 90)
    place('C34', 78.6, 58.1, 90)
    place('C35', 78.6, 62.1, 90)
