"""Perturb the local tracker without changing inputs, timing, scoring or the selected trial."""
from check import root, frames, meas, truth
from pathlib import Path
import sys

sys.path.insert(0, str(root / "solution"))
import solve as S
import numpy as np

log, images, refs = S.inputs(root / "environment/assets")
actual = [tuple(sorted(v)) for v in meas["contact"]]
original = S.cv.calcOpticalFlowPyrLK
for w in (17, 25):

    def variant(*args, **kwargs):
        kwargs["winSize"] = (w, w)
        return original(*args, **kwargs)

    S.cv.calcOpticalFlowPyrLK = variant
    z = S.estimate_flow(images, refs, frames, np.array(log["K"]), np.array(log["D"]))
    print("window", w, "frames with poses", len(z))
    if len(z) == len(frames):
        pred = S.links(log, z)
        a, ties = S.optimize(pred, len(log["caches"]))
        print(
            "contacts",
            sum(x == y for x, y in zip(pred, actual)),
            "top pair",
            a["pair"] if a else None,
            "reward",
            int(ties == 1 and a == truth),
            flush=True,
        )
S.cv.calcOpticalFlowPyrLK = original
