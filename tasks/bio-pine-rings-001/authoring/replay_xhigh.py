"""Verify the xhigh input hashes and rescore saved answers offline."""
from hashlib import sha256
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

    for trial in record["trials"]:
        label = trial["model"] + " " + trial["session"]
        if trial["report"] is None:
            assert trial["answer"] is None
            print(label, "unscored", trial["status"])
            continue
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
