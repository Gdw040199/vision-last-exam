"""Use fictitious labels and inert reference files for every test."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_prompt_examples as audit


def block(value):
    return "```json\n" + json.dumps(value) + "\n```\n"


def script(value):
    return "cat <<'EOF' > \"$workspace/answer.json\"\n" + json.dumps(value) + "\nEOF\n"


class PromptAudit(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.task = self.root / "tasks" / "example-001"
        (self.task / "solution").mkdir(parents=True)
        (self.task / "task.toml").touch()
        self.prompt = self.task / "instruction.md"
        self.oracle = self.task / "solution/solve.sh"
        self.answer = {"tags": {"v1": "jade", "v2": "pink", "v3": "jade", "v4": "pink"}}
        self.oracle.write_text(script(self.answer))
        self.example = {"tags": {"v1": "jade", "...": "...", "v4": "pink"}}
        self.prompt.write_text("Format\n\n" + block(self.example))

    def inspect(self):
        return audit.inspect_task(self.task)

    def test_line_number_and_cycle(self):
        r = self.inspect()
        self.assertEqual(r.example_lines, [3])
        self.assertEqual(r.periodic_series, 1)
        self.assertEqual(r.coverage, "example-and-order")

    def test_partial_coincidence(self):
        self.example["tags"]["v4"] = "jade"
        self.prompt.write_text(block(self.example))
        self.assertFalse(self.inspect().example_lines)

    def test_multiple_blocks_and_placeholders(self):
        a = {"tags": {"v1": "jade", "v2": "<label>", "v3": "…"}}
        self.prompt.write_text(block(a) + block(self.example))
        self.assertEqual(self.inspect().example_lines, [4])

    def test_ID_join_does_not_depend_on_array_order(self):
        r = [{"part_id": k, "state": v} for k, v in self.answer["tags"].items()]
        self.oracle.write_text(script({"parts": r}))
        self.prompt.write_text(block({"parts": [r[3], r[0]]}))
        self.assertEqual(self.inspect().example_lines, [1])
        self.prompt.write_text(block({"parts": [r[0], r[0]]}))
        self.assertFalse(self.inspect().example_lines)

    def test_reject_wrong_or_duplicate_id(self):
        for idx in [True, 1.0, "1", 3]:
            records = [{"id": i, "label": str(i % 2)} for i in range(1, 5)]
            self.oracle.write_text(script({"rows": records}))
            self.prompt.write_text(
                block({"rows": [{"id": idx, "label": "1"}, records[2]]})
            )
            self.assertFalse(self.inspect().example_lines)

    def test_inner_columns_and_constant_metadata(self):
        records = {
            k: {"shade": v, "unit": "millimeter"}
            for k, v in self.answer["tags"].items()
        }
        self.oracle.write_text(script({"views": records}))
        self.prompt.write_text(
            block({"views": {"v1": records["v1"], "v2": records["v2"]}})
        )
        self.assertEqual(self.inspect().series, 1)
        self.assertEqual(self.inspect().example_lines, [1])

    def test_numeric_order_and_template(self):
        data = {"part%d.dat" % i: str(i % 3) for i in range(1, 13)}
        self.oracle.write_text(script({"labels": dict(sorted(data.items()))}))
        self.prompt.write_text('```json\n{"labels": <...>}\n```\n')
        r = self.inspect()
        self.assertEqual(
            (r.periodic_series, r.unparsed_blocks, r.coverage), (1, 1, "order-only")
        )

    def test_abbreviated_cycle_is_not_exact(self):
        self.answer["tags"]["v5"] = "jade"
        self.oracle.write_text(script(self.answer))
        self.assertEqual(self.inspect().periodic_series, 0)

    def test_ambiguous_and_mixed_ids(self):
        for bad in ["v01", "other5"]:
            self.answer["tags"][bad] = "gold"
            self.oracle.write_text(script(self.answer))
            self.assertEqual(self.inspect().series, 0)
            del self.answer["tags"][bad]

    def test_refuses_ambiguous_json(self):
        for bad in ('{"tags":null,"tags":{}}', '{"tags":NaN}', "[" * 1100 + "]" * 1099):
            self.oracle.write_text(
                script(self.answer).replace(json.dumps(self.answer), bad)
            )
            self.assertEqual(self.inspect().coverage, "no-static-reference")

    def test_valid_non_object_is_not_a_label_series(self):
        self.oracle.write_text(script([1, 2, 3, 4]))
        self.assertEqual(self.inspect().coverage, "no-label-series")

    def test_does_not_run_dynamic_oracles(self):
        marker = self.root / "marker"
        self.oracle.write_text(f"touch '{marker}'\n")
        self.assertEqual(self.inspect().coverage, "no-static-reference")
        self.assertFalse(marker.exists())

    def test_multiple_or_unquoted_heredocs_are_skipped(self):
        raw = script(self.answer)
        for bad in [
            raw + raw,
            raw.replace("'EOF'", "EOF"),
            raw.replace("answer.json", "data.json"),
        ]:
            self.oracle.write_text(bad)
            self.assertEqual(self.inspect().coverage, "no-static-reference")

    def test_quoted_redirect_first(self):
        text = (
            "cat > \"$workspace/answer.json\" <<'RESULT'\n"
            + json.dumps(self.answer)
            + "\nRESULT\n"
        )
        self.oracle.write_text(text)
        self.assertEqual(self.inspect().example_lines, [3])

    def test_skips_symlinks_and_oversize_inputs(self):
        external = self.root / "outside"
        self.oracle.rename(external)
        self.oracle.symlink_to(external)
        self.assertEqual(self.inspect().coverage, "no-static-reference")
        self.prompt.write_bytes(b"x" * (audit.MAX_BYTES + 1))
        self.assertEqual(self.inspect().coverage, "input-unavailable")

    def test_cli_does_not_print_labels_or_period(self):
        command = [
            sys.executable,
            audit.__file__,
            "--repo",
            str(self.root),
            "--task",
            self.task.name,
        ]
        for extra in [[], ["--details"], ["--json"]]:
            r = subprocess.run(
                command + extra, capture_output=True, text=True, check=True
            )
            for word in ("jade", "pink", "tags", "v1", "v4"):
                self.assertNotIn(word, r.stdout + r.stderr)
            if not extra:
                self.assertNotIn(self.task.name, r.stdout)
            if extra == ["--details"]:
                self.assertIn(self.task.name, r.stdout)
            if extra == ["--json"]:
                self.assertEqual(json.loads(r.stdout)["tasks"][0]["periodic_series"], 1)
        self.assertNotEqual(
            subprocess.run(command + ["--task", "../"], capture_output=True).returncode,
            0,
        )


if __name__ == "__main__":
    unittest.main()
