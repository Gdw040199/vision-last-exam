"""Replay saved blind answers. No network access or model credentials needed."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "environment/assets"


def render(path):
    video = cv2.VideoCapture(str(path))
    frames = []
    while True:
        ok, frame = video.read()
        if not ok:
            break
        frames.append(frame)
    video.release()
    assert np.shape(frames) == (10, 360, 448, 3)
    sheet = np.vstack([np.hstack(frames[i : i + 2]) for i in range(0, 10, 2)])
    ok, encoded = cv2.imencode(".png", sheet, [cv2.IMWRITE_PNG_COMPRESSION, 5])
    assert ok and np.array_equal(sheet, cv2.imdecode(encoded, cv2.IMREAD_COLOR))
    return encoded.tobytes(), sheet.tobytes()


def score(raw):
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        log = work / "logs"
        (work / "answer.json").write_text(raw)
        env = dict(os.environ, VLE_WORKSPACE_DIR=tmp, VLE_LOG_DIR=str(log))
        subprocess.run(["bash", ROOT / "tests/test.sh"], cwd=work, env=env, check=True)
        result = json.loads((log / "report.json").read_text())
        assert result["reward"] == int((log / "reward.txt").read_text())
        return result


def main():
    data = json.loads(Path(__file__).with_name("trials.json").read_text())
    for f in (ROOT / "instruction.md", ASSETS / "cameras.json"):
        assert sha256(f.read_bytes()).hexdigest() == data["sha256"][f.name]
    for name, digest in data["mp4"].items():
        assert sha256((ASSETS / name).read_bytes()).hexdigest() == digest
        encoded, pixels = render(ASSETS / name)
        png = Path(name).stem + ".png"
        if sha256(encoded).hexdigest() != data["sha256"][png]:
            print(png, "compressed PNG differs, checking decoded BGR pixels")
        assert sha256(pixels).hexdigest() == data["bgr"][png]
    # Guess a fixed segment of nominal length at a common location.
    static = {
        "match": "A1+B1",
        "spine_mm": {k: [[0, 0, 0], [0, 0, 190]] for k in ("1", "4", "8", "10")},
    }
    assert score(json.dumps(static))["reward"] == 0
    for record in data["trials"]:
        result = score(record["response"])
        assert result == record["report"]
        print(record["model"], result)


if __name__ == "__main__":
    main()
