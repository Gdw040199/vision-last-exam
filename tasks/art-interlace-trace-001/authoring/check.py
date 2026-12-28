"""Rebuild both crossing codes, ablate the pixel solver and replay both submissions."""
import hashlib
import itertools as it
import json
from pathlib import Path
import re
import sys
import tempfile

import cv2 as cv
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ASSETS = ROOT / "environment/assets"
TRIALS = HERE / "trials"
sys.path[:0] = [str(ROOT / x) for x in ("solution", "tests")] + [str(TRIALS)]
import solve
import evaluate
import grade

GT = ROOT / "tests/gt.json"
ref = json.loads(GT.read_text())
gates = json.loads((ASSETS / "gates.json").read_text())


def intersections(ps):
    # parametric proper crossings only, in traversal order
    a = np.vstack([p[:-1] for p in ps])
    v = np.vstack([np.diff(p, axis=0) for p in ps])
    labels = np.repeat(np.arange(len(ps)), [len(x) - 1 for x in ps])
    h = np.concatenate([np.arange(len(x) - 1) for x in ps])
    i, j = np.triu_indices(len(a), 1)
    ok = (labels[i] != labels[j]) | (j > i + 1)
    i = i[ok]
    j = j[ok]
    cross = lambda u, v: u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]
    den = cross(v[i], v[j])
    D = a[j] - a[i]
    with np.errstate(divide="ignore", invalid="ignore"):
        u, w = cross(D, v[j]) / den, cross(D, v[i]) / den
    hits = np.where((u >= 0) & (u < 1) & (w >= 0) & (w < 1))[0]
    rows = [[] for p in ps]
    xy = []
    angles = []
    for n in hits:
        b, c = i[n], j[n]
        key = len(xy)
        rows[labels[b]].append((h[b] + u[n], key))
        rows[labels[c]].append((h[c] + w[n], key))
        xy.append(a[b] + u[n] * v[b])
        angles.append(den[n] / np.linalg.norm(v[b]) / np.linalg.norm(v[c]))
    return [[j for p, j in sorted(r)] for r in rows], np.array(xy), np.array(angles)


def code(rows):
    pairs = [k for row in rows for k in row]
    return [
        next(j + 1 for j, v in enumerate(pairs) if k == v and i != j)
        for i, k in enumerate(pairs)
    ]


def directions(rows):
    opts = []
    for z in it.product((0, 1), repeat=6):
        seen = {}
        for i, row in enumerate(rows):
            for j, k in enumerate(row):
                seen.setdefault(k, []).append((z[i] + j) % 2)
        if all(sorted(a) == [0, 1] for a in seen.values()):
            opts.append(z)
    return opts


def check_geometry():
    for name, curves in json.loads((HERE / "traces.json").read_text()).items():
        paths = list(map(np.array, curves))
        rows, centers, angles = intersections(paths)
        assert len(centers) == 89 and min(abs(angles)) > 0.1
        assert list(map(len, rows)) == ref["visits"] and code(rows) == ref["partner"]
        # The two phase choices are global complements, with identical pairings.
        assert len(directions(rows)) == 2
        print(
            name,
            len(centers),
            "crossings,",
            sum(len(r) - len(set(r)) for r in rows),
            "self-crossings",
        )
        if name == "registered":
            stops = np.array([gates[str(n)] for n in range(1, 7)])
            for p, c, stop in zip(paths, "ABCDEF", ref["exit"]):
                q = gates[c]["point"]
                assert np.linalg.norm(p[0] - q) < 5
                assert (p[1] - p[0]) @ (np.array(gates[c]["toward"]) - q) > 0
                d = np.linalg.norm(stops - p[-1], axis=1)
                assert d.argmin() + 1 == stop and d.min() < 5


def check_pixels():
    img = cv.imread(str(ASSETS / "plate.png"), 0)
    for top, split, gaps in it.product([False, True], repeat=3):
        paths = solve.extract(img, top, split)
        result = solve.walk(paths, solve.connect(paths, gaps), gates)
        print(
            "upper, split, gaps",
            top,
            split,
            gaps,
            result["exit"],
            result["visits"],
            result == ref,
        )
        if top and split and gaps:
            assert result == ref


def local_pairs(obj):
    labels = [(k, i) for k, n in enumerate(obj["visits"]) for i in range(n)]
    return {
        (labels[i], labels[j - 1]) for i, j in enumerate(obj["partner"]) if i + 1 < j
    }


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def replay():
    assert (ROOT / "instruction.md").read_text().replace("/workspace/", "") == (
        TRIALS / "instruction.md"
    ).read_text()
    with tempfile.TemporaryDirectory() as tmp:
        grade.HERE = Path(tmp)
        (grade.HERE / "answer.json").write_bytes(GT.read_bytes())
        for model in ("astra", "opus"):
            folder = TRIALS / model
            audit = json.loads((folder / "audit.json").read_text())
            for k, h in audit["inputs"].items():
                assert sha((TRIALS if k == "instruction.md" else ASSETS) / k) == h
            assert sha(GT) == audit["hashes"]["answer.json"]
            assert sha(TRIALS / "grade.py") == audit["hashes"]["grade.py"]
            prompt = (
                json.loads((folder / "prompt.json").read_text())
                if model == "opus"
                else (folder / "prompt.txt").read_text()
            )
            assert hashlib.sha256(prompt.encode()).hexdigest() == audit["prompt_sha256"]
            path = folder / "answer.json"
            assert sha(path) == audit["submission_sha256"]
            obj = json.loads(path.read_text())
            result = evaluate.evaluate(path)
            assert (
                result["valid_format"]
                and result["reward"] == grade.grade(path) == audit["reward"]
            )
            correct = [
                sum(i == j for i, j in zip(obj[k], ref[k]))
                for k in ("exit", "visits", "partner")
            ]
            print(
                model,
                result,
                "exits, lengths, pairs, local pairs",
                *correct[:2],
                correct[2] // 2,
                len(local_pairs(obj) & local_pairs(ref))
            )
            if model == "opus":
                final = folder / "final.txt"
                assert sha(final) == audit["final_sha256"]
                msg = json.loads(
                    re.search(r"```json\s*(.*?)\s*```", final.read_text(), re.S).group(
                        1
                    )
                )
                assert msg["partner"][171:] == list(range(173, 179))
                msg["partner"].insert(171, 171)
                for j in (172, 174, 176):
                    msg["partner"][j : j + 2] = msg["partner"][j : j + 2][::-1]
                assert (
                    msg
                    == json.loads((folder / "corrected-transcript.json").read_text())
                    == obj
                )


if __name__ == "__main__":
    check_geometry()
    check_pixels()
    replay()
