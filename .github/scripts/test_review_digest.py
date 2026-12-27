"""Exercise the daily summary without credentials, network calls or delivery."""
import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import review_digest as digest


def pr(number, *labels, draft=False):
    return {
        "number": number,
        "title": f"Task {number}",
        "html_url": f"https://example.invalid/pull/{number}",
        "labels": [{"name": name} for name in labels],
        "draft": draft,
        "user": {"login": "contributor"},
        "updated_at": "2026-01-01T00:00:00Z",
    }


class DigestTests(unittest.TestCase):
    def render(self, *items):
        output = io.StringIO()
        with tempfile.TemporaryDirectory() as directory:
            summary = Path(directory) / "summary.md"
            env = {"GITHUB_STEP_SUMMARY": str(summary), "REVIEW_WEBHOOK_URL": "https://example.invalid"}
            with (
                patch.dict(os.environ, env, clear=True),
                patch.object(sys, "argv", ["review_digest", "--repo", "example/vle", "--dry-run"]),
                patch.object(digest, "gh_api", return_value=items),
                patch.object(digest, "post_webhook") as send,
                redirect_stdout(output),
            ):
                self.assertEqual(digest.main(), 0)
                send.assert_not_called()
            if not summary.exists():
                return ""
            self.assertEqual(output.getvalue().strip(), summary.read_text().strip())
            return summary.read_text()

    def test_design_hold_separate_from_initial_ci_even_with_stale_labels(self):
        text = self.render(pr(1, "design-todo"), pr(2, "new-task"),
                           pr(3, "design-todo", "waiting-on-reviewer"), pr(4, "design-todo", "ready-to-merge"))
        self.assertIn("**Untriaged**: `1`", text)
        self.assertIn("**Held**: `3`", text)
        self.assertIn("**Waiting on Reviewer**: `0`", text)
        self.assertIn("**Ready to Merge**: `0`", text)
        self.assertIn("[#2]", text)
        for n in (1, 3, 4):
            self.assertIn(f"| `design-todo` | [#{n}]", text)
            self.assertEqual(text.count(f"[#{n}]"), 1)

    def test_borderline_keeps_active_review_or_author_action(self):
        text = self.render(pr(1, "v0.2-borderline"), pr(2, "v0.2-borderline", "waiting-on-reviewer", "ready-to-merge"),
                           pr(3, "v0.2-borderline", "waiting-on-author"), pr(4, "v0.2-borderline", "ready-to-merge"))
        self.assertIn("**Held**: `2`", text)
        self.assertIn("**Waiting on Reviewer**: `1`", text)
        self.assertIn("**Waiting on Author**: `1`", text)
        self.assertIn("**Ready to Merge**: `0`", text)
        self.assertIn("**Untriaged**: `0`", text)
        self.assertIn("| `v0.2-borderline` | [#1]", text)
        self.assertIn("| `v0.2-borderline` | [#4]", text)
        self.assertIn("[#2]", text)
        self.assertNotIn("[#3]", text)

    def test_hold_only_digest_and_existing_exclusions(self):
        text = self.render(pr(1, "design-todo"), pr(2, "design-todo", draft=True), pr(3, "infra", "design-todo"))
        self.assertIn("**Held**: `1`", text)
        self.assertIn("[#1]", text)
        self.assertNotIn("[#2]", text)
        self.assertNotIn("[#3]", text)
        self.assertNotIn("#### Untriaged", text)

    def test_no_hold_keeps_the_existing_sections(self):
        text = self.render(pr(1, "waiting-on-reviewer"), pr(2, "ready-to-merge"), pr(3))
        self.assertNotIn("Held", text)
        self.assertIn("**Ready to Merge**: `1`", text)
        self.assertIn("**Waiting on Reviewer**: `1`", text)
        self.assertIn("**Untriaged**: `1`", text)

    def test_no_actionable_pr_skips_summary(self):
        self.assertEqual(self.render(pr(1, "waiting-on-author"), pr(2, "infra"), pr(3, draft=True)), "")


if __name__ == "__main__":
    unittest.main()
