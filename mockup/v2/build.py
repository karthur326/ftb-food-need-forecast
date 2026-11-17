"""Build the multi-geography mockup (census tract / ZIP / county) from public boundary files.
Geometry is real; every number shown in the page is invented.

Inputs, downloaded once and kept OUTSIDE the repo (treat as untrusted: run with python -I):
  curl -O https://www2.census.gov/geo/tiger/GENZ2020/shp/cb_2020_12_tract_500k.zip && unzip cb_2020_12_tract_500k.zip -d tracts
  curl -o fl_zips.json https://raw.githubusercontent.com/OpenDataDE/State-zip-code-GeoJSON/master/fl_florida_zip_codes_geo.min.json
  curl -o counties.json https://raw.githubusercontent.com/plotly/datasets/master/geojson-counties-fips.json

Run:  python3 -I mockup/v2/build.py --geo-dir /path/to/geo      (expects tracts/cb_2020_12_tract_500k.shp inside)
"""
import argparse
import json
import math
import os
import struct

COUNTIES = [("Citrus", "017"), ("Hardee", "049"), ("Hernando", "053"), ("Highlands", "055"),
            ("Hillsborough", "057"), ("Manatee", "081"), ("Pasco", "101"), ("Pinellas", "103"),
            ("Polk", "105"), ("Sumter", "119")]
FIPS_TO_IDX = {f: i for i, (_, f) in enumerate(COUNTIES)}
WIDTH = 760.0


def polys(geom):
    return [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]


def pip(x, y, ring):
    inside, j = False, len(ring) - 1
    for i in range(len(ring)):
        xi, yi, xj, yj = ring[i][0], ring[i][1], ring[j][0], ring[j][1]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def dp(pts, tol):
    if len(pts) < 3:
        return pts
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop()
        ax, ay = pts[a]
        bx, by = pts[b]
        dx, dy = bx - ax, by - ay
        norm = math.hypot(dx, dy) or 1e-12
        best, idx = -1.0, -1
        for i in range(a + 1, b):
            d = abs(dy * (pts[i][0] - ax) - dx * (pts[i][1] - ay)) / norm
            if d > best:
                best, idx = d, i
        if best > tol:
            keep[idx] = True
            stack.extend([(a, idx), (idx, b)])
    return [p for p, k in zip(pts, keep) if k]


def simplify_ring(pts, tol):
    """Douglas-Peucker for a closed ring: split at the farthest point so the chord is not degenerate."""
    if len(pts) < 5:
        return pts
    x0, y0 = pts[0]
    far = max(range(1, len(pts) - 1), key=lambda i: (pts[i][0] - x0) ** 2 + (pts[i][1] - y0) ** 2)
    return dp(pts[: far + 1], tol)[:-1] + dp(pts[far:], tol)


def read_dbf(path):
    with open(path, "rb") as f:
        data = f.read()
    nrec = struct.unpack("<I", data[4:8])[0]
    hlen, rlen = struct.unpack("<HH", data[8:12])
    fields, pos = [], 32
    while data[pos] != 0x0D:
        fields.append((data[pos:pos + 11].split(b"\x00")[0].decode(), data[pos + 16]))
        pos += 32
    recs, p = [], hlen
    for _ in range(nrec):
        rec, off, d = data[p:p + rlen], 1, {}
        p += rlen
        for name, flen in fields:
            d[name] = rec[off:off + flen].decode("latin-1").strip()
            off += flen
        recs.append(d)
    return recs


def read_shp(path):
    """Polygon shapefile -> list of ring lists (None for null shapes)."""
    with open(path, "rb") as f:
        data = f.read()
    pos, shapes = 100, []
    while pos < len(data):
        _, clen = struct.unpack(">2i", data[pos:pos + 8])
        pos += 8
        c = data[pos:pos + clen * 2]
        pos += clen * 2
        if struct.unpack("<i", c[:4])[0] == 0:
            shapes.append(None)
            continue
        nparts, npts = struct.unpack("<2i", c[36:44])
        parts = struct.unpack("<%di" % nparts, c[44:44 + 4 * nparts])
        o = 44 + 4 * nparts
        co = struct.unpack("<%dd" % (2 * npts), c[o:o + 16 * npts])
        pts = list(zip(co[0::2], co[1::2]))
        shapes.append([pts[parts[i]:(parts[i + 1] if i + 1 < nparts else npts)] for i in range(nparts)])
    return shapes


