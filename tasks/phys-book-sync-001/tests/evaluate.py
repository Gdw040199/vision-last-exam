"""Offline binary grading for the synchronized pair and four 3D spine segments."""

import json
from pathlib import Path
import re
import stat
import sys


def unique(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("duplicate key")
    return data


def parse(path):
    if not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError("expected regular file")
    with path.open("rb") as stream:
        data = stream.read(4097)
    if len(data) > 4096:
        raise ValueError("answer too large")
    answer = json.loads(data.decode("utf-8-sig"), object_pairs_hook=unique)
    if type(answer) is not dict or set(answer) != {"match", "spine_mm"}:
        raise ValueError("expected match and spine_mm")
    label = answer["match"]
    if type(label) is not str or not re.fullmatch(r"A[123]\+B[123]", label):
        raise ValueError("invalid pair")
    segments = answer["spine_mm"]
    if type(segments) is not dict or set(segments) != {"1", "4", "8", "10"}:
        raise ValueError("expected the four requested frames")
    for segment in segments.values():
        if type(segment) is not list or len(segment) != 2:
            raise ValueError("expected two endpoints")
        for point in segment:
            if (
                type(point) is not list
                or len(point) != 3
                or any(type(x) is not int for x in point)
            ):
                raise ValueError("expected integer world coordinates")
    return answer


def fits(points, reference):
    # The order is free. Require a bijection and compare squared integer
    # distances to keep both sides of the inclusive boundary exact.
    return any(
        all(
            sum((x - y) ** 2 for x, y in zip(p, q)) <= 25**2
            for p, q in zip(candidate, reference)
        )
        for candidate in (points, points[::-1])
    )


def evaluate(path):
    gt = json.loads(Path(__file__).with_name("gt.json").read_text())
    try:
        answer = parse(path)
    except (OSError, ValueError, RecursionError):
        return {"valid_format": False, "reward": 0}
    matched = answer["match"] == gt["match"]
    hits = sum(
        fits(answer["spine_mm"][key], ref) for key, ref in gt["spine_mm"].items()
    )
    return {
        "valid_format": True,
        "correct_pair": matched,
        "correct_segments": hits,
        "reward": int(matched and hits == 4),
    }


if __name__ == "__main__":
    report = evaluate(Path(sys.argv[1]))
    log = Path(sys.argv[2])
    (log / "report.json").write_text(json.dumps(report) + "\n")
    (log / "reward.txt").write_text(str(report["reward"]) + "\n")
