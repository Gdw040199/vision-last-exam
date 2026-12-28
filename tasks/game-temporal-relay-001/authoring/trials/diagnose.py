"""Post-run motion diagnostic only. Does not construct or grade any model answer."""
import math, json
from pathlib import Path

p = Path(__file__).resolve().parent


def load(f):
    return json.loads((p / f).read_text())


log = load("../../environment/assets/log.json")
gt = load("../measurements.json")
assert gt["frames"] == [r["frame"] for r in log["pulses"]]


def score(points):
    hit = 0
    gaps = []
    bad = []
    for i, (r, target) in enumerate(zip(log["pulses"], gt["contact"]), 1):
        if str(i) not in points:
            gaps.append(i)
            continue
        obs = points[str(i)]

        def nearest(tip):
            y = [
                c + sum(a * b for a, b in zip(row, tip))
                for c, row in zip(obs["C"], obs["R"])
            ]
            return min(
                range(len(log["caches"])), key=lambda j: math.dist(y, log["caches"][j])
            )

        if sorted(map(nearest, r["tips"])) == sorted(target):
            hit += 1
        else:
            bad.append(i)
    return dict(correct=hit, unavailable=gaps, incorrect=bad)


k = load("opus/poses_klt.json")
s = load("opus/poses_persurvey.json")
print("KLT only", score(k))
print("Per-survey only", score(s))
print("Post-run diagnostic, KLT first with per-survey fallback", score({**s, **k}))
