"""Offline regrading of completed trials using the task's verifier."""

import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    runs = json.loads((HERE / "runs.json").read_text())
    for key, name in (
        ("image", "environment/assets/missing.png"),
        ("instruction", "instruction.md"),
        ("verifier", "tests/evaluate.py"),
        ("reference", "tests/gt.json"),
    ):
        assert digest(ROOT / name) == runs[key + "_sha256"]
    assert digest(HERE / "astra-prompt.txt") == runs["astra"]["prompt_sha256"]
    with (HERE / "tool_events.csv").open() as f:
        events = list(csv.DictReader(f))
    for trial in ("astra", "opus"):
        data = runs[trial]
        seq = [int(row["index"]) for row in events if row["trial"] == trial]
        assert seq == list(range(1, data["commands"] + 1))
        if "grade" not in data:
            print(trial, "unscored")
            continue
        answer = HERE / (trial + ".json")
        assert digest(answer) == data["reply_sha256"]
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(
                [sys.executable, "-I", ROOT / "tests/evaluate.py", answer, d],
                check=True,
            )
            report = json.loads((Path(d) / "report.json").read_text())
            assert data["grade"] == report
            print(trial, report)


if __name__ == "__main__":
    main()
