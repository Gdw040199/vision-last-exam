import sys, json, math
from pathlib import Path


def strict(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("duplicate")
    return dict(pairs)


def numbers(x, n):
    return (
        type(x) == list
        and len(x) == n
        and all(type(k) == int and abs(k) <= 1000000 for k in x)
    )


def evaluate(raw, gt):
    fail = {"reward": 0, "valid": False}
    try:
        if len(raw) > 4096:
            return fail
        d = json.loads(
            raw.decode("utf8"), object_pairs_hook=strict, parse_constant=reject
        )
        if type(d) != dict or set(d) != set(gt):
            return fail
        a = []
        b = []
        out = {}
        if not numbers(d["mount_mm"], 3):
            return fail
        delta = sum((a - b) ** 2 for a, b in zip(d["mount_mm"], gt["mount_mm"]))
        reward = delta <= 625
        out["mount_error_mm"] = round(math.sqrt(delta), 4)
        for k, n in [("two", 2), ("four", 4)]:
            h = d[k]
            t = gt[k]
            if type(h) != dict or set(h) != set(t):
                return fail
            if (
                type(h["a"]) != int
                or h["a"] not in (1, 2, 3)
                or not numbers(h["b"], n)
                or not all(1 <= i <= 22 for i in h["b"])
            ):
                return fail
            v = h["corners_mm"]
            if type(v) != list or len(v) != n:
                return fail
            a.append(h["a"])
            b += h["b"]
            err = []
            for pts, key in zip(v, t["corners_mm"]):
                if (
                    type(pts) != list
                    or len(pts) != 4
                    or not all(numbers(x, 3) for x in pts)
                ):
                    return fail
                err.append(
                    [sum((x - y) ** 2 for x, y in zip(p, q)) for p, q in zip(pts, key)]
                )
            hits = sum(v <= 625 for row in err for v in row)
            hit = sum(x == y for x, y in zip(h["b"], t["b"]))
            out[k] = dict(
                clip=h["a"] == t["a"],
                stills=hit,
                points=hits,
                frames=sum(max(row) <= 625 for row in err),
                max_mm=round(math.sqrt(max(map(max, err))), 4),
            )
            reward &= h["a"] == t["a"] and hit == n and hits == 4 * n
        if len(set(a)) != 2 or len(set(b)) != 6:
            return fail
        return {"valid": True, "reward": int(reward), "details": out}
    except (ValueError, TypeError, RecursionError):
        return fail


def reject(value):
    raise ValueError("Invalid numeric constant")


def score(path):
    gt = json.loads(Path(__file__).with_name("gt.json").read_text())
    try:
        if path.is_file() and not path.is_symlink():
            with path.open("rb") as fh:
                return evaluate(fh.read(4097), gt)
    except OSError:
        pass
    return {"valid": False, "reward": 0}


if __name__ == "__main__":
    report = score(Path(sys.argv[1]))
    log = Path(sys.argv[2])
    (log / "report.json").write_text(json.dumps(report) + "\n")
    (log / "reward.txt").write_text(str(report["reward"]) + "\n")