def centroid(ring):
    a = cx = cy = 0.0
    for i in range(len(ring) - 1):
        x0, y0 = ring[i]
        x1, y1 = ring[i + 1]
        w = x0 * y1 - x1 * y0
        a += w
        cx += (x0 + x1) * w
        cy += (y0 + y1) * w
    if abs(a) < 1e-9:
        return sum(p[0] for p in ring) / len(ring), sum(p[1] for p in ring) / len(ring)
    return cx / (3 * a), cy / (3 * a)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--geo-dir", required=True)
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "food-need-forecast-map-v2.html"))
    ap.add_argument("--tol", type=float, default=0.5)
    args = ap.parse_args()
    here = os.path.dirname(os.path.abspath(__file__))
    gd = args.geo_dir

    # counties (plotly geojson)
    with open(os.path.join(gd, "counties.json")) as f:
        cj = json.load(f)
    cfeat = {FIPS_TO_IDX[ft["properties"]["COUNTY"]]: ft["geometry"] for ft in cj["features"]
             if ft["properties"]["STATE"] == "12" and ft["properties"]["COUNTY"] in FIPS_TO_IDX}
    assert len(cfeat) == len(COUNTIES), "missing county geometry"

    # tracts (cartographic boundary shapefile, shoreline-clipped)
    base = os.path.join(gd, "tracts", "cb_2020_12_tract_500k")
    recs, shapes = read_dbf(base + ".dbf"), read_shp(base + ".shp")
    assert len(recs) == len(shapes)
    tracts = []
    for r, rings in zip(recs, shapes):
        if r["COUNTYFP"] in FIPS_TO_IDX and rings:
            tracts.append({"g": r["GEOID"], "t": r["NAME"], "ci": FIPS_TO_IDX[r["COUNTYFP"]],
                           "a": round(float(r["ALAND"]) / 1e6, 2), "rings": rings})
    tracts.sort(key=lambda t: t["g"])

    # ZIPs (ZCTA geojson), assigned to a county by internal point
    with open(os.path.join(gd, "fl_zips.json")) as f:
        zj = json.load(f)
    zips = []
    for ft in zj["features"]:
        p = ft["properties"]
        lon, lat = float(p["INTPTLON10"]), float(p["INTPTLAT10"])
        ci = next((i for i, g in cfeat.items() if any(pip(lon, lat, poly[0]) for poly in polys(g))), None)
        if ci is not None:
            zips.append({"z": p["ZCTA5CE10"], "ci": ci, "a": round(p["ALAND10"] / 1e6, 2),
                         "rings": [r for poly in polys(ft["geometry"]) for r in poly]})
    zips.sort(key=lambda z: z["z"])

    # projection over everything we draw
    allpts = [pt for g in cfeat.values() for poly in polys(g) for pt in poly[0]]
    allpts += [pt for t in tracts for r in t["rings"] for pt in r]
    lon0, lon1 = min(p[0] for p in allpts), max(p[0] for p in allpts)
    lat0, lat1 = min(p[1] for p in allpts), max(p[1] for p in allpts)
    kx = math.cos(math.radians((lat0 + lat1) / 2))
    s = WIDTH / ((lon1 - lon0) * kx)
    proj = lambda lon, lat: ((lon - lon0) * kx * s, (lat1 - lat) * s)

    def path(rings, tol):
        out = []
        for ring in rings:
            pts = simplify_ring([proj(a, b) for a, b in ring], tol)
            if len(pts) >= 4:
                out.append("M" + " ".join("%.1f,%.1f" % q for q in pts) + "Z")
        return "".join(out)

    def label_point(rings):
        best = max(rings, key=len)
        pr = [proj(a, b) for a, b in best]
        x, y = centroid(pr)
        return round(x, 1), round(y, 1)

    geo = {"w": round(WIDTH, 1), "h": round((lat1 - lat0) * s, 1), "tracts": [], "zips": [], "counties": []}
    for t in tracts:
        x, y = label_point(t["rings"])
        geo["tracts"].append({"g": t["g"], "t": t["t"], "c": t["ci"], "d": path(t["rings"], args.tol), "x": x, "y": y, "a": t["a"]})
    for z in zips:
        x, y = label_point(z["rings"])
        geo["zips"].append({"z": z["z"], "c": z["ci"], "d": path(z["rings"], args.tol), "x": x, "y": y, "a": z["a"]})
    for i, (name, _) in enumerate(COUNTIES):
        rings = [r for poly in polys(cfeat[i]) for r in poly]
        pts = [proj(a, b) for r in rings for a, b in r]
        xs, ys = [q[0] for q in pts], [q[1] for q in pts]
        geo["counties"].append({"n": name, "d": path(rings, 0.4),
                                "bb": [round(min(xs), 1), round(min(ys), 1), round(max(xs), 1), round(max(ys), 1)]})

    with open(os.path.join(here, "template.html")) as f:
        html = f.read()
    html = html.replace("/*__GEO__*/", "const GEO = " + json.dumps(geo, separators=(",", ":")) + ";")
    with open(args.out, "w") as f:
        f.write(html)
    per = {}
    for t in tracts:
        per[COUNTIES[t["ci"]][0]] = per.get(COUNTIES[t["ci"]][0], 0) + 1
    print("tracts:", len(tracts), per, "| zips:", len(zips), "| html KB:", len(html) // 1024)


if __name__ == "__main__":
    main()
