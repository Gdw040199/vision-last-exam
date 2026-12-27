"""Exercise the cue-ball JSON key checks through the public verifier entry point."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TASK = Path(__file__).resolve().parents[2]


class PredictionKeyTests(unittest.TestCase):
    def setUp(self):
        shots = json.loads((TASK / "tests/gt.json").read_text(encoding="utf-8"))["shots"]
        self.mapping = json.dumps(shots)
        self.valid = json.dumps({"shots": shots})

    def check(self, payload, expected):
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            (tmp / "answer.json").write_text(payload, encoding="utf-8")
            subprocess.run(
                ["bash", str(TASK / "tests/test.sh")],
                cwd=tmp,
                env=dict(os.environ, VLE_PYTHON=sys.executable,
                         VLE_WORKSPACE_DIR=directory, VLE_LOG_DIR=directory),
                capture_output=True, check=True,
            )
            report = json.loads((tmp / "report.json").read_text())
            self.assertEqual(report["valid_format"], bool(expected))
            self.assertEqual(report["reward"], expected)
            self.assertEqual(int((tmp / "reward.txt").read_text()), expected)

    def test_unique_escaped_keys(self):
        self.check(self.valid.replace('"shots"', r'"sh\u006fts"').replace('"1"', r'"\u0031"'), 1)

    def test_top_level_keys(self):
        good = '"shots":' + self.mapping
        for key in ('"shots"', r'"sh\u006fts"', '"shots "', r'"\tshots"', '"other"'):
            for fields in ((key + ':null', good), (good, key + ':null')):
                with self.subTest(key=key, valid_last=fields[-1] == good):
                    self.check('{' + ','.join(fields) + '}', 0)
        self.check('{' + good + ',' + good + '}', 0)

    def test_shot_ids(self):
        for key in ('"1"', r'"\u0031"', '" 1"', r'"1\u00a0"'):
            extra = key + ':null'
            for raw in ('{' + extra + ',' + self.mapping[1:],
                        self.mapping[:-1] + ',' + extra + '}'):
                with self.subTest(key=key, prefix=raw.startswith('{' + extra)):
                    self.check('{"shots":' + raw + '}', 0)


if __name__ == "__main__":
    unittest.main()
