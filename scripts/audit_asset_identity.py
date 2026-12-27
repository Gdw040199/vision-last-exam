#!/usr/bin/env python3
"""Compare static per-sample answers by Git asset identity across two local commits."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass, field
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess

from audit_prompt_examples import MAX_BYTES, MAX_RECORDS, parse, reference

TASK = re.compile(r"[a-z]+-[a-z0-9-]+-[0-9]{3}")
PREFIX = "environment/assets/"
MASKS = "tests/masks/"
SOLUTION = "solution/solve.sh"
GT = "tests/gt.json"


@dataclass
class Task:
    assets: dict[str, str] = field(default_factory=dict)
    inputs: dict[str, str] = field(default_factory=dict)
    unsupported: bool = False
    masks: dict[str, str] = field(default_factory=dict)


def git(repo, *args):
    # Do not materialize promised objects in partial clones.
    return subprocess.check_output(
        ["git", "-C", repo, "--no-replace-objects", *args], stderr=subprocess.DEVNULL,
        env={**os.environ, "GIT_ALLOW_PROTOCOL": "", "GIT_NO_LAZY_FETCH": "1"},
    )


def inventory(repo, rev):
    commit = git(repo, "rev-parse", "--verify", "--end-of-options", rev + "^{commit}").strip().decode()
    tasks = defaultdict(Task)
    for item in git(repo, "ls-tree", "-rz", commit, "--", "tasks").split(b"\0"):
        if not item:
            continue
        meta, path = item.split(b"\t", 1)
        parts = path.decode().split("/", 2)
        if len(parts) != 3 or not TASK.fullmatch(parts[1]):
            continue
        _, name, rel = parts
        mode, kind, oid = meta.decode().split()
        task = tasks[name]
        if rel not in (SOLUTION, GT) and not rel.startswith((PREFIX, MASKS)):
            continue
        if mode not in ("100644", "100755") or kind != "blob":
            task.unsupported = True
        elif rel.startswith(MASKS):
            task.masks[rel[len(MASKS):]] = oid
        elif rel.startswith(PREFIX):
            task.assets[rel[len(PREFIX):]] = oid
        else:
            task.inputs[rel] = oid
    return tasks


def read_text(repo, oid):
    if int(git(repo, "cat-file", "-s", oid)) > MAX_BYTES:
        raise ValueError("oversized input")
    return git(repo, "cat-file", "blob", oid).decode("utf-8-sig")


def canonical(value):
    # Keep JSON true, 1 and 1.0 distinct.
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":"))


def record_projection(values, records):
    """Require the same nonempty field set on every answer, matched by name and value."""
    row = next(iter(values.values()))
    if not isinstance(row, dict) or not row:
        return None
    keys = row.keys()
    for idx, answer in values.items():
        if not isinstance(answer, dict) or answer.keys() != keys:
            return None
        if not keys <= records[idx].keys():
            return None
        if any(canonical(answer[k]) != canonical(records[idx][k]) for k in keys):
            return None
    return tuple(sorted(keys))


def matching_tables(values, gt):
    """Find a single GT map or record field that independently agrees with the static answer."""
    wanted = canonical(values)
    for name, records in gt.items():
        if not isinstance(records, dict) or records.keys() != values.keys():
            continue
        if canonical(records) == wanted:
            yield name, None
        elif all(isinstance(row, dict) for row in records.values()):
            projection = record_projection(values, records)
            if projection:
                yield name, projection
            for key in min(records.values(), key=len):
                if all(key in row for row in records.values()):
                    if canonical({k: row[key] for k, row in records.items()}) == wanted:
                        yield name, key


def index_assets(assets):
    index = defaultdict(set)
    for path in assets:
        p = PurePosixPath(path)
        for key in {p.name, p.stem}:
            index[key].add(path)
    return index


def mask_bindings(masks, records):
    """Only bind one explicitly named, unique tracked mask per sample."""
    names = {k: row["mask_file"] for k, row in records.items()
             if isinstance(row, dict) and "mask_file" in row}
    if not masks and not names:
        return {}
    if (len(names) != len(records) or len(names) != len(masks)
            or any(not isinstance(v, str) for v in names.values())
            or set(names.values()) != masks.keys() or len(set(masks.values())) != len(masks)):
        raise ValueError("incomplete or ambiguous mask references")
    return {k: masks[name] for k, name in names.items()}


def binding(assets, values, masks=None):
    """Return a content-keyed multiset and the unbound context. Reject ambiguous names."""
    index = index_assets(assets)
    used = set()
    matches = Counter()

    def lookup(key):
        paths = index[key]
        if len(paths) != 1:
            raise ValueError("missing or ambiguous name")
        path = next(iter(paths))
        used.add(path)
        return assets[path]

    paired = all(i + "_pre" in index and i + "_post" in index for i in values)
    if paired and any(i in index for i in values):
        raise ValueError("ambiguous pairing")
    targets = [isinstance(v, str) and v in index for v in values.values()]
    if any(targets) and not all(targets):
        raise ValueError("partial target resolution")
    use_targets = all(targets)
    seen = set()
    for key, value in values.items():
        group = (lookup(key + "_pre"), lookup(key + "_post")) if paired else (lookup(key),)
        if group in seen:
            raise ValueError("multiple IDs for one input")
        seen.add(group)
        label = lookup(value) if use_targets else canonical(value)
        if masks:
            group += (masks[key],)
        matches[group, label] += 1
    context = {name: oid for name, oid in assets.items() if name not in used}
    return (paired, use_targets), matches, context


def extract(repo, task):
    answer = reference(read_text(repo, task.inputs[SOLUTION]))
    gt = parse(read_text(repo, task.inputs[GT]))
    if not isinstance(answer, dict) or len(answer) != 1 or not isinstance(gt, dict):
        raise ValueError("unsupported schema")
    name, table = next(iter(answer.items()))
    if not isinstance(table, dict) or not 2 <= len(table) <= MAX_RECORDS:
        raise ValueError("no keyed series")
    if any(not key or key.strip() != key for key in table):
        raise ValueError("invalid id")
    sources = list(matching_tables(table, gt))
    if len(sources) != 1:
        raise ValueError("unconfirmed projection")
    masks = mask_bindings(task.masks, gt[sources[0][0]])
    mode, links, context = binding(task.assets, table, masks)
    return (name, sources[0], mode, bool(masks)), links, context


def compare(repo, old, new):
    if old is None or new is None:
        return "one-sided"
    if old.unsupported or new.unsupported:
        return "unsupported-file"
    if Counter(old.assets.values()) != Counter(new.assets.values()):
        return "inventory-changed"
    if Counter(old.masks.values()) != Counter(new.masks.values()):
        return "mask-inventory-changed"
    if len(old.assets) < 2:
        return "insufficient-assets"
    if len(set(old.assets.values())) != len(old.assets):
        return "repeated-content"
    try:
        first = extract(repo, old)
    except (KeyError, ValueError, RecursionError, subprocess.CalledProcessError):
        return "unresolved-base"
    try:
        second = first if old == new else extract(repo, new)
    except (KeyError, ValueError, RecursionError, subprocess.CalledProcessError):
        return "unresolved-head"
    if first[0] != second[0]:
        return "schema-changed"
    if first[2] != second[2]:
        return "context-changed"
    if first[1] != second[1]:
        return "binding-changed"
    moved = old.assets != new.assets or old.masks != new.masks
    return "consistent-reorder" if moved else "consistent"


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    cli.add_argument("--base", required=True, help="Trusted local baseline commit")
    cli.add_argument("--head", default="HEAD", help="Local candidate commit (default HEAD)")
    cli.add_argument("--task", action="append", help="Limit scope to a task. Repeatable.")
    cli.add_argument("--details", action="store_true", help="Include task IDs for private review")
    args = cli.parse_args()
    try:
        old = inventory(args.repo, args.base)
        new = inventory(args.repo, args.head)
    except (OSError, ValueError, subprocess.CalledProcessError):
        cli.error("cannot read local commits or trees")
    names = old.keys() | new.keys()
    if not names or (args.task and not set(args.task) <= names):
        cli.error("no tasks found or unknown task")
    counts = Counter()
    for task in sorted(set(args.task or names)):
        outcome = compare(args.repo, old.get(task), new.get(task))
        counts[outcome] += 1
        if args.details:
            print(task, outcome)
    print(json.dumps(dict(counts), sort_keys=True))
    print("Static review only. No task code executed. Unresolved tasks need separate checks.")


if __name__ == "__main__":
    main()
