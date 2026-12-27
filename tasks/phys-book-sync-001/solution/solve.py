"""Synchronize via motion over epipolar planes, then triangulate the spine."""

import json
from pathlib import Path
import sys

import cv2
import numpy as np


def unit(v):
    return v / np.linalg.norm(v)


def plane_bins(cameras):
    """Use a common angular coordinate about the line between camera centres."""
    matrices = [np.array(cameras[name], dtype=float) for name in "AB"]
    inverses = [np.linalg.inv(p[:, :3]) for p in matrices]
    a, b = [-m @ p[:, 3] for m, p in zip(inverses, matrices)]
    axis = unit(b - a)
    middle = sum(unit(m @ [223.5, 179.5, 1]) for m in inverses)
    up = unit(np.cross(axis, middle))
    forward = unit(np.cross(up, axis))
    # Pixel centres after a factor-of-two area downsample.
    y, x = np.indices((180, 224))
    pixels = np.stack([2 * x + 0.5, 2 * y + 0.5, np.ones_like(x)], axis=-1)
    for m in inverses:
        angle = np.arctan2(pixels @ (m.T @ up), pixels @ (m.T @ forward))
        yield np.clip(np.rint(angle * 160 + 250), 0, 500).astype(int).ravel()


def decode(path):
    video = cv2.VideoCapture(str(path))
    frames = []
    try:
        while True:
            ok, frame = video.read()
            if not ok:
                break
            frames.append(frame)
    finally:
        video.release()
    if len(frames) != 10:
        raise ValueError(f"Expected ten frames in {path}")

    return np.stack(frames)


def motion_profile(clip, bins):
    frames = [
        cv2.cvtColor(
            cv2.resize(f, (224, 180), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY
        )
        for f in clip
    ]
    profiles = []
    for first, second in zip(frames, frames[1:]):
        flow = cv2.calcOpticalFlowFarneback(
            first, second, None, 0.5, 3, 19, 3, 5, 1.2, 0
        )
        weights = np.maximum(np.linalg.norm(flow, axis=2) - 0.5, 0)
        hist = np.bincount(bins, weights=weights.ravel(), minlength=501)
        profiles.append(np.cumsum(hist / (hist.sum() + 1e-6)))
    return np.stack(profiles)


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
    cleaned = cv2.morphologyEx(
        lower.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)
    )
    yy, xx = np.where(cleaned)
    # In B the lower edge of the cover slopes away from the spine.
    score = yy - 0.75 * xx if second_view else yy
    tip = score >= score.max() - 3
    bottom = (np.median(xx[tip]), np.median(yy[tip]))

    # The other end meets the bright, short page edge. In A this is its
    # lower terminus. In B it is normally the left terminus. When a bright
    # cover region joins it, use the upper left corner of the component.
    # At 210, decoder rounding can join the page to the cover in frame 10.
    # Use the middle of the stable 211-215 range for these fixed clips.
    bright = (
        (233 <= x) & (x <= 380) & (41 <= y) & (y <= 162) & (frame.min(axis=2) > 213)
    )
    _, labels, stats, _ = cv2.connectedComponentsWithStats(bright.astype(np.uint8))
    candidates = [
        i
        for i, (u, v, w, h, area) in enumerate(stats)
        if i and area >= 25 and h + w >= 28 and (not second_view or v < 140)
    ]
    best = max(candidates, key=lambda i: stats[i, cv2.CC_STAT_AREA])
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


def reconstruct(groups, cameras, indices):
    observations = []
    for side, (clips, index) in enumerate(zip(groups, indices)):
        background = np.median(np.vstack(clips), axis=0)
        observations.append(
            [spine_ends(clips[index][i], background, side == 1) for i in (0, 3, 7, 9)]
        )
    matrices = [np.asarray(cameras[s], float) / 1e6 for s in "AB"]
    return {
        key: [triangulate(matrices, xy) for xy in zip(*pair)]
        for key, pair in zip(("1", "4", "8", "10"), zip(*observations))
    }


def solve(root):
    cv2.setNumThreads(1)
    cv2.ocl.setUseOpenCL(False)
    cameras = json.loads((root / "cameras.json").read_text())
    clips = []
    groups = []
    for side, bins in zip("AB", plane_bins(cameras)):
        clips.append([decode(root / f"{side}{i}.mp4") for i in range(1, 4)])
        groups.append([motion_profile(clip, bins) for clip in clips[-1]])
    # A mean 1-D transport cost, averaged across the nine aligned transitions.
    costs = np.array([[np.abs(a - b).mean() for b in groups[1]] for a in groups[0]])
    i, j = np.unravel_index(costs.argmin(), costs.shape)
    return {
        "match": f"A{i + 1}+B{j + 1}",
        "spine_mm": reconstruct(clips, cameras, (i, j)),
    }


if __name__ == "__main__":
    workspace = Path(sys.argv[1])
    (workspace / "answer.json").write_text(json.dumps(solve(workspace)) + "\n")
