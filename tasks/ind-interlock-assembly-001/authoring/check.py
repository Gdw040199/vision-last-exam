"""Recompute static candidates, then test every order by forward insertion."""
from collections import deque
from functools import lru_cache
from itertools import permutations
import hashlib
import json
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "solution"))
import solve


def forward(layout, wall):
    """Independent check using all pairwise differences of occupied cells."""

    @lru_cache(None)
    def length(i, placed):
        part = layout[i]
        fixed = set.union(*(layout[k] for k in placed))
        forbidden = {(x - a, y - b, z - c) for x, y, z in fixed for a, b, c in part}
        axis_bounds = [(min(c), max(c)) for c in zip(*part)]
        low = [
            -2 - (wall == s) - lo
            for s, (lo, hi) in zip(("-X", "-Y", "-Z"), axis_bounds)
        ]
        high = [
            4 + 2 + (wall == s) - hi
            for s, (lo, hi) in zip(("", "+Y", "+Z"), axis_bounds)
        ]
        high[0] = 5 - axis_bounds[0][0]
        queue = deque([((0, 0, 0), 0)])
        seen = {(0, 0, 0)}
        while queue:
            p, n = queue.popleft()
            if p[0] == high[0]:
                return n
            for axis in range(3):
                for sign in (-1, 1):
                    point = list(p)
                    point[axis] += sign
                    q = tuple(point)
                    if (
                        not low[axis] <= q[axis] <= high[axis]
                        or q in seen
                        or q in forbidden
                    ):
                        continue
                    seen.add(q)
                    queue.append((q, n + 1))
        return None

    for order in permutations(range(1, 8)):
        fixed = frozenset([0])
        costs = []
        for part in order:
            d = length(part, fixed)
            if d is None:
                break
            costs.append(d)
            fixed = fixed.union([part])
        else:
            yield "".join(solve.LABELS[k] for k in order), costs


def verify_source(archive, layout):
    """Check the official PUZ and each OBJ by parity along cell-centre rays."""
    import numpy as np

    assert (
        hashlib.sha256(archive.read_bytes()).hexdigest()
        == "365ecc5dbea29da35c9d23af219fa6d848f339a9210659e62412208808e68e08"
    )
    with zipfile.ZipFile(archive) as z:
        data = list(map(int, z.read("Cube_5x5x5_K8.puz").split()))
        assert data[:3] == [5] * 3
        for i, k in enumerate("0EBGDFAC", 1):
            puz = {
                (n % 5, 4 - n // 5 % 5, 4 - n // 25)
                for n, v in enumerate(data[3:])
                if v == 9 - i
            }
            rows = z.read(f"piece_{i}.obj").decode().splitlines()
            verts = np.array([r.split()[1:] for r in rows if r.startswith("v ")], float)
            quads = np.array([r.split()[1:] for r in rows if r.startswith("f ")], int)
            xyz = (verts[quads - 1] + 1) * 2.5
            lo, hi = xyz.min(1), xyz.max(1)
            assert np.all((hi == lo).sum(1) == 1)
            assert np.all((xyz == lo[:, None]) | (xyz == hi[:, None]))
            obj = set()
            for x in range(5):
                for y in range(5):
                    for h in range(5):
                        hits = (
                            (lo[:, 0] == hi[:, 0])
                            & (lo[:, 0] > x + 0.5)
                            & (lo[:, 1] < y + 0.5)
                            & (y + 0.5 < hi[:, 1])
                            & (lo[:, 2] < h + 0.5)
                            & (h + 0.5 < hi[:, 2])
                        )
                        if hits.sum() % 2:
                            obj.add((x, y, h))
            assert obj == puz == layout[solve.LABELS.index(k)], k
    print("All eight OBJ and PUZ occupancies agree.")


if __name__ == "__main__":
    candidates = list(solve.layouts(ROOT / "environment/assets/missing.png"))
    assert len(candidates) == 4
    passed = []
    for match, layout in candidates:
        for wall in solve.WALLS:
            for order, lengths in forward(layout, wall):
                passed.append(
                    dict(
                        match=match,
                        layers=solve.grids(layout),
                        order=order,
                        wall=wall,
                        lengths=lengths,
                    )
                )
                if len(sys.argv) > 1:
                    verify_source(Path(sys.argv[1]), layout)
    assert passed == [json.loads((ROOT / "tests/gt.json").read_text())]
    print("One solution among 4 x 6 x 5040 cases.")
