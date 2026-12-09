# FujiNet-PCjr Rev0: sourcing (2026-12-08)

Stock read 2026-12-08T16:12:03-06:00 by `tools/audit/sourcing.py`: JLCPCB parts library via its own search API, LCSC via its product-detail API (raw answers in `analysis/sourcing/2026-12-08.json`). Quantities for 2 and 5 assembled boards; JLCPCB makes at least 5 PCBs and assembles 2 or more of them. Prices are LCSC unit prices at the 5-board quantity, in USD, before assembly fees.

| Designators | Part | LCSC | Per board | JLC stock | JLC type | LCSC stock | LCSC lifecycle | Need (2 / 5) | Status | USD per board |
|---|---|---|---|---|---|---|---|---|---|---|
| C1,C2,C3,C4,C5,C7,C8,C9,C10,C11,C13,C... | YAGEO CC0603KRX7R9BB104 | C14663 | 24 | 33061604 | basic | 4000 | normal | 48 / 120 | OK | 0.12 |
| C6,C18,C30,C40 | Samsung Electro-Mechanics CL10A106KP8NNNC | C19702 | 4 | 10101488 | basic | 856140 | normal | 8 / 20 | OK | 0.05 |
| C12,C16,C22 | Samsung Electro-Mechanics CL05B104KO5NNNC | C1525 | 3 | 40945670 | basic | 9580000 | normal | 6 / 15 | OK | 0.01 |
| C19,C23 | Samsung Electro-Mechanics CL05A475MP5NRNC | C23733 | 2 | 3886043 | basic | 1058200 | normal | 6 / 15 | OK | 0.01 |
| C24 | Samsung Electro-Mechanics CL05A475MP5NRNC | C23733 | 1 | 3886043 | basic | 1058200 | normal | 6 / 15 | OK | 0.01 |
| C25,C26 | Samsung Electro-Mechanics CL10C150JB8NNNC | C1644 | 2 | 924998 | basic | 216700 | normal | 4 / 10 | OK | 0.02 |
| C27,C39,C42,C43 | Samsung Electro-Mechanics CL21A226MAQNNNE | C45783 | 4 | 4096218 | basic | 244340 | normal | 8 / 20 | OK | 0.37 |
| C29,C33,C37,C38,C44,C45 | Samsung Electro-Mechanics CL10A105KB8NNNC | C15849 | 6 | 16392286 | basic | 4177300 | normal | 12 / 30 | OK | 0.05 |
| C36,C48 | Samsung Electro-Mechanics CL10A475KO8NNNC | C19666 | 2 | 3182772 | basic | 213620 | normal | 4 / 10 | OK | 0.03 |
| D1 | Hubei KENTO Elec KT-0603R | C2286 | 1 | 10081960 | basic | 7485900 | normal | 2 / 5 | OK | 0.01 |
| D2 | Nexperia BAT54C,215 | C37704 | 1 | 443221 | preferred | 399450 | normal | 2 / 5 | OK | 0.01 |
| D3 | OPSCO Optoelectronics SK6812SIDE-A-RVS | C2890037 | 1 | 50439 | extended | 49645 | normal | 2 / 5 | OK | 0.10 |
| F1 | Brightking SMD1206B110TFT | C269119 | 1 | 97110 | extended | 95300 | normal | 2 / 5 | OK | 0.04 |
| F2 | Brightking SMD1206B050TF | C269115 | 1 | 6377 | extended | 6360 | normal | 2 / 5 | OK | 0.03 |
| J2 | SOFNG TF-015 | C113206 | 1 | 19166 | extended | 18320 | normal | 2 / 5 | OK | 0.13 |
| J3 | Korean Hroparts Elec TYPE-C-31-M-12 | C165948 | 1 | 220813 | extended | 212485 | normal | 2 / 5 | OK | 0.19 |
| L1 | Abracon AOTA-B201610S3R3-101-T | C42411119 | 1 | 957 | extended | 0 | normal | 2 / 5 | OK | 0.30 |
| L2 | Sunlord SWPA4030S2R2MT | C36409 | 1 | 14902 | extended | 0 | no LCSC record (JLC lists it) | 2 / 5 | OK | ? |
| R1,R6,R8,R13,R14,R22,R25 | UNI-ROYAL 0603WAF1002T5E | C25804 | 7 | 45977989 | basic | 6362600 | normal | 14 / 35 | OK | 0.01 |
| R2 | UNI-ROYAL 0603WAF6800T5E | C23228 | 1 | 1294297 | basic | 458600 | normal | 2 / 5 | OK | 0.00 |
| R3,R7,R9,R10,R20 | UNI-ROYAL 0603WAF1001T5E | C21190 | 5 | 38217944 | basic | 13329000 | normal | 10 / 25 | OK | 0.01 |
| R4 | UNI-ROYAL 0402WGF330JTCE | C25105 | 1 | 4257798 | basic | 1158800 | normal | 2 / 5 | OK | 0.00 |
| R5 | UNI-ROYAL 0402WGF1001TCE | C11702 | 1 | 25123426 | basic | 12281000 | normal | 2 / 5 | OK | 0.00 |
| R11,R12 | UNI-ROYAL 0402WGF270JTCE | C25100 | 2 | 470722 | extended | 294400 | normal | 4 / 10 | OK | 0.00 |
| R15 | UNI-ROYAL 0603WAF3300T5E | C23138 | 1 | 2441072 | basic | 52500 | normal | 2 / 5 | OK | 0.00 |
| R16,R17 | UNI-ROYAL 0603WAF5101T5E | C23186 | 2 | 14589675 | basic | 9412700 | normal | 4 / 10 | OK | 0.00 |
| R18,R24 | UNI-ROYAL 0603WAF2202T5E | C31850 | 2 | 1820463 | basic | 535100 | normal | 4 / 10 | OK | 0.01 |
| R19 | UNI-ROYAL 0603WAF4702T5E | C25819 | 1 | 4207437 | basic | 1679400 | normal | 2 / 5 | OK | 0.00 |
| R21 | UNI-ROYAL 0603WAF3302T5E | C4216 | 1 | 2226545 | basic | 1311000 | normal | 2 / 5 | OK | 0.00 |
| R23 | UNI-ROYAL 0603WAF1003T5E | C25803 | 1 | 19084790 | basic | 10298800 | normal | 2 / 5 | OK | 0.00 |
| RN1 | UNI-ROYAL 4D03WGJ0104T5E | C1996 | 1 | 92021 | extended | 91000 | normal | 2 / 5 | OK | 0.01 |
| RN2,RN3 | UNI-ROYAL 4D03WGJ0103T5E | C29718 | 2 | 1614157 | basic | 978700 | normal | 4 / 10 | OK | 0.01 |
| SW1 | SHOU HAN 2.54-6P TPGT | C6331172 | 1 | 11944 | extended | 11944 | normal | 2 / 5 | OK | 0.64 |
| SW2 | XKB Connection TS-1187A-B-A-B | C318884 | 1 | 396130 | basic | 115500 | normal | 8 / 20 | OK | 0.02 |
| SW3 | XKB Connection TS-1187A-B-A-B | C318884 | 1 | 396130 | basic | 115500 | normal | 8 / 20 | OK | 0.02 |
| SW4 | XKB Connection TS-1187A-B-A-B | C318884 | 1 | 396130 | basic | 115500 | normal | 8 / 20 | OK | 0.02 |
| SW5 | XKB Connection TS-1187A-B-A-B | C318884 | 1 | 396130 | basic | 115500 | normal | 8 / 20 | OK | 0.02 |
| U1 | Raspberry Pi RP2354B | C39843328 | 1 | 7778 | extended | 7118 | normal | 2 / 5 | OK | 1.53 |
| U2,U3,U4,U5,U6 | Texas Instruments SN74CB3T3245PWR | C15298 | 5 | 3167 | extended | 2145 | normal | 10 / 25 | OK | 10.51 |
| U7 | Espressif ESP32-S3-WROOM-1-N16R8 | C2913202 | 1 | 38573 | extended | 32476 | normal | 2 / 5 | OK | 5.50 |
| U8 | Texas Instruments SN74AHCT1G125DBVR | C7484 | 1 | 26194 | extended | 25740 | normal | 2 / 5 | OK | 0.13 |
| U9 | STMicroelectronics USBLC6-2SC6 | C7519 | 1 | 11648 | extended | 9450 | normal | 2 / 5 | OK | 0.17 |
| U10 | Silicon Labs CP2102N-A02-GQFN28R | C964632 | 1 | 22316 | extended | 21189 | normal | 2 / 5 | OK | 1.82 |
| U11 | Jiangsu Changjing (JSCJ) UMH3N | C62892 | 1 | 34108 | extended | 25460 | normal | 2 / 5 | OK | 0.05 |
| U12 | Texas Instruments TPS2116DRLR | C3235557 | 1 | 40536 | extended | 40540 | normal | 2 / 5 | OK | 0.38 |
| U13 | Texas Instruments TLV62569DBVR | C141836 | 1 | 307609 | extended | 307660 | normal | 2 / 5 | OK | 0.07 |
| U14 | Diodes Incorporated AP2112K-3.3TRG1 | C51118 | 1 | 18536 | extended | 16290 | normal | 2 / 5 | OK | 0.17 |
| U15 | Infineon (Cypress) CY62148ELL-45ZSXI | C2947424 | 1 | 15 | extended | 15 | normal | 2 / 5 | OK | 6.90 |
| U16 | Nexperia 74HCT151D,653 | C547364 | 1 | 1687 | extended | 1685 | normal | 2 / 5 | OK | 0.28 |
| Y1 | Abracon ABM8-272-T3 | C20625731 | 1 | 2454 | extended | 2585 | normal | 2 / 5 | OK | 0.40 |

Parts cost per board (LCSC prices, 5-board quantities): **USD 30.17**, before JLC assembly, extended-part and Global Sourcing fees.

## Lifecycle

LCSC's product-cycle flag for every line: not "normal" for:

- SWPA4030S2R2MT C36409 (L2): no LCSC record (JLC lists it)

## Short at JLCPCB

Nothing: every assembled line is in JLCPCB stock for 5 boards.


For a short line, one of:

1. **Consign** the parts to JLCPCB (buy from DigiKey / Mouser by MPN, ship to JLC).
2. **JLC Global Sourcing**: JLC buys them for the order (lead time and a fee; quote on the order page).
3. **A drop-in substitute** in stock at JLC (same footprint and pinout): change design.py, re-run `tools/build_all.sh` and the JLC rotation measurement.
