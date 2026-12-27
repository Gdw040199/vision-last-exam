# Reviewing example labels and order

Use this opt-in check on a **trusted local checkout** when reviewing numbered classification tasks. It reads the prompt and a static reference as text. It never runs task code, opens media, calls a model, or writes to the repository. It is independent of the validator and does not block CI.

```sh
python3 -B scripts/audit_prompt_examples.py
python3 -B scripts/audit_prompt_examples.py --details
python3 -B scripts/audit_prompt_examples.py --task forensics-coin-ping-001 --json
python3 -B scripts/test_audit_prompt_examples.py
```

Use `--repo PATH` to select a different checkout. Repeat `--task` to restrict the selection. The default output is aggregate. Keep `--details` and `--json` private. They omit labels, literal values, field names, matching IDs and period lengths, but identifying an example can still confirm information in a public prompt. Do not publish these reports in CI or automatically post issues.

## Interpreting signals

- **Matching example.** At least two literal entries with different IDs in the same series and fenced JSON block agree with a static answer. Every comparable entry for that series must agree. The two label values may be equal. The reported line is the opening fence. Matching IDs alone never count. Angle-bracket placeholders, ellipses and strings of question marks or underscores are ignored.
- **Periodic series.** In numeric ID order, the entire nonconstant series consists of two or more exact repetitions of a shorter block. Reordering the rows in a file without changing IDs does not remove this signal.

A small binary example can match by coincidence. A repeating series does not tell a solver what the first block is. Review the original context and test a prompt-only prediction with the actual verifier before making any claim about reward. Never use inspected reference labels to fill gaps in a blind submission. For a correction, prefer placeholder-only examples. A change to sample identity, media or GT requires separate review under the [contribution guide](../docs/CONTRIBUTING.md).

## Coverage

The tool looks for one unindented `cat` command writing a single-quoted here-document to a path ending in `/answer.json` in `solution/solve.sh`. This is a narrow text pattern, not shell interpretation. A matching literal in dead code could be stale. Check it against the official verifier before acting. Python solvers and other dynamic answer generators are skipped.

Supported series are top-level fields containing a map of IDs to string labels, a map of IDs to records with string fields, or an array of records with one unique `id` or `*_id` field. Each record field is examined separately. IDs must be integers or strings with a common digit pattern, with a single type and no ambiguous natural-sort ties. Only nonconstant series with 4–4096 entries are considered. Lists of numbers, free text, raw permutations, and image masks are outside scope.

- `example-and-order` means a series and at least one parseable JSON block were found. Blocks may contain only placeholders or unrelated fields.
- `order-only` means there is a series but no parseable JSON block.
- `no-label-series` means the static answer has no supported series.
- `no-static-reference` or `input-unavailable` indicates a missing, unreadable, unsupported or ambiguous input. Files over 2 MiB and symlinks are skipped.

Only triple-backtick JSON fences are recognized. The parser skips invalid JSON, duplicate keys and non-standard constants. The JSON report includes unparsed block counts for tasks with a static reference. No signal is a guarantee of solvability, randomness or absence of other shortcuts.
