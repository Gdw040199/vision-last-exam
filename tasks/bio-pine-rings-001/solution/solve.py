"""F07b image oracle. Uses hand-estimated polar search guides, no saved contours."""
import sys
import json
from pathlib import Path
import cv2 as cv
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter as gf, gaussian_filter1d as gf1
from scipy.signal import find_peaks


def evidence(d, blur=2):
    """Green and normalized red/green transitions from latewood to earlywood."""
    _, green, red = d.transpose(2, 0, 1)

    def normalized(field):
        m = ("wrap", "reflect")
        v = gf(field, (blur, 2.5), order=(0, 1), mode=m)
        scale = gf(v * v, (7, 35), mode=m) ** 0.5
        return np.clip(v / (scale + 1e-6), -3, 3)

    return normalized(green) - 0.5 * normalized((red - green) / (red + green + 10))


def polar(root):
    o = json.load(open(root / "probes.json"))
    p = np.array(o["center"])
    u = np.array([o["points"][c] for c in "ABCD"]) - p
    a = np.round(np.rad2deg(np.arctan2(u[:, 1], u[:, 0]))).astype(int) % 360
    r = np.linalg.norm(u, axis=1)
    img = cv.imread(str(root / "scan.png"))
    ang = np.deg2rad(np.arange(360))[:, None]
    z = np.arange(830)
    data = cv.remap(
        img,
        np.float32(p[0] + z * np.cos(ang)),
        np.float32(p[1] + z * np.sin(ang)),
        cv.INTER_LINEAR,
    )
    return data.astype(float), r, a


def walk(F, guide, strength=0.0014, pen=0.22, w=42):
    mid = np.rint(guide).astype(int)
    grid = np.arange(-w, w + 1)
    R = mid[:, :, None] + grid
    J = F[np.arange(360)[None, :, None], R.clip(0, 829)] - strength * grid**2
    n, b, _ = J.shape
    steps = np.arange(-5, 6)
    val = -J[:, 0]
    H = []
    for i in range(1, b):
        P = np.stack([np.roll(val, t, axis=1) for t in steps])
        # Penalize derivative in physical radius.
        P += (
            pen
            * (steps[:, None, None] + (mid[:, i] - mid[:, i - 1])[None, :, None]) ** 2
        )
        H.append(steps[P.argmin(0)])
        val = P.min(0) - J[:, i]
        val[:, :5] = 1e6
        val[:, -5:] = 1e6
    x = val.argmin(1)
    path = [x]
    for h in H[::-1]:
        x = x - h[np.arange(n), x]
        path.append(x)
    return gf1(
        (np.stack(path[::-1], axis=1) - w + mid).astype(float), 2, axis=1, mode="wrap"
    )


def guide_ridge(F, r, theta):
    # Anchor a full turn at the first strong transition outside the innermost probe.
    peaks = find_peaks(F[theta], distance=10, height=0.6)[0]
    u = peaks[peaks > r + 6][0]
    dist = (np.arange(F.shape[1]) - u) ** 2
    cost = -F[theta] + 0.03005 * dist
    steps = np.arange(-8, 9)
    back = []
    for j in range(1, 361):
        opts = np.stack([np.roll(cost, k) for k in steps]) + 0.4 * steps[:, None] ** 2
        back.append(steps[opts.argmin(0)])
        cost = (
            opts.min(0)
            - F[(theta + j) % 360]
            + (0.03005 if j == 360 else 0.00005) * dist
        )
        cost[:8] = cost[-8:] = 1e6
    x = cost.argmin()
    path = []
    for step in reversed(back):
        x -= step[x]
        path.append(x)
    return np.roll(path[::-1], theta)


