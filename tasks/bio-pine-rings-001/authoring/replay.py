"""Regrade the exact Astra submission and test no-image controls."""
from pathlib import Path
import hashlib, json, math, sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "tests"))
from evaluate import evaluate


def read(p):
    return json.loads(p.read_text())


assets = root / "environment/assets"
gt = read(root / "tests/gt.json")
record = read(root / "authoring/astra.json")
sha = lambda b: hashlib.sha256(b).hexdigest()
assert sha((root / "tests/gt.json").read_bytes()) == record["lock"]["gt"]
for name, h in record["session"]["inputs"].items():
    if name == "instruction.md":
        prompt = record["session"]["delivery"]
        assert sha(prompt.encode()) == h
        assert (
            prompt.replace(
                "supplied files and", "supplied files in `/workspace/` and"
            ).replace("`answer.json`", "`/workspace/answer.json`")
            == (root / name).read_text()
        )
    else:
        assert sha((assets / name).read_bytes()) == h
raw = record["submission"].encode()
assert sha(raw) == record["sha256"]
assert evaluate(raw, gt) == record["score"]
print("Astra xhigh", evaluate(raw, gt))
p = read(assets / "probes.json")
q = read(assets / "cuts.json")
# No image. Assume equal widths, so area increases with distance from pith.
ranking = "".join(
    sorted(p["points"], key=lambda k: math.dist(p["points"][k], p["center"]))
)
signs = ""
for label, t, _ in q:
    x, y = [a - b for a, b in zip(p["points"][label], p["center"])]
    angle = math.radians(t)
    signs += "P" if y * math.cos(angle) > x * math.sin(angle) else "N"
for title, z in [
    ("prompt only", dict(order="ABCD", choices="P" * 38)),
    ("geometry only", dict(order=ranking, choices=signs)),
]:
    res = evaluate(json.dumps(z).encode(), gt)
    assert res["reward"] == 0
    print(title, res)
for j in range(38):
    c = list(gt["choices"])
    c[j] = "N" if c[j] == "P" else "P"
    assert (
        evaluate(json.dumps(dict(order=gt["order"], choices="".join(c))).encode(), gt)[
            "reward"
        ]
        == 0
    )
