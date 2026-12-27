#!/usr/bin/env python3
"""Offline review of categorical answer examples and label order, without running task code."""

from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import asdict, dataclass, field
import json
from pathlib import Path
import re
import stat

MAX_BYTES = 2 * 1024 * 1024
MAX_RECORDS = 4096
FENCE = re.compile(
    r"^[ \t]{0,3}```json[ \t]*$\n(.*?)^[ \t]{0,3}```[ \t]*$", re.I | re.M | re.S
)
# Read an inert, quoted heredoc only. Never try to interpret the shell.
START = re.compile(
    r"""^cat[ \t]+(?:>[ \t]*[^\s]+[ \t]+)?<<'([A-Za-z_][A-Za-z_0-9]*)'(?:[ \t]+>[ \t]*[^\s]+)?[ \t]*$"""
)
PLACEHOLDER = re.compile(r"<[^>]*>|\.\.\.|…|^\?+$|^_+$", re.S)


@dataclass
class Review:
    task: str
    coverage: str
    json_blocks: int = 0
    unparsed_blocks: int = 0
    series: int = 0
    example_lines: list[int] = field(default_factory=list)
    periodic_series: int = 0


def read_small(task, relative):
    path = task
    for component in Path(relative).parts:
        path = path / component
        if path.is_symlink():
            raise ValueError("symlink")
    info = path.stat()
    if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_BYTES:
        raise ValueError("unsupported file")
    return path.read_text(encoding="utf-8-sig")


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate key")
    return result


def reject_constant(_):
    raise ValueError("non-JSON number")


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique, parse_constant=reject_constant)


def reference(script):
    lines = script.splitlines()
    blocks = []
    for index, line in enumerate(lines):
        header = START.fullmatch(line)
        if header and re.search(
            r""">[ \t]*[^\s]*?/answer\.json["']?(?:[ \t]|$)""", line
        ):
            if blocks:
                raise ValueError("ambiguous static answer")
            end = lines.index(header[1], index + 1)
            blocks.append("\n".join(lines[index + 1 : end]))
    if len(blocks) != 1:
        raise ValueError("expected one static answer block")
    return parse(blocks[0])


def rows(value):
    """Return id field and id -> record, or decline unsupported containers."""
    if isinstance(value, dict):
        return None, value
    if (
        not isinstance(value, list)
        or not value
        or not all(isinstance(r, dict) for r in value)
    ):
        return None
    ids = {k for row in value for k in row if k == "id" or k.endswith("_id")}
    if len(ids) != 1:
        return None
    key = ids.pop()
    result = {}
    for item in value:
        idx = item.get(key)
        if type(idx) not in (int, str) or idx in result:
            return None
        result[idx] = item
    return key, result


def natural(idx):
    # Use numeric ID order even when serialized lexicographically.
    # Callers reject ties such as clip_1 and clip_01.
    return tuple(
        int(x) if i % 2 else x for i, x in enumerate(re.split(r"([0-9]+)", str(idx)))
    )


def label_series(answer):
    """Support keyed labels and one level of records, including named ID lists."""
    if not isinstance(answer, dict):
        return
    for name, values in answer.items():
        table = rows(values)
        if not table:
            continue
        id_key, data = table
        if not 4 <= len(data) <= MAX_RECORDS:
            continue
        ids = list(data)
        if (
            len({type(i) for i in ids}) != 1
            or len({re.sub("[0-9]+", "#", str(i)) for i in ids}) != 1
            or any(not re.search("[0-9]", str(i)) or len(str(i)) > 128 for i in ids)
            or len({natural(i) for i in ids}) != len(ids)
        ):
            continue
        order = sorted(ids, key=natural)
        if all(isinstance(r, str) for r in data.values()):
            yield name, id_key, None, {i: data[i] for i in order}
        elif all(isinstance(r, dict) for r in data.values()):
            for col in data[ids[0]]:
                if col == id_key or col == "id" or col.endswith("_id"):
                    continue
                if all(isinstance(r.get(col), str) for r in data.values()):
                    yield name, id_key, col, {i: data[i][col] for i in order}


