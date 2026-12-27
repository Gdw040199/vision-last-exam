"""Digitize the plot and compare finite drilling plans by acoustic propagation."""
from pathlib import Path
from itertools import permutations, product
import json
import numpy as np
from PIL import Image


def dots(image):
    rgb = np.asarray(Image.open(image).convert("RGB"))
    red = (rgb == [181, 55, 34]).all(2)
    # The zero lines are two pixels thick. Their first row marks zero.
    zero = np.flatnonzero((rgb == [139, 160, 168]).all(2).mean(1) > 0.5)[::2]
    ticks = np.flatnonzero((rgb == [186, 203, 209]).all(2).mean(1) > 0.5)
    scale = np.median(np.diff(ticks)) / 5
    cols = np.flatnonzero(red.sum(0) == 6)
    assert len(cols) == 345 and len(zero) == 2
    rows = np.array([np.flatnonzero(red[:, x]).reshape(2, 3)[:, 1] for x in cols])
    return ((zero - rows) / scale).T


def plans():
    xx = product(
        range(80, 111, 10),
        range(120, 151, 10),
        range(170, 201, 10),
        range(210, 241, 10),
    )
    dd = sorted(set(permutations([2.5, 3.0, 3.5, 3.5])))
    return np.asarray([(x, d) for x in xx for d in dd])


H = np.array([1.7, 1.3, 1.5, 1.4])


def predict(designs, f, opened, speed, loss, correction=1.27, heights=H, sealed=True):
    k = 2 * np.pi * f / (1000 * speed)

    def q(a):
        return k * (1 + (1 - 1j) * loss / (a * np.sqrt(f)))

    b = 2.0
    part = 1j * np.tan(0.61 * b * q(b)) + (k * b) ** 2 / 4
    # Use only the distinct segment lengths and local branch radii.
    x = designs[:, 0, :]
    gaps = np.diff(np.column_stack([np.zeros(len(x)), x, np.full(len(x), 287.5)]))
    lengths, idx = np.unique(gaps.ravel(), return_inverse=True)
    idx = idx.reshape(gaps.shape)
    tan = 1j * np.tan(lengths[:, None] * q(b))
    radii, ri = np.unique(designs[:, 1, :].ravel() / 2, return_inverse=True)
    ri = ri.reshape(x.shape)
    a = radii[:, None]
    yo = (a / b) ** 2 / (
        1j * np.tan((heights[opened - 1] + correction * a) * q(a)) + (k * a) ** 2 / 2
    )
    yc = [1j * (a / b) ** 2 * np.tan(k * h) * sealed for h in heights]
    result = []
    for i in range(0, len(x), 128):
        r = ri[i : i + 128]
        g = idx[i : i + 128]
        z = part
        for j in range(4, -1, -1):
            t = tan[g[:, j], None, :]
            z = (z + t) / (1 + z * t)
            if j:
                y = yc[j - 1][r[:, j - 1], None, :]
                if j == opened:
                    y = np.concatenate([y, yo[r[:, j - 1], None, :]], axis=1)
                z = z / (1 + z * y)
        result.append(20 * np.log10(abs(z)))
    return np.concatenate(result)


def cylinder(f, c, l, b=2):
    k = 2 * np.pi * f / (1000 * c)
    q = k * (1 + (1 - 1j) * l / (b * np.sqrt(f)))
    z = 1j * np.tan(0.61 * b * q) + (k * b) ** 2 / 4
    t = 1j * np.tan(436 * q)
    return 20 * np.log10(abs((z + t) / (1 + z * t)))


def calibration(y, b=2):
    trials = np.array(list(product(range(100, 301), range(7, 12))))
    axes = trials[:, 0, None] + trials[:, 1, None] * np.arange(len(y))
    C = np.arange(3420, 3461, 2) / 10
    L = np.arange(15, 21) / 10
    params = list(product(C, L))
    cols = np.array([((cylinder(axes, c, l, b) - y) ** 2).mean(1) for c, l in params])
    w, i = np.unravel_index(cols.argmin(), cols.shape)
    c, l = params[w]
    return axes[i], c, l


G = plans()


def curves(f, c, l):
    all5 = np.concatenate(
        [
            predict(G, f=f, speed=c, loss=l, opened=k)[:, 0 if k == 1 else 1 :]
            for k in range(1, 5)
        ],
        axis=1,
    )
    return np.stack([np.delete(all5, i, axis=1).max(1) for i in range(1, 5)])


def plan(i):
    k, j = divmod(int(i), len(G))
    return dict(
        never_opened=k + 1,
        centers_mm=G[j, 0].astype(int).tolist(),
        diameters_mm=G[j, 1].tolist(),
    )


def solve(image):
    a, b = dots(image)
    f, c, l = calibration(a)
    predictions = curves(f, c, l).reshape(-1, len(f))
    mse = np.mean((predictions - b) ** 2, axis=1)
    assert (mse == mse.min()).sum() == 1
    return dict(plan(int(mse.argmin())), start_hz=int(f[0]), step_hz=int(f[1] - f[0]))


if __name__ == "__main__":
    import sys

    work = Path(sys.argv[1])
    answer = solve(work / "plates.png")
    (work / "answer.json").write_text(json.dumps(answer) + "\n", encoding="utf-8")