def broad(F, d, r, a):
    # Track D's outer edge first. A deforms partly with this ridge, partly with the rim.
    x = guide_ridge(F, r[3], a[3])
    bark = 829 - np.argmax((d.min(2) < 244)[:, ::-1], axis=1)
    b = gf1(np.minimum(bark, 790).astype(float), 7, mode="wrap")
    mid = 430 + 0.52 * (x - np.median(x)) + 0.18 * (b - np.median(b))
    lo, hi, inner = walk(F, np.stack([mid - 22, mid + 22, x - 70]), 0.003, 0.15, 40)
    return gf1(np.stack([lo, hi, inner, x]).reshape(2, 2, 360), 2, axis=-1, mode="wrap")


def narrow(F):
    # Approximate radii read on an unwrapped scan. Add anchors near the knot in C.
    def periodic(angles, radii):
        return CubicSpline([*angles, 360], [*radii, radii[0]], bc_type="periodic")(
            np.arange(360)
        )

    guide = np.stack(
        [
            periodic(
                range(0, 360, 30),
                [650, 665, 685, 695, 705, 705, 715, 730, 730, 695, 670, 650],
            ),
            periodic(
                [0, 45, 90, 135, 180, 225, 270, 300, 315, 330, 345],
                [500, 510, 530, 525, 530, 555, 530, 525, 485, 500, 510],
            ),
        ]
    )
    # Score both transitions jointly so narrow bands cannot collapse to one ridge.
    widths = np.arange(12, 29)
    scores = np.stack(
        [
            np.roll(F, k // 2, 1) + np.roll(F, k // 2 - k, 1) - 0.04 * (k - 20) ** 2
            for k in widths
        ]
    )
    center = walk(scores.max(0), guide, 0.015, 0.15, 38)
    best = scores[:, np.arange(360), np.rint(center).astype(int)].argmax(0)
    width = gf1(widths[best].astype(float), 3, axis=-1, mode="wrap")
    return np.stack([center - width / 2, center + width / 2], axis=1)


def area(poly):
    x, y = poly.T
    return abs(x @ np.roll(y, 1) - y @ np.roll(x, 1)) / 2


def compare(pair, deg, d):
    # Intersect both loops in tangent coordinates. Pair consecutive crossings by parity.
    angle = np.deg2rad(deg)
    n = np.array([np.cos(angle), np.sin(angle)])
    hits = []
    for xy in pair:
        x, y = xy @ n, xy @ np.array([-n[1], n[0]])
        x1, y1 = np.roll(x, -1), np.roll(y, -1)
        i = (x > d) != (x1 > d)
        hits.extend(y[i] + (d - x[i]) * (y1[i] - y[i]) / (x1[i] - x[i]))
    runs = np.sort(hits).reshape(-1, 2)
    pos = max([0.0] + [b - max(a, 0.0) for a, b in runs])
    neg = max([0.0] + [min(b, 0.0) - a for a, b in runs])
    if abs(pos - neg) < 1e-6:
        raise ValueError("unresolved cut")
    return "P" if pos > neg else "N"


def recover(root):
    d, r, a = polar(root)
    F = evidence(d)
    A, D = broad(F, d, r, a)
    B, C = narrow(F)
    phi = np.deg2rad(np.arange(360))
    rays = np.stack([np.cos(phi), np.sin(phi)], axis=1)
    bands = {k: v[..., None] * rays for k, v in zip("ABCD", (A, B, C, D))}
    for k, x, t in zip("ABCD", r, a):
        boundaries = np.linalg.norm(bands[k], axis=2)
        assert boundaries[0, t] < x < boundaries[1, t] and np.all(
            boundaries[0] < boundaries[1]
        )
    return bands


def solve(root):
    bands = recover(root)
    ranking = sorted(bands, key=lambda k: area(bands[k][1]) - area(bands[k][0]))
    cuts = json.loads((root / "cuts.json").read_text())
    choices = "".join(compare(bands[k], t, d) for k, t, d in cuts)
    return dict(order="".join(ranking), choices=choices)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    (root / "answer.json").write_text(json.dumps(solve(root)) + "\n")
