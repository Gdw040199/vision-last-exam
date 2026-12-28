"""Recreate the blind files and physical records from an extracted TUM sequence and its official movie."""
from pathlib import Path
import numpy as np, cv2 as cv, sys, json, shutil, hashlib
from scipy.spatial.transform import Rotation, Slerp
from scipy.spatial.distance import cdist

source, movie, out = map(Path, sys.argv[1:])
assets = out / "environment/assets"
for p in (assets / "depth", out / "authoring"):
    p.mkdir(parents=True, exist_ok=True)
spec = json.loads(Path(__file__).with_name("design.json").read_text())


def series(kind):
    rows = np.loadtxt(source / (kind + ".txt"), dtype=str, comments="#")
    return rows[:, 0].astype(float), rows[:, 1]


rt, rgb = series("rgb")
dt, dep = series("depth")
g = np.loadtxt(source / "groundtruth.txt")


def poses(ids):
    t = rt[ids]
    assert min(t) >= g[0, 0] and max(t) <= g[-1, 0]
    rr = Slerp(g[:, 0], Rotation.from_quat(g[:, 4:]))(t).as_matrix()
    tr = np.column_stack([np.interp(t, g[:, 0], u) for u in g[:, 1:4].T])
    return rr, tr


survey = spec["survey"]
pulses = spec["pulses"]
frames = [u["frame"] for u in pulses]
assert not set(survey) & set(frames)
assert frames == sorted(set(frames))
shutil.copyfile(movie, assets / "scan.avi")
rr, tr = poses(survey)
log = dict(
    K=[[517.3, 0, 318.6], [0, 516.5, 255.3], [0, 0, 1]],
    D=[0.2624, -0.9531, -0.0054, 0.0026, 1.1633],
    times_s=(rt - rt[0]).round(6).tolist(),
    survey=[],
    caches=spec["caches"],
    pulses=pulses,
)
for frame, r, c in zip(survey, rr, tr):
    j = np.argmin(abs(dt - rt[frame]))
    name = f"depth/{frame:03d}.png"
    shutil.copyfile(source / dep[j], assets / name)
    log["survey"].append(
        dict(
            frame=frame,
            R=r.tolist(),
            C=c.tolist(),
            depth=name,
            depth_offset_s=round(float(dt[j] - rt[frame]), 6),
        )
    )
(assets / "log.json").write_text(json.dumps(log, indent=2) + "\n")
# Independent ground truth is only kept under authoring.
r, x = poses(frames)
points = x[:, None, :] + np.array([v["tips"] for v in pulses]) @ r.transpose(0, 2, 1)
dist = cdist(points.reshape(-1, 3), np.array(log["caches"]))
links = dist.argmin(1).reshape(-1, 2)
assert (links[:, 0] != links[:, 1]).all()
private = dict(
    frames=frames,
    contact=links.tolist(),
    source_times=rt[frames].tolist(),
    R=r.tolist(),
    C=x.tolist(),
)
(out / "authoring/measurements.json").write_text(json.dumps(private, indent=2) + "\n")
shutil.copyfile(source / "groundtruth.txt", out / "authoring/mocap.txt")
shutil.copyfile(source / "rgb.txt", out / "authoring/rgb.txt")
# Verify movie-to-sensor alignment against every decoded RGB frame in the original recording.
v = cv.VideoCapture(str(movie))
errs = []
for file in rgb:
    ok, f = v.read()
    assert ok
    ref = cv.imread(str(source / file), 0)
    errs.append(float(cv.absdiff(cv.cvtColor(f, cv.COLOR_BGR2GRAY), ref).mean()))
assert not v.read()[0] and max(errs) < 5
print("RGB frames", len(rt), "max mean absolute RGB-to-AVI luma error", max(errs))
print(
    "survey frames",
    len(survey),
    "non-survey pulses",
    len(frames),
    "motion-capture samples",
    len(g),
)
