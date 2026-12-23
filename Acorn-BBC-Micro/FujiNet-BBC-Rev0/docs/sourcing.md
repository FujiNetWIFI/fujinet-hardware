# FujiNet-BBC Rev0: sourcing (2026-12-23)

Stock read 2026-12-23T13:42:15-06:00 by `tools/audit/sourcing.py`: JLCPCB parts library via its own search API, LCSC via its product-detail API (raw answers in `analysis/sourcing/2026-12-23.json`). Quantities for 2 and 5 assembled boards; JLCPCB makes at least 5 PCBs and assembles 2 or more of them. Prices are LCSC unit prices at the 5-board quantity, in USD, before assembly fees.

| Designators | Part | LCSC | Per board | JLC stock | JLC type | LCSC stock | LCSC lifecycle | Need (2 / 5) | Status | USD per board |
|---|---|---|---|---|---|---|---|---|---|---|
| C1,C2,C3,C4,C6,C7,C8,C10,C19,C23,C34,... | YAGEO CC0603KRX7R9BB104 | C14663 | 16 | 34922153 | basic | 4300 | normal | 32 / 80 | OK | 0.07 |
| C5 | Samsung Electro-Mechanics CL10C560JB8NNNC | C39148 | 1 | 24637 | preferred | 0 | normal | 2 / 5 | OK | 0.03 |
| C9,C24,C36,C46 | Samsung Electro-Mechanics CL10A106KP8NNNC | C19702 | 4 | 8022290 | basic | 0 | normal | 8 / 20 | OK | 0.05 |
| C11 | Samsung Electro-Mechanics CL10B103KB8NNNC | C1589 | 1 | 922732 | extended | 704950 | normal | 2 / 5 | OK | 0.01 |
| C12,C35,C39,C43,C44,C50,C51 | Samsung Electro-Mechanics CL10A105KB8NNNC | C15849 | 7 | 11892112 | basic | 340150 | normal | 14 / 35 | OK | 0.06 |
| C13,C14,C15,C16,C17,C18,C20,C21,C22,C... | Samsung Electro-Mechanics CL05B104KO5NNNC | C1525 | 12 | 26048430 | basic | 0 | normal | 24 / 60 | OK | 0.03 |
| C25,C29 | Samsung Electro-Mechanics CL05A475MP5NRNC | C23733 | 2 | 3862823 | basic | 886550 | normal | 6 / 15 | OK | 0.01 |
| C30 | Samsung Electro-Mechanics CL05A475MP5NRNC | C23733 | 1 | 3862823 | basic | 886550 | normal | 6 / 15 | OK | 0.01 |
| C31,C32 | Samsung Electro-Mechanics CL10C150JB8NNNC | C1644 | 2 | 925815 | basic | 176100 | normal | 4 / 10 | OK | 0.02 |
| C33,C45,C48,C49 | Samsung Electro-Mechanics CL21A226MAQNNNE | C45783 | 4 | 3843075 | basic | 0 | normal | 8 / 20 | OK | 0.20 |
| C42 | Samsung Electro-Mechanics CL10A475KO8NNNC | C19666 | 1 | 2959335 | basic | 101930 | normal | 2 / 5 | OK | 0.01 |
| D1,D4 | Hubei KENTO Elec KT-0603R | C2286 | 2 | 9098458 | basic | 6603400 | normal | 4 / 10 | OK | 0.02 |
| D2 | Nexperia BAT54C,215 | C37704 | 1 | 255403 | preferred | 197150 | normal | 2 / 5 | OK | 0.01 |
| D3 | Hubei KENTO Elec KT-0603YG | C2289 | 1 | 47528 | extended | 48050 | normal | 2 / 5 | OK | 0.01 |
| D5 | Worldsemi WS2812B-2020-V6 | C52917434 | 1 | 944816 | extended | 909855 | normal | 2 / 5 | OK | 0.09 |
| F1 | Brightking SMD1206B075TF/16 | C269118 | 1 | 59856 | extended | 58920 | normal | 2 / 5 | OK | 0.04 |
| F2 | Brightking SMD1206B110TFT | C269119 | 1 | 96252 | extended | 94090 | normal | 2 / 5 | OK | 0.04 |
| J1 | XFCN BH254V-34P | C48687631 | 1 | 971 | extended | 940 | normal | 4 / 10 | OK | 0.27 |
| J2 | XFCN BH254V-34P | C48687631 | 1 | 971 | extended | 940 | normal | 4 / 10 | OK | 0.27 |
| J4 | SOFNG TF-015 | C113206 | 1 | 18442 | extended | 18030 | normal | 2 / 5 | OK | 0.13 |
| J5 | Korean Hroparts Elec TYPE-C-31-M-12 | C165948 | 1 | 190540 | extended | 171460 | normal | 2 / 5 | OK | 0.19 |
| J6 | JST B2B-XH-A(LF)(SN) | C158012 | 1 | 252089 | extended | 244060 | normal | 2 / 5 | OK | 0.04 |
| L1 | Abracon AOTA-B201610S3R3-101-T | C42411119 | 1 | 6285 | extended | 3440 | normal | 2 / 5 | OK | 0.35 |
| L2 | Sunlord SWPA4030S2R2MT | C36409 | 1 | 11179 | extended | 0 | no LCSC record (JLC lists it) | 2 / 5 | OK | ? |
| R1,R4,R5 | UNI-ROYAL 0603WAF4701T5E | C23162 | 3 | 22402964 | basic | 9593800 | normal | 6 / 15 | OK | 0.00 |
| R2,R6,R12,R14,R15,R21,R22,R28 | UNI-ROYAL 0603WAF1001T5E | C21190 | 8 | 30839613 | basic | 5744000 | normal | 16 / 40 | OK | 0.01 |
| R3 | UNI-ROYAL 0603WAF3303T5E | C23137 | 1 | 534501 | basic | 193500 | normal | 2 / 5 | OK | 0.00 |
| R7,R11,R13,R18,R19,R20,R30 | UNI-ROYAL 0603WAF1002T5E | C25804 | 7 | 44133077 | basic | 3676300 | normal | 14 / 35 | OK | 0.01 |
| R8 | UNI-ROYAL 0603WAF6800T5E | C23228 | 1 | 1024140 | basic | 188600 | normal | 2 / 5 | OK | 0.00 |
| R9 | UNI-ROYAL 0402WGF330JTCE | C25105 | 1 | 3864857 | basic | 677800 | normal | 2 / 5 | OK | 0.00 |
| R10 | UNI-ROYAL 0402WGF1001TCE | C11702 | 1 | 20257104 | basic | 7547200 | normal | 2 / 5 | OK | 0.00 |
| R16,R17 | UNI-ROYAL 0402WGF270JTCE | C25100 | 2 | 324393 | extended | 165000 | normal | 4 / 10 | OK | 0.00 |
| R23 | UNI-ROYAL 0603WAF3300T5E | C23138 | 1 | 3808012 | basic | 1400200 | normal | 2 / 5 | OK | 0.00 |
| R24,R25 | UNI-ROYAL 0603WAF5101T5E | C23186 | 2 | 12057896 | basic | 6804300 | normal | 4 / 10 | OK | 0.00 |
| R26,R32 | UNI-ROYAL 0603WAF2202T5E | C31850 | 2 | 2167363 | basic | 895100 | normal | 4 / 10 | OK | 0.00 |
| R27 | UNI-ROYAL 0603WAF4702T5E | C25819 | 1 | 4711183 | basic | 2078100 | normal | 2 / 5 | OK | 0.00 |
| R29 | UNI-ROYAL 0603WAF3302T5E | C4216 | 1 | 1833805 | basic | 882400 | normal | 2 / 5 | OK | 0.00 |
| R31 | UNI-ROYAL 0603WAF1003T5E | C25803 | 1 | 16778505 | basic | 7864000 | normal | 2 / 5 | OK | 0.00 |
| RN1,RN2,RN5,RN6,RN7 | UNI-ROYAL 4D03WGJ0334T5E | C157842 | 5 | 5843 | extended | 5550 | normal | 10 / 25 | OK | 0.04 |
| RN3,RN4 | UNI-ROYAL 4D03WGJ0330T5E | C25508 | 2 | 28410 | extended | 24700 | normal | 4 / 10 | OK | 0.02 |
| RN8 | UNI-ROYAL 4D03WGJ0103T5E | C29718 | 1 | 1196198 | basic | 542500 | normal | 2 / 5 | OK | 0.01 |
| SW1 | XKB Connection TS-1187A-B-A-B | C318884 | 1 | 619202 | basic | 308440 | normal | 10 / 25 | OK | 0.02 |
| SW2 | XKB Connection TS-1187A-B-A-B | C318884 | 1 | 619202 | basic | 308440 | normal | 10 / 25 | OK | 0.02 |
| SW3 | XKB Connection TS-1187A-B-A-B | C318884 | 1 | 619202 | basic | 308440 | normal | 10 / 25 | OK | 0.02 |
| SW4 | XKB Connection TS-1187A-B-A-B | C318884 | 1 | 619202 | basic | 308440 | normal | 10 / 25 | OK | 0.02 |
| SW5 | XKB Connection TS-1187A-B-A-B | C318884 | 1 | 619202 | basic | 308440 | normal | 10 / 25 | OK | 0.02 |
| U1 | Raspberry Pi RP2354B | C39843328 | 1 | 4417 | extended | 3967 | normal | 2 / 5 | OK | 1.52 |
| U2,U3 | Texas Instruments SN74LVC245APWR | C7848 | 2 | 46370 | extended | 45290 | normal | 4 / 10 | OK | 0.55 |
| U4 | Texas Instruments SN74LVC1G08DBVR | C7666 | 1 | 225468 | extended | 225460 | normal | 2 / 5 | OK | 0.05 |
| U5 | Texas Instruments SN74LVC1G14DBVR | C7835 | 1 | 14397 | extended | 11950 | normal | 2 / 5 | OK | 0.06 |
| U6,U7,U8 | Texas Instruments SN74LVC2G17DBVR | C10429 | 3 | 55749 | extended | 55810 | normal | 6 / 15 | OK | 0.54 |
| U9 | Texas Instruments SN74LVC2G07DCKR | C7849 | 1 | 28690 | extended | 28690 | normal | 2 / 5 | OK | 0.10 |
| U10 | Espressif ESP32-S3-WROOM-1-N16R8 | C2913202 | 1 | 15621 | extended | 6945 | normal | 2 / 5 | OK | 5.47 |
| U11 | Texas Instruments SN74AHCT1G32DBVR | C43450 | 1 | 5550 | extended | 0 | normal | 2 / 5 | OK | 0.11 |
| U12 | STMicroelectronics USBLC6-2SC6 | C7519 | 1 | 38409 | extended | 0 | no LCSC record (JLC lists it) | 2 / 5 | OK | ? |
| U13 | Silicon Labs CP2102N-A02-GQFN28R | C964632 | 1 | 73529 | extended | 73470 | normal | 2 / 5 | OK | 1.81 |
| U14 | Jiangsu Changjing (JSCJ) UMH3N | C62892 | 1 | 15213 | extended | 7650 | normal | 2 / 5 | OK | 0.05 |
| U15 | Texas Instruments TPS2116DRLR | C3235557 | 1 | 40802 | extended | 39839 | normal | 2 / 5 | OK | 0.38 |
| U16 | Texas Instruments TLV62569DBVR | C141836 | 1 | 521753 | extended | 518920 | normal | 2 / 5 | OK | 0.08 |
| U17 | Diodes Incorporated AP2112K-3.3TRG1 | C51118 | 1 | 7086 | extended | 7090 | normal | 2 / 5 | OK | 0.17 |
| Y1 | Abracon ABM8-272-T3 | C20625731 | 1 | 4295 | extended | 4295 | normal | 2 / 5 | OK | 0.40 |

Parts cost per board (LCSC prices, 5-board quantities): **USD 13.45**, before JLC assembly, extended-part and Global Sourcing fees.

## Lifecycle

LCSC's product-cycle flag for every line: not "normal" for:

- SWPA4030S2R2MT C36409 (L2): no LCSC record (JLC lists it)
- USBLC6-2SC6 C7519 (U12): no LCSC record (JLC lists it)

## Short at JLCPCB

Nothing: every assembled line is in JLCPCB stock for 5 boards.


For a short line, one of:

1. **Consign** the parts to JLCPCB (buy from DigiKey / Mouser by MPN, ship to JLC).
2. **JLC Global Sourcing**: JLC buys them for the order (lead time and a fee; quote on the order page).
3. **A drop-in substitute** in stock at JLC (same footprint and pinout): change design.py, re-run `tools/build_all.sh` and the JLC rotation measurement.
