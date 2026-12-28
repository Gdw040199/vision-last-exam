"""Solve from the projection sheet and the public inventory alone."""

from collections import deque
from itertools import combinations, permutations, product
from pathlib import Path
import json
import sys

import cv2
import numpy as np

LABELS = "0ABCDEFG"
VOLUMES = (16, 15, 16, 15, 16, 16, 15, 16)
DIRECTIONS = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))
WALLS = ("none", "-X", "-Y", "+Y", "-Z", "+Z")


def read_plate(path):
    """Locate frames, then sample away from rulings and anti-aliased edges."""
    gray = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    width = gray.shape[1]
    outlines, _ = cv2.findContours(
        (gray < 180).astype("uint8"), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )
    boxes = [
        (x, y, w, h)
        for x, y, w, h in map(cv2.boundingRect, outlines)
        if 0.093 * width < w < 0.12 * width and 0.95 * w < h < 1.05 * w
    ]
    boxes.sort(key=lambda b: b[1])
    if len(boxes) != 26:
        raise ValueError("unexpected plate layout")

    def sample(box):
        x, y, w, h = box
        patch = cv2.resize(
            gray[y : y + h, x : x + w], (100, 100), interpolation=cv2.INTER_AREA
        )
        return {
            (i, 4 - j)
            for i, j in product(range(5), repeat=2)
            if np.median(patch[20 * j + 7 : 20 * j + 13, 20 * i + 7 : 20 * i + 13])
            < 170
        }

    xy, xz, yz, layers = [
        [sample(b) for b in sorted(boxes[i:j])]
        for i, j in ((0, 7), (7, 14), (14, 21), (21, 26))
    ]
    base = {(x, y, z) for z, layer in enumerate(layers) for x, y in layer}
    return xy, xz, yz, base


def connected(cells):
    todo = set(cells)
    stack = [todo.pop()]
    while stack:
        x, y, z = stack.pop()
        for a, b, c in DIRECTIONS:
            p = (x + a, y + b, z + c)
            if p in todo:
                todo.remove(p)
                stack.append(p)
    return not todo


def candidates(xy, xz, yz, n):
    hull = sorted(
        (x, y, z) for x, y in xy for z in range(5) if (x, z) in xz and (y, z) in yz
    )
    for shape in combinations(hull, n):
        if (
            {(x, y) for x, y, z in shape} == xy
            and {(x, z) for x, y, z in shape} == xz
            and {(y, z) for x, y, z in shape} == yz
            and connected(shape)
        ):
            yield shape


def mask(shape):
    return sum(1 << (x + 5 * y + 25 * z) for x, y, z in shape)


def unmask(bits):
    return {(i % 5, (i // 5) % 5, i // 25) for i in range(125) if bits >> i & 1}


def poses(shapes, base):
    """Keep distinct placements under the 24 proper rotations."""
    result = set()
    for shape in shapes:
        for axes in permutations(range(3)):
            inversions = sum(i > j for i, j in combinations(axes, 2))
            for signs in product((-1, 1), repeat=3):
                if (inversions + signs.count(-1)) % 2:
                    continue
                rotated = np.array(shape)[:, axes] * signs
                rotated -= rotated.min(axis=0)
                bits = mask(rotated.tolist())
                for x, y, z in product(*(range(5 - m) for m in rotated.max(axis=0))):
                    moved = bits << (x + 5 * y + 25 * z)
                    if not moved & base:
                        result.add(moved)
    return result


def layouts(path):
    xy, xz, yz, fixed = read_plate(path)
    base = mask(fixed)
    # E, 3 and V are the missing panels on the public sheet.
    options = {}
    for i in (1, 2, 3, 4, 6, 7):
        rows = {}
        for j, k in product((0, 1, 3, 4, 5, 6), range(6)):
            cells = poses(candidates(xy[i - 1], xz[j], yz[k], VOLUMES[i]), base)
            if cells:
                rows[(j, k)] = cells
        options[i] = rows

    def fill(remaining, used, placed):
        if not remaining:
            missing = unmask(((1 << 125) - 1) ^ used)
            if len(missing) == VOLUMES[5] and connected(missing):
                yield {**placed, 5: missing}
            return
        # Branch on the most constrained part and filter incompatible placements.
        i = min(remaining, key=lambda k: len(remaining[k]))
        for bits in sorted(remaining[i]):
            rest = {
                k: [p for p in v if not p & bits]
                for k, v in remaining.items()
                if k != i
            }
            if all(rest.values()):
                yield from fill(rest, used | bits, {**placed, i: unmask(bits)})

    for views in product(*options.values()):
        if any(len(set(axis)) != 6 for axis in zip(*views)):
            continue
        match = ["--"] * 7
        groups = {}
        for i, (j, k) in zip(options, views):
            match[i - 1] = str(j + 1) + "PQRSTUV"[k]
            groups[i] = options[i][j, k]
        for layout in fill(groups, base, {0: fixed}):
            yield match, layout


def distance(cells, obstacles, wall):
    """Reverse one insertion. Test every intermediate translation including detours."""
    xmin = -2 - (wall == "-X")
    ymin, ymax = -2 - (wall == "-Y"), 6 + (wall == "+Y")
    zmin, zmax = -2 - (wall == "-Z"), 6 + (wall == "+Z")
    entrance = 5 - min(x for x, _, _ in cells)
    seen = {(0, 0, 0)}
    todo = deque([((0, 0, 0), 0)])
    while todo:
        (x, y, z), length = todo.popleft()
        if x == entrance:
            return length
        for dx, dy, dz in DIRECTIONS:
            a, b, c = x + dx, y + dy, z + dz
            if (a, b, c) in seen:
                continue
            seen.add((a, b, c))
            if all(
                u + a >= xmin
                and ymin <= v + b <= ymax
                and zmin <= w + c <= zmax
                and (u + a, v + b, w + c) not in obstacles
                for u, v, w in cells
            ):
                todo.append(((a, b, c), length + 1))
    return None


def orders(layout, wall):
    if len(layout) == 1:
        yield "", []
        return
    for i in sorted(layout):
        if i == 0:
            continue
        rest = {k: v for k, v in layout.items() if k != i}
        length = distance(layout[i], set.union(*rest.values()), wall)
        if length is not None:
            for prefix, steps in orders(rest, wall):
                yield prefix + LABELS[i], steps + [length]


def grids(layout):
    grid = {v: LABELS[k] for k, p in layout.items() for v in p}
    return [
        ["".join(grid[x, y, z] for x in range(5)) for y in reversed(range(5))]
        for z in range(5)
    ]


def solve(path):
    answers = []
    for match, layout in layouts(path):
        layers = grids(layout)
        for wall in WALLS:
            for order, lengths in orders(layout, wall):
                answers.append(
                    dict(
                        match=match,
                        layers=layers,
                        wall=wall,
                        order=order,
                        lengths=lengths,
                    )
                )
    (answer,) = answers
    return answer


if __name__ == "__main__":
    workspace = Path(sys.argv[1])
    result = solve(workspace / "missing.png")
    (workspace / "answer.json").write_text(json.dumps(result) + "\n")
