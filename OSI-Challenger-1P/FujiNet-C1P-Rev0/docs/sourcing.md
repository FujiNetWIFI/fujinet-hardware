# FujiNet-C1P Rev0: sourcing (2026-11-29)

Stock read 2026-11-29T12:59:14-06:00 by `tools/audit/sourcing.py`: JLCPCB parts library via its own search API, LCSC via its product-detail API (raw answers in `analysis/sourcing/2026-11-29.json`). Quantities for 2 and 5 assembled boards; JLCPCB makes at least 5 PCBs and assembles 2 or more of them. Prices are LCSC unit prices at the 5-board quantity, in USD, before assembly fees.

| Designators | Part | LCSC | Per board | JLC stock | JLC type | LCSC stock | LCSC lifecycle | Need (2 / 5) | Status | USD per board |
|---|---|---|---|---|---|---|---|---|---|---|
| C1,C2,C3,C4,C5,C6,C8,C9,C10,C11,C12,C... | YAGEO CC0603KRX7R9BB104 | C14663 | 22 | 47274703 | basic | 4100 | normal | 44 / 110 | OK | 0.11 |
| C7,C19,C31,C38 | Samsung Electro-Mechanics CL10A106KP8NNNC | C19702 | 4 | 12439499 | basic | 2578820 | normal | 8 / 20 | OK | 0.04 |
| C13,C17,C23 | Samsung Electro-Mechanics CL05B104KO5NNNC | C1525 | 3 | 27421853 | basic | 1522400 | normal | 6 / 15 | OK | 0.01 |
| C20,C24 | Samsung Electro-Mechanics CL05A475MP5NRNC | C23733 | 2 | 4994930 | basic | 2358750 | normal | 6 / 15 | OK | 0.02 |
| C25 | Samsung Electro-Mechanics CL05A475MP5NRNC | C23733 | 1 | 4994930 | basic | 2358750 | normal | 6 / 15 | OK | 0.01 |
| C26,C27 | Samsung Electro-Mechanics CL10C150JB8NNNC | C1644 | 2 | 809456 | basic | 68000 | normal | 4 / 10 | OK | 0.02 |
| C28,C37,C40,C41 | Samsung Electro-Mechanics CL21A226MAQNNNE | C45783 | 4 | 4288944 | basic | 144780 | normal | 8 / 20 | OK | 0.36 |
| C30,C33,C42,C43 | Samsung Electro-Mechanics CL10A105KB8NNNC | C15849 | 4 | 16805109 | basic | 3088050 | normal | 8 / 20 | OK | 0.05 |
| C36 | Samsung Electro-Mechanics CL10A475KO8NNNC | C19666 | 1 | 2984369 | basic | 323840 | normal | 2 / 5 | OK | 0.02 |
| D1 | Hubei KENTO Elec KT-0603R | C2286 | 1 | 8351166 | basic | 5587000 | normal | 2 / 5 | OK | 0.01 |
| D2 | Nexperia BAT54C,215 | C37704 | 1 | 382819 | preferred | 335050 | normal | 2 / 5 | OK | 0.01 |
| D3 | Worldsemi WS2812B-2020-V6 | C52917434 | 1 | 614397 | extended | 581070 | normal | 2 / 5 | OK | 0.09 |
| F1 | Brightking SMD1206B110TFT | C269119 | 1 | 98442 | extended | 96560 | normal | 2 / 5 | OK | 0.04 |
| J1 | BOOMELE IC-40P | C2332 | 1 | 11268 | extended | 10116 | normal | 4 / 10 | OK | 0.14 |
| J2 | BOOMELE IC-40P | C2332 | 1 | 11268 | extended | 10116 | normal | 4 / 10 | OK | 0.14 |
| J4 | SOFNG TF-015 | C113206 | 1 | 27159 | extended | 26275 | normal | 2 / 5 | OK | 0.13 |
| J5 | Korean Hroparts Elec TYPE-C-31-M-12 | C165948 | 1 | 387001 | extended | 365735 | normal | 2 / 5 | OK | 0.19 |
| L1 | Abracon AOTA-B201610S3R3-101-T | C42411119 | 1 | 4595 | extended | 0 | normal | 2 / 5 | OK | 0.32 |
| L2 | Sunlord SWPA4030S2R2MT | C36409 | 1 | 20094 | extended | 0 | no LCSC record (JLC lists it) | 2 / 5 | OK | ? |
| R1 | UNI-ROYAL 0603WAF4701T5E | C23162 | 1 | 17712050 | basic | 4547600 | normal | 2 / 5 | OK | 0.00 |
| R2,R3,R7,R9,R14,R15 | UNI-ROYAL 0603WAF1002T5E | C25804 | 6 | 38741326 | basic | 0 | normal | 12 / 30 | OK | 0.01 |
| R4 | UNI-ROYAL 0603WAF6800T5E | C23228 | 1 | 1158369 | basic | 293900 | normal | 2 / 5 | OK | 0.00 |
| R5 | UNI-ROYAL 0402WGF330JTCE | C25105 | 1 | 3728739 | basic | 537500 | normal | 2 / 5 | OK | 0.00 |
| R6,R8,R10,R11,R21 | UNI-ROYAL 0603WAF1001T5E | C21190 | 5 | 35731172 | basic | 9109400 | normal | 10 / 25 | OK | 0.01 |
| R12,R13 | UNI-ROYAL 0402WGF270JTCE | C25100 | 2 | 555744 | extended | 359400 | normal | 4 / 10 | OK | 0.00 |
| R16 | UNI-ROYAL 0603WAF3300T5E | C23138 | 1 | 2211568 | basic | 0 | normal | 2 / 5 | OK | 0.00 |
| R17,R18 | UNI-ROYAL 0603WAF5101T5E | C23186 | 2 | 17172880 | basic | 11696900 | normal | 4 / 10 | OK | 0.00 |
| R19,R23 | UNI-ROYAL 0603WAF2202T5E | C31850 | 2 | 1914573 | basic | 525800 | normal | 4 / 10 | OK | 0.01 |
| R20 | UNI-ROYAL 0603WAF4702T5E | C25819 | 1 | 4465376 | basic | 1737900 | normal | 2 / 5 | OK | 0.00 |
| R22 | UNI-ROYAL 0603WAF1003T5E | C25803 | 1 | 13622761 | basic | 4044500 | normal | 2 / 5 | OK | 0.00 |
| RN1,RN2,RN3,RN4,RN7,RN8,RN9 | UNI-ROYAL 4D03WGJ0104T5E | C1996 | 7 | 101552 | extended | 101500 | normal | 14 / 35 | OK | 0.06 |
| RN5,RN6 | UNI-ROYAL 4D03WGJ0750T5E | C25514 | 2 | 11283 | extended | 11250 | normal | 4 / 10 | OK | 0.02 |
| RN10,RN11 | UNI-ROYAL 4D03WGJ0103T5E | C29718 | 2 | 1120307 | basic | 436600 | normal | 4 / 10 | OK | 0.01 |
| SW1 | SHOU HAN 2.54-2P TPGT | C6331180 | 1 | 39650 | extended | 38662 | normal | 2 / 5 | OK | 0.44 |
| SW2 | XKB Connection TS-1187A-B-A-B | C318884 | 1 | 603774 | basic | 306520 | normal | 8 / 20 | OK | 0.02 |
| SW3 | XKB Connection TS-1187A-B-A-B | C318884 | 1 | 603774 | basic | 306520 | normal | 8 / 20 | OK | 0.02 |
| SW4 | XKB Connection TS-1187A-B-A-B | C318884 | 1 | 603774 | basic | 306520 | normal | 8 / 20 | OK | 0.02 |
| SW5 | XKB Connection TS-1187A-B-A-B | C318884 | 1 | 603774 | basic | 306520 | normal | 8 / 20 | OK | 0.02 |
| U1 | Raspberry Pi RP2354B | C39843328 | 1 | 10247 | extended | 9586 | normal | 2 / 5 | OK | 1.53 |
| U2,U3,U4 | Texas Instruments SN74LVC245APWR | C7848 | 3 | 36871 | extended | 35460 | normal | 6 / 15 | OK | 0.86 |
| U5 | Texas Instruments SN74LVC1G10DBVR | C403721 | 1 | 6904 | extended | 6210 | normal | 2 / 5 | OK | 0.19 |
| U6 | Texas Instruments SN74LVC2G17DBVR | C10429 | 1 | 69228 | extended | 68865 | normal | 2 / 5 | OK | 0.18 |
| U7 | Texas Instruments SN74LVC3G07DCTR | C131914 | 1 | 17867 | extended | 17867 | normal | 2 / 5 | OK | 0.70 |
| U8 | Espressif ESP32-S3-WROOM-1-N16R8 | C2913202 | 1 | 29099 | extended | 8680 | normal | 2 / 5 | OK | 5.35 |
| U9 | STMicroelectronics USBLC6-2SC6 | C7519 | 1 | 45985 | extended | 38460 | normal | 2 / 5 | OK | 0.15 |
| U10 | Silicon Labs CP2102N-A02-GQFN28R | C964632 | 1 | 27148 | extended | 25976 | normal | 2 / 5 | OK | 1.82 |
| U11 | Jiangsu Changjing (JSCJ) UMH3N | C62892 | 1 | 38699 | extended | 31600 | normal | 2 / 5 | OK | 0.05 |
| U12 | Texas Instruments TLV62569DBVR | C141836 | 1 | 424048 | extended | 422455 | normal | 2 / 5 | OK | 0.07 |
| U13 | Diodes Incorporated AP2112K-3.3TRG1 | C51118 | 1 | 37558 | extended | 32640 | normal | 2 / 5 | OK | 0.17 |
| Y1 | Abracon ABM8-272-T3 | C20625731 | 1 | 14725 | extended | 12345 | normal | 2 / 5 | OK | 0.40 |

Parts cost per board (LCSC prices, 5-board quantities): **USD 13.86**, before JLC assembly, extended-part and Global Sourcing fees.

## Lifecycle

LCSC's product-cycle flag for every line: not "normal" for:

- SWPA4030S2R2MT C36409 (L2): no LCSC record (JLC lists it)

## Short at JLCPCB

Nothing: every assembled line is in JLCPCB stock for 5 boards.


For a short line, one of:

1. **Consign** the parts to JLCPCB (buy from DigiKey / Mouser by MPN, ship to JLC).
2. **JLC Global Sourcing**: JLC buys them for the order (lead time and a fee; quote on the order page).
3. **A drop-in substitute** in stock at JLC (same footprint and pinout): change design.py, re-run `tools/build_all.sh` and the JLC rotation measurement.
