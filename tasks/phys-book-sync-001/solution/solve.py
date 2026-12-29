"""Image-only reference for this recording. The detector thresholds and regions are crop-specific."""
import json
import sys
import subprocess
from itertools import permutations
from pathlib import Path

import cv2 as cv
import numpy as np
from scipy.ndimage import gaussian_filter
from scipy.optimize import linear_sum_assignment


def decode(path):
    """Fix chroma expansion and rounding across FFmpeg SIMD implementations."""
    raw = subprocess.check_output(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-i",
            str(path),
            "-pix_fmt",
            "yuv420p",
            "-f",
            "rawvideo",
            "pipe:1",
        ],
        timeout=60,
    )
    # Ten 448x360 frames in planar 4:2:0. Duplicate each chroma sample
    # over its 2x2 block and use limited-range BT.601 integer arithmetic.
    frames = np.frombuffer(raw, np.uint8).reshape(10, 540, 448)
    y = frames[:, :360].astype(np.int32) - 16
    uv = frames[:, 360:].reshape(10, 2, 180, 224).astype(np.int32) - 128
    u, v = uv.repeat(2, axis=2).repeat(2, axis=3).transpose(1, 0, 2, 3)
    bgr = np.stack(
        [298 * y + 516 * u, 298 * y - 100 * u - 208 * v, 298 * y + 409 * v], axis=-1
    )
    return np.clip(bgr // 256, 0, 255).astype(np.uint8)


def spine_ends(frame, background, second_view):
    """Locate the two visible ends using the paper, page block and backdrop.

    This is tuned to the fixed crops and color balance of this recording.
    """
    y, x = np.indices(frame.shape[:2])
    blue, green, red = frame.astype(float).transpose(2, 0, 1)
    change = np.max(np.abs(frame.astype(float) - background), axis=2)
    # The lower end of the spine projects against the desk. Isolate
    # foreground paper and suppress the warmer arm and table.
    lower = (
        (230 <= x)
        & (x <= 358)
        & (110 <= y)
        & (y < 199)
        & (blue - red >= (-4 if second_view else -12))
        & (blue >= 70)
        & (red >= 45)
        & (change > 8)
    )
    cleaned = cv.morphologyEx(
        lower.astype(np.uint8), cv.MORPH_OPEN, np.ones((3, 3), np.uint8)
    )
    yy, xx = np.where(cleaned)
    # In B the lower edge of the cover slopes away from the spine.
    score = yy - 0.75 * xx if second_view else yy
    tip = score >= score.max() - 3
    bottom = (np.median(xx[tip]), np.median(yy[tip]))

    # The other end meets the bright, short page edge. In A this is its
    # lower terminus. In B it is normally the left terminus. When a bright
    # cover region joins it, use the upper left corner of the component.
    bright = (
        (233 <= x) & (x <= 380) & (41 <= y) & (y <= 162) & (frame.min(axis=2) > 213)
    )
    _, labels, stats, _ = cv.connectedComponentsWithStats(bright.astype(np.uint8))
    candidates = [
        i
        for i, (u, v, w, h, area) in enumerate(stats)
        if i and area >= 25 and h + w >= 28 and (not second_view or v < 140)
    ]
    best = max(candidates, key=lambda i: stats[i, cv.CC_STAT_AREA])
    u, v, w, h, _ = stats[best]
    if second_view and h > w:
        top = (u + min(w, 10) / 2, v + 2)
    else:
        yy, xx = np.where(labels == best)
        score = -xx + 0.2 * yy if second_view else yy
        tip = score >= score.max() - 2
        top = (np.median(xx[tip]), np.median(yy[tip]))
    return bottom, top


def triangulate(matrices, points):
    rows = np.vstack(
        [p[:2] - p[2] * np.asarray(xy)[:, None] for p, xy in zip(matrices, points)]
    )
    v = np.linalg.svd(rows)[-1][-1]
    xyz = v[:3] / v[3]
    if any(p[2] @ np.r_[xyz, 1] <= 0 for p in matrices):
        raise ValueError("point behind camera")
    return np.rint(1000 * xyz).astype(int).tolist()


def tips(frames, side):
    bg = np.median(frames, axis=0)
    q = []
    for v in frames:
        try:
            pt = spine_ends(v, bg, side)
        except (ValueError, IndexError):
            pt = [[np.nan] * 2] * 2
        q.append(pt)
    return np.array(q)


def aends(im, threshold=184):
    yy, xx = np.indices(im.shape[:2])
    a = (
        (im.min(2) > threshold)
        & (xx >= 215)
        & (xx < 360)
        & (yy > 29)
        & (yy < 169)
        & (xx + 0.7 * yy < 403)
    )
    m = cv.morphologyEx(
        a.astype("uint8"),
        cv.MORPH_CLOSE,
        cv.getStructuringElement(cv.MORPH_ELLIPSE, (11, 11)),
    )
    n, L, s, c = cv.connectedComponentsWithStats(m)
    p = [
        (int(z), i) for i, (x0, y0, w, h, z) in enumerate(s) if i and h > 35 and w > 20
    ]
    if not p:
        return None
    i = max(p)[1]
    q = (L == i) & a
    X = np.stack([xx[q], yy[q]], axis=-1)

    # printed spine slopes up to the right in the recovered first partial arc
    def ext(z):
        return np.median(X[z >= z.max() - 3], axis=0)

    return np.array([ext(yy[q] - xx[q]), ext(xx[q] - yy[q])])


def bends(im, threshold=167):
    yy, xx = np.indices(im.shape[:2])
    m = (
        (im.min(2) > threshold)
        & (xx >= 241)
        & (xx <= 422)
        & (yy >= 32)
        & (yy < 151)
        & (im[:, :, 0] > 190)
    )
    # estimate long, near-horizontal printed edge, permitting broken lettering
    a = cv.morphologyEx(
        m.astype("uint8"),
        cv.MORPH_CLOSE,
        cv.getStructuringElement(cv.MORPH_ELLIPSE, (13, 13)),
    )
    n, L, stats, c = cv.connectedComponentsWithStats(a)
    p = [
        (int(z), i)
        for i, (x0, y0, w, h, z) in enumerate(stats)
        if i and w >= 68 and 1.3 * h < w
    ]
    if not p:
        return None
    i = max(p)[1]
    q = (L == i) & m
    x, y = xx[q], yy[q]
    X = np.stack([x, y], -1)
    return np.array(
        [np.median(X[x <= x.min() + 3], 0), np.median(X[x >= x.max() - 3], 0)]
    )


def score(P, uv):
    if not np.isfinite(uv).all():
        return np.inf, None
    try:
        xyz = np.array([triangulate(P, pts) for pts in zip(*uv)])
    except (ValueError, np.linalg.LinAlgError):
        return np.inf, None
    err = []
    for cam, x in zip(P, uv):
        y = (xyz / 1000) @ cam[:, :3].T + cam[:, 3]
        err.extend((y[:, :2] / y[:, 2:] - x).ravel())
    return np.sqrt(np.mean(np.square(err))), xyz


def tables(P, a, b):
    x = tips(np.vstack(a), False).reshape(3, 10, 2, 2)[:, [0, 3, 7, 9]]
    y = tips(b, True)
    loss = np.full((3, 4, len(b), 2), np.inf)
    length = loss.copy()
    X = np.zeros((3, 4, len(b), 2, 2, 3))
    for i, j, k, s in np.ndindex(3, 4, len(b), 2):
        val, pts = score(P, np.array([x[i, j], y[k, :: 1 - 2 * s]]))
        if pts is not None:
            loss[i, j, k, s] = val
            X[i, j, k, s] = pts
            length[i, j, k, s] = abs(np.linalg.norm(pts[0] - pts[1]) - 190)
    return x, y, loss, length, X


def choose(L):
    sol = []
    i = np.arange(4)
    for k, cost in enumerate(L):
        v = np.min(cost, axis=-1)
        try:
            j = linear_sum_assignment(v)[1]
        except ValueError:
            continue
        sol.append((float(v[i, j].sum()), k, j, cost[i, j].argmin(-1)))
    return min(sol, key=lambda t: t[0])


def proj(p, G):
    y = G @ p[:, :3].T * 0.001 + p[:, 3]
    return y[..., :2] / y[..., 2:]


def norm(v):
    return v / np.linalg.norm(v)


def hinges(spine):
    a, b = spine
    n = norm(b - a)
    h = norm(np.cross(n, [1, 0, 0]))
    v = np.cross(n, h)
    t = np.deg2rad(np.arange(360))[:, None]
    delta = (np.cos(t) * h + np.sin(t) * v) * 140
    u = spine.mean(0) + np.array([-95.0, 95.0])[:, None] * n
    return np.concatenate([np.broadcast_to(u, (360, 2, 3)), u + delta[:, None, :]], 1)


def mask(img, bg, thr=20):
    b, g, r = img.astype(float).transpose(2, 0, 1)
    return (
        (np.max(abs(img.astype(float) - bg), axis=2) > thr)
        & (b > 80)
        & (b - r > -16)
        & (g > 65)
    )


def costs(P, images, bg, pool, thr=20, mode="dice"):
    total = []
    for i in range(2):
        m = mask(images[i], bg[i], thr)
        xys = np.rint(proj(P[i], pool)).astype("int32")
        # crop for calculation
        left, top = np.maximum([0, 0], xys.min((0, 1)) - 4)
        m = m[top : xys[:, :, 1].max() + 5, left : xys[:, :, 0].max() + 5].astype(
            "uint8"
        )
        arr = np.zeros_like(m)
        costs = []
        for p in xys - [left, top]:
            arr.fill(0)
            cv.fillConvexPoly(arr, p[[0, 1, 3, 2]].astype("int32"), 1)
            overlap = cv.countNonZero(arr & m)
            if mode == "dice":
                costs.append(overlap / (cv.countNonZero(arr) + cv.countNonZero(m) + 1))
            else:
                costs.append(
                    (2 * overlap - cv.countNonZero(arr)) / (1 + cv.countNonZero(m))
                )
        total.append(np.array(costs))
    return np.array(total)


def edgecost(P, images, pool, delta=6, blur=1.0):
    total = []
    for i in range(2):
        I = gaussian_filter(images[i].astype(float), (blur, blur, 0))
        p = proj(P[i], pool)

        def line(a, b):
            q, r = p[:, a], p[:, b]
            z = np.linspace(0.04, 0.96, 64)
            centers = (
                q[:, None, :] * (1 - z[None, :, None])
                + r[:, None, :] * z[None, :, None]
            )
            v = (r - q)[:, [1, 0]] * [-1, 1]
            v /= np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 0.01)
            grid = (
                centers[:, None, :, :]
                + v[:, None, None, :]
                * np.arange(-delta, delta + 1)[None, :, None, None]
            )
            patch = cv.remap(
                I, grid.reshape(-1, 64, 2).astype("f"), None, cv.INTER_LINEAR
            ).reshape(*grid.shape[:-1], 3)
            mag = np.linalg.norm(patch[:, 1:] - patch[:, :-1], axis=-1)
            return mag.max(1).clip(0, 65).mean(1)

        total.append(np.stack([line(0, 2), line(1, 3), line(2, 3)]))
    return np.stack(total)


