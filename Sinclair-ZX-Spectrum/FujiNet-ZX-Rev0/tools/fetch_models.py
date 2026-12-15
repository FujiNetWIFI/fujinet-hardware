#!/usr/bin/env python3
"""Fetch the EasyEDA 3D models of the ZX card's LCSC-only parts (the vendors' models via LCSC / EasyEDA) into 3d/.

Each model id is read from the part's EasyEDA record (tools/audit/jlc/easyeda_cache/<LCSC>.json, its SVGNODE), fetched
from EasyEDA's model server (easyeda2kicad's endpoint), checked to be a STEP file and normalized (the Inty-FujiCard's
fetch_models.py: every 3D point moved so the vertex box is centered on the origin in x / y with its lowest vertex at
height 0).  tools/set_models.py places each with EasyEDA's own offsets (c_origin less the footprint's origin, z) and turns
it as the footprint expects; the render (tools/export.py) is the check.

Usage: python3 tools/fetch_models.py
"""
import gzip, json, os, re, sys, tempfile, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.dirname(HERE)
CACHE = os.path.join(HERE, 'audit', 'jlc', 'easyeda_cache')
URL = 'https://modules.easyeda.com/qAxj6KHrDKw4blvCG8QJPs7Y/%s'
USER_AGENT = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'


# model file in 3d/ -> LCSC part
PARTS = {'ZX_Socket_ER60BGFBK.step': 'C5173348', 'DE9_Male_RA_CONNFLY_DS1037.step': 'C75750',
         'AudioJack3_PJ-307C.step': 'C16684', 'TSSOP-16_4.4x5mm_P0.65mm.step': 'C41558098'}


def svgnode(lcsc):
    """(uuid, c_origin (x, y) in EasyEDA units, z, c_rotation) of the part's 3D model."""
    sval = json.dumps(json.load(open(os.path.join(CACHE, lcsc + '.json'))))
    seg = sval[sval.index('SVGNODE'):][:1500]
    gitem = lambda kval: re.search(r'%s\\+":\s*\\+"([^"\\]+)' % kval, seg).group(1)
    off_x, off_y = (float(val) for val in gitem('c_origin').split(','))
    return gitem('uuid'), (off_x, off_y), float(gitem('z')), gitem('c_rotation')


def fetch(uid):
    for attempt in range(4):
        try:
            req = urllib.request.Request(URL % uid, headers={'User-Agent': USER_AGENT})
            return urllib.request.urlopen(req, timeout=60).read()
        except Exception as elem:                       # rate limit or a dropped connection: back off
            if attempt == 3:
                raise SystemExit('model %s: %s' % (uid, elem))
            time.sleep(10 * (attempt + 1))


REP = re.compile(rb"=\s*(?:ADVANCED_BREP_SHAPE_REPRESENTATION|SHAPE_REPRESENTATION|MANIFOLD_SURFACE_SHAPE_REPRESENTATION)"
                 rb"\s*\(\s*'[^']*'\s*,\s*\(([^)]*)\)")
PT3 = re.compile(rb"(#\d+\s*=\s*CARTESIAN_POINT\s*\(\s*'[^']*'\s*,\s*\()\s*([-\d.eE+]+)\s*,\s*([-\d.eE+]+)\s*,\s*([-\d.eE+]+)\s*\)")


def normalize(data):
    """The STEP with every 3D point of its solids moved so that their vertex box is centered on the
    origin in x and y and its lowest vertex is at height 0 (EasyEDA's placement convention); 2D points
    (curve parameters) and the representation's own placement are not touched.  Returns (data, the
    shift)."""
    pts = {}
    for found in re.finditer(rb"#(\d+)\s*=\s*CARTESIAN_POINT\s*\(\s*'[^']*'\s*,\s*\(\s*([-\d.eE+]+)\s*,\s*([-\d.eE+]+)\s*,\s*([-\d.eE+]+)\s*\)", data):
        pts[found.group(1)] = tuple(float(found.group(kval)) for kval in (2, 3, 4))
    verts = [pts[found.group(1)] for found in re.finditer(rb"VERTEX_POINT\s*\(\s*'[^']*'\s*,\s*#(\d+)",
                                                          data) if found.group(1) in pts]
    if not verts:
        raise SystemExit('a model without vertices')
    low = [min(val[idx] for val in verts) for idx in range(3)]
    high = [max(val[idx] for val in verts) for idx in range(3)]
    dval = (-(low[0] + high[0]) / 2, -(low[1] + high[1]) / 2, -low[2])
    if max(abs(xpos) for xpos in dval) < 1e-6:
        return data, dval
    # the shape representation's own placement (its AXIS2_PLACEMENT_3D item, at the origin) stays:
    # KiCad's STEP reader places the solids through it, so moving it as well moves them twice
    keep = set()
    for found in REP.finditer(data):
        for ref in re.findall(rb'#(\d+)', found.group(1)):
            first = re.search(rb'#%s\s*=\s*AXIS2_PLACEMENT_3D\s*\(\s*\'[^\']*\'\s*,\s*#(\d+)' % ref, data)
            if first:
                keep.add(first.group(1))

    def f(found):
        pid = re.match(rb'#(\d+)', found.group(0)).group(1)
        if pid in keep:
            return found.group(0)
        return found.group(1) + (b' %r, %r, %r )' % tuple(float(found.group(kdx + 2)) + dval[kdx] for kdx in range(3)))
    out = PT3.sub(f, data)
    return out, dval


def main():
    out = os.path.join(PRJ, '3d')
    tmp = tempfile.mkdtemp(prefix='zx-models-')          # the raw downloads: a new, empty directory
    info = {}
    for fname, lcsc in sorted(PARTS.items()):
        uid, org, zpos, rot = svgnode(lcsc)
        data = fetch(uid)
        if not data.startswith(b'ISO-10303-21;'):
            raise SystemExit('model %s (%s) is not a STEP file' % (fname, uid))
        open(os.path.join(tmp, fname), 'wb').write(data)
        data, shift = normalize(data)
        open(os.path.join(out, fname), 'wb').write(data)
        info[fname] = {'lcsc': lcsc, 'uuid': uid, 'c_origin': org, 'z': zpos, 'c_rotation': rot}
        print('%-36s %s %s z %.3f rot %s, moved (%.3f, %.3f, %.3f) mm' % ((fname, lcsc, uid, zpos, rot) + shift))
        time.sleep(2)                                # stay under the rate limit
    json.dump(info, open(os.path.join(out, 'easyeda_models.json'), 'w'), indent=1, sort_keys=True)


if __name__ == '__main__':
    main()
