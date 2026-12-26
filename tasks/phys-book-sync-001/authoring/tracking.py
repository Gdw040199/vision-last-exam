"""Tracking baseline with the true pair and two manually supplied initial points."""
import cv2
import json
import numpy as np
from trajectory import ASSETS, ROOT, FRAMES, PIXELS, triangulate


def track(clip, initial, width):
    points = np.array(initial, dtype=np.float32)
    output = [points]
    for left, right in zip(clip, clip[1:]):
        points, _, _ = cv2.calcOpticalFlowPyrLK(
            left, right, points, None, winSize=(width, width), maxLevel=3
        )
        output.append(points)
    return np.array(output)[[0, 3, 7, 9]]


def main():
    gt = json.loads((ROOT / "tests/gt.json").read_text())
    target = np.array([gt["spine_mm"][k] for k in FRAMES])
    # Upper bound for simple end-to-end interpolation: supply the true
    # first and last segments with the correct endpoint identities.
    f = (np.array(FRAMES, dtype=int) - 1)[:, None, None] / 9
    linear = np.rint(target[0] * (1 - f) + target[-1] * f)
    print("Linear interpolation errors (mm)", np.round(np.linalg.norm(linear - target, axis=2),1))
    mats = json.loads((ASSETS / "cameras.json").read_text())
    cams = np.array([mats[k] for k in "AB"], float) / 1e6
    videos = []
    for clip in gt["match"].split("+"):
        cap = cv2.VideoCapture(str(ASSETS / (clip + ".mp4")))
        frames = []
        while True:
            ok, img = cap.read()
            if not ok:
                break
            frames.append(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY))
        cap.release()
        assert len(frames) == 10
        videos.append(frames)
    for w in (7, 11, 15, 19, 25, 31):
        points = [track(v, PIXELS[k][0], w) for v, k in zip(videos, "AB")]
        est = np.array(
            [[triangulate(cams, x, y) for x, y in zip(a, b)] for a, b in zip(*points)]
        )
        errors = np.linalg.norm(est - target, axis=-1)
        print(
            "LK",
            w,
            "correct segments",
            int((errors <= 25).all(1).sum()),
            "of 4, worst mm",
            round(errors.max(), 1),
        )


if __name__ == "__main__":
    main()
