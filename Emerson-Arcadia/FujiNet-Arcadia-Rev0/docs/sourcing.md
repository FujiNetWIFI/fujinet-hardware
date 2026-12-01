# FujiNet-Arcadia Rev0: sourcing (2026-10-28)

Stock read 2026-10-28T22:23:58-05:00 by `tools/audit/sourcing.py`: JLCPCB parts library via its own search API, LCSC via its product-detail API (raw answers in `analysis/sourcing/2026-10-28.json`). Quantities for 2 and 5 assembled boards; JLCPCB makes at least 5 PCBs and assembles 2 or more of them. Prices are LCSC unit prices at the 5-board quantity, in USD, before assembly fees.

| Designators | Part | LCSC | Per board | JLC stock | JLC type | LCSC stock | LCSC lifecycle | Need (2 / 5) | Status | USD per board |
|---|---|---|---|---|---|---|---|---|---|---|
| C1,C2,C3,C4,C5,C6,C7,C8,C14,C15,C20,C... | YAGEO CC0603KRX7R9BB104 | C14663 | 17 | 39467515 | basic | 47300 | normal | 34 / 85 | OK | 0.14 |
| C9 | Samsung Electro-Mechanics CL05B104KO5NNNC | C1525 | 1 | 32817905 | basic | 2682400 | normal | 2 / 5 | OK | 0.00 |
| C10,C22,C29 | Samsung Electro-Mechanics CL10A106KP8NNNC | C19702 | 3 | 12319857 | basic | 3191040 | normal | 6 / 15 | OK | 0.06 |
| C11,C13 | Samsung Electro-Mechanics CL05A475MP5NRNC | C23733 | 2 | 2500386 | basic | 292800 | normal | 6 / 15 | OK | 0.03 |
| C12 | Samsung Electro-Mechanics CL05A475MP5NRNC | C23733 | 1 | 2500386 | basic | 292800 | normal | 6 / 15 | OK | 0.02 |
| C16,C27 | Samsung Electro-Mechanics CL10A475KO8NNNC | C19666 | 2 | 3081318 | basic | 530310 | normal | 4 / 10 | OK | 0.03 |
| C17,C18 | Samsung Electro-Mechanics CL10C150JB8NNNC | C1644 | 2 | 1095591 | basic | 342600 | normal | 4 / 10 | OK | 0.02 |
| C19,C31,C32,C35,C36 | Samsung Electro-Mechanics CL21A226MAQNNNE | C45783 | 5 | 3948935 | basic | 334520 | normal | 10 / 25 | OK | 0.97 |
| C21,C24,C28,C37,C38 | Samsung Electro-Mechanics CL10A105KB8NNNC | C15849 | 5 | 12695937 | basic | 306500 | normal | 10 / 25 | OK | 0.07 |
| D1 | Hubei KENTO Elec KT-0603R | C2286 | 1 | 7385025 | basic | 4919600 | normal | 2 / 5 | OK | 0.01 |
| D2 | Nexperia BAT54C,215 | C37704 | 1 | 180584 | preferred | 136850 | normal | 2 / 5 | OK | 0.02 |
| D3 | Worldsemi WS2812B-2020-V6 | C52917434 | 1 | 729503 | extended | 726900 | normal | 2 / 5 | OK | 0.09 |
| J2 | SOFNG TF-015 | C113206 | 1 | 15970 | extended | 15970 | normal | 2 / 5 | OK | 0.13 |
| J3 | Korean Hroparts Elec TYPE-C-31-M-12 | C165948 | 1 | 292753 | extended | 281580 | normal | 2 / 5 | OK | 0.19 |
| L1 | Abracon AOTA-B201610S3R3-101-T | C42411119 | 1 | 0 | extended | 0 | normal | 2 / 5 | JLC short: consign / Global Sourcing / PCBWay | 0.36 |
| L2 | Sunlord SWPA4030S6R8MT | C62684 | 1 | 13435 | extended | 0 | no LCSC record (JLC lists it) | 2 / 5 | OK | ? |
| R1,R2,R3,R4,R5,R6,R7,R8,R9,R10,R11,R1... | UNI-ROYAL 0603WAF3300T5E | C23138 | 23 | 3577269 | basic | 1341500 | normal | 46 / 115 | OK | 0.05 |
| R23 | UNI-ROYAL 0603WAF6800T5E | C23228 | 1 | 1934049 | basic | 1145900 | normal | 2 / 5 | OK | 0.00 |
| R24,R28,R30,R35,R36,R44 | UNI-ROYAL 0603WAF1002T5E | C25804 | 6 | 37713381 | basic | 0 | normal | 12 / 30 | OK | 0.01 |
| R25 | UNI-ROYAL 0603WAF1502T5E | C22809 | 1 | 3656810 | basic | 2105400 | normal | 2 / 5 | OK | 0.00 |
| R26 | UNI-ROYAL 0402WGF330JTCE | C25105 | 1 | 2136691 | basic | 0 | normal | 2 / 5 | OK | 0.00 |
| R27,R29,R31,R32,R42 | UNI-ROYAL 0603WAF1001T5E | C21190 | 5 | 32648766 | basic | 6960500 | normal | 10 / 25 | OK | 0.01 |
| R33,R34 | UNI-ROYAL 0402WGF270JTCE | C25100 | 2 | 43691 | extended | 0 | normal | 4 / 10 | OK | 0.00 |
| R38,R39 | UNI-ROYAL 0603WAF5101T5E | C23186 | 2 | 21499759 | basic | 16443800 | normal | 4 / 10 | OK | 0.00 |
| R40 | UNI-ROYAL 0603WAF2202T5E | C31850 | 1 | 2998037 | basic | 1837200 | normal | 2 / 5 | OK | 0.00 |
| R41 | UNI-ROYAL 0603WAF4702T5E | C25819 | 1 | 3260702 | basic | 584400 | normal | 2 / 5 | OK | 0.00 |
| R43 | UNI-ROYAL 0603WAF3302T5E | C4216 | 1 | 3326981 | basic | 2542200 | normal | 2 / 5 | OK | 0.00 |
| RN1 | UNI-ROYAL 4D03WGJ0103T5E | C29718 | 1 | 1356207 | basic | 717300 | normal | 2 / 5 | OK | 0.01 |
| SW1 | XKB Connection TS-1187A-B-A-B | C318884 | 1 | 1143217 | basic | 876360 | normal | 8 / 20 | OK | 0.02 |
| SW2 | XKB Connection TS-1187A-B-A-B | C318884 | 1 | 1143217 | basic | 876360 | normal | 8 / 20 | OK | 0.02 |
| SW3 | XKB Connection TS-1187A-B-A-B | C318884 | 1 | 1143217 | basic | 876360 | normal | 8 / 20 | OK | 0.02 |
| SW4 | XKB Connection TS-1187A-B-A-B | C318884 | 1 | 1143217 | basic | 876360 | normal | 8 / 20 | OK | 0.02 |
| U1 | Raspberry Pi RP2354A | C41378174 | 1 | 0 | extended | 158 | normal | 2 / 5 | JLC short: LCSC has 158 | 1.27 |
| U2 | Espressif ESP32-S3-WROOM-1-N16R8 | C2913202 | 1 | 38440 | extended | 31340 | normal | 2 / 5 | OK | 5.40 |
| U3 | STMicroelectronics USBLC6-2SC6 | C7519 | 1 | 40814 | extended | 38015 | normal | 2 / 5 | OK | 0.18 |
| U4 | Silicon Labs CP2102N-A02-GQFN28R | C964632 | 1 | 39598 | extended | 38590 | normal | 2 / 5 | OK | 1.88 |
| U5 | Jiangsu Changjing (JSCJ) UMH3N | C62892 | 1 | 23787 | extended | 19070 | normal | 2 / 5 | OK | 0.05 |
| U6 | Texas Instruments TPS2116DRLR | C3235557 | 1 | 54699 | extended | 54876 | normal | 2 / 5 | OK | 0.40 |
| U7 | Diodes Incorporated AP63203WU-7 | C780769 | 1 | 5025 | extended | 0 | normal | 2 / 5 | OK | 1.24 |
| U8 | Diodes Incorporated AP2112K-3.3TRG1 | C51118 | 1 | 4363 | extended | 2245 | normal | 2 / 5 | OK | 0.18 |
| Y1 | Abracon ABM8-272-T3 | C20625731 | 1 | 2152 | extended | 1850 | normal | 2 / 5 | OK | 0.66 |

Parts cost per board (LCSC prices, 5-board quantities): **USD 13.59**, before JLC assembly, extended-part and Global Sourcing fees.

## Lifecycle

LCSC's product-cycle flag for every line: not "normal" for:

- SWPA4030S6R8MT C62684 (L2): no LCSC record (JLC lists it)

## Short at JLCPCB

- **Abracon AOTA-B201610S3R3-101-T** (C42411119, L1): JLC 0, LCSC 0, need 5 for 5 boards. Alternates: VLS201610HBX-3R3M-1 TDK C695624: JLC 377, LCSC 370.
- **Raspberry Pi RP2354A** (C41378174, U1): JLC 0, LCSC 158, need 5 for 5 boards. Alternates: RP2354B Raspberry Pi C39843328: JLC 62, LCSC 0.


For a short line, one of:

1. **Consign** the parts to JLCPCB (buy from DigiKey / Mouser by MPN, ship to JLC).
2. **JLC Global Sourcing**: JLC buys them for the order (lead time and a fee; quote on the order page).
3. **A drop-in substitute** in stock at JLC (same footprint and pinout): change design.py, re-run `tools/build_all.sh` and the JLC rotation measurement.
