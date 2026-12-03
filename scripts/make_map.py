"""Make the Explore page's map of Canada (assets/data/canada-map.json, plus
canada-map-detail.json with the smaller lakes and rivers)
from Natural Earth's public-domain map data (https://www.naturalearthdata.com).

This only needs running again to change what the map shows (its detail,
area or layers). Pins are not part of it: they live in content/map.md.

1. Download these files from
   https://github.com/nvkelso/natural-earth-vector/tree/master/geojson
   into one folder:
     ne_10m_admin_0_countries.geojson
     ne_10m_admin_1_states_provinces.geojson
     ne_10m_admin_1_states_provinces_lines.geojson
     ne_10m_lakes.geojson
     ne_10m_lakes_north_america.geojson
     ne_10m_rivers_lake_centerlines.geojson
     ne_10m_rivers_north_america.geojson
2. From the website folder:  python3 scripts/make_map.py <that folder>

The map uses the Lambert conformal conic projection Statistics Canada uses
for maps of the whole country, so the north isn't stretched the way it is
on web maps. assets/js/explore.js uses the same numbers to place pins.
Uses only the Python standard library.
"""
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "data" / "canada-map.json"           # loaded with the page
DETAIL = ROOT / "assets" / "data" / "canada-map-detail.json"  # loaded once someone zooms in
PROVINCES = ROOT / "data" / "provinces.json"   # rough outlines, so build_explore.py can name a pin's province

# area kept (longitude, latitude): all of Canada, the mainland US and Alaska,
# and Greenland; anything outside (like Hawaii) is left off
WEST, EAST, SOUTH, NORTH = -180.0, -10.0, 23.0, 84.0
BOX = (WEST, EAST, SOUTH, NORTH)

# Lambert conformal conic: standard parallels 49 and 77 N, centred on Canada
R = 6371.0
PHI1, PHI2, PHI0, LAM0 = map(math.radians, (49.0, 77.0, 63.390675, -91.866667))
N = math.log(math.cos(PHI1) / math.cos(PHI2)) / math.log(
    math.tan(math.pi / 4 + PHI2 / 2) / math.tan(math.pi / 4 + PHI1 / 2))
F = math.cos(PHI1) * math.tan(math.pi / 4 + PHI1 / 2) ** N / N
RHO0 = R * F / math.tan(math.pi / 4 + PHI0 / 2) ** N


def project(lon, lat):
    """Longitude/latitude -> x/y in kilometres."""
    rho = R * F / math.tan(math.pi / 4 + math.radians(lat) / 2) ** N
    t = N * (math.radians(lon) - LAM0)
    return rho * math.sin(t), RHO0 - rho * math.cos(t)


# ---------- geometry helpers ----------

def clip_ring(ring, box=BOX):
    """Cut a polygon ring to a longitude/latitude box (Sutherland-Hodgman)."""
    w, e, s, n = box
    edges = [lambda p: p[0] >= w, lambda p: p[0] <= e, lambda p: p[1] >= s, lambda p: p[1] <= n]
    pts = ring
    for i, inside in enumerate(edges):
        if not pts:
            break
        out = []
        for j, cur in enumerate(pts):
            prev = pts[j - 1]
            if inside(cur):
                if not inside(prev):
                    out.append(cross(prev, cur, i, box[i]))
                out.append(cur)
            elif inside(prev):
                out.append(cross(prev, cur, i, box[i]))
        pts = out
    return pts


def cross(a, b, edge, value):
    """Where the line a-b crosses a box edge (0, 1: a longitude; 2, 3: a latitude)."""
    (x1, y1), (x2, y2) = a, b
    if edge < 2:
        return (value, y1 + (y2 - y1) * (value - x1) / (x2 - x1))
    return (x1 + (x2 - x1) * (value - y1) / (y2 - y1), value)


def inside_box(p):
    return WEST <= p[0] <= EAST and SOUTH <= p[1] <= NORTH


def simplify(pts, tol):
    """Douglas-Peucker: drop points that bend the line by less than tol km."""
    if len(pts) < 3:
        return pts
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop()
        (ax, ay), (bx, by) = pts[a], pts[b]
        dx, dy = bx - ax, by - ay
        length = math.hypot(dx, dy)
        best, idx = 0.0, None
        for i in range(a + 1, b):
            px, py = pts[i]
            d = (abs(dy * px - dx * py + bx * ay - by * ax) / length) if length else math.hypot(px - ax, py - ay)
            if d > best:
                best, idx = d, i
        if idx is not None and best > tol:
            keep[idx] = True
            stack += [(a, idx), (idx, b)]
    return [p for p, k in zip(pts, keep) if k]


def area(pts):
    return abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]))) / 2


def flat(pts):
    """[[x, y], ...] in km -> [x, y, x, y, ...] in units of 100 m (whole numbers keep the file small)."""
    out = []
    for x, y in pts:
        out += [round(x * 10), round(y * 10)]
    return out