def partial(P, a, b, exclude, used=()):
    Y = [bends(v) for v in b]
    V = []
    for i, seq in enumerate(a):
        if i == exclude:
            continue
        X = [aends(seq[l]) for l in (3, 7)]
        if any(y is None for y in X):
            continue
        d = np.full((2, len(b), 2), np.inf)
        g = {}
        for k, j, s in np.ndindex(d.shape):
            if j in used or Y[j] is None:
                continue
            e, pt = score(P, np.array([X[k], Y[j][:: 1 - 2 * s]]))
            if pt is not None:
                d[k, j, s] = (
                    e**2 + (0.15 * (np.linalg.norm(pt[0] - pt[1]) - 190)) ** 2
                )
                g[k, j, s] = pt
        r, t = linear_sum_assignment(d.min(2))
        V.append(
            (
                float(d.min(2)[r, t].sum()),
                i,
                t,
                np.array([g[k, j, d[k, j].argmin()] for k, j in zip(r, t)]),
            )
        )
    return min(V, key=lambda z: z[0])


def reconstruct(P, a, b):
    x, y, L, R, G = tables(P, a, b)
    v, i, ix, flip = choose(L**2 + (0.15 * R) ** 2)
    z, j, jx, H = partial(P, a, b, i, ix)
    bg = [np.median(np.vstack(a), axis=0), np.median(b, axis=0)]
    out = {}
    for nm, who, keys, fids, points in [
        ("two", j, [4, 8], jx, H),
        ("four", i, [1, 4, 8, 10], ix, G[i, np.arange(4), ix, flip]),
    ]:
        corners = []
        for l, k, sp in zip(keys, fids, points):
            im = [a[who, l - 1], b[k]]
            v = hinges(sp)
            ev = costs(P, im, bg, v).mean(0)
            extra = edgecost(P, im, v, 5).mean((0, 1))
            angle = np.argmax(ev + 0.01 * extra)
            corners.append(np.rint(v[angle]).astype(int).tolist())
        out[nm] = dict(a=int(who) + 1, b=(fids + 1).tolist(), corners_mm=corners)
    return out


