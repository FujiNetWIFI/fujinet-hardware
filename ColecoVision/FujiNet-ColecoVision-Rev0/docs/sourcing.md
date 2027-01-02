# FujiNet-ColecoVision Rev0: sourcing (2027-01-01)

Stock read 2027-01-01T20:01:04-06:00 by `tools/audit/sourcing.py`: JLCPCB parts library via its own search API, LCSC via its product-detail API (raw answers in `analysis/sourcing/2027-01-01.json`). Quantities for 2 and 5 assembled boards; JLCPCB makes at least 5 PCBs and assembles 2 or more of them. Prices are LCSC unit prices at the 5-board quantity, in USD, before assembly fees.

| Designators | Part | LCSC | Per board | JLC stock | JLC type | LCSC stock | LCSC lifecycle | Need (2 / 5) | Status | USD per board |
|---|---|---|---|---|---|---|---|---|---|---|
| C1,C2,C3,C4,C8,C9,C10,C11,C20,C24,C27... | YAGEO CC0603KRX7R9BB104 | C14663 | 16 | 35034612 | basic | 999800 | normal | 32 / 80 | OK | 0.06 |
| C5,C6,C7,C12,C17,C18 | Samsung Electro-Mechanics CL05B104KO5NNNC | C1525 | 6 | 38279725 | basic | 22168300 | normal | 12 / 30 | OK | 0.01 |
| C13,C26,C33 | Samsung Electro-Mechanics CL10A106KP8NNNC | C19702 | 3 | 8292225 | basic | 3526560 | normal | 6 / 15 | OK | 0.04 |
| C14,C16 | Samsung Electro-Mechanics CL05A475MP5NRNC | C23733 | 2 | 3090170 | basic | 1585050 | normal | 8 / 20 | OK | 0.01 |
| C15,C19 | Samsung Electro-Mechanics CL05A475MP5NRNC | C23733 | 2 | 3090170 | basic | 1585050 | normal | 8 / 20 | OK | 0.01 |
| C21,C22 | Samsung Electro-Mechanics CL10C150JB8NNNC | C1644 | 2 | 1135617 | basic | 413650 | normal | 4 / 10 | OK | 0.02 |
| C23,C35,C36,C39,C40 | Samsung Electro-Mechanics CL21A226MAQNNNE | C45783 | 5 | 3924458 | basic | 1799880 | normal | 10 / 25 | OK | 0.27 |
| C25,C28,C32,C41,C42 | Samsung Electro-Mechanics CL10A105KB8NNNC | C15849 | 5 | 11931995 | basic | 5672050 | normal | 10 / 25 | OK | 0.04 |
| C31 | Samsung Electro-Mechanics CL10A475KO8NNNC | C19666 | 1 | 3741027 | basic | 2194880 | normal | 2 / 5 | OK | 0.01 |
| D1 | Hubei KENTO Elec KT-0603R | C2286 | 1 | 8423018 | basic | 5809500 | normal | 2 / 5 | OK | 0.01 |
| D2 | Nexperia BAT54C,215 | C37704 | 1 | 588360 | preferred | 530200 | normal | 2 / 5 | OK | 0.01 |
| D3 | Worldsemi WS2812B-2020-V6 | C52917434 | 1 | 834338 | extended | 834345 | normal | 2 / 5 | OK | 0.09 |
| J2 | SOFNG TF-015 | C113206 | 1 | 16338 | extended | 16335 | normal | 2 / 5 | OK | 0.13 |
| J3 | Korean Hroparts Elec TYPE-C-31-M-12 | C165948 | 1 | 138139 | extended | 113675 | normal | 2 / 5 | OK | 0.19 |
| L1 | Abracon AOTA-B201610S3R3-101-T | C42411119 | 1 | 3766 | extended | 800 | normal | 2 / 5 | OK | 0.36 |
| L2 | Sunlord SWPA4030S6R8MT | C62684 | 1 | 33393 | extended | 0 | no LCSC record (JLC lists it) | 2 / 5 | OK | ? |
| R1,R3,R7,R9,R14,R15,R23 | UNI-ROYAL 0603WAF1002T5E | C25804 | 7 | 46639263 | basic | 5295500 | normal | 14 / 35 | OK | 0.01 |
| R2 | UNI-ROYAL 0603WAF6800T5E | C23228 | 1 | 1049425 | basic | 158300 | normal | 2 / 5 | OK | 0.00 |
| R4 | UNI-ROYAL 0603WAF1502T5E | C22809 | 1 | 2516534 | basic | 853400 | normal | 2 / 5 | OK | 0.00 |
| R5 | UNI-ROYAL 0402WGF330JTCE | C25105 | 1 | 6910069 | basic | 3701100 | normal | 2 / 5 | OK | 0.00 |
| R6,R8,R10,R11,R21 | UNI-ROYAL 0603WAF1001T5E | C21190 | 5 | 28891624 | basic | 3814700 | normal | 10 / 25 | OK | 0.01 |
| R12,R13 | UNI-ROYAL 0402WGF270JTCE | C25100 | 2 | 217652 | extended | 115700 | normal | 4 / 10 | OK | 0.00 |
| R16 | UNI-ROYAL 0603WAF3300T5E | C23138 | 1 | 4326396 | basic | 1863500 | normal | 2 / 5 | OK | 0.00 |
| R17,R18 | UNI-ROYAL 0603WAF5101T5E | C23186 | 2 | 11081893 | basic | 5698800 | normal | 4 / 10 | OK | 0.00 |
| R19 | UNI-ROYAL 0603WAF2202T5E | C31850 | 1 | 2540806 | basic | 1198500 | normal | 2 / 5 | OK | 0.00 |
| R20 | UNI-ROYAL 0603WAF4702T5E | C25819 | 1 | 4284714 | basic | 1603800 | normal | 2 / 5 | OK | 0.00 |
| R22 | UNI-ROYAL 0603WAF3302T5E | C4216 | 1 | 1622018 | basic | 635400 | normal | 2 / 5 | OK | 0.00 |
| RN1,RN2,RN3,RN4 | UNI-ROYAL 4D03WGJ0331T5E | C12018 | 4 | 19318 | extended | 19300 | normal | 8 / 20 | OK | 0.09 |
| RN5,RN6 | UNI-ROYAL 4D03WGJ0103T5E | C29718 | 2 | 1547330 | basic | 901900 | normal | 4 / 10 | OK | 0.01 |
| SW1 | XKB Connection TS-1187A-B-A-B | C318884 | 1 | 1097268 | basic | 765000 | normal | 6 / 15 | OK | 0.02 |
| SW2 | XKB Connection TS-1187A-B-A-B | C318884 | 1 | 1097268 | basic | 765000 | normal | 6 / 15 | OK | 0.02 |
| SW3 | XKB Connection TS-1187A-B-A-B | C318884 | 1 | 1097268 | basic | 765000 | normal | 6 / 15 | OK | 0.02 |
| U1 | Raspberry Pi RP2350A | C42411118 | 1 | 6389 | extended | 6394 | normal | 2 / 5 | OK | 1.33 |
| U2 | Texas Instruments SN74LVC1G11DBVR | C22046 | 1 | 29906 | extended | 29735 | normal | 2 / 5 | OK | 0.12 |
| U3 | Texas Instruments SN74LVC1G08DBVR | C7666 | 1 | 164607 | extended | 163620 | normal | 2 / 5 | OK | 0.05 |
| U4 | Texas Instruments SN74LVC245APWR | C7848 | 1 | 36573 | extended | 35515 | normal | 2 / 5 | OK | 0.27 |
| U5 | Winbond W25Q16JVUXIQ | C2843335 | 1 | 14037 | extended | 14037 | normal | 2 / 5 | OK | 1.48 |
| U6 | Espressif ESP32-S3-WROOM-1-N16R8 | C2913202 | 1 | 26531 | extended | 2 | normal | 2 / 5 | OK | 5.50 |
| U7 | STMicroelectronics USBLC6-2SC6 | C7519 | 1 | 35421 | extended | 33930 | normal | 2 / 5 | OK | 0.17 |
| U8 | Silicon Labs CP2102N-A02-GQFN28R | C964632 | 1 | 65985 | extended | 64174 | normal | 2 / 5 | OK | 1.80 |
| U9 | Jiangsu Changjing (JSCJ) UMH3N | C62892 | 1 | 16921 | extended | 9210 | normal | 2 / 5 | OK | 0.05 |
| U10 | Texas Instruments TPS2116DRLR | C3235557 | 1 | 17135 | extended | 16111 | normal | 2 / 5 | OK | 0.38 |
| U11 | Diodes Incorporated AP63203WU-7 | C780769 | 1 | 210 | extended | 0 | normal | 2 / 5 | OK | 1.45 |
| U12 | Diodes Incorporated AP2112K-3.3TRG1 | C51118 | 1 | 15593 | extended | 15600 | normal | 2 / 5 | OK | 0.16 |
| Y1 | Abracon ABM8-272-T3 | C20625731 | 1 | 9427 | extended | 7932 | normal | 2 / 5 | OK | 0.48 |

Parts cost per board (LCSC prices, 5-board quantities): **USD 14.72**, before JLC assembly, extended-part and Global Sourcing fees.

## Lifecycle

LCSC's product-cycle flag for every line: not "normal" for:

- SWPA4030S6R8MT C62684 (L2): no LCSC record (JLC lists it)

## Short at JLCPCB

Nothing: every assembled line is in JLCPCB stock for 5 boards.


For a short line, one of:

1. **Consign** the parts to JLCPCB (buy from DigiKey / Mouser by MPN, ship to JLC).
2. **JLC Global Sourcing**: JLC buys them for the order (lead time and a fee; quote on the order page).
3. **A drop-in substitute** in stock at JLC (same footprint and pinout): change design.py, re-run `tools/build_all.sh` and the JLC rotation measurement.
