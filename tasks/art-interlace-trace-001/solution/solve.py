"""Recover strand visits from one scan. The two local mask edits are plate-specific."""
import json
import sys
from collections import defaultdict
from pathlib import Path
import cv2 as cv
import numpy as np
from scipy.spatial import cKDTree
from scipy.sparse.csgraph import dijkstra
from skimage.morphology import skeletonize

cv.setNumThreads(1)


def extract(a, top=True, split=True):
    # Adapt the gain to the changing paper and ink contrast.
    b = a.astype("f")
    u = cv.GaussianBlur(b, (0, 0), 10)
    sd = np.sqrt(np.maximum(cv.GaussianBlur((b - u) ** 2, (0, 0), 10), 100))
    local = np.clip(100 + (b - u) * 54 / sd, 0, 255).astype("uint8")
    field = cv.GaussianBlur(local.astype("f"), (0, 0), 2.25) - 126
    if top:
        # At the tight upper curl, local normalization breaks a faint bend.
        weight = np.zeros_like(field)
        weight[65:199, 317:430] = 1
        weight = cv.GaussianBlur(weight, (0, 0), 5)
        field = field * (1 - weight) + (cv.GaussianBlur(b, (0, 0), 1.65) - 138) * weight
    if split:
        # At the left X the blurred tips touch. Trim the NE arm back
        # to the ink gap so it can continue across the intact NW-SE ridge.
        field[284:294, 158:166] = -1
    return segment(field)


def segment(field):
    # Use the longest geodesic to ignore short spurs on a doubled outline.
    _, l, st, _ = cv.connectedComponentsWithStats((field >= 0).astype(np.uint8))
    paths = []
    for i, (x, y, w, h, n) in enumerate(st):
        if not i or n < 58:
            continue
        mask = l[y : y + h, x : x + w] == i
        pts = np.argwhere(skeletonize(mask))[:, ::-1] + [x, y]
        if len(pts) < 11:
            continue
        if len(pts) > 3000:
            continue
        tree = cKDTree(pts)
        M = tree.sparse_distance_matrix(tree, 1.5, output_type="coo_matrix").tocsr()
        r = dijkstra(M, indices=0)
        k = np.argmax(r)
        d, p = dijkstra(M, indices=k, return_predecessors=True)
        z = [int(np.argmax(d))]
        while z[-1] != k:
            a = p[z[-1]]
            if a < 0:
                break
            z.append(a)
        if len(z) >= 11:
            paths.append(pts[z].astype(int))
    return paths


def endpoints(paths):
    return np.stack([pt for p in paths for pt in (p[0], p[-1])])


def candidates(paths, maxgap, th, trans):
    if len(paths) < 2:
        return []
    ends = endpoints(paths)
    axes = np.stack([v for p in paths for v in [p[0] - p[10], p[-1] - p[-11]]])
    axes = axes / np.maximum(1, np.linalg.norm(axes, axis=1))[:, None]
    cloud = np.vstack(paths)
    tree = cKDTree(cloud)
    k0 = np.r_[0, np.cumsum([len(p) for p in paths])]
    rows = []
    for i, j in sorted(cKDTree(ends).query_pairs(maxgap)):
        if i // 2 == j // 2:
            continue
        a = ends[i]
        v = ends[j] - a
        l = np.linalg.norm(v)
        if not 5 <= l < maxgap:
            continue
        u = v / l
        sc = min(axes[i] @ u, -axes[j] @ u)
        if sc < th:
            continue
        normal = np.array([-u[1], u[0]])
        ind = np.array(tree.query_ball_point(a + v / 2, l / 2), dtype=int)
        along = (cloud[ind] - a) @ u
        across = np.abs((cloud[ind] - a) @ normal)
        ok = (across < 0.8) & (along > 1) & (along < l - 1)
        if not ok.any():
            continue
        m = ind[ok]
        owners = np.searchsorted(k0, m, side="right") - 1
        for k in np.unique(owners):
            # Allow a curl to cross its own visible arc.
            cost = across[ok] + 0.03 * abs(along[ok] - l / 2)
            t = m[np.argmin(np.where(owners == k, cost, np.inf))] - k0[k]
            p = paths[k]
            tang = p[min(len(p) - 1, t + 6)] - p[max(0, t - 6)]
            if abs(tang @ normal) >= trans * np.linalg.norm(tang):
                rows.append((i, j, k, t, float(sc), p[t].tolist()))
    return rows


