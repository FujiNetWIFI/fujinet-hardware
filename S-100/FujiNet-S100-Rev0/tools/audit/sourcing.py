#!/usr/bin/env python3
"""Build-day sourcing for FujiNet-S100 Rev0: every assembled BOM line's stock at JLCPCB (its own
parts-library API, the one jlcpcb.com/parts uses: jlcsearch's index misses codes -- it reported no
74HCT08 at all, which the first Rev0 README repeated) and at LCSC (wmsc.lcsc.com product detail),
against the quantities for 2 and 5 assembled boards, and a parts-cost estimate.  Writes docs/sourcing.md; the raw answers go to
analysis/sourcing/<date>.json so the table can be re-read without the network.

Usage: python3 tools/audit/sourcing.py [--offline]     (--offline: re-use the newest saved answers)
"""
import datetime, glob, json, os, sys, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(PRJ, 'tools'))
import design as design
import export as export

BOARDS = (2, 5)
# second sources for lines JLC / LCSC are short of (filled in when a line is short).  The TDK is the same 2016 size;
# the RP2350 datasheet (6.3) asks for a polarity-marked inductor and names only the AOTA, so a swap is the owner's
# call, as on the Arcadia (2026-10-28)
ALTERNATES = {
    'AOTA-B201610S3R3-101-T': [('VLS201610HBX-3R3M-1', 'TDK', 'C695624')],
}
DISTRIBUTORS = ''
USER_AGENT = {'User-Agent': 'Mozilla/5.0 (FujiNet hardware sourcing check)'}


def get(url):
    req = urllib.request.Request(url, headers=USER_AGENT)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def lcsc(code):
    try:
        dval = get('https://wmsc.lcsc.com/ftps/wm/product/detail?productCode=%s' % code)['result'] or {}
    except Exception as elem:                                    # noqa: BLE001  (report, keep going)
        return {'error': str(elem)}
    ladder = [(pnt['ladder'], pnt['usdPrice']) for pnt in dval.get('productPriceList') or []]
    # productCycle is LCSC's lifecycle flag ('normal' for an active part; anything else is reported)
    return {'model': dval.get('productModel'), 'brand': dval.get('brandNameEn'), 'stock': dval.get('stockNumber'),
            'ladder': ladder, 'cycle': dval.get('productCycle')}


def ohms(val):
    found = {'k': 1e3, 'M': 1e6, 'R': 1.0}
    return float(val[:-1]) * found[val[-1]] if val[-1] in found else float(val)


def jlc(code, part=None):
    """JLC parts-library stock from JLCPCB's own search API (by LCSC code, exact match)."""
    body = json.dumps({'keyword': code, 'currentPage': 1, 'pageSize': 25, 'searchSource': 'search'}).encode()
    req = urllib.request.Request(
        'https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList', data=body,
        headers={'Content-Type': 'application/json', 'Accept': 'application/json, text/plain, */*',
                 'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/126 Safari/537.36',
                 'Origin': 'https://jlcpcb.com', 'Referer': 'https://jlcpcb.com/parts'})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.load(resp)
    except Exception as elem:                                    # noqa: BLE001
        return {'error': str(elem)}
    for height in ((data.get('data') or {}).get('componentPageInfo') or {}).get('list') or []:
        if height.get('componentCode') == code:
            kind = height.get('componentLibraryType')
            return {'stock': height.get('stockCount'), 'basic': kind == 'base', 'preferred': kind == 'expand' and
                    bool(height.get('preferredComponentFlag')), 'type': kind, 'model': height.get('componentModelEn')}
    return {'stock': None, 'listed': False}


def price(layer, qty):
    pnt = None
    for lad, usd in layer.get('ladder') or []:
        if qty >= lad:
            pnt = usd
    if pnt is None and layer.get('ladder'):
        pnt = layer['ladder'][0][1]
    return pnt


