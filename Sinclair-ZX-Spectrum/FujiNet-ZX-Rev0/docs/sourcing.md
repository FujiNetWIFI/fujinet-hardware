# FujiNet-ZX Rev0: sourcing (2026-12-15)

Stock read 2026-12-15T07:55:51-06:00 by `tools/audit/sourcing.py`: JLCPCB parts library via its own search API, LCSC via its product-detail API (raw answers in `analysis/sourcing/2026-12-15.json`). Quantities for 2 and 5 assembled boards; JLCPCB makes at least 5 PCBs and assembles 2 or more of them. Prices are LCSC unit prices at the 5-board quantity, in USD, before assembly fees.

| Designators | Part | LCSC | Per board | JLC stock | JLC type | LCSC stock | LCSC lifecycle | Need (2 / 5) | Status | USD per board |
|---|---|---|---|---|---|---|---|---|---|---|
| C1,C2,C3,C4,C5,C6,C7,C8,C9,C11,C12,C1... | YAGEO CC0603KRX7R9BB104 | C14663 | 23 | 34116832 | basic | 4000 | normal | 46 / 115 | OK | 0.17 |
| C10,C29,C41,C49 | Samsung Electro-Mechanics CL10A106KP8NNNC | C19702 | 4 | 9443639 | basic | 292580 | normal | 8 / 20 | OK | 0.04 |
| C16,C40,C44,C53,C54 | Samsung Electro-Mechanics CL10A105KB8NNNC | C15849 | 5 | 14174045 | basic | 1969800 | normal | 10 / 25 | OK | 0.04 |
| C18,C19,C20,C21,C22,C23,C25,C26,C27,C... | Samsung Electro-Mechanics CL05B104KO5NNNC | C1525 | 12 | 33253346 | basic | 2040000 | normal | 24 / 60 | OK | 0.03 |
| C30,C34 | Samsung Electro-Mechanics CL05A475MP5NRNC | C23733 | 2 | 3174877 | basic | 558650 | normal | 6 / 15 | OK | 0.01 |
| C35 | Samsung Electro-Mechanics CL05A475MP5NRNC | C23733 | 1 | 3174877 | basic | 558650 | normal | 6 / 15 | OK | 0.01 |
| C36,C37 | Samsung Electro-Mechanics CL10C150JB8NNNC | C1644 | 2 | 1083226 | basic | 378300 | normal | 4 / 10 | OK | 0.02 |
| C38,C48,C51,C52 | Samsung Electro-Mechanics CL21A226MAQNNNE | C45783 | 4 | 3868589 | basic | 74380 | normal | 8 / 20 | OK | 0.30 |
| C47 | Samsung Electro-Mechanics CL10A475KO8NNNC | C19666 | 1 | 3469411 | basic | 665740 | normal | 2 / 5 | OK | 0.01 |
| D1 | Hubei KENTO Elec KT-0603R | C2286 | 1 | 9922318 | basic | 7384400 | normal | 2 / 5 | OK | 0.01 |
| D2 | Nexperia BAT54C,215 | C37704 | 1 | 369571 | preferred | 324750 | normal | 2 / 5 | OK | 0.01 |
| D3 | Worldsemi WS2812B-2020-V6 | C52917434 | 1 | 1068433 | extended | 1068435 | normal | 2 / 5 | OK | 0.09 |
| F1 | Brightking SMD1206B020TF/24 | C269111 | 1 | 39581 | extended | 37580 | normal | 2 / 5 | OK | 0.04 |
| F2 | Brightking SMD1206B110TFT | C269119 | 1 | 96928 | extended | 94900 | normal | 2 / 5 | OK | 0.04 |
| J1 | WingTAT ER60BGFBK | C5173348 | 1 | 62 | extended | 62 | normal | 2 / 5 | OK | 1.92 |
| J4 | BOOMELE PJ-307C | C16684 | 1 | 9925 | extended | 9920 | normal | 2 / 5 | OK | 0.05 |
| J5 | CONNFLY DS1037-09MNAKT74-0CC | C75750 | 1 | 7403 | extended | 6312 | normal | 2 / 5 | OK | 0.51 |
| J6 | SOFNG TF-015 | C113206 | 1 | 16467 | extended | 16200 | normal | 2 / 5 | OK | 0.13 |
| J7 | Korean Hroparts Elec TYPE-C-31-M-12 | C165948 | 1 | 178102 | extended | 156955 | normal | 2 / 5 | OK | 0.19 |
| L1 | Abracon AOTA-B201610S3R3-101-T | C42411119 | 1 | 8 | extended | 0 | normal | 2 / 5 | OK | 0.30 |
| L2 | Sunlord SWPA4030S2R2MT | C36409 | 1 | 12145 | extended | 0 | no LCSC record (JLC lists it) | 2 / 5 | OK | ? |
| R1,R4,R5,R6,R7,R8 | UNI-ROYAL 0603WAF4701T5E | C23162 | 6 | 17458078 | basic | 4839700 | normal | 12 / 30 | OK | 0.01 |
| R2,R16,R20,R22,R27,R28 | UNI-ROYAL 0603WAF1002T5E | C25804 | 6 | 43216358 | basic | 3938800 | normal | 12 / 30 | OK | 0.01 |
| R3,R35 | UNI-ROYAL 0603WAF1003T5E | C25803 | 2 | 17815008 | basic | 8902000 | normal | 4 / 10 | OK | 0.00 |
| R9,R10,R11,R12,R13,R14,R15,R21,R23,R2... | UNI-ROYAL 0603WAF1001T5E | C21190 | 11 | 32791435 | basic | 7823200 | normal | 22 / 55 | OK | 0.02 |
| R17 | UNI-ROYAL 0603WAF6800T5E | C23228 | 1 | 1166946 | basic | 393300 | normal | 2 / 5 | OK | 0.00 |
| R18 | UNI-ROYAL 0402WGF330JTCE | C25105 | 1 | 4407351 | basic | 1519600 | normal | 2 / 5 | OK | 0.00 |
| R19 | UNI-ROYAL 0402WGF1001TCE | C11702 | 1 | 22968036 | basic | 10386700 | normal | 2 / 5 | OK | 0.00 |
| R25,R26 | UNI-ROYAL 0402WGF270JTCE | C25100 | 2 | 357324 | extended | 191900 | normal | 4 / 10 | OK | 0.00 |
| R29 | UNI-ROYAL 0603WAF3300T5E | C23138 | 1 | 2059913 | basic | 200 | normal | 2 / 5 | OK | 0.00 |
| R30,R31 | UNI-ROYAL 0603WAF5101T5E | C23186 | 2 | 13611270 | basic | 8433200 | normal | 4 / 10 | OK | 0.00 |
| R32,R36 | UNI-ROYAL 0603WAF2202T5E | C31850 | 2 | 2289535 | basic | 997500 | normal | 4 / 10 | OK | 0.00 |
| R33 | UNI-ROYAL 0603WAF4702T5E | C25819 | 1 | 3727621 | basic | 1190500 | normal | 2 / 5 | OK | 0.00 |
| RN1,RN2,RN3,RN4,RN7,RN8,RN9,RN10 | UNI-ROYAL 4D03WGJ0104T5E | C1996 | 8 | 72677 | extended | 72600 | normal | 16 / 40 | OK | 0.07 |
| RN5,RN6 | UNI-ROYAL 4D03WGJ0330T5E | C25508 | 2 | 66078 | extended | 66050 | normal | 4 / 10 | OK | 0.02 |
| RN11,RN12,RN13 | UNI-ROYAL 4D03WGJ0103T5E | C29718 | 3 | 1382850 | basic | 760600 | normal | 6 / 15 | OK | 0.02 |
| SW1 | XKB Connection TS-1187A-B-A-B | C318884 | 1 | 289535 | basic | 22400 | normal | 12 / 30 | OK | 0.02 |
| SW2 | SHOU HAN 2.54-3P TPGT | C7421520 | 1 | 19165 | extended | 18346 | normal | 2 / 5 | OK | 0.53 |
| SW3 | XKB Connection TS-1187A-B-A-B | C318884 | 1 | 289535 | basic | 22400 | normal | 12 / 30 | OK | 0.02 |
| SW4 | XKB Connection TS-1187A-B-A-B | C318884 | 1 | 289535 | basic | 22400 | normal | 12 / 30 | OK | 0.02 |
| SW5 | XKB Connection TS-1187A-B-A-B | C318884 | 1 | 289535 | basic | 22400 | normal | 12 / 30 | OK | 0.02 |
| SW6 | XKB Connection TS-1187A-B-A-B | C318884 | 1 | 289535 | basic | 22400 | normal | 12 / 30 | OK | 0.02 |
| SW7 | XKB Connection TS-1187A-B-A-B | C318884 | 1 | 289535 | basic | 22400 | normal | 12 / 30 | OK | 0.02 |
| U1 | Raspberry Pi RP2354B | C39843328 | 1 | 6721 | extended | 6299 | normal | 2 / 5 | OK | 1.53 |
| U2,U3,U4 | Texas Instruments SN74LVC245APWR | C7848 | 3 | 52740 | extended | 52050 | normal | 6 / 15 | OK | 0.82 |
| U5 | Texas Instruments SN74LVC1G08DBVR | C7666 | 1 | 197900 | extended | 197900 | normal | 2 / 5 | OK | 0.05 |
| U6,U7,U8,U9,U10 | Texas Instruments SN74LVC2G17DBVR | C10429 | 5 | 74847 | extended | 74845 | normal | 10 / 25 | OK | 0.91 |
| U11,U12,U13 | Texas Instruments SN74LVC1G126DBVR | C7834 | 3 | 7680 | extended | 5950 | normal | 6 / 15 | OK | 0.21 |
| U14,U18 | Texas Instruments SN74AHCT1G32DBVR | C43450 | 2 | 7109 | extended | 4110 | normal | 4 / 10 | OK | 0.22 |
| U15 | Texas Instruments SN74LVC2G07DCKR | C7849 | 1 | 32732 | extended | 32510 | normal | 2 / 5 | OK | 0.10 |
| U16 | Texas Instruments SN74LVC165APWR | C41558098 | 1 | 406 | extended | 405 | normal | 2 / 5 | OK | 0.30 |
| U17 | Espressif ESP32-S3-WROOM-1-N16R8 | C2913202 | 1 | 29888 | extended | 22230 | normal | 2 / 5 | OK | 5.48 |
| U19 | STMicroelectronics USBLC6-2SC6 | C7519 | 1 | 29670 | extended | 29660 | normal | 2 / 5 | OK | 0.16 |
| U20 | Silicon Labs CP2102N-A02-GQFN28R | C964632 | 1 | 77787 | extended | 77596 | normal | 2 / 5 | OK | 1.81 |
| U21 | Jiangsu Changjing (JSCJ) UMH3N | C62892 | 1 | 7669 | extended | 6440 | normal | 2 / 5 | OK | 0.05 |
| U22 | Texas Instruments TLV62569DBVR | C141836 | 1 | 268452 | extended | 255750 | normal | 2 / 5 | OK | 0.09 |
| U23 | Diodes Incorporated AP2112K-3.3TRG1 | C51118 | 1 | 0 | extended | 3700 | normal | 2 / 5 | JLC short: LCSC has 3700 | 0.17 |
| Y1 | Abracon ABM8-272-T3 | C20625731 | 1 | 10003 | extended | 9415 | normal | 2 / 5 | OK | 0.40 |

Parts cost per board (LCSC prices, 5-board quantities): **USD 17.04**, before JLC assembly, extended-part and Global Sourcing fees.

## Lifecycle

LCSC's product-cycle flag for every line: not "normal" for:

- SWPA4030S2R2MT C36409 (L2): no LCSC record (JLC lists it)

## Short at JLCPCB

- **Diodes Incorporated AP2112K-3.3TRG1** (C51118, U23): JLC 0, LCSC 3700, need 5 for 5 boards.


For a short line, one of:

1. **Consign** the parts to JLCPCB (buy from DigiKey / Mouser by MPN, ship to JLC).
2. **JLC Global Sourcing**: JLC buys them for the order (lead time and a fee; quote on the order page).
3. **A drop-in substitute** in stock at JLC (same footprint and pinout): change design.py, re-run `tools/build_all.sh` and the JLC rotation measurement.
