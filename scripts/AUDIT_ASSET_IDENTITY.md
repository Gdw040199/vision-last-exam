# Checking asset and answer correspondence after a reorder

Use this optional local diagnostic when a candidate renumbers existing examples. A reference answer can still pass its verifier after the files were shuffled incorrectly. This check follows the Git contents of the inputs across two committed snapshots and compares their associated answers.

Run the script from a trusted checkout. Select a baseline commit containing the original tasks and a candidate commit containing the proposed replacements. Use the merge base as the baseline to isolate a PR from unrelated updates on main.

```sh
python3 -B scripts/audit_asset_identity.py --base HEAD~1
python3 -B scripts/audit_asset_identity.py --repo /path/to/checkout --base main --head candidate --details
python3 -B scripts/test_audit_asset_identity.py
```

Commits and trees must be available locally. The tool reads tree entries and two small text blobs per eligible task using Git plumbing. It disables lazy fetching and Git transports. It does not check out a revision, open media blobs, run task code, contact providers or modify the working tree. Uncommitted changes are invisible. Assets staged externally during Docker builds are outside coverage.

The default report contains aggregate counts. Use repeated `--task` options to restrict scope. Keep `--details` and targeted reports private. A comparison of a small subset can indirectly reveal information about the answer key. Do not use this as a public CI gate or a scoring endpoint. The exit status reflects whether the check ran. The existing frozen-data policy remains in force.

## Supported records

1. An unambiguous static answer in a quoted here-document, following the [prompt audit parser](AUDIT_PROMPT_EXAMPLES.md), with one top-level field containing a map of 2 to 4,096 IDs. Both the script and tests/gt.json must be regular Git blobs no larger than 2 MiB.
2. Exactly one top-level ground-truth map with the same IDs and identical JSON values, or a single matching field of records in such a map. For structured answers a uniform, nonempty subset of same-named fields also qualifies when every value agrees exactly across all records. Field names must remain stable across revisions. This compares the values used in the answer only. Descriptive metadata and unrelated GT fields are ignored.
3. An ID names a unique asset by filename or filename stem, ignoring parent directories. Alternatively, every ID has an ordered pair of assets named with the suffixes `_pre` and `_post`. For mapping tasks where all answer values identify assets, both endpoints use content identities. Other values use canonical JSON, including their type. A partial set of file-valued answers is ambiguous and skipped.
4. If there are tracked files under `tests/masks/` or explicit `mask_file` fields on the matched records, each ID must point to one unique mask relative to that directory. All mask names and contents must be distinct and covered. The mask blob identity is included in the binding. Partial coverage is unsupported.
5. Compare the multiset of pairs formed by input content and associated answer. Files outside the binding, such as visual references, must also be unchanged at their paths. A single repeated asset blob in a task suppresses comparison because it does not uniquely identify a file.

## Reading the output

| Result | Interpretation |
| --- | --- |
| consistent | Same path-to-blob inventory and answer bindings for supported records. |
| consistent-reorder | Paths changed but the content-to-answer associations were preserved. |
| binding-changed | At least one association changed. Check for a deliberate correction as well as a possible misassignment. |
| context-changed | Unbound files changed paths or roles. Inspect the context before comparing answers. |
| inventory-changed | The multiset of Git asset blobs changed. Even lossless re-encoding can trigger this. |
| mask-inventory-changed | The multiset of tracked mask contents changed. |
| unresolved-base / unresolved-head | Missing text objects, unsupported schema, ambiguous names or disagreement between GT and static answer. If previously covered, check the candidate manually. |
| schema-changed | The GT projection, answer field or type of binding changed. |
| insufficient-assets / repeated-content | Fewer than two assets or byte-identical assets within a task. |
| one-sided / unsupported-file | Task present at one revision only, or an input is a symlink or other unsupported Git entry. |

The first applicable outcome is reported. It is possible for several conditions to coexist. No result establishes that the original labels were correct, that the prompt still names the right files, or that a task is solvable. Two items with identical answers and no other distinguishing references can be exchanged without changing the measured association. References to other samples embedded inside structured values and timestamps within a single video require separate review. Treat file-like categorical labels with caution. Human verification of the schema and raw media remains necessary.
