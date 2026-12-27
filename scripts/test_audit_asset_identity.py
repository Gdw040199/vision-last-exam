"""Offline synthetic fixtures. No benchmark assets, labels or network required."""

from __future__ import annotations

from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_asset_identity as audit


def task(assets=None):
    return audit.Task(assets or {"a.png": "1", "b.png": "2"}, {audit.GT: "gt", audit.SOLUTION: "sol"})


def inputs(rows):
    return {"gt": json.dumps({"items": rows}),
            "sol": "cat > /workspace/answer.json <<'EOF'\n" + json.dumps({"items": rows}) + "\nEOF\n"}


class BindingTests(unittest.TestCase):
    def check(self, files, old, new, expected):
        left, right = task(), task(files)
        right.inputs = {k: v + "2" for k, v in right.inputs.items()}
        source = {**old, **{k + "2": v for k, v in new.items()}}
        with patch.object(audit, "read_text", side_effect=lambda repo, oid: source[oid]):
            self.assertEqual(audit.compare(None, left, right), expected)

    def test_reorder_follows_media(self):
        old = inputs({"a": "red", "b": "blue"})
        new = inputs({"b": "red", "a": "blue"})
        swapped = {"a.png": "2", "b.png": "1"}
        self.check(swapped, old, new, "consistent-reorder")
        self.check(swapped, old, old, "binding-changed")
        self.check(task().assets, old, new, "binding-changed")

    def test_mismatched_or_invalid_ground_truth(self):
        old = inputs({"a": 1, "b": 2})
        for text in ('{"items":{"a":true,"b":2}}', '{"items":{"a":2,"a":1,"b":2}}',
                     '{"items":{"a":1,"b":NaN}}', 'null', '{}', 'broken'):
            with self.subTest(text=text):
                self.check(task().assets, old, dict(old, gt=text), "unresolved-head")

    def test_paired_roles_are_ordered(self):
        files = {"a_pre.jpg": "1", "a_post.jpg": "2", "b_pre.jpg": "3", "b_post.jpg": "4"}
        values = {"a": 1, "b": 2}
        original = audit.binding(files, values)
        files["a_post.jpg"], files["b_post.jpg"] = files["b_post.jpg"], files["a_post.jpg"]
        self.assertNotEqual(original, audit.binding(files, values))

    def test_both_sides_of_av_mapping(self):
        files = {"v1.mp4": "1", "v2.mp4": "2", "u1.wav": "3", "u2.wav": "4"}
        labels = {"v1": "u1", "v2": "u2"}
        before = audit.binding(files, labels)
        files["u2.wav"], files["u1.wav"] = files["u1.wav"], files["u2.wav"]
        self.assertNotEqual(before, audit.binding(files, labels))
        self.assertEqual(before, audit.binding(files, {"v1": "u2", "v2": "u1"}))

    def test_ambiguous_names_and_partial_targets(self):
        vals = {"a": "X", "b": "Y"}
        for extra in ({"nested/a.png": "3"}, {"a.jpg": "3"}, {"X.png": "3"},
                      {"a_pre.png": "3", "a_post.png": "4", "b_pre.png": "5", "b_post.png": "6"}):
            with self.assertRaises(ValueError):
                audit.binding({**task().assets, **extra}, vals)

    def test_aliases_must_not_reuse_input(self):
        with self.assertRaises(ValueError):
            audit.binding(task().assets, {"a": "one", "a.png": "two"})

    def test_changed_field_and_unavailable_objects(self):
        src = inputs({"a": "X", "b": "Y"})
        changed = dict(src, gt=src["gt"].replace('"items"', '"different"'))
        self.check(task().assets, src, changed, "schema-changed")
        with patch.object(audit, "read_text", side_effect=subprocess.CalledProcessError(1, "git")):
            self.assertEqual(audit.compare(None, task(), task()), "unresolved-base")

    def test_unbound_context_changes(self):
        left = task({"a.png": "1", "b.png": "2", "r.png": "3", "s.png": "4"})
        right = task({**left.assets, "r.png": "4", "s.png": "3"})
        src = inputs({"a": "x", "b": "y"})
        with patch.object(audit, "read_text", side_effect=lambda repo, oid: src[oid]):
            self.assertEqual(audit.compare(None, left, right), "context-changed")

    def test_ground_truth_projection_must_be_unique(self):
        vals = {"a": "x", "b": "y"}
        gt = {"records": {k: {"type": v, "note": 1} for k, v in vals.items()}}
        self.assertEqual(list(audit.matching_tables(vals, gt)), [("records", "type")])
        src = inputs(vals)
        self.check(task().assets, src, dict(src, gt=json.dumps({**gt, "labels": vals})), "unresolved-head")

    def test_projection_requires_every_field_for_every_id(self):
        rows = {"a": {"x": 1, "y": 2}, "b": {"x": 2, "y": 3}}
        full = {k: dict(row, note="unused") for k, row in rows.items()}
        self.assertEqual(list(audit.matching_tables(rows, {"r": full})), [("r", ("x", "y"))])
        for row in ({"x": 2}, {"x": 2, "y": 3.0}, {"x": 2, "y": 4}, {}):
            with self.subTest(row=row):
                values = dict(rows, b=row)
                self.assertEqual(list(audit.matching_tables(values, {"r": full})), [])

    def test_mask_cannot_move_independently_of_image(self):
        masks = {"x.png": "3", "y.png": "4"}
        a, b = task(), task()
        a.masks = masks
        b.masks = {"x.png": "4", "y.png": "3"}
        records = {"a": {"label": "same", "mask_file": "x.png"},
                   "b": {"label": "same", "mask_file": "y.png"}}
        src = inputs({"a": "same", "b": "same"})
        src["gt"] = json.dumps({"items": records})
        with patch.object(audit, "read_text", side_effect=lambda repo, oid: src[oid]):
            self.assertEqual(audit.compare(None, a, b), "binding-changed")
            b.assets = {"a.png": "2", "b.png": "1"}
            self.assertEqual(audit.compare(None, a, b), "consistent-reorder")
            b.masks["x.png"] = "new"
            self.assertEqual(audit.compare(None, a, b), "mask-inventory-changed")

    def test_mask_references_must_cover_both_sides(self):
        masks = {"x": "1", "y": "2"}
        for row in ({}, {"mask_file": None}, {"mask_file": []}, {"mask_file": "x"}, {"mask_file": "z"}):
            with self.subTest(row=row), self.assertRaises(ValueError):
                audit.mask_bindings(masks, {"a": {"mask_file": "x"}, "b": row})
        records = {"a": {"mask_file": "x"}, "b": {"mask_file": "y"}}
        for bad in ({}, {"x": "1", "y": "1"}, dict(masks, other="3")):
            with self.assertRaises(ValueError):
                audit.mask_bindings(bad, records)

    def test_no_unsupported_case_silently_passes(self):
        for a, b, state in (
            (None, task(), "one-sided"), (task(), None, "one-sided"),
            (task(), task({"a.png": "1"}), "inventory-changed"),
            (task(), audit.Task(unsupported=True), "unsupported-file"),
            (task({"a": "1"}), task({"a": "1"}), "insufficient-assets"),
            (task({"a": "1", "b": "1"}), task({"a": "1", "b": "1"}), "repeated-content"),
            (audit.Task(task().assets), task(), "unresolved-base"),
        ):
            self.assertEqual(audit.compare(None, a, b), state)