def main():
    os.makedirs(os.path.join(PRJ, 'analysis', 'sourcing'), exist_ok=True)
    # export.groups: (value, footprint, MPN, LCSC, DNP) -> parts; here with the manufacturer folded in
    lines = [((kval[0], kval[1], kval[2], parts[0].mfr, kval[3], kval[4]), parts) for kval,
             parts in export.groups(True)]
    codes = sorted({kval[4] for kval,
                    _unused in lines} | {first[2] for alternate in ALTERNATES.values() for first in alternate})
    part_of = {kval[4]: parts[0] for kval, parts in lines}
    per_code = {}
    for kval, parts in lines:
        per_code[kval[4]] = per_code.get(kval[4], 0) + len(parts)
    if '--offline' in sys.argv:
        fname = sorted(glob.glob(os.path.join(PRJ, 'analysis', 'sourcing', '*.json')))[-1]
        saved = json.load(open(fname))
        ans, when = saved['answers'], saved['when']
    else:
        when = datetime.datetime.now().astimezone().replace(microsecond=0).isoformat()
        ans = {}
        for cval in codes:
            ans[cval] = {'lcsc': lcsc(cval), 'jlc': jlc(cval, part_of.get(cval))}
            time.sleep(0.3)
        fname = os.path.join(PRJ, 'analysis', 'sourcing', when[:10] + '.json')
        json.dump({'when': when, 'answers': ans}, open(fname, 'w'), indent=1)
    day = when[:10]
    out = ['# FujiNet-S100 Rev0: sourcing (%s)' % day, '',
           'Stock read %s by `tools/audit/sourcing.py`: JLCPCB parts library via its own search API, LCSC via its '
           'product-detail API (raw answers in `%s`). Quantities for %s assembled boards; JLCPCB makes at '
           'least 5 PCBs and assembles 2 or more of them. Prices are LCSC unit prices at the 5-board quantity, '
           'in USD, before assembly fees.' % (when, os.path.relpath(fname, PRJ), ' and '.join(map(str, BOARDS))), '',
           '| Designators | Part | LCSC | Per board | JLC stock | JLC type | LCSC stock | LCSC lifecycle | Need (2 / 5) | Status | USD per board |',
           '|---|---|---|---|---|---|---|---|---|---|---|']
    eol = []
    short, cost, done = [], 0.0, set()
    for (val, footprint, mpn, mfr, code, dnp), parts in lines:
        first = ans[code]
        count = len(parts)
        unknown = first['jlc'].get('stock') is None
        jlc_stock, lcsc_stock = first['jlc'].get('stock') or 0, first['lcsc'].get('stock') or 0
        kind = 'basic' if first['jlc'].get('basic') else 'preferred' if first['jlc'].get('preferred') else \
            'unknown' if unknown else 'extended'
        need = [per_code[code] * board for board in BOARDS]     # the code's whole need (the four buttons are four lines)
        good = jlc_stock >= need[-1]
        status = 'OK' if good else '%s: %s' % ('not listed at JLC' if unknown else 'JLC short',
                                              'LCSC has %d' % lcsc_stock if lcsc_stock >= need[-1] else 'consign / Global Sourcing / PCBWay')
        if not good and code not in done:
            short.append((parts, mpn, mfr, code, jlc_stock, lcsc_stock, need, unknown))
            done.add(code)
        pnt = price(first['lcsc'], count * BOARDS[-1])
        cost += (pnt or 0) * count
        refs = ','.join(sorted((other.ref for other in parts), key=export.ref_key))
        cyc = first['lcsc'].get('cycle') or ('no LCSC record (JLC lists it)' if first['lcsc'].get('model') is None
                                             and first['jlc'].get('model') else '?')
        if cyc != 'normal' and code not in {elem[2] for elem in eol}:
            eol.append((refs, mpn, code, cyc))
        out.append('| %s | %s %s | %s | %d | %s | %s | %s | %s | %d / %d | %s | %s |'
                   % (refs if len(refs) < 40 else refs[:37] + '...', mfr, mpn, code, count, jlc_stock, kind, lcsc_stock, cyc, need[0], need[1],
                      status, '%.2f' % (pnt * count) if pnt is not None else '?'))
    out += ['', 'Parts cost per board (LCSC prices, 5-board quantities): **USD %.2f**, before JLC assembly, '
            'extended-part and Global Sourcing fees.' % cost, '']
    out += ['## Lifecycle', '', 'LCSC\'s product-cycle flag for every line: %s' % (
        'all "normal" (active).' if not eol else 'not "normal" for:'), '']
    out += ['- %s %s (%s): %s' % (mpn, code, refs, cyc) for refs, mpn, code, cyc in eol] + ([''] if eol else [])
    out += ['## Short at JLCPCB', '']
    if not short:
        out.append('Nothing: every assembled line is in JLCPCB stock for 5 boards.')
    for parts, mpn, mfr, code, jlc_stock, lcsc_stock, need, unknown in short:
        refs = ', '.join(sorted((other.ref for other in parts), key=export.ref_key))
        alts = ALTERNATES.get(mpn, [])
        alt = '; '.join('%s %s %s: JLC %s, LCSC %s' % (found, fobj, cval, ans[cval]['jlc'].get('stock') or 0,
                                                       ans[cval]['lcsc'].get('stock') or 0) for found, fobj, cval in alts)
        out.append('- **%s %s** (%s, %s): %s, LCSC %d, need %d for 5 boards.%s'
                   % (mfr, mpn, code, refs, 'not found by the JLC search (confirm on the order page)'
                      if unknown else 'JLC %d' % jlc_stock, lcsc_stock, need[-1], (' Alternates: ' + alt + '.' + (' The RP2350 datasheet (6.3) asks for a polarity-marked inductor and '
                      'names only the AOTA: a swap is the owner\'s call.' if mpn.startswith('AOTA') else '')) if alt else ''))
    out += ['', DISTRIBUTORS, 'For a short line, one of:', '',
            '1. **Consign** the parts to JLCPCB (buy from DigiKey / Mouser by MPN, ship to JLC).',
            "2. **JLC Global Sourcing**: JLC buys them for the order (lead time and a fee; quote on the order page).",
            '3. **A drop-in substitute** in stock at JLC (same footprint and pinout): change design.py, re-run '
            '`tools/build_all.sh` and the JLC rotation measurement.', '']
    os.makedirs(os.path.join(PRJ, 'docs'), exist_ok=True)
    open(os.path.join(PRJ, 'docs', 'sourcing.md'), 'w').write('\n'.join(out))
    print('sourcing: %d lines, %d short at JLCPCB for %d boards, %d not "normal" at LCSC; USD %.2f parts per board; '
          'docs/sourcing.md' % (len(lines), len(short), BOARDS[-1], len(eol), cost))
    return short


if __name__ == '__main__':
    main()
