from pathlib import Path
import json, sys


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError
    return dict(pairs)


def evaluate(data, gt):
    fail = dict(valid=False, reward=0)
    try:
        if len(data) > 512:
            return fail
        a = json.loads(
            data.decode("utf8"),
            object_pairs_hook=unique,
            parse_constant=reject_constant,
        )
        if (
            type(a) != dict
            or set(a) != {"order", "choices"}
            or type(a["order"]) != str
            or sorted(a["order"]) != list("ABCD")
        ):
            return fail
        z = a["choices"]
        if type(z) != str or len(z) != 38 or set(z) - set("PN"):
            return fail
        return dict(
            valid=True,
            order_ok=a["order"] == gt["order"],
            correct=sum(x == y for x, y in zip(z, gt["choices"])),
            reward=int(a == gt),
        )
    except (ValueError, RecursionError, TypeError):
        return fail


def reject_constant(value):
    raise ValueError("nonstandard JSON constant")


def score(path):
    gt = json.loads(Path(__file__).with_name("gt.json").read_text())
    try:
        if not path.is_file() or path.is_symlink():
            return {"valid": False, "reward": 0}
        with path.open("rb") as stream:
            return evaluate(stream.read(513), gt)
    except OSError:
        return {"valid": False, "reward": 0}


if __name__ == "__main__":
    result = score(Path(sys.argv[1]))
    log = Path(sys.argv[2])
    (log / "report.json").write_text(json.dumps(result) + "\n")
    (log / "reward.txt").write_text(str(result["reward"]) + "\n")
