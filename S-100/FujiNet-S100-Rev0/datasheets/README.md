# Sources

The bus, as `tools/audit/edge_pinout.py` reads it:

| File | From |
|---|---|
| `IEEE696-pins.txt` | IEEE Std 696-1983's bus pin list, read from the S-100 symbol of the published "2070 S-100 bus analyzer" KiCad project and compared by eye with the standard's own table |
| `Altair-8800b-bus-excerpt.txt` | MITS Altair 8800b Documentation (May 1977), Table 4-2 |
| `IMSAI-8080-bus-excerpt.txt` | two published redraws of the IMSAI schematics, "MPU" (2012) and "Front Control Panel" (2013): redraws, not IMSAI's own sheets |

The outline and finger positions (`tools/board_geom.py`) are IEEE 696-1983's Figure 16, checked against the card in the
same 2070 project.

Part numbers and their limits in `tools/audit/margins.py` are from the makers' datasheets (TI, onsemi, Nexperia, Diodes
Incorporated, Littelfuse, Raspberry Pi, Espressif), named beside each number there.