def periodic(labels):
    """True if a nonconstant block repeats exactly at least twice."""
    seq = list(labels.values())
    n = len(seq)
    return any(n % p == 0 and seq[:p] * (n // p) == seq for p in range(2, n // 2 + 1))


def full_overlap(example, series):
    if not isinstance(example, dict):
        return False
    name, id_key, col, ref = series
    table = rows(example.get(name))
    if not table or table[0] != id_key:
        return False
    count = 0
    for idx, row in table[1].items():
        if isinstance(idx, str) and PLACEHOLDER.search(idx):
            continue
        if idx not in ref:
            return False
        if col is not None:
            if not isinstance(row, dict) or col not in row:
                return False
            row = row[col]
        if not isinstance(row, str):
            return False
        if PLACEHOLDER.search(row):
            continue
        if row != ref[idx]:
            return False
        count += 1
    return count >= 2


def inspect_task(task):
    report = Review(task.name, "input-unavailable")
    try:
        if task.is_symlink():
            return report
        prompt = read_small(task, "instruction.md")
        blocks = list(FENCE.finditer(prompt))
        report.json_blocks = len(blocks)
        report.coverage = "no-static-reference"
        answer = reference(read_small(task, "solution/solve.sh"))
    except (OSError, ValueError, RecursionError):
        return report
    # Constant metadata columns (units, schemas) are not classification evidence.
    series = [s for s in label_series(answer) if len(set(s[-1].values())) > 1]
    report.series = len(series)
    report.periodic_series = sum(periodic(s[-1]) for s in series)
    for block in blocks:
        try:
            example = parse(block[1])
        except (ValueError, RecursionError):
            report.unparsed_blocks += 1
            continue
        if any(full_overlap(example, s) for s in series):
            report.example_lines.append(prompt.count("\n", 0, block.start()) + 1)
    if not series:
        report.coverage = "no-label-series"
    elif not blocks or report.unparsed_blocks == len(blocks):
        report.coverage = "order-only"
    else:
        report.coverage = "example-and-order"
    return report


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    ap.add_argument("--task", action="append", help="Task ID. Repeat for a subset.")
    report_mode = ap.add_mutually_exclusive_group()
    report_mode.add_argument(
        "--details",
        action="store_true",
        help="Show task IDs and fence line numbers for private review.",
    )
    report_mode.add_argument(
        "--json",
        action="store_true",
        help="Private diagnostic report with coverage for every selected task.",
    )
    args = ap.parse_args()
    root = args.repo / "tasks"
    if root.is_symlink() or not root.is_dir():
        ap.error("expected a tasks directory")
    names = {
        p.name
        for p in root.iterdir()
        if p.is_dir() and not p.is_symlink() and (p / "task.toml").is_file()
    }
    if args.task:
        if not set(args.task) <= names:
            ap.error("unknown or unavailable task")
        names = set(args.task)
    if not names:
        ap.error("no tasks found")
    reports = [inspect_task(root / n) for n in sorted(names)]
    coverage = Counter(r.coverage for r in reports)
    if args.json:
        print(
            json.dumps(
                {"coverage": coverage, "tasks": [asdict(r) for r in reports]}, indent=2
            )
        )
        return
    for r in reports:
        if args.details and (r.example_lines or r.periodic_series):
            print(
                r.task,
                "example lines",
                r.example_lines,
                "periodic series",
                r.periodic_series,
            )
    print(f"Coverage ({len(reports)} tasks)", dict(sorted(coverage.items())))
    print("Tasks with matching examples", sum(bool(r.example_lines) for r in reports))
    print("Tasks with periodic series", sum(bool(r.periodic_series) for r in reports))
    print(
        "Review signals only. No verifier was executed. Absence of a signal is not clearance."
    )


if __name__ == "__main__":
    main()
