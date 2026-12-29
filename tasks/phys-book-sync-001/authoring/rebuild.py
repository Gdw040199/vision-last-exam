"""Verify source indices, optical centre and (optionally) all 24 HO-Cap corners."""
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
import tarfile

import numpy as np
from scipy.spatial.transform import Rotation

root = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads(path.read_text())


def geometry(times):
    lab = Path(sys.argv[1])
    assert (
        hashlib.sha256(lab.read_bytes()).hexdigest()
        == "be3be5f9e5beacab45d75d996c96d3fc959a6d822e31e402214ca899342416e2"
    )
    with tarfile.open(lab) as f:
        r = np.load(
            BytesIO(f.extractfile("subject_6-20231025_111357.poses_o.npy").read())
        )[0, times]
    R = Rotation.from_quat(r[:, :4]).as_matrix()
    points = np.array(
        [[-70, -95, 0], [-70, 95, 0], [70, -95, 0], [70, 95, 0], [0, 0, 0]]
    )
    P = R @ points.T + r[:, 4:, None] * 1000
    return P.transpose(0, 2, 1)


src = read(root / "authoring/sources.json")
gt = read(root / "tests/gt.json")
camera = read(root / "environment/assets/cameras.json")
P = read(root / "authoring/calibration.json")
B = np.array(P["B"], float)
c = -1000 * np.linalg.solve(B[:, :3], B[:, 3])
assert P["A"] == camera["A"] and B[:, :3].tolist() == camera["B_axes"]
assert (100 * np.rint(c / 100)).tolist() == camera["B_rough_mm"]
assert np.rint(c).tolist() == gt["mount_mm"]
assert len(set(src["b"])) == 22
for i, start in enumerate(src["starts"], 1):
    hits = {
        j + 1: src["b"].index(start + 3 * j) + 1
        for j in range(10)
        if start + 3 * j in src["b"]
    }
    if not hits:
        assert i not in [gt[k]["a"] for k in ["two", "four"]]
        continue
    key = {2: "two", 4: "four"}[len(hits)]
    q = gt[key]
    assert list(hits) == {"two": [4, 8], "four": [1, 4, 8, 10]}[key]
    assert i == q["a"] and list(hits.values()) == q["b"]
    times = [start + 3 * (f - 1) for f in hits]
    print(key, times, hits)
    if len(sys.argv) > 1:
        xyz = geometry(times)[:, :4]
        assert np.array_equal(np.rint(xyz), q["corners_mm"])
        projected = xyz[0] @ np.array(P["A"])[:, :3].T * 0.001 + np.array(P["A"])[:, 3]
        y = projected[:, 1] / projected[:, 2]
        assert y[0] > y[1]
        print("Verified ordered corners and initial spine order")
