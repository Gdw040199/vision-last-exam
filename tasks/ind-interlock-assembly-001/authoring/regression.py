"""Verify shell entry points, malformed submissions and exact scoring."""
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import shutil

ROOT = Path(__file__).resolve().parents[1]


def run(work):
    env = dict(
        os.environ,
        VLE_WORKSPACE_DIR=str(work),
        VLE_LOG_DIR=str(work / "log"),
        VLE_PYTHON=sys.executable,
    )
    path = work / "answer.json"

    def check(value):
        subprocess.run(
            ["bash", str(ROOT / "tests/test.sh")], env=env, cwd=work, check=True
        )
        assert (work / "log/reward.txt").read_text().strip() == str(value)
        assert json.loads((work / "log/report.json").read_text())["reward"] == value

    shutil.copy(ROOT / "environment/assets/missing.png", work)
    check(0)
    # Label-order control with no image information: pack volumes in scan order.
    blocks = "".join(
        ch * n for ch, n in zip("0ABCDEFG", (16, 15, 16, 15, 16, 16, 15, 16))
    )
    rows = [blocks[i : i + 5] for i in range(0, 125, 5)]
    guess = dict(
        match=["1P", "2Q", "3R", "4S", "--", "5T", "6U"],
        layers=[rows[i : i + 5] for i in range(0, 25, 5)],
        wall="none",
        order="ABCDEFG",
        lengths=[5] * 7,
    )
    path.write_text(json.dumps(guess))
    check(0)
    path.unlink()
    subprocess.run(
        ["bash", str(ROOT / "solution/solve.sh")], env=env, cwd=work, check=True
    )
    check(1)
    ref = json.loads(path.read_text())
    raw = path.read_bytes()
    order = ref["order"]
    path.write_text(json.dumps({**ref, "order": list(order)}))
    check(1)
    path.write_bytes(raw.ljust(8192))
    check(1)
    bad = [
        raw.ljust(8193),
        b"",
        b"null",
        b"[]",
        b"{}",
        b"{",
        b"NaN",
        b"Infinity",
        b"\xff",
        b"[" * 3000 + b"]" * 3000,
    ]
    for field in ref:
        bad.append(json.dumps({k: v for k, v in ref.items() if k != field}).encode())
        bad.append(json.dumps({**ref, field: None}).encode())
        bad.append(json.dumps({**ref, field + " ": ref[field]}).encode())
        bad.append(('{"' + field + '":null,').encode() + raw[1:])
    bad.append(json.dumps({**ref, "extra": False}).encode())
    for field, value in [
        ("lengths", True),
        ("lengths", float(ref["lengths"][0])),
        ("lengths", -1),
        ("match", ref["match"][1]),
    ]:
        other = copy.deepcopy(ref)
        other[field][0] = value
        bad.append(json.dumps(other).encode())
    for field, value in [
        ("order", "A" * 7),
        ("order", list(order[::-1])),
        ("order", [order]),
        ("order", [order[:2], ""] + list(order[2:])),
        ("order", [False] + list(order[1:])),
        ("order", list(order) + [""]),
        ("order", list(order.lower())),
        ("order", list(order[:-1] + order[0])),
        ("wall", "none"),
        ("layers", ref["layers"][::-1]),
    ]:
        bad.append(json.dumps({**ref, field: value}).encode())
    for case in bad:
        path.write_bytes(case)
        check(0)
    path.unlink()
    path.symlink_to(ROOT / "tests/gt.json")
    check(0)
    print(f"Oracle, nop, size limit and {len(bad)+1} negative cases passed.")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as d:
        run(Path(d))