def data(root):
    d = json.load(open(root / "cameras.json"))
    A = np.double(d["A"]) / 1e6
    B = np.double(d["B_axes"]) / 1e6
    ca = -1000 * np.linalg.solve(A[:, :3], A[:, 3])
    c = np.double(d["B_rough_mm"])
    a = np.array([decode(root / f"A{i}.mp4") for i in range(1, 4)])
    b = np.array([cv.imread(str(root / f"B{i:02}.png")) for i in range(1, 23)])
    return A, B, ca, c, a, b


def mats(A, B, c):
    return np.array([A, np.column_stack([B, -B @ c / 1000])])


def gettips(a, b):
    x = tips(np.vstack(a), False).reshape(3, 10, 2, 2)[:, [0, 3, 7, 9]]
    y = tips(b, True)

    def nonempty(pt):
        return np.full((2, 2), np.nan) if pt is None else pt

    u = np.array([[nonempty(aends(img)) for img in seq[[3, 7]]] for seq in a])
    v = np.array([nonempty(bends(img)) for img in b])
    return (x, y), (u, v)


def rays(P, x):
    v = np.concatenate([x, np.ones_like(x[..., :1])], -1) @ np.linalg.inv(P[:, :3]).T
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def loss(A, B, x, y, ds, weight=0.15):
    u = rays(A, x)[:, :, None, None, :, :]
    v = rays(B, np.stack([y, y[:, ::-1]], 1))[None, None]
    t = np.cross(u, v)
    t /= np.linalg.norm(t, axis=-1, keepdims=True)
    dot = (u * v).sum(-1)
    # For each pair of rays find closest points as a linear function of baseline.
    s = (u - dot[..., None] * v) / (1 - dot[..., None] ** 2)
    z = (dot[..., None] * u - v) / (1 - dot[..., None] ** 2)
    op = lambda x: (x.reshape(-1, 3) @ ds.T).reshape(*x.shape[:-1], len(ds))
    a = op(s)
    b = op(z)
    gap = op(t)
    length = np.sqrt(
        np.maximum(
            0,
            (a[..., 0, :] - a[..., 1, :]) ** 2
            + 2
            * a[..., 0, :]
            * a[..., 1, :]
            * (1 - (u[..., 0, :] * u[..., 1, :]).sum(-1)[..., None]),
        )
    )
    e = (gap * 380 / np.maximum(1, a + b)) ** 2
    f = e.mean(-2) + weight**2 * (length - 190) ** 2
    f[~np.isfinite(f)] = 1e12
    return f.min(3).transpose(3, 0, 1, 2)


