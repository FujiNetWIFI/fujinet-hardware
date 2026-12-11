# 3D models bundled with FujiNet-PCjr Rev0

`tools/set_models.py` points every footprint at `${KIPRJMOD}/3d/<file>`, so
the board renders (`kicad-cli pcb render`, the 3D viewer) without KiCad's
optional model package.

| File | Source | Licence |
|---|---|---|
| `C_*`, `R_*` (0402 and 0603), `LED_0603_*`, `SOT-23`, `SOT-23-5`, `SOT-23-6`, `SOT-363_SC-70-6`, `Crystal_SMD_3225-*`, `L_Sunlord_SWPA4030S`, `QFN-28-*`, `ESP32-S3-WROOM-1`, `SW_SPST_TL3342`, `R_Array_Convex_4x0603`, `TSSOP-20_4.4x6.5mm_P0.65mm` (.step) | KiCad `kicad-packages3D` (gitlab.com/kicad/libraries/kicad-packages3D), as bundled with FujiNet-O2 / ColecoVision Rev0 | CC-BY-SA 4.0 with the KiCad library exception |
| `PinHeader_2x10_P2.54mm_Vertical`, `Fuse_1206_3216Metric`, `SOT-583-8`, `TSOP-II-32_21.0x10.2mm_P1.27mm`, `SOIC-16_3.9x9.9mm_P1.27mm`, `SW_DIP_SPSTx06_Slide_6.7x16.8mm_W8.61mm_P2.54mm_LowProfile` (.step) | KiCad `kicad-packages3D`, tag 9.0.0. The DIP switch is KiCad's generic model on the EasyEDA-derived footprint (`tools/make_fp_pcjr.py`) | CC-BY-SA 4.0 with the KiCad library exception |
| `IDC-Header_2x30_P2.54mm_Vertical`, `PinSocket_2x30_P2.54mm_Vertical` (.step) | KiCad `kicad-packages3D`: stand-ins for the AMP 532773-2 pin shroud (F.Cu) and 532771-2 receptacle (B.Cu), as on the PCjr adapter Rev0 (no model published) | CC-BY-SA 4.0 with the KiCad library exception |
| `RP2354B_QFN-80_10x10.step` | Raspberry Pi RP2354B model via LCSC/EasyEDA C39843328 (easyeda2kicad), as bundled with FujiNet-StudioII Rev0 | vendor model, redistributed as supplied |
| `AOTA-B201610S3R3.step` | Abracon model via LCSC/EasyEDA (easyeda2kicad) | vendor model, redistributed as supplied |
| `TF-015.step` | SOFNG model via LCSC/EasyEDA C113206 | vendor model |
| `USB-C_HRO_TYPE-C-31-M-12.step` | HRO model via LCSC/EasyEDA C165948 | vendor model |
| `LED_SK6812SIDE-A.step` | simple coloured stand-in (`tools/make_models.py`; no vendor model published) | CERN-OHL-W-2.0 (this project) |

No model: `TestPoint_Pad_D1.5mm`, `MountingHole_*`, `Fiducial_*` and the solder jumpers need none.