def polygons(geom):
    if geom["type"] == "Polygon":
        return [geom["coordinates"]]
    if geom["type"] == "MultiPolygon":
        return geom["coordinates"]
    return []


def lines(geom):
    if geom["type"] == "LineString":
        return [geom["coordinates"]]
    if geom["type"] == "MultiLineString":
        return geom["coordinates"]
    return []


def shape_layer(features, tol, min_area, box=BOX):
    """Polygons as lists of rings, clipped, projected and simplified."""
    out = []
    w, e, s, n = box
    for f in features:
        for poly in polygons(f["geometry"]):
            xs = [p[0] for p in poly[0]]
            ys = [p[1] for p in poly[0]]
            if max(xs) < w or min(xs) > e or max(ys) < s or min(ys) > n:
                continue                       # nowhere near this box
            rings = []
            for k, ring in enumerate(poly):
                ring = clip_ring([tuple(p[:2]) for p in ring[:-1]], box)
                if len(ring) < 3:
                    continue
                pts = simplify([project(*p) for p in ring] + [project(*ring[0])], tol)[:-1]
                if len(pts) < 3 or area(pts) < (min_area if k == 0 else min_area * 4):
                    if k == 0:
                        break          # outer ring gone: skip its holes too
                    continue
                rings.append(flat(pts))
            if rings:
                out.append(rings)
    return out


def line_layer(features, tol):
    out = []
    for f in features:
        for line in lines(f["geometry"]):
            run = []
            for p in line + [None]:            # split where a line leaves the kept area
                if p is not None and inside_box(p):
                    run.append(project(*p[:2]))
                    continue
                if len(run) > 1:
                    pts = simplify(run, tol)
                    if len(pts) > 1:
                        out.append(flat(pts))
                run = []
    return out


def load(folder, name):
    return json.loads((folder / f"{name}.geojson").read_text())["features"]


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        return 1
    folder = Path(sys.argv[1])
    countries = load(folder, "ne_10m_admin_0_countries")
    canada = [f for f in countries if f["properties"]["ADM0_A3"] == "CAN"]
    others = [f for f in countries if f["properties"]["ADM0_A3"] in ("USA", "GRL", "SPM")]
    lakes = load(folder, "ne_10m_lakes") + load(folder, "ne_10m_lakes_north_america")
    rivers = load(folder, "ne_10m_rivers_lake_centerlines") + load(folder, "ne_10m_rivers_north_america")
    rivers = [f for f in rivers if f["properties"].get("featurecla") in ("River", "Canal")]
    borders = [f for f in load(folder, "ne_10m_admin_1_states_provinces_lines")
               if f["properties"]["ADM0_A3"] == "CAN"]

    def zoom(f):
        return float(f["properties"].get("min_zoom") or 7)

    data = {
        "note": "Made by scripts/make_map.py from Natural Earth (public domain). Units of 100 m, Lambert conformal conic.",
        "canada": shape_layer(canada, 0.35, 4),
        "neighbours": shape_layer(others, 1.5, 40),
        # lakes and rivers in groups by how far in you need to zoom to see them
        "lakes": {z: shape_layer([f for f in lakes if lo <= zoom(f) < hi], 0.25, 2)
                  for z, lo, hi in (("0", 0, 4.5), ("5", 4.5, 6.5), ("7", 6.5, 99))},
        "rivers": {z: line_layer([f for f in rivers if lo <= zoom(f) < hi], 0.3)
                   for z, lo, hi in (("0", 0, 4.5), ("5", 4.5, 6.5), ("7", 6.5, 99))},
        "borders": line_layer(borders, 0.4),
    }
    detail = {"lakes": {z: data["lakes"].pop(z) for z in ("5", "7")},
              "rivers": {z: data["rivers"].pop(z) for z in ("5", "7")}}
    provinces = {}
    for f in load(folder, "ne_10m_admin_1_states_provinces"):
        if f["properties"].get("adm0_a3") == "CAN":
            provinces[f["properties"]["name"]] = shape_layer([f], 1.0, 1)
    PROVINCES.write_text(json.dumps({"note": "Made by scripts/make_map.py from Natural Earth (public domain). "
                                             "Same units and projection as the map.",
                                     "provinces": provinces}, separators=(",", ":")))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, separators=(",", ":")))
    DETAIL.write_text(json.dumps(detail, separators=(",", ":")))
    size = OUT.stat().st_size / 1e6
    print(f"Wrote {OUT.relative_to(ROOT)} ({size:.1f} MB) and {DETAIL.name} "
          f"({DETAIL.stat().st_size / 1e6:.1f} MB): "
          f"{len(data['canada'])} land shapes, "
          f"{sum(len(v) for d in (data, detail) for v in d['lakes'].values())} lakes, "
          f"{sum(len(v) for d in (data, detail) for v in d['rivers'].values())} river lines.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
