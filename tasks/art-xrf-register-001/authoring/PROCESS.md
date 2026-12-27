# XRF registration · solving and replay

## Observed xhigh runs

| Run ID | Tested commit | Session | Recorded operations | Wall seconds | Outcome | Reward |
| --- | --- | --- | --- | ---: | --- | ---: |
| astra | `6f9476e` | fresh | 5 shell events | 71.38 | completed | 1 |
| opus | `6f9476e` | fresh | 49 shell / 9 view | 1889.69 | completed | 1 |

[Run settings, input and verifier hashes, answers and reports](xhigh.json) · [Ordered tool events](tool_events.csv) · [Earlier direct visual trials](trials.json)

The logs distinguish GPT-6.3 Astra (Codex CLI) and Claude Opus 5.6 (Claude Code). Both clients requested xhigh. Fresh runs used separate temporary workspaces with only the prompt and public inputs. Tool workers could run local analysis and inspect images. Network access in the workers and web search were disabled. Inference used the configured remote services.

The event table records observable operations in order within each session. For Opus the available fields are elapsed time at tool invocation and tool type (run or view). For Astra the retained events are shell durations and exit status. Empty timing fields mean the client did not supply that measurement. Counts from the two clients are not comparable. The log omits command text, local paths, private reasoning and intermediate files.

## Reproducible solution and answer checks

The steps below document the reference implementation and checks on the submitted files. The tool logs alone cannot establish which algorithms a model used.

### Trace order and map registration

1. The [oracle](../solution/solve.py) reconnects the four traces through crossings and extracts background-corrected peak order. The [worked example](README.md#reading-one-panel) gives the site orders in all three element panels for one scan.
2. Apply candidate element assignments and map transformations. A directed four-site segment must satisfy the three orders simultaneously. The [independent raster check](check.py) tests the possible local connections against the observed pixels.
3. All four directed scans together leave one solution. Dropping one scan in turn leaves 3, 2, 3 or 2 fits. The two completed xhigh files each recover all three elements, both map orientations and all four directed scans.

## Replay

From the task directory, run `python3 authoring/replay_xhigh.py`. The script checks the file hashes and event records, recreates each submitted file in a fresh directory and invokes the task's own `tests/test.sh`. It skips unscored runs. This is an offline replay of saved answers, not a new model call.

No completed xhigh run in this record earned zero. The earlier direct visual trials used different tool and effort settings.