def locate(A, B, ca, gridset, obs, weight=0.15):
    f, h = [loss(A, B, x, y, gridset - ca, weight) for x, y in obs]
    fits = []
    for g in range(len(gridset)):
        for i, j in permutations(range(3), 2):
            cost = np.vstack([f[g, i], h[g, j]])
            k = linear_sum_assignment(cost)[1]
            v = cost[np.arange(6), k].sum()
            if v < 1e10:
                fits.append((float(v), g, i + 1, j + 1, tuple((k + 1).tolist())))
    fits.sort()
    return fits


def search(A, B, ca, c, obs, w=0.15, step=10):
    pool = (
        np.stack(np.meshgrid(*([np.arange(-50, 51, step)] * 3)), -1).reshape(-1, 3) + c
    )
    for s in [5, 1]:
        F = locate(A, B, ca, pool, obs, w)
        # retain distinct local minima of the assignment search
        centers = []
        for item in F:
            p = pool[item[1]]
            if all(np.linalg.norm(p - q) > s * 6 for q in centers):
                centers.append(p)
            if len(centers) == 4:
                break
        move = np.stack(np.meshgrid(*([np.arange(-3, 4) * s] * 3)), -1).reshape(-1, 3)
        pool = np.unique(np.vstack([k + move for k in centers]), axis=0)
        pool = pool[(abs(pool - c) <= 50).all(1)]
    F = locate(A, B, ca, pool, obs, w)
    return pool[F[0][1]]


def answer(A, B, a, b, C):
    out = reconstruct(mats(A, B, C), a, b)
    out["mount_mm"] = np.rint(C).astype(int).tolist()
    return out


def extend(obs, amount):
    def adjust(u):
        d = u - u.mean(-2, keepdims=True)
        return u + amount * d / np.maximum(
            0.01, np.linalg.norm(d, axis=-1, keepdims=True)
        )

    return [(adjust(x), adjust(y)) for x, y in obs]


def calibrate(A, B, ca, c, obs, C, amount=1.0, w=0.15):
    # Fit scale along the initial direction to corrected endpoint separation.
    t = np.arange(0.90, 1.101, 0.001)
    grid = ca + t[:, None] * (C - ca)
    grid = grid[np.all(abs(grid - c) <= 50, axis=1)]
    f = locate(A, B, ca, grid, extend(obs, amount), w)
    return grid[f[0][1]]


def solve(root):
    A, B, ca, c, a, b = data(root)
    obs = gettips(a, b)
    C = search(A, B, ca, c, obs)
    q = calibrate(A, B, ca, c, obs, C)
    return answer(A, B, a, b, q)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    (root / "answer.json").write_text(json.dumps(solve(root)) + "\n")