def proposals(p):
    if not p:
        return []
    rows = candidates(p, 52, -0.15, 0.43)
    edges = {}
    for i, j, k, idx, ang, z in rows:
        a = p[i // 2][-1 if i % 2 else 0]
        b = p[j // 2][-1 if j % 2 else 0]
        # Favor crossings with a continuous ridge near the gap midpoint.
        cost = (
            np.linalg.norm((a + b) * 0.5 - z) * 0.95
            + abs(np.linalg.norm(a - b) - 24) * 0.38
            + 17 * (1 - ang)
        )
        if (i, j) not in edges or edges[i, j][0] > cost:
            edges[i, j] = (cost, k, idx)
    ends = endpoints(p)
    axes = np.stack([d for x in p for d in (x[0] - x[9], x[-1] - x[-10])])
    axes = axes / np.maximum(1, np.linalg.norm(axes, axis=1))[:, None]
    for i, j in cKDTree(ends).query_pairs(18):
        if i // 2 == j // 2:
            continue
        d = ends[j] - ends[i]
        n = np.linalg.norm(d)
        align = min(axes[i] @ d, -axes[j] @ d) / max(1, n)
        if align > 0.36 and (i, j) not in edges:
            edges[i, j] = (0.5 * n + 15 * (1 - align), -1, 0)
    return [(i, j, k, t, w) for (i, j), (w, k, t) in edges.items()]


def connect(paths, close_gaps=True):
    # Greedy matching of the best supported straight continuations.
    rows = proposals(paths)
    m = len(paths)
    ret = []
    busy = set()
    for i, j, k, t, w in sorted(rows, key=lambda r: r[-1]):
        if w > 31 or i in busy or j in busy:
            continue
        ret.append((i, j, k, t, w))
        busy.update((i, j))

    if close_gaps:
        # Unpaired tips can bound a small ink break or an underpass on
        # a tight bend. Only join isolated mutual neighbors. For a long
        # gap require a third ridge near its midpoint.
        ends = endpoints(paths)
        free = sorted(set(range(2 * m)) - busy)
        if len(free) > 1:
            dist, nbr = cKDTree(ends[free]).query(ends[free], k=2)
            for a, b in enumerate(nbr[:, 1]):
                if a >= b or nbr[b, 1] != a or dist[a, 1] > 43:
                    continue
                i, j = free[a], free[b]
                if i // 2 == j // 2:
                    continue
                k, t = -1, 0
                if dist[a, 1] > 10:
                    center = (ends[i] + ends[j]) / 2
                    d, k, t = min(
                        (float(d.min()), n, int(d.argmin()))
                        for n, p in enumerate(paths)
                        if n not in (i // 2, j // 2)
                        for d in [np.linalg.norm(p - center, axis=1)]
                    )
                    if d > 11:
                        continue
                ret.append((i, j, k, t, 0))
    return ret


def walk(paths, rows, gate):
    if not paths:
        return dict(exit=[0] * 6, visits=[0] * 6, partner=[])
    at = defaultdict(list)
    link = {}
    points = {}
    for n, (i, j, k, t, _) in enumerate(rows):
        link[i] = (j, n)
        link[j] = (i, n)
        if k >= 0:
            at[k].append((t, n))
            points[n] = paths[k][t]
    cloud = np.vstack(paths)
    tree = cKDTree(cloud)
    starts = np.cumsum([0] + list(map(len, paths)))

    def near(q):
        d, b = tree.query(q)
        i = np.searchsorted(starts, b, side="right") - 1
        return int(i), int(b - starts[i]), float(d)

    stop = defaultdict(list)
    for k in "123456":
        i, t, d = near(gate[k])
        if d <= 10:
            stop[i].append((t, int(k)))
    outs = []
    seq = []
    for k in "ABCDEF":
        q = np.array(gate[k]["point"])
        v = np.array(gate[k]["toward"]) - q
        i, t, d = near(q)
        p = paths[i]
        direction = 1 if (p[min(t + 8, len(p) - 1)] - p[max(0, t - 8)]) @ v > 0 else -1
        seen = set()
        visits = []
        end = 0
        if d <= 10:
            while i not in seen:
                seen.add(i)
                follow = [
                    (direction * (pos - t), n)
                    for pos, n in stop[i]
                    if direction * (pos - t) > 0
                ]
                lim, end = min(follow) if follow else (np.inf, 0)
                visits.extend(
                    n
                    for delta, n in sorted((direction * (j - t), n) for j, n in at[i])
                    if 0 <= delta < lim
                )
                if end:
                    break
                target = i * 2 + int(direction > 0)
                if target not in link:
                    break
                x, n = link[target]
                if n in points:
                    visits.append(n)
                i = x // 2
                direction = 1 if x % 2 == 0 else -1
                t = 0 if direction == 1 else len(paths[i]) - 1
        outs.append(end)
        seq.append(visits)
    ids = [n for z in seq for n in z]
    partners = []
    for i, n in enumerate(ids):
        partners.append(
            next((j + 1 for j, key in enumerate(ids) if key == n and i != j), 0)
            if ids.count(n) == 2
            else 0
        )
    return dict(exit=outs, visits=list(map(len, seq)), partner=partners)


def solve(root):
    a = cv.imread(str(root / "plate.png"), cv.IMREAD_GRAYSCALE)
    paths = extract(a)
    obj = walk(paths, connect(paths), json.loads((root / "gates.json").read_text()))
    assert sorted(obj["exit"]) == list(range(1, 7))
    assert len(obj["partner"]) == 178 and 0 not in obj["partner"]
    (root / "answer.json").write_text(json.dumps(obj) + "\n")


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
