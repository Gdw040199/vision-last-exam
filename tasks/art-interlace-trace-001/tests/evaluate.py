"""Grade six walks and their crossing pairs, offline."""
import json
from pathlib import Path
import stat
import sys


def unique(pairs):
    obj = dict(pairs)
    if len(pairs) != len(obj):
        raise ValueError("Duplicate key")
    return obj


def valid(x):
    if not isinstance(x, dict) or set(x) != {"exit", "visits", "partner"}:
        return False
    for field, n in [("exit", 6), ("visits", 6), ("partner", 178)]:
        if (
            type(x[field]) != list
            or len(x[field]) != n
            or any(type(i) != int for i in x[field])
        ):
            return False
    if (
        sorted(x["exit"]) != list(range(1, 7))
        or min(x["visits"]) < 0
        or sum(x["visits"]) != 178
    ):
        return False
    p = x["partner"]
    return all(1 <= j <= 178 and j != i and p[j - 1] == i for i, j in enumerate(p, 1))


def evaluate(path):
    gt = json.loads(Path(__file__).with_name("gt.json").read_text())
    invalid = {"valid_format": False, "reward": 0}
    try:
        if not stat.S_ISREG(path.lstat().st_mode):
            return invalid
        with path.open("rb") as stream:
            raw = stream.read(8193)
        if len(raw) > 8192:
            return invalid
        obj = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
        if not valid(obj):
            return invalid
    except (OSError, ValueError, RecursionError):
        return invalid
    return {"valid_format": True, "reward": int(obj == gt)}


if __name__ == "__main__":
    report = evaluate(Path(sys.argv[1]))
    logs = Path(sys.argv[2])
    (logs / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    (logs / "reward.txt").write_text(str(report["reward"]) + "\n")
