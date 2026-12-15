# FujiNet-ZX Rev0: design review

Review of the generated design (`tools/design.py`, `tools/sch_layout.py`, `tools/placement.py`, `tools/gen_pcb.py`)
and the routed board, 2026-12-14 to 2026-12-15. The project's own audits come first, then the kicad-happy analyzers
(2.2.1) and their triage.

## Verdict

**Ready to order from JLCPCB**, with one stock action: U23 (AP2112K-3.3TRG1, C51118) has none at JLCPCB (LCSC 3,700
on 2026-12-15). Buy it into the JLC parts inventory from LCSC, consign it, or let JLC Global Sourcing buy it
(`exports/jlcpcb/ORDER-JLCPCB.md`, Before ordering, step 3).

Every gate passes on the routed board, and `bash tools/build_all.sh` runs all of them end to end. No kicad-happy
finding survives triage as a defect.

Before the shell is ordered, the fit gauge must be test-fitted on a 48K / 48K+ (`case/case-spec.md`). The board
does not wait for it.

## Blockers found and fixed during this review

| # | Finding | Evidence | Fix |
|---|---|---|---|
| 1 | Connector genders swapped: the Spectrum's port is its own board edge (male fingers on a straight 213 mm edge), so the card needs a **socket**, and the through-port **fingers** | Issue 4B recreation (iansbremner/ZX-Spectrum-Issue-4B-KiCAD), its edge footprint | J1 = WingTAT ER60BGFBK socket on the underside, ends sawn, keyed; J2 = gold fingers on a north tab |
| 2 | Upper 28 is not /RESET on a +2A/+3: the +3 manual (ch. 10) prints RESET without a bar, likely the FDC's active-high reset; the draft joined it to lower 20 (/RESET), which would hold a +2A/+3 in reset | `datasheets/zx-plus3-manual-ch10-expansion.txt`, MAME `exp.h` | ZX_RESET_U28 is its own net, passed J1 -> J2 only |
| 3 | SN74LVC3G17DCTR (C18213) unorderable: 45 in stock, -265 pre-sale | JLC parts API | 5 x SN74LVC2G17DBVR (C10429), the spare channel tied off |
| 4 | Data '245 low level through the 48K's 470R CPU / ULA resistors: 0.94 V with 75R series, above the Z80's VIL 0.8 V | `tools/audit/margins.py` | 33R series: 0.62 V |
| 5 | WS2812B-2020-V6 VIH = 0.55 VDD (2.89 V at 5.25 V) > the S3's VOH 2.61 V | `tools/audit/margins.py`, Worldsemi datasheet | 74AHCT1G32 level shifter (the A15 gate's part) |
| 6 | Through-port A15 gate on +3V3_RP would leave a device behind with A15 stuck while the card is off | `tools/audit/bus_logic.py` power-off cases | 74AHCT1G32 on the Spectrum's own +5V |
| 7 | Even-pitch In2 lanes (1.27 mm) left a via only +-0.09 mm to land between them: Freerouting could barely change layers in the band | first routing pass: 165 unrouted | lanes paired 0.6 mm apart per position, vias in 1.74 mm gaps at the boundaries |
| 8 | J1's key at the socket's mouth would stop the Spectrum's edge 2 mm short: the edge's notch is only 6.99 mm deep | Issue 4B edge footprint | the key fills 2.5-9.0 mm of the slot, the mouth stays clear |
| 9 | R_XOUT a 0603 standing across the RP2354B's east pin lanes (the draft's change from FujiNet-ISA Rev0's 0402): RD, WR, DRIVE and RP_CLK stayed open on every route, even routed alone on an empty board | `tools/fr_subset.py` on 15 control nets; F.Cu render of the RP's east side | FujiNet-ISA Rev0's crystal corner restored: R_XOUT 0402 lying in XOUT's lane, C_XIN south, C_XOUT east |
| 10 | Two GND planes (In1, In4) with +3V3 on In3 left only F and B to cross the through-bus lanes: 27-30 connections open after Freerouting and the grid finisher | KiCad unconnected after `tools/route.py`, four placements | In3 a signal layer across the lanes, In4 the +3V3 plane with the +3V3_RP island, In1 the GND plane (with stitched F / B pours) |
| 11 | Strobe gates paired by function put CLK's and M1's lanes far from their gates | first full route | the 2G17s re-paired by edge position: ST3 = CLK + INT, ST4 = M1 + RESET (all schematic gates re-run) |
| 12 | The data '245's B row was the mirror of its 33R arrays: turned 270, its pins 11-18 run B8-B1 west to east, so with the channels in edge order (A1/B1 = D7) all eight data lines crossed each other in the 2.8 mm between the '245 and the arrays, where vias land only between the lanes; three or four stayed open on every route | pin map of U_DB, RN5, RN6; `tools/finish_route.py` rip-ups on ZX_DS* | channels reversed (B8 = D7 west): every line drops straight down; the data pull-downs moved to the edge side of the 33R (ZX_D, on the lanes by taps, north-east of the RP), where a branch off each line no longer has to cross the others |
| 13 | The RP2354B sat 1.7 mm from the lane band: its east pins (D5-D7, the strobes, M1, DRIVE, the enables, SWD, RUN) could drop vias only in the band's lane gaps, so they fought for F.Cu while In3 and B.Cu stayed empty east of it; 5 to 12 RP pins open after every route | renders of F / In3 / B east of the RP, four routes | the RP 4 mm west (a 5.7 mm via field before the band); its south-, west- and east-side supply caps re-homed in the corners as 0402s (the same C1525), each within 14 mm of its pin; the +3V3_RP island grown south-west to take them |
| 14 | Layout gate 2 / 9 failures: five RP supply caps 14.3-19.7 mm from their pins (four from this review's own earlier moves), C_UART 6.9 mm and C_DB 6.6 mm from their supply pins (limit 6), the buck's input caps 5.2 mm from VIN after the buck was turned | `tools/audit/layout_checks.py` | caps placed within the limits (14 / 6 / 5 mm), checked on the placed board |

## Project audits (the gates)

| Audit | Covers | Result |
|---|---|---|
| `tools/gen_sch.py` | drawing checks on every sheet (wired, no stub labels), netlist parity with design.py | 0 / 0, 173 nets |
| KiCad ERC | | 0 errors, 0 warnings |
| `tools/audit/edge_pinout.py` | every J1 tail and J2 finger against MAME `exp.h`, the +3 manual ch. 10 and the k1 table, per model (48K, 128K, +2, +2A/+3); J1 on B.Cu, pin 1 west, rows, J2's sides and key slot, the board edge 4.8 mm from J1's front row | 598 checks, 0 failed (1 NOTE: k1 writes upper 28 as /RESET) |
| `tools/check_nets.py` | the netlist against the firmware's own pin map (`zx_card.h`, `main.c` in ~/Workspace/fn-zx), independent of design.py | 159 checks, 0 failed |
| `tools/audit/bus_logic.py` | every Z80 cycle (M1, memory read / write, refresh, I/O, INTA, BUSACK) through the '245s, the OE gate, the ROM drivers and the A15 gate, against core1's DRIVE / ROMCS / DENY sequence; the card unpowered with the Spectrum on, and the reverse | 265 checks, 0 failed |
| `tools/audit/bus_logic_mutants.py` | the gate must fail on: OE on the rail, OE without /RD, DIR grounded, ROM drivers stuck low, the A15 gate on +3V3_RP, a push-pull RESET, the address '245 turned round | 7 of 7 caught |
| `tools/audit/margins.py` | TI's figures: LVC VOH into NMOS VIH, AHCT VIH from 3.3 V, the 2G17 thresholds against the +5V sense divider, /ROMCS into 680R and ROM OE into 1k, the read path against the Z80A's 303 ns M1 budget (192 ns), the floating bus through 470R, EAR into 48K / 128K / +3 inputs, the WS2812 shifter, both rails' power | 38 margins, 0 negative |
| `tools/audit/jlc/pad_shapes.py` | every EasyEDA-derived land against EasyEDA's own | 45 footprints, 0 failures |
| `tools/audit/sourcing.py` | JLCPCB and LCSC stock and lifecycle for every assembled line, 2026-12-15 | 58 lines; U23 (AP2112K) short at JLCPCB (0; LCSC 3,700); L1 (AOTA) 8 at JLCPCB, enough for 5; USD 17.04 parts per board |

## kicad-happy, schematic stage

Run: `analysis/2026-12-14_1152/` (`tools/audit/run_sch_audit.sh`).

- `analyze_schematic.py`: 159 components, 236 nets (with hierarchy), MPN coverage 100 %, trust level high
  (110 deterministic, 24 heuristic).
- SPICE (`simulate_subcircuits.py`, ngspice): 16 of 16 pass. Highlights:
  - buck feedback 0.595 V (TLV62569 VFB 0.6 V);
  - crystal load 10.5 pF (ABM8-272-T3 CL 10 pF);
  - the +5V sense divider 3.0 V into the 2G17 (VT+ max 2.0 V);
  - the VBUS sense 3.41 V into the CP2102N;
  - the EAR divider 1.65 V;
  - the S3 EN RC 15.9 Hz;
  - every decoupling group's PDN impedance and both rails' inrush.
- Datasheets: 51 of 51 parts have a PDF in `datasheets/` (LCSC sync plus sibling boards; the SWPA4030 series sheet
  stands in for the 2.2 uH part). Structured extraction (`datasheets/extracted/`) for SN74LVC245APWR (quality 65:
  no category extension for logic), TLV62569DBVR (93) and AP2112K-3.3TRG1 (94). The project's own audits read
  every other IC figure they use straight from the PDFs, with page citations in `tools/audit/margins.py`.
- Lifecycle (`lifecycle_audit.py --only lcsc`): LCSC gives no lifecycle status (all 51 "unknown" by construction).
  `tools/audit/sourcing.py` reads LCSC's product-cycle flag instead: all "normal" but L2 (SWPA4030S2R2MT), which has
  no LCSC record but 12,995 in JLCPCB stock.

### Findings and triage

| Rule | Severity | Finding | Triage |
|---|---|---|---|
| VM-001 | error | A15_DENY: 5 V / 3.3 V crossing without a level shifter | **False positive.** A15_DENY (3.3 V, the RP) drives a 74AHCT1G32 input on the Spectrum's +5V: AHCT's TTL VIH is 2.0 V (TI SN74AHCT1G32 datasheet, 5.3 Recommended Operating Conditions). The gate is the level shifter. |
| VM-001 | error | ZX_A15: 5 V / 3.3 V crossing | **False positive.** ZX_A15 (5 V NMOS) meets the 74LVC245A (TI SN74LVC245A, Features: "Inputs accept voltages to 5.5 V"; Ioff at VI 5.5 V, 7.5 Electrical Characteristics) and the AHCT gate on +5V. |
| VM-001 | error | LED_STRIP: 5 V / 3.3 V crossing | **False positive.** LED_STRIP (the S3's 3.3 V) drives the 74AHCT1G32 shifter on +5V, which drives the WS2812B (finding 5 above). |
| PU-001 | warning | U20 CHREN missing pull-up | **Intended.** CP2102N CHREN / CHR0 / CHR1 are battery-charger detection outputs; no battery, left open (as FujiNet-ChannelF Rev0). |
| RS-001 | warning | VBUS_SNS has no declared source | **False positive.** VBUS_SNS is the R32 / R33 divider's node from VBUS (3.41 V, SPICE), not a rail. |
| PS-001 | info | U22 PG status unknown | The TLV62569's DBV package has no PG pin (extraction: `power_good_pin` null); the analyzer ran before the extraction existed. |
| VD-004 | info | R33 (47k) over-designed (0.5 mW in 0603) | Accepted: 0603 throughout the board. |
| LB-001 x27, CG-AUD x23, EP-AUD x37 | info | label aliases; the edge's ground ratio; unprotected connector pins | Sheet pins + hierarchical labels by design. The edge is Sinclair's (three grounds in 56 contacts; two full GND planes under it). Every edge line meets an LVC input behind a 100k pull-down, as on every Spectrum interface. |

## PCB

The board: 110 x 108 mm with the finger tab, 6 layers (JLC06161H-2116), 166 footprints (146 assembled), 2,330 track
segments (10.8 m), 932 vias (0.6 / 0.3 mm), routing complete.

The stack:
- F.Cu: parts and fan-outs, with a GND pour.
- In1: the GND plane.
- In2: the through-bus lanes and their taps.
- In3: signals across the lanes.
- In4: +3V3, with a +3V3_RP island.
- B.Cu: J1's tails and spill-over routes, with a GND pour.

How it was routed:
1. `tools/rp_escape.py --draw` draws every RP2354B signal pin's escape fan (a locked F.Cu stub and via): 49 of 49
   kept.
2. Freerouting 2.4.1, then the grid finisher (`tools/finish_route.py`).
3. `tools/prune_dangling.py`, `tools/return_vias.py`, `tools/stitch_gnd.py` (337 GND vias) and the zone fill.

### Gates on the routed board

| Gate | Result |
|---|---|
| KiCad DRC with schematic parity | 0 errors, 0 unconnected, 0 parity; warnings: 16 silk_edge_clearance (silk on the DE9, EAR jack, USB-C and microSD bodies that overhang the edge: the fab drops silk off the board), 1 copper_sliver (F.Cu GND pour; KiCad gives no position: degenerate 0.09 mm spikes in the fill, no function) |
| `tools/check_vias.py`: no via in another net's SMD pad | 932 vias, 0 failures |
| `tools/audit/layout_checks.py`: decoupling distances, the buffers' order, J1 -> J2 straight through, every Spectrum line reaching its buffer, XIN length, the S3's antenna and keep-out, the buck's input loop | 87 checks, 0 failures |
| Shell: `check` view, `tools/audit/shell_walls.py` | empty; walls 1.41 / 1.20 / 1.21 mm (bottom / top / plunger) against JLC3DP's 1.2 mm |
| `tools/audit/check_gerbers.py`: outline, holes, the gold fingers and bare tab, plane shorts | 0 failures |
| `tools/audit/check_fab.py`: the JLCPCB and PCBWay packages (BOM, CPL with measured rotations, drills, no order-number text) | all pass; 146 parts; 1,025 drill hits = 932 vias + 80 plated + 13 unplated |
| Rendered views (`docs/board-top.png`, `docs/board-bottom.png`, F.Cu / In3 at the RP2354B) | inspected: J1 underneath at the south edge, fingers B1-B28 on top and A28-A1 below, the antenna keep-out clear, the escape fans and supply rings intact |

### Fixed at the PCB stage

| # | Finding | Fix |
|---|---|---|
| 15 | U16 (74LVC165A, TSSOP-16) silk crossed all 16 pads: EasyEDA's lands put the pin rows at y +-2.87, and the outline was drawn along the wrong axis | `tools/make_fp_zx.py`: silk on the package's short ends (DRC silk_over_copper 18 -> 0) |
| 16 | J3's pin-1 mark sat on pad 1; the DIP legend sat on C17's pad | the mark above pad 1; the legend 1.5 mm west |
| 17 | `layout_checks.py` check 7 reported ZX_A13 / ZX_A14 open: the finisher ends a track 0.001 mm off the via it leaves (KiCad joins them), and the tracer's 0.001 mm nodes split them | nodes at 0.01 mm (a tool fix; KiCad's DRC had them connected) |
| 18 | `build_all.sh` failed its shell check: openscad exits 1 on an empty result, which is the pass, and `set -o pipefail` took that status | the script reads openscad's words, not its status |
| 19 | EMC RP-001: no GND via within 1 mm of the USB pair's and the clocks' layer changes; ES-002: one GND via near U19 (USBLC6) | `tools/return_vias.py`: 6 GND vias where there is room, and a second GND via on U19's GND pin, joined on F.Cu |
| 20 | The order notes named only the exposed pads' vias as via-in-pad; 16 more vias (In2 taps and supply vias) sit in small pads of their own net | `tools/export.py` counts them from the board: every via filled and capped, which JLCPCB applies to all 6-layer boards at no charge |
| 21 | The order notes' stock step was hard-coded to 2026-12-14's AOTA figures | it reads `docs/sourcing.md`: U23 short today, the AOTA's and J1's stock |

### kicad-happy, PCB stage

Runs: `analysis/2026-12-15_0736/` (schematic, `analyze_pcb.py --full --proximity`, cross-domain) and
`analysis/2026-12-15_0748/` (EMC, thermal, SPICE, gerbers). The cache split one run (`tools/audit/run_pcb_audit.sh`)
into two folders.

- PCB: 166 footprints and the 110 x 108 mm outline match the board file. DFM tier standard: min track 0.15 mm,
  spacing 0.15, drill 0.3, annular ring 0.15. Its one DFM item is the size over 100 x 100 mm, which only raises
  the price.
- Cross-domain: 1 finding. EMC: risk score 37. Thermal: U22 (TLV62569) 68 C at 0.17 W.
- SPICE: 16 of 16 pass. Gerbers: 6 copper layers, complete.
- Delta from the schematic-stage run (`diff_analysis.py`): 11 component changes, none added or removed. Ten of the
  RP's supply caps went from 0603 to 0402 (CL05B104KO5NNNC, C1525) and J3 to the SMD header; 58 unique parts (57).

| Rule | Severity | Count | Finding | Triage |
|---|---|---|---|---|
| KO-001 | error | 8 | FID1-3, H1-H4, J2 "inside" keep-out zones | **False positive.** Each rule area is that part's own copper / via keep-out (round the fiducials, under the screw holes, behind the fingers); none forbids footprints, and DRC passes. |
| PM-002 | error | 4 | J2, J4, J5 courtyards past the edge; J6 at the edge | **Intended.** J2 is the finger tab; J4 (EAR jack), J5 (DE9), J6 (microSD) and J7 (USB-C) are edge parts that stand 0.6 mm over so the shell's openings meet them; J1's mouth overhangs the south edge to meet the Spectrum. |
| RP-001 | error | 3 | USB_DM, ZX_CLK, RP_CLK layer changes without a GND via within 1 mm | **Fixed where there is room** (finding 19): 1, 2 and 2 transitions left, down from 3, 4 and 3; USB_DP is clear. The six left sit in the lane band or between packed pads. Most of them change reference from In1 (GND) to In4 (+3V3), where a GND via carries no return; the 36 decoupling caps between the 3.3 V rails and GND do. Edges: USB full speed 12 Mbps, the Spectrum's clock 3.5 MHz. |
| RP-001 | warning / info | 13 / 6 | bus and control lines' layer changes | Accepted on the same grounds. Bus edges are the Z80's (NMOS, 3.5 MHz); the card's own outputs drive through 33R. |
| GP-001 | error | 1 | JOY_5V 53 % over a reference plane | **False positive for EMI.** JOY_5V is the joystick's DC supply behind its PTC, running past the DE9 where the planes stop short of the connector. |
| GP-001 | warning | 12 | joystick, EAR, three bus lines, RP_A2/A3, SWDIO at 83-95 % | Accepted. The joystick lines carry a stick's switch contacts to the 74LVC165A, read at human speed. The rest cross the moat of the +3V3_RP island on In4 (see PS-002). |
| PS-002 | warning | 1 | +3V3_RP "11 islands", 6 signals crossing | **False positive on the islands.** The In4 island is one piece (4,445 mm2); the others are the F.Cu supply-ring pieces under the RP, each tied to its own pads (DRC: 0 unconnected, no isolated copper). The crossings are as RP-001: both rails are bypassed to GND on either side. |
| TS-001 | error | 1 | U23 (AP2112K) Tj 145 C | **False positive.** The analyzer assumed 0.282 A and 250 C/W. `tools/audit/margins.py` budgets 0.1 A for the RP rail, so 0.195 W at 5.25 V in. Diodes' datasheet gives 184 C/W (SOT25, no heatsink): Tj about 61 C at 25 C ambient, 76 C at 40 C, against an absolute maximum of 150 C. |
| TP-001 | info | 4 | MLCCs within 10 mm of U23 | Follows from TS-001; at about 61 C, X5R / X7R derating is small. |
| DC-002 | error | 1 | no decoupling near U21 | Suppressed in `.kicad-happy.json`: U21 is the UMH3N transistor pair of the auto-program circuit, which has no supply pin. |
| VM-001, PU-001, RS-001 | error / warning | 3 / 1 / 1 | schematic findings repeated | Triaged at the schematic stage, above. |
| VP-001 | warning | 16 | vias in small pads, "untented" | **Intended** (finding 20): every via is epoxy filled and capped. |
| CC-002 | warning | 19 | signal tracks necked to 0.15 mm | Accepted: the finisher's necks between pads; signals carry mA. JLCPCB's 6-layer minimum is 0.09 mm. |
| CK-001 | warning | 4 | RP_CLK, XIN, XOUT, XOUT_Y on outer layers | Accepted: the crystal sits beside the RP2354B on F.Cu (layout check 4: XIN 5.8 mm, no via), and RP_CLK leaves its Schmitt gate on F.Cu. |
| CK-002 | warning | 1 | ZX_CLK 126 mm | The Spectrum's own clock, carried J1 -> J2 for the through-port on the In2 lanes. The card never drives it. |
| CK-003 | warning | 1 | SD_SCK near J6 | J6 is the microSD socket that SD_SCK serves. |
| BE-002 | warning | 1 | GND pour on 74 % of the perimeter | Accepted: the edges hold J1's mouth, the finger tab, the antenna keep-out and the side connectors. `stitch_gnd.py` adds a guard row where the pour reaches. |
| SW-001 | warning / info | 1 / 2 | U22 buck harmonics in 30-960 MHz | Accepted: the input loop is tight (layout check 9: C_BINHF 2.5 mm, C_BIN 4.0 mm from VIN). |
| GR-002 | warning | 1 | copper extents vary 13.2 mm against the outline | **False positive.** The inner layers stop short of the finger tab (fingers on F and B only) and of J1's overhang. |
| GR-004 | warning | 1 | F paste flashes 723 vs copper 1,752 | Expected: the copper count includes 932 via pads and the through-hole pads. |
| TE-001 | warning | 1 | 7 of 232 nets have test points | Accepted: 11 test pads (SWDIO, SWCLK, RUN, the RP's debug UART, GND, DVDD, VBUS, +5V, +3V3, +3V3_RP) and the bus strobes on J3, the unfitted logic-analyser header. |
| IO-001, IO-002 | info | 5 / 3 | no filtering at J1 / J2 / J3 / J5 / J6; few ground pins on J1 / J2 / J4 | J1 / J2 carry Sinclair's edge with its three grounds; J5 has its PTC and LVC inputs; J3 is unfitted; J6 is internal. |
| XT-001, EE-001, OR-001, CP-002, DFM-001 | info | | crosstalk 5 mm at 0.5 mm, cavity resonances, mixed passive turns, no opposite copper under holes / edge parts, size over 100 mm | Noted; DFM-001 is priced below. |

## Cost: 5 assembled boards and shells

From JLC's quote page (the real gerbers, 2026-12-15, signed out), the fee table dated 2026-10-22, LCSC prices and
`docs/sourcing.md`. Duty 32.5 % and tax 8.4 % are the real 5200 order's rates.

| Item | USD |
|---|---|
| PCB x 5 (JLC detected the gerbers as 6 layers, 108 x 110 mm): engineering 33.00 + ENIG 18.00 + board 7.70. Gold fingers, the 45 degree bevel and filled-and-capped vias cost 0 | 58.70 |
| Standard PCBA: setup 25.56, stencil 8.21, 55 SMT lines 84.15, fixtures 16.42, 706 joints x 5 5.65, through-hole 80 pins x 5 10.14, X-ray 4 parts x 5 16.40, packing + confirmation 0.96 | 167.49 |
| Parts (LCSC, 5-board quantities: 17.04 a board) | 85.20 |
| Shipping (UPS DDP, sibling figure) | 26.60 |
| **Boards landed** | **485.45 (97.09 a board)** |
| Risk: JLC treating J1 on the bottom as a second assembly side | +48.50 landed |
| JLC3DP shell, 9600 resin white (5 tops, 5 bottoms, 10 plungers, 5 keys) + shipping | 62.39 landed (black tops / bottoms: 100.05) |
| **All, with white shells** | **547.85 (109.57 a finished card)** |

Smaller vias would not save money: a drill under 0.3 mm makes JLC add the Kelvin test and Tg155, which raises the
PCB from 58.70 to 97.15.

## Not performed / review limits

- No board has been built; nothing here ran on a Spectrum. The fit gauge is the first physical test
  (`case/case-spec.md`).
- Lifecycle from DigiKey / Mouser / element14: no API credentials on this machine; LCSC's product-cycle flag only.
- Structured datasheet extraction covers three ICs. The project's audits cite the others' PDFs directly.
- The PCBA price comes from JLC's fee table, not a live quote: the PCBA step of JLC's quote page needs a sign-in.
- Six of the fast nets' layer changes have no GND via within 1 mm (RP-001 above). That is a heuristic rule, not a
  measured emission. No EMC test has been run.
