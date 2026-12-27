"""Exercise the actual shell grader, stored responses, and malformed inputs."""
from pathlib import Path
import hashlib, json, os, subprocess, tempfile

root = Path(__file__).resolve().parents[1]


def main():
    trials = json.loads((root / "authoring/trials.json").read_text())
    assert (
        hashlib.sha256((root / "instruction.md").read_bytes()).hexdigest()
        == trials["prompt_sha256"]
    )
    with tempfile.TemporaryDirectory() as tmp:
        logs = Path(tmp) / "log"
        answer = Path(tmp) / "answer.json"

        def check(data, want):
            if data is not None:
                answer.write_bytes(
                    data if type(data) == bytes else data.encode("utf-8")
                )
            subprocess.run(
                ["bash", root / "tests/test.sh"],
                cwd=tmp,
                check=True,
                env=dict(os.environ, VLE_WORKSPACE_DIR=tmp, VLE_LOG_DIR=str(logs)),
            )
            result = json.loads((logs / "report.json").read_text())
            assert (
                result["reward"] == int((logs / "reward.txt").read_text()) == want
            ), result

        check(None, 0)
        truth = json.loads((root / "tests/gt.json").read_text())
        raw = json.dumps(truth)
        check(raw, 1)
        check(raw.ljust(4096), 1)
        for field in truth:
            check("{" + json.dumps(field) + ":null," + raw[1:], 0)
            check(raw[:-1] + "," + json.dumps(" " + field) + ":false}", 0)
            check(json.dumps({k: x for k, x in truth.items() if k != field}), 0)
            check(json.dumps({**truth, field: True}), 0)
        for data in [
            "",
            b"\xff",
            "null",
            "{}",
            "[]",
            "{",
            "[" * 2000,
            raw.ljust(4097),
            raw[:-1] + ',"extra":0}',
        ]:
            check(data, 0)
        for run in trials["runs"]:
            if run["report"] is None:
                assert run["response"] is None
                continue
            response = run["response"]
            assert (
                hashlib.sha256(response.encode("utf-8")).hexdigest()
                == run["answer_sha256"]
            )
            check(response, run["report"]["reward"])
            print(run["model"], run["prompt"], run["report"])
    print("Replay and malformed inputs OK")


if __name__ == "__main__":
    main()
