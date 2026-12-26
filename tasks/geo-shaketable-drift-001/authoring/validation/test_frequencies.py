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
    for field in ("run_frequencies_hz", "resonance_runs"):
        yield field, json.dumps({**oracle, field: dict(oracle[field], other=2)}), 0
    yield "duplicate", raw.replace('"1":', '"1": 0, "1":'), 0
    yield "float ID", raw.replace('"medium_center": 1', '"medium_center": 1.0'), 0
    values = {**oracle["run_frequencies_hz"], "1": "VALUE"}
    pattern = json.dumps(dict(oracle, run_frequencies_hz=values))
    for token in ('"6.89"', "NaN", "1e9999", "6.689999999999999999", "7.090000000000000001"):
        yield token, pattern.replace('"VALUE"', token), 0
    for token in ("7", "6.69", "7.09", "709e-2"):
        yield token, pattern.replace('"VALUE"', token), 1


if __name__ == "__main__":
    unittest.main()
