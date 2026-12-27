# 3D models bundled with FujiNet-S100 Rev0

`tools/set_models.py` points every footprint at `${KIPRJMOD}/3d/<file>`, so
the board renders (`kicad-cli pcb render`, the 3D viewer) without KiCad's
optional model package.

| File | Source | License |
|---|---|---|
| `C_*`, `R_*` (0402 and 0603), `LED_0603_*`, `SOT-23`, `SOT-23-5`, `SOT-23-6`, `SOT-363_SC-70-6`, `Crystal_SMD_3225-*`, `L_Sunlord_SWPA4030S`, `QFN-28-*`, `ESP32-S3-WROOM-1U`, `SW_SPST_TL3342`, `R_Array_Convex_4x0603`, `TSSOP-20_4.4x6.5mm_P0.65mm`, `Fuse_1206_3216Metric`, `C_1206_*`, `D_SMB`, `TSSOP-14_*`, `SOIC-14_*`, `SOIC-16_*`, `L_Sunlord_SWPA6045S`, `SW_DIP_SPSTx06_*`, `SW_DIP_SPSTx08_*` (.step) | KiCad `kicad-packages3D` (gitlab.com/kicad/libraries/kicad-packages3D), as bundled with FujiNet-ZX / C1P / O2 / ColecoVision Rev0 | CC-BY-SA 4.0 with the KiCad library exception |
| `SOT-583-8.step` | as bundled with FujiNet-ISA Rev0 (the TPS2116's package) | as FujiNet-ISA Rev0's |
| `RP2354B_QFN-80_10x10.step` | Raspberry Pi RP2354B model via LCSC/EasyEDA C39843328 (easyeda2kicad), as bundled with FujiNet-StudioII Rev0 | vendor model, redistributed as supplied |
| `AOTA-B201610S3R3.step` | Abracon model via LCSC/EasyEDA (easyeda2kicad) | vendor model, redistributed as supplied |
| `TF-015.step` | SOFNG model via LCSC/EasyEDA C113206 | vendor model |
| `USB-C_HRO_TYPE-C-31-M-12.step` | HRO model via LCSC/EasyEDA C165948 | vendor model |
| `LED_WS2812B-2020.wrl` | simple stand-in (no vendor model published) | CERN-OHL-W-2.0 (this project) |

No model: `Fuse_1812_4532Metric` (KiCad has none), `TestPoint_Pad_D1.5mm`, `EjectorHole_*`, `Fiducial_*`, `S100_CardEdge` and the solder jumpers:
the board renders without them.
