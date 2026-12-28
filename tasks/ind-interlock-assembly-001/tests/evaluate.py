"""Offline, exact grading for the complete reconstruction."""
import json
from pathlib import Path
import stat
import sys


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate field")
    return obj


def grade(path, reference):
    try:
        if not stat.S_ISREG(path.lstat().st_mode):
            return {"reward": 0}
        with path.open("rb") as stream:
            data = stream.read(8193)
        if len(data) > 8192:
            return {"reward": 0}
        obj = json.loads(data.decode("utf-8"), object_pairs_hook=unique)
        if type(obj) is not dict or obj.keys() != reference.keys():
            return {"reward": 0}
        if type(obj["lengths"]) is not list or any(
            type(n) is not int for n in obj["lengths"]
        ):
            return {"reward": 0}
        if type(obj["order"]) is list:
            if len(obj["order"]) != 7 or not all(
                type(letter) is str and len(letter) == 1 for letter in obj["order"]
            ):
                return {"reward": 0}
            obj["order"] = "".join(obj["order"])
        correct = {key: obj[key] == value for key, value in reference.items()}
        return {"reward": int(all(correct.values())), "correct": correct}
    except (OSError, ValueError, RecursionError):
        return {"reward": 0}


if __name__ == "__main__":
    reference = json.loads(Path(__file__).with_name("gt.json").read_text())
    result = grade(Path(sys.argv[1]), reference)
    log = Path(sys.argv[2])
    (log / "report.json").write_text(json.dumps(result) + "\n")
    (log / "reward.txt").write_text(str(result["reward"]) + "\n")
