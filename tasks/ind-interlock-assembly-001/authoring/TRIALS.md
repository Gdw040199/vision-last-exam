# Frontier trials

Both runs used a fresh directory and the same unmodified missing.png. The model clients used their configured inference services. Model tools had no network access or external data. No trial was resumed. Neither local CLI run used Harbor.

## GPT-6.3 Astra

The Codex CLI ran at xhigh with user configuration, search, memory, project instructions and subagents disabled. It received the image and the exact text in astra-prompt.txt. That preliminary instruction used relative paths, requested a JSON answer both in a file and in chat, and omitted the later explicit file size and schema rejection rules. It specified the same geometry, fixture, output fields and motion constraints. The returned file satisfies the submitted schema.

Astra completed in 148.91 seconds and scored 0. It matched all projections, the entire occupancy grid, the seven-part order and six of the seven distances. Its wall choice and proposed distance for F are inconsistent with the reachable component described in README.md. The failure is in the reported physical plan. No timeout, parse failure or malformed output was counted as a model failure.

## Claude Opus 5.6

Claude Code was launched at xhigh on the submitted instruction.md and the same plate. Only the isolated command and local image tools were enabled. The run had a 7,200-second task limit, a 180-second per-command limit, and a USD 25 client budget limit. A command can time out and return control to the agent. The file is scored independently of the tool event sequence.

The Opus trial was in progress at draft creation. No reward is assigned while it is pending.

## Regrading

From the task directory run `python3 -B authoring/replay.py`. It checks the image, instruction, submitted verifier and reference hashes, validates the order of recorded tool events, and invokes the submitted verifier on each saved answer. runs.json records the requested client settings, trial metadata and resulting reports. tool_events.csv gives reported shell durations for Astra and elapsed times at invocation for Opus. The columns are not directly comparable. No private reasoning, credentials or local user paths are included.
