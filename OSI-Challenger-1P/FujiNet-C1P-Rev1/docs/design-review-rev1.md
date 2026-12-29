# FujiNet-C1P Rev1: design review

The circuit is Rev0's, net for net and pin for pin: 188 nets of the exported netlists are identical. So Rev0's review
(`../../FujiNet-C1P-Rev0/docs/design-review-rev0.md`, the glue logic, margins and parts) carries over. This one covers
what changed: how the card meets the 600 board, the placement, and the fab package.

## 1. Layout decisions

| Decision | Why |
|---|---|
| J1 is machine pins on the underside | The card plugs straight into the 600's J1 (Crawford's suggestion) |
| The card is turned 180 degrees over the 600 | The 600's J1 is 24.5 mm from the right edge with pin 1 at the keyboard end: the card has to run left |
| USB-C and microSD on the rear edge | Turned as it was, Rev0 has USB-C about 12 mm from the key switches |
| 126 x 89 mm, front edge trimmed 10.4 mm, rear edge grown 23.4 mm | Rev0's outline covers the 600's upright resistors R1-R11 |
| Two 3.8 mm holes | They lie on two of the 600's 5 mm holes, above or below it, for the 610's 6-32 hardware |
| J1's strips are round, 0.5 mm | Square 0.64 mm pins strain a DIP socket |
| WROOM-1, no footprint change for the WROOM-1U | Same pads; the 1U is the option if Wi-Fi is weak over the 600 |

## 2. Routing

- Rev0's copper went over with its parts: 79 nets whole, 37 in pieces. `tools/rip_up.py` closed the rest, `clean_copper.py`
  and `polish.py` shortened it (/IRQ went from 18 vias to 7).
- **Two faults DRC did not show, found by the layout checks:**
  - The F.Cu and B.Cu GND pours were missing. Only the Freerouting path added them. With no pour to tie to, all but 6 stitching vias
    were dropped. `tools/pour_gnd.py` adds them on both paths: 494 stitching vias now.
  - Some RP2354B escapes were left as stubs after their nets were routed another way. `clean_copper.py --final` removes them.
- `layout_checks.py` now counts tracks that meet inside one pad as joined; it used to want the same end point.
- **+5V to the buck** crosses the 3.3 V areas as a 0.5 mm track, as on Rev0: about 10 mV at the buck's load.

## 3. kicad-happy, high findings

| Finding | Verdict |
|---|---|
| KO-001 (21): vias, holes and fiducials "inside" keep-outs | A bounding-box test on round keep-outs. KiCad's DRC tests the circle and passes |
| GP-001: RP_A4, 79 % of its reference plane over 31 mm; SWCLK, partial | RP_A4 is Rev0's copper (75 % there). Rev0's RST_BTN and RP_A6 are no longer high |
| PS-002 / RP-002: +5V in 8 islands, SWCLK crossing | The islands are single +5V vias inside the 3.3 V areas, joined by tracks; Rev0 has them too. SWCLK is a debug line on test pads |
| TS-001: AP2112K at 142 C | Assumes 275 mA, about four times the RP2354B side's load (Rev0's review) |
| DC-002: UMH3N without a capacitor | Two transistors, no supply pin |
| PM-002: microSD at the board edge | The card goes in there |

## 4. Verdict

Every check in the README's "Gates" passes. Before ordering:
1. **Heights, on a real C1P:** the tallest part left of J1 (10.6 mm in the 3D library, 12.8 mm of room on one riser socket), the
   room under the lid, whether J1 is socketed.
2. **The two 5 mm holes** at the offsets in the README's "Fit".
3. **J1A / J1B in JLCPCB's preview:** their rotation is set by hand.
4. **Wi-Fi** with the antenna over the 600: known only on a built card. The WROOM-1U fits the same pads.