class GitTests(unittest.TestCase):
    def test_commits_only_no_labels_and_no_execution(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def git(*args):
                subprocess.run(["git", "-C", tmp, "-c", "user.name=Fixture",
                                "-c", "user.email=fixture@example.invalid", "-c", "commit.gpgsign=false",
                                *args], check=True, capture_output=True)
            git("init", "-q")
            t = root / "tasks/phys-toy-001"
            sentinel = root / "sentinel"
            src = inputs({"a": "hidden-secret", "b": "other"})
            for name, content in ((audit.PREFIX + "a.png", "opaque-1"), (audit.PREFIX + "b.png", "opaque-2"),
                                  (audit.GT, src["gt"]), (audit.SOLUTION, f"touch {sentinel}\n" + src["sol"])):
                path = t / name
                path.parent.mkdir(exist_ok=True, parents=True)
                path.write_text(content)
            git("add", "tasks")
            git("commit", "-qm", "first")
            for name, content in [("a.png", "opaque-2"), ("b.png", "opaque-1")]:
                (t / audit.PREFIX / name).write_text(content)
            git("commit", "-qam", "swapped")
            (t / audit.GT).write_text("{}")
            (t / audit.PREFIX / "a.png").unlink()
            for args in ([], ["--details"]):
                buf = io.StringIO()
                with patch.object(sys, "argv", ["audit", "--repo", tmp, "--base", "HEAD~", *args]), redirect_stdout(buf):
                    audit.main()
                report = buf.getvalue()
                self.assertIn('"binding-changed": 1', report)
                self.assertEqual("phys-toy-001" in report, bool(args))
                for word in ("hidden-secret", "a.png", "opaque", "items"):
                    self.assertNotIn(word, report)
            self.assertFalse(sentinel.exists())

if __name__ == "__main__":
    unittest.main()
