"""Exercise the offline shell entry points and exact endpoint grading."""

from copy import deepcopy
import importlib.util
from itertools import product, permutations
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


def check_decode_offsets(work, output, grader):
    """Exercise page-edge detection under small shifts in decoded channels."""
    spec = importlib.util.spec_from_file_location("oracle", ROOT / "solution/solve.py")
    oracle = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(oracle)
    decode = oracle.decode

    for offset in (-2, -1, 1, 2):
        def shifted(path, delta=offset):
            frames = decode(path).astype("int16")
            return (frames + delta).clip(0, 255).astype("uint8")

        oracle.decode = shifted
        output.write_text(json.dumps(oracle.solve(work)))
        assert grader.evaluate(output)["reward"] == 1, offset


def main(folder):
    work = folder / "workspace"
    log = folder / "log"
    shutil.copytree(ROOT / "environment/assets", work)
    env = dict(os.environ, VLE_WORKSPACE_DIR=str(work), VLE_LOG_DIR=str(log))
    output = work / "answer.json"
    gt = json.loads((ROOT / "tests/gt.json").read_text())
    spec = importlib.util.spec_from_file_location("grader", ROOT / "tests/evaluate.py")
    grader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(grader)

    def run(entry):
        subprocess.run(["bash", ROOT / entry], env=env, cwd=work, check=True)

    def check(expected):
        run("tests/test.sh")
        assert (log / "reward.txt").read_text().strip() == str(expected)
        assert json.loads((log / "report.json").read_text())["reward"] == expected

    def test(obj, want, valid=True):
        output.write_text(json.dumps(obj))
        result = grader.evaluate(output)
        assert result["reward"] == want and result["valid_format"] == valid, (
            obj,
            result,
        )

    check(0)
    run("solution/solve.sh")
    check(1)
    first = json.loads(output.read_text())
    print("Oracle:", first)
    for i, j in product(range(1, 4), repeat=2):
        candidate = dict(gt, match=f"A{i}+B{j}")
        test(candidate, int(candidate == gt))
    keys = list(gt["spine_mm"])
    for p in permutations(keys):
        test(
            dict(gt, spine_mm={k: gt["spine_mm"][v] for k, v in zip(keys, p)}),
            int(list(p) == keys),
        )
    for signs in product((1, -1), repeat=4):
        test(
            dict(gt, spine_mm={k: gt["spine_mm"][k][::i] for k, i in zip(keys, signs)}),
            1,
        )
    for k, j in product(keys, range(2)):
        for delta, result in [
            ([15, 20, 0], 1),
            ([15, 20, 1], 0),
            ([-25, 0, 0], 1),
            ([26, 0, 0], 0),
        ]:
            candidate = deepcopy(gt)
            point = candidate["spine_mm"][k][j]
            candidate["spine_mm"][k][j] = [x + y for x, y in zip(point, delta)]
            test(candidate, result)
        for val in [
            None,
            False,
            True,
            "123",
            1.25,
            float(gt["spine_mm"][k][j][0]),
            [],
            {},
        ]:
            candidate = deepcopy(gt)
            candidate["spine_mm"][k][j][0] = val
            test(candidate, 0, False)
        candidate = deepcopy(gt)
        candidate["spine_mm"][k][j] = candidate["spine_mm"][k][1 - j]
        test(candidate, 0)
    for k in keys:
        candidate = deepcopy(gt)
        del candidate["spine_mm"][k]
        test(candidate, 0, False)
        candidate = deepcopy(gt)
        candidate["spine_mm"][k][0].append(0)
        test(candidate, 0, False)
    for invalid in [None, 3, ["A3+B2"], "a3+b2", "A2+B4", "A1 + B1"]:
        test(dict(gt, match=invalid), 0, False)
    test(dict(gt, extra=True), 0, False)
    test(dict(gt, spine_mm=dict(gt["spine_mm"], other=[])), 0, False)
    raw = json.dumps(gt).encode()
    output.write_bytes(raw.ljust(4096))
    check(1)
    for data in [
        b"",
        b"not json",
        b"[]",
        b"null",
        b"{}",
        b'{"match":"A1+B2",' + raw[1:],
        raw[:-1] + b',"match":"A1+B2"}',
        raw.replace(b'"1":', b'"1":null,"1":'),
        raw + raw,
        raw.ljust(4097),
        b"\xff" + raw,
    ]:
        output.write_bytes(data)
        check(0)

    check_decode_offsets(work, output, grader)

    # Permute all clip indices cyclically, moving both members of the answer.
    for side in "AB":
        paths = [work / f"{side}{n}.mp4" for n in (1, 2, 3)]
        saved = [p.read_bytes() for p in paths]
        for i, p in enumerate(paths):
            p.write_bytes(saved[(i - 1) % 3])
    output.unlink()
    run("solution/solve.sh")
    changed = json.loads(output.read_text())
    expected = first["match"].translate(str.maketrans("123", "231"))
    assert changed == dict(first, match=expected)
    print(
        "PASS: oracle, nop, pair, 24 frame orders, 16 endpoint orders, boundaries, schema, file size and rename"
    )


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        main(Path(tmp))
