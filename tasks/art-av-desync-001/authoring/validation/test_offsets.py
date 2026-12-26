"""Exercise the task's numeric input and inclusive limits through tests/test.sh."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TASK = Path(__file__).resolve().parents[2]


def reject_constant(value):
    raise ValueError(value)


class TestMeasurements(unittest.TestCase):
    def test_grading(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            logs = work / "logs"
            env = dict(os.environ, VLE_WORKSPACE_DIR=tmp, VLE_LOG_DIR=str(logs),
                       VLE_PYTHON=sys.executable)
            answer = work / "answer.json"
            subprocess.run(["bash", TASK / "solution/solve.sh"], env=env, check=True)
            oracle = json.loads(answer.read_text())
            for case, raw, expected in cases(oracle):
                with self.subTest(case=case):
                    answer.write_text(raw)
                    subprocess.run(["bash", TASK / "tests/test.sh"], env=env,
                                   check=True, stdout=subprocess.PIPE)
                    self.assertEqual((logs / "reward.txt").read_text().strip(), str(expected))
                    report = json.loads((logs / "report.json").read_text(),
                                        parse_constant=reject_constant)
                    self.assertEqual(report["reward"], expected)


def cases(oracle):
    raw = json.dumps(oracle)
    yield "oracle", raw, 1
    yield "extra field", json.dumps(dict(oracle, other=1)), 0
    offsets = oracle["offsets_ms"]
    yield "extra clip", json.dumps({"offsets_ms": dict(offsets, clip_7=0)}), 0
    yield "duplicate", raw.replace('"clip_3":', '"clip_3": 200, "clip_3":'), 0
    pattern = json.dumps({"offsets_ms": dict(offsets, clip_3="VALUE")})
    for token in ("true", "false", '"0"', "NaN", "1e9999",
                  "40.000000000000000001", "-40.000000000000000001"):
        yield token, pattern.replace('"VALUE"', token), 0
    for token in ("40", "-4e1", "0.125"):
        yield token, pattern.replace('"VALUE"', token), 1
    yield "finite MAE", json.dumps({"offsets_ms": dict.fromkeys(offsets, 1e308)}), 0


if __name__ == "__main__":
    unittest.main()
