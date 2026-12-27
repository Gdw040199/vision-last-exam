"""Offline exact grading. Reject malformed data before comparison."""
import json
import stat
from decimal import Decimal, InvalidOperation
import sys
from pathlib import Path

LIMIT = 4096


def unique(pairs):
    value = dict(pairs)
    if len(value) != len(pairs):
        raise ValueError("duplicate key")
    return value


def schema(a):
    return (
        set(a) == {"start_hz", "step_hz", "never_opened", "centers_mm", "diameters_mm"}
        and all(type(a[k]) == int for k in ("start_hz", "step_hz", "never_opened"))
        and all(
            type(a[k]) == list
            and len(a[k]) == 4
            and all(type(v) in (Decimal, int) and 0 < v < 1000 for v in a[k])
            for k in ("centers_mm", "diameters_mm")
        )
    )


def parse(path):
    if not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError("regular file required")
    with path.open("rb") as f:
        data = f.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError("oversize")
    a = json.loads(data.decode("utf-8"), object_pairs_hook=unique, parse_float=Decimal)
    if type(a) != dict or not schema(a):
        raise ValueError("invalid schema")
    return a


def score(path):
    truth = json.loads(Path(__file__).with_name("gt.json").read_text())
    try:
        a = parse(path)
    except (
        InvalidOperation,
        OSError,
        ValueError,
        RecursionError,
        TypeError,
        OverflowError,
    ):
        return dict(valid_format=False, reward=0)
    return dict(valid_format=True, reward=int(a == truth))


if __name__ == "__main__":
    report = score(Path(sys.argv[1]))
    logs = Path(sys.argv[2])
    (logs / "report.json").write_text(json.dumps(report) + "\n")
    (logs / "reward.txt").write_text(str(report["reward"]) + "\n")
