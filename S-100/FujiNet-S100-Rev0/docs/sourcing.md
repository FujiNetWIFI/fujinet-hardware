# FujiNet-S100 Rev0: sourcing (2026-12-27)

Stock read 2026-12-27T10:42:05-06:00 by `tools/audit/sourcing.py`: JLCPCB parts library via its own search API, LCSC via its product-detail API (raw answers in `analysis/sourcing/2026-12-27.json`). Quantities for 2 and 5 assembled boards; JLCPCB makes at least 5 PCBs and assembles 2 or more of them. Prices are LCSC unit prices at the 5-board quantity, in USD, before assembly fees.

| Designators | Part | LCSC | Per board | JLC stock | JLC type | LCSC stock | LCSC lifecycle | Need (2 / 5) | Status | USD per board |
|---|---|---|---|---|---|---|---|---|---|---|
| C1,C2,C3,C4,C5,C6,C7,C8,C9,C10,C12,C1... | YAGEO CC0603KRX7R9BB104 | C14663 | 36 | 30094823 | basic | 4100 | normal | 72 / 180 | OK | 0.15 |
| C11,C28,C49,C63,C64,C67,C70,C71 | Samsung Electro-Mechanics CL21A226MAQNNNE | C45783 | 8 | 3761554 | basic | 378800 | normal | 16 / 40 | OK | 0.49 |
| C29,C30,C31,C32,C33,C34,C36,C37,C38,C... | Samsung Electro-Mechanics CL05B104KO5NNNC | C1525 | 12 | 41601951 | basic | 8573300 | normal | 24 / 60 | OK | 0.03 |
| C40,C52,C68 | Samsung Electro-Mechanics CL10A106KP8NNNC | C19702 | 3 | 8178633 | basic | 314840 | normal | 6 / 15 | OK | 0.04 |
| C41,C45 | Samsung Electro-Mechanics CL05A475MP5NRNC | C23733 | 2 | 3565981 | basic | 596000 | normal | 6 / 15 | OK | 0.01 |
| C46 | Samsung Electro-Mechanics CL05A475MP5NRNC | C23733 | 1 | 3565981 | basic | 596000 | normal | 6 / 15 | OK | 0.01 |
| C47,C48 | Samsung Electro-Mechanics CL10C150JB8NNNC | C1644 | 2 | 1096247 | basic | 352900 | normal | 4 / 10 | OK | 0.02 |
| C51,C55,C65,C66,C72,C73 | Samsung Electro-Mechanics CL10A105KB8NNNC | C15849 | 6 | 11805809 | basic | 0 | normal | 12 / 30 | OK | 0.05 |
| C58 | Samsung Electro-Mechanics CL10A475KO8NNNC | C19666 | 1 | 3531292 | basic | 843990 | normal | 2 / 5 | OK | 0.01 |
| C59,C60 | Samsung Electro-Mechanics CL31A106KBHNNNE | C13585 | 2 | 3676839 | basic | 0 | normal | 4 / 10 | OK | 0.14 |
| D1,D4 | Hubei KENTO Elec KT-0603R | C2286 | 2 | 8828897 | basic | 6232600 | normal | 4 / 10 | OK | 0.02 |
| D2 | Nexperia BAT54C,215 | C37704 | 1 | 687866 | preferred | 636450 | normal | 2 / 5 | OK | 0.01 |
| D3 | Hubei KENTO Elec KT-0603YG | C2289 | 1 | 45305 | extended | 45300 | normal | 2 / 5 | OK | 0.01 |
| D5 | Worldsemi WS2812B-2020-V6 | C52917434 | 1 | 749887 | extended | 749905 | normal | 2 / 5 | OK | 0.09 |
| D6 | Littelfuse SMBJ24A | C123819 | 1 | 41620 | extended | 41620 | normal | 2 / 5 | OK | 0.06 |
| F1 | PTTC SMD1812P110TF/33 | C495358 | 1 | 23571 | extended | 22000 | normal | 2 / 5 | OK | 0.11 |
| F2 | Brightking SMD1206B110TFT | C269119 | 1 | 95133 | extended | 93150 | normal | 2 / 5 | OK | 0.04 |
| J2 | SOFNG TF-015 | C113206 | 1 | 18005 | extended | 17465 | normal | 2 / 5 | OK | 0.13 |
| J3 | Korean Hroparts Elec TYPE-C-31-M-12 | C165948 | 1 | 176620 | extended | 153420 | normal | 2 / 5 | OK | 0.19 |
| L1 | Abracon AOTA-B201610S3R3-101-T | C42411119 | 1 | 6088 | extended | 0 | normal | 2 / 5 | OK | 0.36 |
| L2 | Sunlord SWPA6045S4R7MT | C78804 | 1 | 50683 | extended | 0 | no LCSC record (JLC lists it) | 2 / 5 | OK | ? |
| L3 | Sunlord SWPA4030S2R2MT | C36409 | 1 | 10796 | extended | 0 | no LCSC record (JLC lists it) | 2 / 5 | OK | ? |
| R1,R2 | UNI-ROYAL 0603WAF3303T5E | C23137 | 2 | 589753 | basic | 253100 | normal | 4 / 10 | OK | 0.00 |
| R3,R4,R5,R6,R7,R8,R9,R10,R16,R18,R23,... | UNI-ROYAL 0603WAF1002T5E | C25804 | 14 | 53519921 | basic | 12653600 | normal | 28 / 70 | OK | 0.02 |
| R11,R36 | UNI-ROYAL 0603WAF1003T5E | C25803 | 2 | 15647202 | basic | 6847000 | normal | 4 / 10 | OK | 0.00 |
| R12,R32 | UNI-ROYAL 0603WAF4702T5E | C25819 | 2 | 4516896 | basic | 1887400 | normal | 4 / 10 | OK | 0.01 |
| R13 | UNI-ROYAL 0603WAF6800T5E | C23228 | 1 | 947666 | basic | 145700 | normal | 2 / 5 | OK | 0.00 |
| R14 | UNI-ROYAL 0402WGF330JTCE | C25105 | 1 | 3633672 | basic | 541000 | normal | 2 / 5 | OK | 0.00 |
| R15 | UNI-ROYAL 0402WGF1001TCE | C11702 | 1 | 19136621 | basic | 6346300 | normal | 2 / 5 | OK | 0.00 |
| R17,R19,R20,R26,R27,R33 | UNI-ROYAL 0603WAF1001T5E | C21190 | 6 | 30745596 | basic | 5576000 | normal | 12 / 30 | OK | 0.01 |
| R21,R22 | UNI-ROYAL 0402WGF270JTCE | C25100 | 2 | 307622 | extended | 163100 | normal | 4 / 10 | OK | 0.00 |
| R28 | UNI-ROYAL 0603WAF3300T5E | C23138 | 1 | 3608260 | basic | 1149500 | normal | 2 / 5 | OK | 0.00 |
| R29,R30 | UNI-ROYAL 0603WAF5101T5E | C23186 | 2 | 11604579 | basic | 6327200 | normal | 4 / 10 | OK | 0.00 |
| R31,R37 | UNI-ROYAL 0603WAF2202T5E | C31850 | 2 | 2758473 | basic | 1433700 | normal | 4 / 10 | OK | 0.00 |
| R34 | UNI-ROYAL 0603WAF3302T5E | C4216 | 1 | 1711972 | basic | 730200 | normal | 2 / 5 | OK | 0.00 |
| RN1,RN2,RN3,RN4,RN5,RN6,RN7,RN8 | UNI-ROYAL 4D03WGJ0334T5E | C157842 | 8 | 5843 | extended | 5550 | normal | 16 / 40 | OK | 0.06 |
| RN9,RN10,RN11,RN12,RN13,RN14,RN15 | UNI-ROYAL 4D03WGJ0103T5E | C29718 | 7 | 1752994 | basic | 1100400 | normal | 14 / 35 | OK | 0.05 |
| SW1 | SHOU HAN 2.54-6P TPGT | C6331172 | 1 | 9602 | extended | 9602 | normal | 4 / 10 | OK | 0.64 |
| SW2 | SHOU HAN 2.54-6P TPGT | C6331172 | 1 | 9602 | extended | 9602 | normal | 4 / 10 | OK | 0.64 |
| SW3 | SHOU HAN 2.54-8P TPGT | C7529406 | 1 | 3498 | extended | 3498 | normal | 4 / 10 | OK | 0.72 |
| SW4 | SHOU HAN 2.54-8P TPGT | C7529406 | 1 | 3498 | extended | 3498 | normal | 4 / 10 | OK | 0.72 |
| SW5 | XKB Connection TS-1187A-B-A-B | C318884 | 1 | 1110028 | basic | 777280 | normal | 10 / 25 | OK | 0.02 |
| SW6 | XKB Connection TS-1187A-B-A-B | C318884 | 1 | 1110028 | basic | 777280 | normal | 10 / 25 | OK | 0.02 |
| SW7 | XKB Connection TS-1187A-B-A-B | C318884 | 1 | 1110028 | basic | 777280 | normal | 10 / 25 | OK | 0.02 |
| SW8 | XKB Connection TS-1187A-B-A-B | C318884 | 1 | 1110028 | basic | 777280 | normal | 10 / 25 | OK | 0.02 |
| SW9 | XKB Connection TS-1187A-B-A-B | C318884 | 1 | 1110028 | basic | 777280 | normal | 10 / 25 | OK | 0.02 |
| U1 | Raspberry Pi RP2354B | C39843328 | 1 | 4277 | extended | 3804 | normal | 2 / 5 | OK | 1.52 |
| U2,U3,U4 | Texas Instruments SN74AHCT541PWR | C50989 | 3 | 118270 | extended | 117960 | normal | 6 / 15 | OK | 0.97 |
| U5,U6,U26 | Texas Instruments SN74LVC245APWR | C7848 | 3 | 43731 | extended | 43730 | normal | 6 / 15 | OK | 0.82 |
| U7,U8 | Texas Instruments SN74LVC2G17DBVR | C10429 | 2 | 52575 | extended | 49300 | normal | 4 / 10 | OK | 0.32 |
| U9 | Texas Instruments SN74LVC1G08DBVR | C7666 | 1 | 253252 | extended | 250970 | normal | 2 / 5 | OK | 0.05 |
| U10 | onsemi MC74ACT541DTR2G | C8112 | 1 | 5506 | extended | 5506 | normal | 2 / 5 | OK | 0.54 |
| U11 | Texas Instruments SN74LVC07ADR | C7659 | 1 | 2415 | extended | 2415 | normal | 2 / 5 | OK | 0.41 |
| U12,U13,U14,U15 | Texas Instruments SN74HC688PWR | C132045 | 4 | 4817 | extended | 4817 | normal | 8 / 20 | OK | 2.72 |
| U16,U17,U18 | Nexperia 74HCT165D,653 | C456131 | 3 | 5830 | extended | 5830 | normal | 6 / 15 | OK | 0.81 |
| U19 | Texas Instruments SN74AHCT32DR | C7490 | 1 | 1007 | extended | 998 | normal | 2 / 5 | OK | 0.38 |
| U20 | Texas Instruments SN74AHCT08DR | C7480 | 1 | 8236 | extended | 8205 | normal | 2 / 5 | OK | 0.25 |
| U21,U22,U23 | Texas Instruments SN74AHCT00DR | C155451 | 3 | 3816 | extended | 3815 | normal | 6 / 15 | OK | 0.87 |
| U24,U25 | Texas Instruments SN74ACT74PWR | C2652834 | 2 | 1039 | extended | 1039 | normal | 4 / 10 | OK | 0.66 |
| U27 | Espressif ESP32-S3-WROOM-1U-N16R8 | C3013946 | 1 | 18420 | extended | 15034 | normal | 2 / 5 | OK | 5.89 |
| U28 | Texas Instruments SN74AHCT1G32DBVR | C43450 | 1 | 5379 | extended | 150 | normal | 2 / 5 | OK | 0.12 |
| U29 | STMicroelectronics USBLC6-2SC6 | C7519 | 1 | 46989 | extended | 41665 | normal | 2 / 5 | OK | 0.17 |
| U30 | Silicon Labs CP2102N-A02-GQFN28R | C964632 | 1 | 72243 | extended | 70881 | normal | 2 / 5 | OK | 1.80 |
| U31 | Jiangsu Changjing (JSCJ) UMH3N | C62892 | 1 | 14659 | extended | 6840 | normal | 2 / 5 | OK | 0.05 |
| U32 | Diodes Incorporated AP63205WU-7 | C2071056 | 1 | 24154 | extended | 20648 | normal | 2 / 5 | OK | 0.47 |
| U33 | Texas Instruments TPS2116DRLR | C3235557 | 1 | 21463 | extended | 21376 | normal | 2 / 5 | OK | 0.38 |
| U34 | Texas Instruments TLV62569DBVR | C141836 | 1 | 517318 | extended | 506535 | normal | 2 / 5 | OK | 0.08 |
| U35 | Diodes Incorporated AP2112K-3.3TRG1 | C51118 | 1 | 50118 | extended | 46725 | normal | 2 / 5 | OK | 0.17 |
| Y1 | Abracon ABM8-272-T3 | C20625731 | 1 | 2463 | extended | 2475 | normal | 2 / 5 | OK | 0.32 |

Parts cost per board (LCSC prices, 5-board quantities): **USD 24.75**, before JLC assembly, extended-part and Global Sourcing fees.

## Lifecycle

LCSC's product-cycle flag for every line: not "normal" for:

- SWPA6045S4R7MT C78804 (L2): no LCSC record (JLC lists it)
- SWPA4030S2R2MT C36409 (L3): no LCSC record (JLC lists it)

## Short at JLCPCB

Nothing: every assembled line is in JLCPCB stock for 5 boards.


For a short line, one of:

1. **Consign** the parts to JLCPCB (buy from DigiKey / Mouser by MPN, ship to JLC).
2. **JLC Global Sourcing**: JLC buys them for the order (lead time and a fee; quote on the order page).
3. **A drop-in substitute** in stock at JLC (same footprint and pinout): change design.py, re-run `tools/build_all.sh` and the JLC rotation measurement.
