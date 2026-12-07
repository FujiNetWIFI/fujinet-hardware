# FujiNet-ISA Rev0: sourcing (2026-12-06)

Stock read 2026-12-06T19:54:27-06:00 by `tools/audit/sourcing.py`: JLCPCB parts library via its own search API, LCSC via its product-detail API (raw answers in `analysis/sourcing/2026-12-06.json`). Quantities for 2 and 5 assembled boards; JLCPCB makes at least 5 PCBs and assembles 2 or more of them. Prices are LCSC unit prices at the 5-board quantity, in USD, before assembly fees.

| Designators | Part | LCSC | Per board | JLC stock | JLC type | LCSC stock | LCSC lifecycle | Need (2 / 5) | Status | USD per board |
|---|---|---|---|---|---|---|---|---|---|---|
| C1,C2,C3,C4,C5,C7,C8,C9,C10,C11,C13,C... | YAGEO CC0603KRX7R9BB104 | C14663 | 22 | 35367576 | basic | 1990900 | normal | 44 / 110 | OK | 0.11 |
| C6,C18,C30,C40 | Samsung Electro-Mechanics CL10A106KP8NNNC | C19702 | 4 | 9767253 | basic | 447420 | normal | 8 / 20 | OK | 0.04 |
| C12,C16,C22 | Samsung Electro-Mechanics CL05B104KO5NNNC | C1525 | 3 | 44006361 | basic | 12804400 | normal | 6 / 15 | OK | 0.01 |
| C19,C23 | Samsung Electro-Mechanics CL05A475MP5NRNC | C23733 | 2 | 4316194 | basic | 1469450 | normal | 6 / 15 | OK | 0.02 |
| C24 | Samsung Electro-Mechanics CL05A475MP5NRNC | C23733 | 1 | 4316194 | basic | 1469450 | normal | 6 / 15 | OK | 0.01 |
| C25,C26 | Samsung Electro-Mechanics CL10C150JB8NNNC | C1644 | 2 | 977876 | basic | 246000 | normal | 4 / 10 | OK | 0.02 |
| C27,C39,C42,C43 | Samsung Electro-Mechanics CL21A226MAQNNNE | C45783 | 4 | 4334633 | basic | 473140 | normal | 8 / 20 | OK | 0.37 |
| C29,C33,C37,C38,C44,C45 | Samsung Electro-Mechanics CL10A105KB8NNNC | C15849 | 6 | 14109731 | basic | 1699050 | normal | 12 / 30 | OK | 0.05 |
| C36 | Samsung Electro-Mechanics CL10A475KO8NNNC | C19666 | 1 | 3547051 | basic | 541710 | normal | 2 / 5 | OK | 0.01 |
| D1 | Hubei KENTO Elec KT-0603R | C2286 | 1 | 9428043 | basic | 6815200 | normal | 2 / 5 | OK | 0.01 |
| D2 | Nexperia BAT54C,215 | C37704 | 1 | 506385 | preferred | 461850 | normal | 2 / 5 | OK | 0.01 |
| D3 | OPSCO Optoelectronics SK6812SIDE-A-RVS | C2890037 | 1 | 50690 | extended | 50690 | normal | 2 / 5 | OK | 0.10 |
| F1,F2 | Brightking SMD1206B110TFT | C269119 | 2 | 97283 | extended | 95490 | normal | 4 / 10 | OK | 0.09 |
| J3 | SOFNG TF-015 | C113206 | 1 | 20303 | extended | 19410 | normal | 2 / 5 | OK | 0.13 |
| J4 | Korean Hroparts Elec TYPE-C-31-M-12 | C165948 | 1 | 356202 | extended | 332930 | normal | 2 / 5 | OK | 0.19 |
| L1 | Abracon AOTA-B201610S3R3-101-T | C42411119 | 1 | 1728 | extended | 0 | normal | 2 / 5 | OK | 0.30 |
| L2 | Sunlord SWPA4030S2R2MT | C36409 | 1 | 15059 | extended | 0 | no LCSC record (JLC lists it) | 2 / 5 | OK | ? |
| R1,R5,R7,R12,R13,R21 | UNI-ROYAL 0603WAF1002T5E | C25804 | 6 | 49641956 | basic | 9823100 | normal | 12 / 30 | OK | 0.01 |
| R2 | UNI-ROYAL 0603WAF6800T5E | C23228 | 1 | 1333481 | basic | 503900 | normal | 2 / 5 | OK | 0.00 |
| R3 | UNI-ROYAL 0402WGF330JTCE | C25105 | 1 | 4401702 | basic | 1319100 | normal | 2 / 5 | OK | 0.00 |
| R4 | UNI-ROYAL 0402WGF1001TCE | C11702 | 1 | 25187424 | basic | 12333200 | normal | 2 / 5 | OK | 0.00 |
| R6,R8,R9,R19 | UNI-ROYAL 0603WAF1001T5E | C21190 | 4 | 30972403 | basic | 5803100 | normal | 8 / 20 | OK | 0.01 |
| R10,R11 | UNI-ROYAL 0402WGF270JTCE | C25100 | 2 | 474525 | extended | 299100 | normal | 4 / 10 | OK | 0.00 |
| R14 | UNI-ROYAL 0603WAF3300T5E | C23138 | 1 | 2591348 | basic | 197300 | normal | 2 / 5 | OK | 0.00 |
| R15,R16 | UNI-ROYAL 0603WAF5101T5E | C23186 | 2 | 15114801 | basic | 9988900 | normal | 4 / 10 | OK | 0.00 |
| R17,R23 | UNI-ROYAL 0603WAF2202T5E | C31850 | 2 | 1683536 | basic | 573300 | normal | 4 / 10 | OK | 0.01 |
| R18 | UNI-ROYAL 0603WAF4702T5E | C25819 | 1 | 4882993 | basic | 2358800 | normal | 2 / 5 | OK | 0.00 |
| R20 | UNI-ROYAL 0603WAF3302T5E | C4216 | 1 | 2284659 | basic | 1393200 | normal | 2 / 5 | OK | 0.00 |
| R22 | UNI-ROYAL 0603WAF1003T5E | C25803 | 1 | 15351223 | basic | 6492500 | normal | 2 / 5 | OK | 0.00 |
| RN1 | UNI-ROYAL 4D03WGJ0104T5E | C1996 | 1 | 92404 | extended | 91600 | normal | 2 / 5 | OK | 0.01 |
| RN2,RN3 | UNI-ROYAL 4D03WGJ0103T5E | C29718 | 2 | 1639957 | basic | 992800 | normal | 4 / 10 | OK | 0.02 |
| SW1 | SHOU HAN 2.54-5P TPGT | C6331175 | 1 | 14879 | extended | 14879 | normal | 2 / 5 | OK | 0.59 |
| SW2 | XKB Connection TS-1187A-B-A-B | C318884 | 1 | 443255 | basic | 195040 | normal | 8 / 20 | OK | 0.02 |
| SW3 | XKB Connection TS-1187A-B-A-B | C318884 | 1 | 443255 | basic | 195040 | normal | 8 / 20 | OK | 0.02 |
| SW4 | XKB Connection TS-1187A-B-A-B | C318884 | 1 | 443255 | basic | 195040 | normal | 8 / 20 | OK | 0.02 |
| SW5 | XKB Connection TS-1187A-B-A-B | C318884 | 1 | 443255 | basic | 195040 | normal | 8 / 20 | OK | 0.02 |
| U1 | Raspberry Pi RP2354B | C39843328 | 1 | 7888 | extended | 7231 | normal | 2 / 5 | OK | 1.53 |
| U2,U3,U4,U5,U6 | Texas Instruments SN74CB3T3245PWR | C15298 | 5 | 3187 | extended | 2452 | normal | 10 / 25 | OK | 10.51 |
| U7 | Espressif ESP32-S3-WROOM-1U-N16R8 | C3013946 | 1 | 12865 | extended | 0 | normal | 2 / 5 | OK | 5.17 |
| U8 | Texas Instruments SN74AHCT1G125DBVR | C7484 | 1 | 27533 | extended | 27540 | normal | 2 / 5 | OK | 0.13 |
| U9 | STMicroelectronics USBLC6-2SC6 | C7519 | 1 | 23940 | extended | 18840 | normal | 2 / 5 | OK | 0.18 |
| U10 | Silicon Labs CP2102N-A02-GQFN28R | C964632 | 1 | 23507 | extended | 23506 | normal | 2 / 5 | OK | 1.82 |
| U11 | Jiangsu Changjing (JSCJ) UMH3N | C62892 | 1 | 34518 | extended | 26200 | normal | 2 / 5 | OK | 0.05 |
| U12 | Texas Instruments TPS2116DRLR | C3235557 | 1 | 47094 | extended | 46300 | normal | 2 / 5 | OK | 0.38 |
| U13 | Texas Instruments TLV62569DBVR | C141836 | 1 | 299209 | extended | 297100 | normal | 2 / 5 | OK | 0.07 |
| U14 | Diodes Incorporated AP2112K-3.3TRG1 | C51118 | 1 | 24679 | extended | 24690 | normal | 2 / 5 | OK | 0.17 |
| Y1 | Abracon ABM8-272-T3 | C20625731 | 1 | 3371 | extended | 3380 | normal | 2 / 5 | OK | 0.40 |

Parts cost per board (LCSC prices, 5-board quantities): **USD 22.61**, before JLC assembly, extended-part and Global Sourcing fees.

## Lifecycle

LCSC's product-cycle flag for every line: not "normal" for:

- SWPA4030S2R2MT C36409 (L2): no LCSC record (JLC lists it)

## Short at JLCPCB

Nothing: every assembled line is in JLCPCB stock for 5 boards.


For a short line, one of:

1. **Consign** the parts to JLCPCB (buy from DigiKey / Mouser by MPN, ship to JLC).
2. **JLC Global Sourcing**: JLC buys them for the order (lead time and a fee; quote on the order page).
3. **A drop-in substitute** in stock at JLC (same footprint and pinout): change design.py, re-run `tools/build_all.sh` and the JLC rotation measurement.
