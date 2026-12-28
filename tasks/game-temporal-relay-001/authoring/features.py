from pathlib import Path
import numpy as np, cv2 as cv, json

cv.setNumThreads(1)
K = np.array([[517.3, 0, 318.6], [0, 516.5, 255.3], [0, 0, 1.0]], float)
D = np.array([0.2624, -0.9531, -0.0054, 0.0026, 1.1633])


def detect(im, kind):
    g = im if im.ndim == 2 else cv.cvtColor(im, cv.COLOR_BGR2GRAY)
    obj = (
        cv.SIFT_create(nfeatures=1200, contrastThreshold=0.025)
        if kind == "sift"
        else cv.ORB_create(2200, fastThreshold=12)
    )
    k, d = obj.detectAndCompute(g, None)
    return np.array([pt.pt for pt in k], np.float32), d


def prepare(images, refs, kind="sift", K=K, D=D):
    ref = []
    for i, r, t, dep in refs:
        pix, d = detect(images[i], kind)
        xx, yy = np.rint(pix).astype(int).T
        z = dep[yy, xx].astype(float) / 5000
        keep = (z > 0.35) & (z < 5)
        norm = cv.undistortPoints(pix[:, None], K, D).reshape(-1, 2)
        q = np.column_stack((norm, np.ones(len(norm)))) * z[:, None]
        world = q @ r.T + t
        ref.append((i, d[keep], world[keep]))
    return ref


def findpose(g, i, ref, kind="sift", K=K, D=D, m=4):
    cv.setRNGSeed(374 + i)
    xy, q = detect(g, kind)
    if q is None:
        return None
    sel = sorted(ref, key=lambda v: abs(v[0] - i))[:m]
    matches = []
    for j, d, p in sel:
        mt = (
            cv.FlannBasedMatcher(dict(algorithm=1, trees=4), dict(checks=48))
            if kind == "sift"
            else cv.BFMatcher(cv.NORM_HAMMING)
        )
        for a, b in mt.knnMatch(q, d, k=2):
            if a.distance < (0.76 if kind == "sift" else 0.79) * b.distance:
                matches.append((a.queryIdx, p[a.trainIdx]))
    if len(matches) < 8:
        return None
    px = xy[[a for a, p in matches]].astype(float)
    world = np.asarray([p for a, p in matches])
    ok, v, t, sel = cv.solvePnPRansac(
        world,
        px,
        K,
        D,
        iterationsCount=500,
        reprojectionError=4.0,
        confidence=0.999,
        flags=cv.SOLVEPNP_EPNP,
    )
    if not ok or sel is None or len(sel) < 7:
        return None
    ix = sel.ravel()
    v, t = cv.solvePnPRefineLM(world[ix], px[ix], K, D, v, t)
    R = cv.Rodrigues(v)[0].T
    return R, (-R @ t.ravel()), len(ix), len(matches)
