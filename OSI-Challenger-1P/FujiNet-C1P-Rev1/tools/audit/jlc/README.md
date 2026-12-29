# JLCPCB CPL rotations and origin offsets (FujiNet-C1P Rev1)

JLCPCB places each part by the EasyEDA footprint of its LCSC code, not by our KiCad footprint. `measure_rotations.py`
compares, for every (footprint, LCSC) pair in `tools/design.py`, our `.kicad_mod` with that EasyEDA footprint pad by pad
and writes `jlc_rotations.json` (48 entries, one set by hand: `BY_HAND`), which `tools/export.py` applies to the CPL. The method is the one
FujiNet-SMS Rev0, Fujiversal-Atari2600 Rev1 and FujiNet-TRS80M1 Rev0 use; `easyeda_cache/` holds the raw EasyEDA answers so
reruns are offline.

```sh
python3 tools/audit/jlc/measure_rotations.py            # cache first, fetches only missing codes
python3 tools/audit/jlc/measure_rotations.py --offline  # cache only
python3 tools/audit/jlc/measure_rotations.py --markdown # also print the full table with all notes
```

New against the TRS-80 card: the DIP-40 socket C2332 (270 deg, origin offset (7.62, 24.13): EasyEDA draws it lying down about
its centre), the 74LVC1G10 C403721 and 74LVC2G17 C10429 (270, high), the 74LVC3G07 C131914 (180, medium: a 0.3 mm
land-pattern residual) and the DIP switch C6331180 (0, high). Check U7 (3G07), J2, J1A / J1B (set by hand, not measured), the AOTA and buck inductors, the
BAT54C, the USB-C and the TLV62569 in JLCPCB's placement preview before paying.

Footprint and symbol data: EasyEDA / JLCEDA official library (<https://easyeda.com>), fetched through the public
component API.
