"""Recompute the eligible lines, the ordered answer and annotation margins offline."""
import json
import sys
from pathlib import Path
from zipfile import ZipFile
import numpy as np

root = Path(__file__).resolve().parents[1]
assets = root / "environment/assets"


def read(path):
    return json.loads(path.read_text())


probes = read(assets / "probes.json")
O = np.array(probes["center"])
D = np.arange(0, 801, 25)
labels = "ABCD"


def chord(pair, deg, ds):
    n = np.array([np.cos(np.deg2rad(deg)), np.sin(np.deg2rad(deg))])
    lines = []
    for p in pair:
        xy = np.asarray(p) - O
        x = xy @ n
        y = xy @ (n[::-1] * [-1, 1])
        x1 = np.roll(x, -1)
        y1 = np.roll(y, -1)
        d = np.array(ds)[:, None]
        m, j = np.where((x > d) != (x1 > d))
        hits = y[j] + (d[m, 0] - x[j]) * (y1[j] - y[j]) / (x1[j] - x[j])
        lines.append((m, hits))
    out = []
    for k in range(len(ds)):
        w = np.sort(np.concatenate([h[m == k] for m, h in lines]))
        assert len(w) % 2 == 0
        runs = w.reshape(-1, 2)
        out.append(runs)
    return out


def merge(segments):
    out = []
    for a, b in sorted(segments):
        if b - a < 1e-8:
            continue
        if out and a <= out[-1][1] + 1e-8:
            out[-1][1] = max(b, out[-1][1])
        else:
            out.append([float(a), float(b)])
    return out


def ranges(pair, t):
    # Project the portions inside a strip onto the longitudinal axis.
    n = np.array([np.cos(np.deg2rad(t)), np.sin(np.deg2rad(t))])
    T = np.array([n, [-n[1], n[0]]])
    xy = np.vstack([(np.array(p) - O) @ T.T for p in pair])
    edge = chord(pair, t, np.r_[D - 2, D + 2])
    intervals = []
    probes = []
    for j, d in enumerate(D):
        y = np.r_[
            xy[abs(xy[:, 0] - d) <= 2 + 1e-9, 1],
            edge[j].ravel(),
            edge[j + len(D)].ravel(),
        ]
        y = np.unique(y)
        half = (y[1:] + y[:-1]) / 2
        intervals.append(list(zip(y[:-1], y[1:])))
        probes.extend(half)
    X = chord(pair, t + 90, probes)
    low = []
    high = []
    i = 0
    for d, rows in zip(D, intervals):
        L = []
        H = []
        for a, b in rows:
            runs = X[i]
            i += 1
            # Local tangent of the perpendicular line points in the negative normal direction.
            for l, r in runs:
                if -r <= d - 2 + 1e-8 and -l >= d + 2 - 1e-8:
                    L.append((a, b))
                if -r <= d + 2 + 1e-8 and -l >= d - 2 - 1e-8:
                    H.append((a, b))
        low.append(merge(L))
        high.append(merge(H))
    return low, high


def sizes(intervals):
    return np.array(
        [
            max([0.0] + [min(b, h) - max(a, l) for a, b in intervals])
            for l, h in [(0, 3000), (-3000, 0)]
        ]
    )


def truth(gt):
    rows = []
    ans = []
    gaps = []
    for k in labels:
        for deg in range(0, 360, 15):
            sets = [ranges(p[k], deg) for p in gt.values()]
            for i, d in enumerate(D):
                if d == 0 and deg >= 180:
                    continue
                lo = np.array([sizes(l[i]) for l, h in sets]).min(0)
                hi = np.array([sizes(h[i]) for l, h in sets]).max(0)
                j = lo.argmax()
                gap = lo[j] - hi[1 - j]
                if lo.min() >= 50 and gap >= 20:
                    rows.append([k, deg, int(d)])
                    ans.append("PN"[j])
                    gaps.append(gap)
                    break
    return rows, "".join(ans), gaps


def area(points):
    x, y = np.asarray(points).T
    return abs(x @ np.roll(y, 1) - y @ np.roll(x, 1)) / 2


def check_archive(path, gt):
    with ZipFile(path) as z:
        for suffix, expected in gt.items():
            shapes = json.loads(z.read(f"ring_annotations/F07b{suffix}.json"))["shapes"]
            rings = sorted([s["points"] for s in shapes], key=area)
            for k, j in zip(labels, [5, 19, 8, 3]):
                assert rings[j : j + 2] == expected[k]


def main():
    layers = read(root / "authoring/contours.json")
    if len(sys.argv) > 1:
        check_archive(sys.argv[1], layers)
    cells = {k: [] for k in labels}
    for data in layers.values():
        for k, (inner, outer) in data.items():
            cells[k].append(area(outer) - area(inner))
            p = np.array(probes["points"][k]) - O
            angle = np.degrees(np.arctan2(p[1], p[0])) - 90
            intervals = chord((inner, outer), angle, [0])[0]
            assert any(a < np.linalg.norm(p) < b for a, b in intervals)
    ranking = sorted(labels, key=lambda k: min(cells[k]))
    assert all(max(cells[i]) < min(cells[j]) for i, j in zip(ranking, ranking[1:]))
    cuts, choices, gaps = truth(layers)
    assert cuts == read(assets / "cuts.json")
    assert dict(order="".join(ranking), choices=choices) == read(root / "tests/gt.json")
    print(
        "Verified",
        len(cuts),
        "cuts, minimum conservative gap",
        min(gaps),
        "px. Areas",
        cells,
    )


if __name__ == "__main__":
    main()
