"""Recover the relay path from the released inputs and evaluate the outages."""
import cv2 as cv, numpy as np
from pathlib import Path
import itertools as it, json, sys
from collections import Counter

cv.setNumThreads(1)


def inputs(work):
    log = json.loads((work / "log.json").read_text())
    cap = cv.VideoCapture(str(work / "scan.avi"))
    a = []
    while True:
        ok, z = cap.read()
        if not ok:
            break
        a.append(cv.cvtColor(z, cv.COLOR_BGR2GRAY))
    cap.release()
    assert len(a) == len(log["times_s"])
    refs = [
        (
            u["frame"],
            np.array(u["R"]),
            np.array(u["C"]),
            cv.imread(str(work / u["depth"]), cv.IMREAD_UNCHANGED),
        )
        for u in log["survey"]
    ]
    return log, a, refs


def estimate_flow(images, refs, frames, K, D):
    pool = {i: [] for i in frames}
    for u, (a0, rot, X, dep) in enumerate(refs):
        corners = cv.goodFeaturesToTrack(
            images[a0],
            1500,
            0.004,
            7,
            mask=((dep > 1800) & (dep < 23000)).astype("uint8"),
            blockSize=5,
        ).reshape(-1, 2)
        x, y = np.round(corners).astype(int).T
        z = dep[y, x].astype("f") / 5000.0
        q = cv.undistortPoints(corners[:, None], K, D).reshape(-1, 2)
        world = (np.column_stack([q, np.ones(len(z))]) * z[:, None]) @ rot.T + X
        for dr in (1, -1):
            p = corners
            pts = world
            ix = u + dr
            end = (
                refs[ix][0]
                if 0 <= ix < len(refs)
                else (0 if dr < 0 else len(images) - 1)
            )
            for j in range(a0 + dr, end + dr, dr):
                if len(p) < 10:
                    break
                prev = images[j - dr]
                now = images[j]
                b, m, _ = cv.calcOpticalFlowPyrLK(
                    prev, now, p, None, winSize=(21, 21), maxLevel=3
                )
                c, s, _ = cv.calcOpticalFlowPyrLK(
                    now, prev, b, None, winSize=(21, 21), maxLevel=3
                )
                keep = (
                    (m[:, 0] == 1)
                    & (s[:, 0] == 1)
                    & (np.linalg.norm(c - p, axis=1) < 0.9)
                    & (b[:, 0] >= 5)
                    & (b[:, 0] < 635)
                    & (b[:, 1] >= 5)
                    & (b[:, 1] < 475)
                )
                pts = pts[keep]
                p = b[keep]
                if j in pool and len(p) >= 8:
                    pool[j].append((pts, p.copy()))
    results = {}
    for i, cs in pool.items():
        if not cs:
            continue
        obj = np.vstack([c[0] for c in cs])
        pix = np.vstack([c[1] for c in cs]).astype(float)
        cv.setRNGSeed(131 + int(i))
        ok, rv, t, inl = cv.solvePnPRansac(
            obj,
            pix,
            K,
            D,
            iterationsCount=500,
            reprojectionError=4.0,
            confidence=0.999,
            flags=cv.SOLVEPNP_EPNP,
        )
        if not ok or len(inl) < 7:
            continue
        h = inl.ravel()
        rv, t = cv.solvePnPRefineLM(obj[h], pix[h], K, D, rv, t)
        R = cv.Rodrigues(rv)[0].T
        results[i] = (R, -R @ t.ravel(), len(h), len(obj))
    return results


def links(log, poses):
    xyz = np.array(log["caches"])
    rows = []
    for pulse in log["pulses"]:
        R, C = poses[pulse["frame"]][:2]
        points = np.array(pulse["tips"]) @ R.T + C
        rows.append(
            tuple(
                sorted(
                    map(int, np.linalg.norm(points[:, None] - xyz, axis=2).argmin(1))
                )
            )
        )
    return rows


def replay(edges, n, skip=()):
    states = [1 << i for i in range(n)]
    for i, (u, v) in enumerate(edges, 1):
        if i not in skip:
            states[u] = states[v] = states[u] | states[v]
    return states


def optimize(edges, n):
    freq = Counter(edges)
    full = replay(edges, n)
    safe = [
        i
        for i, e in enumerate(edges, 1)
        if freq[e] > 1 and replay(edges, n, (i,)) == full
    ]
    best = -1
    answer = None
    ties = 0
    for a, b in it.combinations(safe, 2):
        if len(set(edges[a - 1] + edges[b - 1])) < 4:
            continue
        damaged = replay(edges, n, (a, b))
        delta = [x & ~y for x, y in zip(full, damaged)]
        lost = sum(v.bit_count() for v in delta)
        if lost > best:
            best = lost
            ties = 1
            answer = dict(
                counts=[v.bit_count() for v in full],
                pair=[a, b],
                missing=[
                    [i, j] for i, v in enumerate(delta) for j in range(n) if v >> j & 1
                ],
            )
        elif lost == best:
            ties += 1
    return answer, ties


def solve(work):
    log, images, refs = inputs(work)
    poses = estimate_flow(
        images,
        refs,
        [v["frame"] for v in log["pulses"]],
        np.array(log["K"]),
        np.array(log["D"]),
    )
    ans, ties = optimize(links(log, poses), len(log["caches"]))
    assert ties == 1
    return ans


if __name__ == "__main__":
    work = Path(sys.argv[1])
    (work / "answer.json").write_text(json.dumps(solve(work), indent=2) + "\n")
