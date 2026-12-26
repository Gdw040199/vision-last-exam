"""Rebuild the 3D targets and cross-check visual estimates. Requires NumPy."""
from hashlib import sha256
from io import BytesIO
from itertools import product, combinations
import json
from pathlib import Path
import sys
import tarfile

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "environment/assets"
FRAMES = ("1", "4", "8", "10")
# Approximate end midpoints on the decoded frames, in pixels. These are a
# visual check only. The grader and the automated oracle never read them.
PIXELS = {
    "A": [
        [[262, 173], [349, 138]],
        [[282, 174], [318, 143]],
        [[300, 173], [295, 124]],
        [[308, 173], [273, 97]],
    ],
    "B": [
        [[251, 151], [322, 125]],
        [[272, 183], [290, 109]],
        [[283, 186], [286, 82]],
        [[278, 167], [291, 61]],
    ],
}
# G06_1 local frame, nominal 140 x 190 mm rectangle in the page midplane.
LOCAL = np.array([[-70, -95, 0], [-70, 95, 0]])
MEMBER = "subject_6-20231025_111357.poses_o.npy"
DIGEST = "be3be5f9e5beacab45d75d996c96d3fc959a6d822e31e402214ca899342416e2"


def rebuild(archive):
    from scipy.spatial.transform import Rotation

    if sha256(archive.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("Unexpected sequence_labels.tar")
    with tarfile.open(archive, "r") as tar:
        poses = np.load(BytesIO(tar.extractfile(MEMBER).read()), allow_pickle=False)[0]
    out = []
    for frame in FRAMES:
        row = poses[2054 + 3 * (int(frame) - 1)]
        xyz = Rotation.from_quat(row[:4]).apply(LOCAL) + row[4:] * 1000
        out.append(np.rint(xyz).astype(int))
    return np.stack(out)


def project(camera, points):
    q = points @ camera[:, :3].T / 1000 + camera[:, 3]
    assert np.all(q[..., 2] > 0)
    return q[..., :2] / q[..., 2:]


def triangulate(cams, a, b):
    matrix = np.vstack(
        [cam[:2] - np.array(pt)[:, None] * cam[2] for cam, pt in zip(cams, [a, b])]
    )
    v = np.linalg.svd(matrix)[-1][-1]
    result = np.rint(1000 * v[:3] / v[3])
    assert all(cam[2] @ np.r_[result / 1000, 1] > 0 for cam in cams)
    return result


def main():
    gt = json.loads((ROOT / "tests/gt.json").read_text())["spine_mm"]
    target = np.array([gt[k] for k in FRAMES])
    if len(sys.argv) > 1:
        assert np.array_equal(rebuild(Path(sys.argv[1])), target)
        print("All reference coordinates reproduced from poses")
    p = json.loads((ASSETS / "cameras.json").read_text())
    cams = np.array([p["A"], p["B"]], float) / 1e6
    for key, cam in zip("AB", cams):
        error = np.max(abs(project(cam, target) - PIXELS[key]))
        print(key, "maximum reprojection residual (px)", round(error, 3))
        assert error < 6
    # A static segment cannot match two different requested frames.
    separation = min(
        max(np.linalg.norm(a - b, axis=1))
        for a, v in combinations(target, 2)
        for b in (v, v[::-1])
    )
    print(
        "Smallest bottleneck distance between two segments (mm)", round(separation, 3)
    )
    assert separation > 50
    for radius in (0, 1, 2, 3):
        distances = []
        for a, b, t in zip(
            np.reshape(PIXELS["A"], (-1, 2)),
            np.reshape(PIXELS["B"], (-1, 2)),
            target.reshape(-1, 3),
        ):
            distances.append(
                max(
                    np.linalg.norm(triangulate(cams, a + d[:2], b + d[2:]) - t)
                    for d in product(range(-radius, radius + 1), repeat=4)
                )
            )
        worst = max(distances)
        print("Pixel perturbation", radius, "max endpoint error (mm)", round(worst, 3))
        if radius <= 2:
            assert worst <= 25


if __name__ == "__main__":
    main()
