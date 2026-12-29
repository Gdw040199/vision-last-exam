"""Verify the blind inputs, regrade the recorded output and test scoring boundaries."""
from pathlib import Path
import hashlib, json, sys, copy

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "tests"))
from evaluate import evaluate


def read(p):
    return json.loads(p.read_text())


def digest(b):
    return hashlib.sha256(b).hexdigest()


record = read(root / "authoring/astra.json")
gt = read(root / "tests/gt.json")
assert digest((root / "tests/gt.json").read_bytes()) == record["lock"]["gt"]
for name, sha in record["trial"]["inputs"].items():
    if name == "instruction.md":
        prompt = record["trial"]["delivery"]
        assert digest(prompt.encode()) == sha
        assert (
            prompt.replace("`answer.json`", "`/workspace/answer.json`").replace(
                "Use only the supplied files.",
                "Use only the supplied files in `/workspace/`.",
            )
            == (root / name).read_text()
        )
    else:
        assert digest((root / "environment/assets" / name).read_bytes()) == sha
raw = record["submission"].encode()
assert digest(raw) == record["answer_sha"]
result = evaluate(raw, gt)
assert result == record["result"]
print("Astra", result)


def check(q, expected):
    assert evaluate(json.dumps(q).encode(), gt)["reward"] == expected


check(gt, 1)
for delta, ok in [(25, 1), (26, 0)]:
    q = copy.deepcopy(gt)
    q["mount_mm"][0] += delta
    check(q, ok)
    for part in ["two", "four"]:
        for i in range(len(gt[part]["b"])):
            for j in range(4):
                q = copy.deepcopy(gt)
                q[part]["corners_mm"][i][j][0] += delta
                check(q, ok)
            q = copy.deepcopy(gt)
            q[part]["b"][i] = 2
            check(q, 0)
            q = copy.deepcopy(gt)
            v = q[part]["corners_mm"][i]
            v[0], v[1] = v[1], v[0]
            check(q, 0)
# Two deterministic controls without media. Use arbitrary non-overlapping IDs,
# then additionally use the rough centre from the calibration sidecar.
for c in [[0, 0, 0], read(root / "environment/assets/cameras.json")["B_rough_mm"]]:
    q = dict(mount_mm=c)
    for name, i, b in [("two", 1, [1, 2]), ("four", 2, [3, 4, 5, 6])]:
        q[name] = dict(a=i, b=b, corners_mm=[[[0, 0, 0]] * 4] * len(b))
    check(q, 0)
print("Boundary, order, still-ID and no-media checks passed")
