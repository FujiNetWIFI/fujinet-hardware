# FujiNet-PCjr Rev0: sourcing (2026-12-08)

Stock read 2026-12-08T07:13:18-06:00 by `tools/audit/sourcing.py`: JLCPCB parts library via its own search API, LCSC via its product-detail API (raw answers in `analysis/sourcing/2026-12-08.json`). Quantities for 2 and 5 assembled boards; JLCPCB makes at least 5 PCBs and assembles 2 or more of them. Prices are LCSC unit prices at the 5-board quantity, in USD, before assembly fees.

| Designators | Part | LCSC | Per board | JLC stock | JLC type | LCSC stock | LCSC lifecycle | Need (2 / 5) | Status | USD per board |
|---|---|---|---|---|---|---|---|---|---|---|
| C1,C2,C3,C4,C5,C7,C8,C9,C10,C11,C13,C... | YAGEO CC0603KRX7R9BB104 | C14663 | 22 | 33049614 | basic | 779700 | normal | 44 / 110 | OK | 0.11 |
| C6,C18,C30,C40 | Samsung Electro-Mechanics CL10A106KP8NNNC | C19702 | 4 | 10127938 | basic | 1095920 | normal | 8 / 20 | OK | 0.05 |
| C12,C16,C22 | Samsung Electro-Mechanics CL05B104KO5NNNC | C1525 | 3 | 41017249 | basic | 10405700 | normal | 6 / 15 | OK | 0.01 |
| C19,C23 | Samsung Electro-Mechanics CL05A475MP5NRNC | C23733 | 2 | 3901377 | basic | 1081200 | normal | 6 / 15 | OK | 0.01 |
| C24 | Samsung Electro-Mechanics CL05A475MP5NRNC | C23733 | 1 | 3901377 | basic | 1081200 | normal | 6 / 15 | OK | 0.01 |
| C25,C26 | Samsung Electro-Mechanics CL10C150JB8NNNC | C1644 | 2 | 926069 | basic | 218550 | normal | 4 / 10 | OK | 0.02 |
| C27,C39,C42,C43 | Samsung Electro-Mechanics CL21A226MAQNNNE | C45783 | 4 | 4144002 | basic | 293360 | normal | 8 / 20 | OK | 0.37 |
| C29,C33,C37,C38,C44,C45 | Samsung Electro-Mechanics CL10A105KB8NNNC | C15849 | 6 | 16503479 | basic | 4207450 | normal | 12 / 30 | OK | 0.05 |
| C36 | Samsung Electro-Mechanics CL10A475KO8NNNC | C19666 | 1 | 3188836 | basic | 157870 | normal | 2 / 5 | OK | 0.01 |
| D1 | Hubei KENTO Elec KT-0603R | C2286 | 1 | 10101782 | basic | 7542200 | normal | 2 / 5 | OK | 0.01 |
| D2 | Nexperia BAT54C,215 | C37704 | 1 | 443578 | preferred | 400200 | normal | 2 / 5 | OK | 0.01 |
| D3 | OPSCO Optoelectronics SK6812SIDE-A-RVS | C2890037 | 1 | 50483 | extended | 49800 | normal | 2 / 5 | OK | 0.10 |
| F1 | Brightking SMD1206B110TFT | C269119 | 1 | 97110 | extended | 95490 | normal | 2 / 5 | OK | 0.04 |
| F2 | Brightking SMD1206B050TF | C269115 | 1 | 6377 | extended | 6360 | normal | 2 / 5 | OK | 0.03 |
| J2 | SOFNG TF-015 | C113206 | 1 | 19212 | extended | 18405 | normal | 2 / 5 | OK | 0.13 |
| J3 | Korean Hroparts Elec TYPE-C-31-M-12 | C165948 | 1 | 236410 | extended | 220905 | normal | 2 / 5 | OK | 0.19 |
| L1 | Abracon AOTA-B201610S3R3-101-T | C42411119 | 1 | 1041 | extended | 10 | normal | 2 / 5 | OK | 0.30 |
| L2 | Sunlord SWPA4030S2R2MT | C36409 | 1 | 14914 | extended | 0 | no LCSC record (JLC lists it) | 2 / 5 | OK | ? |
| R1,R6,R8,R13,R14,R22 | UNI-ROYAL 0603WAF1002T5E | C25804 | 6 | 46167098 | basic | 6884300 | normal | 12 / 30 | OK | 0.01 |
| R2 | UNI-ROYAL 0603WAF6800T5E | C23228 | 1 | 1294163 | basic | 477800 | normal | 2 / 5 | OK | 0.00 |
| R3,R7,R9,R10,R20 | UNI-ROYAL 0603WAF1001T5E | C21190 | 5 | 38215596 | basic | 13322000 | normal | 10 / 25 | OK | 0.01 |
| R4 | UNI-ROYAL 0402WGF330JTCE | C25105 | 1 | 4284441 | basic | 1198800 | normal | 2 / 5 | OK | 0.00 |
| R5 | UNI-ROYAL 0402WGF1001TCE | C11702 | 1 | 24685571 | basic | 11945100 | normal | 2 / 5 | OK | 0.00 |
| R11,R12 | UNI-ROYAL 0402WGF270JTCE | C25100 | 2 | 471165 | extended | 295300 | normal | 4 / 10 | OK | 0.00 |
| R15 | UNI-ROYAL 0603WAF3300T5E | C23138 | 1 | 2456153 | basic | 85400 | normal | 2 / 5 | OK | 0.00 |
| R16,R17 | UNI-ROYAL 0603WAF5101T5E | C23186 | 2 | 14599521 | basic | 9507600 | normal | 4 / 10 | OK | 0.00 |
| R18,R24 | UNI-ROYAL 0603WAF2202T5E | C31850 | 2 | 1862863 | basic | 588500 | normal | 4 / 10 | OK | 0.01 |
| R19 | UNI-ROYAL 0603WAF4702T5E | C25819 | 1 | 4214331 | basic | 1726300 | normal | 2 / 5 | OK | 0.00 |
| R21 | UNI-ROYAL 0603WAF3302T5E | C4216 | 1 | 2232579 | basic | 1320500 | normal | 2 / 5 | OK | 0.00 |
| R23 | UNI-ROYAL 0603WAF1003T5E | C25803 | 1 | 19114789 | basic | 10351900 | normal | 2 / 5 | OK | 0.00 |
| RN1 | UNI-ROYAL 4D03WGJ0104T5E | C1996 | 1 | 92181 | extended | 91200 | normal | 2 / 5 | OK | 0.01 |
| RN2,RN3 | UNI-ROYAL 4D03WGJ0103T5E | C29718 | 2 | 1607292 | basic | 979000 | normal | 4 / 10 | OK | 0.01 |
| SW1 | SHOU HAN 2.54-5P TPGT | C6331175 | 1 | 14800 | extended | 14800 | normal | 2 / 5 | OK | 0.59 |
| SW2 | XKB Connection TS-1187A-B-A-B | C318884 | 1 | 412621 | basic | 121780 | normal | 8 / 20 | OK | 0.02 |
| SW3 | XKB Connection TS-1187A-B-A-B | C318884 | 1 | 412621 | basic | 121780 | normal | 8 / 20 | OK | 0.02 |
| SW4 | XKB Connection TS-1187A-B-A-B | C318884 | 1 | 412621 | basic | 121780 | normal | 8 / 20 | OK | 0.02 |
| SW5 | XKB Connection TS-1187A-B-A-B | C318884 | 1 | 412621 | basic | 121780 | normal | 8 / 20 | OK | 0.02 |
| U1 | Raspberry Pi RP2354B | C39843328 | 1 | 7788 | extended | 7223 | normal | 2 / 5 | OK | 1.53 |
| U2,U3,U4,U5,U6 | Texas Instruments SN74CB3T3245PWR | C15298 | 5 | 3167 | extended | 2260 | normal | 10 / 25 | OK | 10.51 |
| U7 | Espressif ESP32-S3-WROOM-1-N16R8 | C2913202 | 1 | 38995 | extended | 32849 | normal | 2 / 5 | OK | 5.50 |
| U8 | Texas Instruments SN74AHCT1G125DBVR | C7484 | 1 | 26367 | extended | 26365 | normal | 2 / 5 | OK | 0.13 |
| U9 | STMicroelectronics USBLC6-2SC6 | C7519 | 1 | 12965 | extended | 10910 | normal | 2 / 5 | OK | 0.18 |
| U10 | Silicon Labs CP2102N-A02-GQFN28R | C964632 | 1 | 22318 | extended | 21211 | normal | 2 / 5 | OK | 1.82 |
| U11 | Jiangsu Changjing (JSCJ) UMH3N | C62892 | 1 | 34233 | extended | 26030 | normal | 2 / 5 | OK | 0.05 |
| U12 | Texas Instruments TPS2116DRLR | C3235557 | 1 | 40597 | extended | 40606 | normal | 2 / 5 | OK | 0.38 |
| U13 | Texas Instruments TLV62569DBVR | C141836 | 1 | 306652 | extended | 301420 | normal | 2 / 5 | OK | 0.07 |
| U14 | Diodes Incorporated AP2112K-3.3TRG1 | C51118 | 1 | 18996 | extended | 14810 | normal | 2 / 5 | OK | 0.17 |
| Y1 | Abracon ABM8-272-T3 | C20625731 | 1 | 2640 | extended | 2765 | normal | 2 / 5 | OK | 0.40 |

Parts cost per board (LCSC prices, 5-board quantities): **USD 22.91**, before JLC assembly, extended-part and Global Sourcing fees.

## Lifecycle

LCSC's product-cycle flag for every line: not "normal" for:

- SWPA4030S2R2MT C36409 (L2): no LCSC record (JLC lists it)

## Short at JLCPCB

Nothing: every assembled line is in JLCPCB stock for 5 boards.


For a short line, one of:

1. **Consign** the parts to JLCPCB (buy from DigiKey / Mouser by MPN, ship to JLC).
2. **JLC Global Sourcing**: JLC buys them for the order (lead time and a fee; quote on the order page).
3. **A drop-in substitute** in stock at JLC (same footprint and pinout): change design.py, re-run `tools/build_all.sh` and the JLC rotation measurement.
