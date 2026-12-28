"""Offline replay of saved answers. Keep tests and answers out of any new trial."""
from pathlib import Path
import hashlib
import json
import sys

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root.parents[1] / "tests"))
from evaluate import evaluate


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def replay():
    lock = json.loads((root / "lock.json").read_text())
    for folder, items in lock.items():
        for filename, digest in items.items():
            base = root.parents[1]
            if folder == "tests":
                source = base / "tests" / filename
            elif filename == "instruction.md":
                source = base / filename
            else:
                source = base / "environment/assets" / filename
            assert sha(source) == digest, source
    for key in ["astra", "opus"]:
        d = root / key
        assert (d / "audit.json").is_file()
        status = json.loads((d / "audit.json").read_text())
        assert status["inputs"] == lock["input"]
        assert status["inputs_intact"]
        for filename, digest in status["artifacts"].items():
            assert sha(d / filename) == digest
        if (d / "prompt.json").is_file():
            prompt = json.loads((d / "prompt.json").read_text())
            assert (
                hashlib.sha256(prompt.encode()).hexdigest() == status["prompt_sha256"]
            )
        else:
            prompt = (d / "prompt.txt").read_text()
        assert (root.parents[1] / "instruction.md").read_text() in prompt
        if not status["scorable"]:
            assert not (d / "answer.json").exists()
            assert evaluate(d / "answer.json") == json.loads(
                (d / "missing-file-grade.json").read_text()
            )
            print(key, "unscored", status["end"])
            continue
        result = evaluate(d / "answer.json")
        assert result == status["result"]
        print(key, result)


if __name__ == "__main__":
    replay()
