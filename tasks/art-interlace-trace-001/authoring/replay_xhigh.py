"""Verify the xhigh input hashes and rescore saved answers offline."""
from hashlib import sha256
import csv
from collections import Counter
import json
import os
from pathlib import Path
import subprocess
import tempfile


def main():
    record = json.loads(Path(__file__).with_name("xhigh.json").read_text())
    task = Path(__file__).resolve().parents[1]
    files = [task / "instruction.md", *(task / "environment/assets").iterdir()]
    hashes = {f.name: sha256(f.read_bytes()).hexdigest() for f in files}
    assert hashes == record["inputs_sha256"], "Task inputs have changed"

    verifier = record["verifier_sha256"]
    assert set(verifier) == {"test.sh", "evaluate.py", "gt.json"}
    for name, digest in verifier.items():
        assert sha256((task / "tests" / name).read_bytes()).hexdigest() == digest
    with Path(__file__).with_name("tool_events.csv").open(newline="") as f:
        events = list(csv.DictReader(f))
    run_ids = [t["run_id"] for t in record["trials"]]
    assert len(run_ids) == len(set(run_ids))
    assert set(run_ids) == {e["run_id"] for e in events}
    for trial in record["trials"]:
        rows = [e for e in events if e["run_id"] == trial["run_id"]]
        assert [int(e["sequence"]) for e in rows] == list(range(1, len(rows) + 1))
        if "tool_calls" in trial:
            assert Counter(e["tool"] for e in rows) == trial["tool_calls"]
            times = [float(e["elapsed_at_call_s"]) for e in rows]
            assert times == sorted(times) and 0 <= times[0] <= times[-1] <= trial["wall_seconds"] + 0.1
        else:
            assert len(rows) == trial["shell_invocations"]
            assert all(e["tool"] == "shell" and int(e["duration_ms"]) >= 0 for e in rows)
        assert trial["web_search"] == 0 and not trial["tool_network"]
        assert trial["inputs_intact"]
        label = trial["run_id"]
        if trial["report"] is None:
            assert trial["answer"] is None and trial["exit_code"] != 0
            print(label, "unscored", trial["status"])
            continue
        assert trial["status"] == "completed" and trial["exit_code"] == 0
        data = trial["answer"].encode("utf-8")
        assert sha256(data).hexdigest() == trial["answer_sha256"]
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            logs = work / "logs"
            (work / "answer.json").write_bytes(data)
            env = dict(os.environ, VLE_WORKSPACE_DIR=tmp, VLE_LOG_DIR=str(logs))
            subprocess.run(["bash", task / "tests/test.sh"], cwd=work, env=env, check=True)
            report = json.loads((logs / "report.json").read_text())
            assert report == trial["report"]
            assert (logs / "reward.txt").read_text().strip() == str(report["reward"])
            print(label, report)


if __name__ == "__main__":
    main()