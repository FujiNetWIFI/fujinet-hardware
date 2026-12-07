# JLCPCB CPL rotations and origin offsets (FujiNet-ISA Rev0)

JLCPCB places each part by the EasyEDA footprint of its LCSC code, not by our KiCad footprint. `measure_rotations.py`
compares, for every (footprint, LCSC) pair in `tools/design.py`, our `.kicad_mod` with that EasyEDA footprint pad by pad
and writes `jlc_rotations.json` (44 entries), which `tools/export.py` applies to the CPL. The method is the one
FujiNet-SMS Rev0, Fujiversal-Atari2600 Rev1 and FujiNet-TRS80M1 Rev0 use; `easyeda_cache/` holds the raw EasyEDA answers so
reruns are offline.

```sh
python3 tools/audit/jlc/measure_rotations.py            # cache first, fetches only missing codes
python3 tools/audit/jlc/measure_rotations.py --offline  # cache only
python3 tools/audit/jlc/measure_rotations.py --markdown # also print the full table with all notes
```

New against the C1P card: the SN74CB3T3245PWR C15298 (TSSOP-20, 270 deg, high), the TPS2116DRLR C3235557
(SOT-583, 270, high), the SN74AHCT1G125DBVR C7484 (SOT-23-5, 180, medium: a 0.2 mm land-pattern residual), the
SK6812SIDE-A C2890037 (0, high), the 5-way DIP switch C6331175 (0, high), the 0402 1k C11702 (0, high) and the
ESP32-S3-WROOM-1U C3013946 (0, origin offset (0, 3.62): EasyEDA's origin is the 1U's body centre, ours the WROOM-1
land pattern's). Its confidence reads low only because EasyEDA's symbol numbers the module's pads its own way; the pad
geometry and the pin-1 mark agree with ours. Check U7 (the WROOM-1U), the AOTA and buck inductors, the BAT54C, the
USB-C and the SOT-23-5s in JLCPCB's placement preview before paying.

Footprint and symbol data: EasyEDA / JLCEDA official library (<https://easyeda.com>), fetched through the public
component API.
