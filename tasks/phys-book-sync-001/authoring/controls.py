"""Repeat the rough-mount and image-median SIFT controls using the public images."""
import sys
import json
from pathlib import Path
import numpy as np
import cv2 as cv

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root / "solution"), str(root / "tests")]
from solve import rays, data, answer
from evaluate import evaluate


def correspond(A, B, a, b):
    med = [np.median(t, axis=0).astype("uint8") for t in [np.vstack(a), b]]
    det = cv.SIFT_create(contrastThreshold=0.012)
    (u, g), (v, h) = [det.detectAndCompute(im, None) for im in med]
    matches = cv.BFMatcher().knnMatch(g, h, k=2)
    M = sorted(
        [
            (m.distance / z.distance, u[m.queryIdx].pt, v[m.trainIdx].pt)
            for m, z in matches
            if m.distance < 0.9 * z.distance
        ]
    )
    x = rays(A, np.array([m[1] for m in M]))
    y = rays(B, np.array([m[2] for m in M]))
    t = np.cross(x, y)
    t /= np.linalg.norm(t, axis=-1, keepdims=True)
    return M, t, med


A, B, ca, c, a, b = data(root / "environment/assets")
gt = json.load(open(root / "tests/gt.json"))
M, t, _ = correspond(A, B, a, b)


def assess(name, C):
    print(name, np.round(C, 1), flush=True)
    try:
        out = answer(A, B, a, b, C)
        print(evaluate(json.dumps(out).encode(), gt), flush=True)
    except Exception as e:
        print(repr(e))


def interval(r):
    z = np.stack([(c - 50 - ca) / r, (c + 50 - ca) / r])
    return z.min(0).max(), z.max(0).min()


# Upper baseline control with the true direction. The length is estimated using the cell only.
assess("rough", c)
truth = np.array(gt["mount_mm"]) - ca
u = truth / np.linalg.norm(truth)
L, H = interval(u)
print("true direction range", L, H)
assess("oracle midpoint", ca + u * (L + H) / 2)
for cut in [0.75, 0.9]:
    q = t[[r < cut for r, x, y in M]]
    v = np.cross(q[:, None], q[None, :]).reshape(-1, 3)
    v = v[np.linalg.norm(v, axis=1) > 1e-4]
    v /= np.linalg.norm(v, axis=1, keepdims=True)
    ds = np.array([interval(x) for x in v])
    keep = (ds[:, 1] >= ds[:, 0]) & (ds[:, 0] > 0)
    if not keep.any():
        print("no direction", cut)
        continue
    h = v[keep]
    mid = ds[keep].mean(-1)
    e = np.minimum(abs(q @ h.T) * 650, 5).sum(0)
    k = e.argmin()
    assess("SIFT median " + str(cut), ca + mid[k] * h[k])
