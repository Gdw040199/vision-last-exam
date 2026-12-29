from shapely.geometry import Polygon, Point, LineString
import math, json
from pathlib import Path

root = Path(__file__).resolve().parents[1]


def get(name):
    return json.loads((root / name).read_text())


g = get("tests/gt.json")
e = get("authoring/contours.json")
cases = get("environment/assets/cuts.json")
p = get("environment/assets/probes.json")


def runlen(geom):
    if geom.is_empty:
        return 0
    if hasattr(geom, "geoms"):
        return max(map(runlen, geom.geoms), default=0)
    return geom.length


report = []
worst = []
aa = {k: [] for k in "ABCD"}
for name, polys in e.items():
    bands = {}
    for key, (a, b) in polys.items():
        i, o = Polygon(a), Polygon(b)
        assert i.is_valid and o.is_valid and o.contains(i)
        bands[key] = o.difference(i)
        pt = Point(p["points"][key])
        assert bands[key].contains(pt) and bands[key].boundary.distance(pt) > 9
        aa[key].append(bands[key].area)
    assert "".join(sorted(bands, key=lambda k: bands[k].area)) == g["order"]
    for j, (k, t, d) in enumerate(cases):
        u, v = math.cos(math.radians(t)), math.sin(math.radians(t))
        for drift in range(-2, 3):
            f = (p["center"][0] + u * (d + drift), p["center"][1] + v * (d + drift))
            lengths = [
                runlen(
                    bands[k].intersection(
                        LineString([f, (f[0] - s * v * 2500, f[1] + s * u * 2500)])
                    )
                )
                for s in [1, -1]
            ]
            assert "PN"[int(lengths[1] > lengths[0])] == g["choices"][j]
            assert min(lengths) > 49.999
            report.append([j, name, drift, *lengths])
for j in range(len(cases)):
    win = "PN".index(g["choices"][j])
    rows = [x for x in report if x[0] == j]
    lo = min(x[3 + win] for x in rows)
    hi = max(x[4 - win] for x in rows)
    assert lo - hi >= 20 - 1e-7
    worst.append((lo - hi, j, lo, hi))
assert all(max(aa[a]) < min(aa[b]) for a, b in zip(g["order"], g["order"][1:]))
print(len(report), "line comparisons", min(worst), "order", g["order"], aa)
