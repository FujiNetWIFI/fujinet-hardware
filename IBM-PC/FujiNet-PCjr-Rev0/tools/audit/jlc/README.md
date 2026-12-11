# JLCPCB CPL rotations and origin offsets (FujiNet-PCjr Rev0)

JLCPCB places each part by the EasyEDA footprint of its LCSC code, not by our KiCad footprint. `measure_rotations.py`
compares, for every (footprint, LCSC) pair in `tools/design.py`, our `.kicad_mod` with that EasyEDA footprint pad by pad
and writes `jlc_rotations.json` (47 entries), which `tools/export.py` applies to the CPL. The method is the one
FujiNet-SMS Rev0, Fujiversal-Atari2600 Rev1 and FujiNet-TRS80M1 Rev0 use; `easyeda_cache/` holds the raw EasyEDA answers so
reruns are offline.

```sh
python3 tools/audit/jlc/measure_rotations.py            # cache first, fetches only missing codes
python3 tools/audit/jlc/measure_rotations.py --offline  # cache only
python3 tools/audit/jlc/measure_rotations.py --markdown # also print the full table with all notes
```

New against the C1P card: the SN74CB3T3245PWR C15298 (TSSOP-20, 270 deg, high), the TPS2116DRLR C3235557
(SOT-583, 270, high), the SN74AHCT1G125DBVR C7484 (SOT-23-5, 180, medium: a 0.2 mm land-pattern residual), the
SK6812SIDE-A C2890037 (0, high), the 6-way DIP switch C6331172 (0, high), the 0402 1k C11702 (0, high), the 0.5 A
PTC C269115 (0, high); for the expansion RAM the CY62148ELL-45ZSXI C2947424 (TSOP-II-32, 270, high) and the
74HCT151D C547364 (SOIC-16, 270, medium: a 0.29 mm land-pattern residual, symmetric). The PCjr I/O channel's AMP pair is fitted by hand (no CPL row). Check the AOTA and buck
inductors, the BAT54C, the USB-C and the SOT-23-5s in JLCPCB's placement preview before paying.

Footprint and symbol data: EasyEDA / JLCEDA official library (<https://easyeda.com>), fetched through the public
component API.
