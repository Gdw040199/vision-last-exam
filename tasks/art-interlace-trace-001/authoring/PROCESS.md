# Woodcut interlace · solving and replay

## Observed xhigh runs

| Run ID | Tested commit | Session | Recorded operations | Wall seconds | Outcome | Reward |
| --- | --- | --- | --- | ---: | --- | ---: |
| astra | `137b702` | fresh | 7 shell events | 114.28 | completed | 1 |
| opus | `137b702` | fresh | 57 shell / 33 view | 2882.61 | budget_limit_no_answer | unscored |
| opus-follow-up | `137b702` | continuation | 3 shell / 5 view | 87.60 | completed | 1 |
| opus-full | `f66d7cd` | fresh | 69 shell / 40 view | 5405.77 | completed | 1 |

[Run settings, input and verifier hashes, answers and reports](xhigh.json) · [Ordered tool events](tool_events.csv) · [Earlier direct visual trials](trials.json)

The logs distinguish GPT-6.3 Astra (Codex CLI) and Claude Opus 5.6 (Claude Code). Both clients requested xhigh. Fresh runs used separate temporary workspaces with only the prompt and public inputs. Tool workers could run local analysis and inspect images. Network access in the workers and web search were disabled. Inference used the configured remote services.

The event table records observable operations in order within each session. For Opus the available fields are elapsed time at tool invocation and tool type (run or view). For Astra the retained events are shell durations and exit status. Empty timing fields mean the client did not supply that measurement. Counts from the two clients are not comparable. The log omits command text, local paths, private reasoning and intermediate files.

The first Opus session reached its spending limit. The independent higher-budget run started in a new directory and completed in 5,405.77 s with 69 run and 40 view events, under the same 7,200 s task limit and a USD 25 client limit. Its submitted file and final JSON agree.

## Reproducible solution and answer checks

The steps below document the reference implementation and checks on the submitted files. The tool logs alone cannot establish which algorithms a model used.

### Directed traversal

1. The [image solver](../solution/solve.py) extracts the pale arcs and considers gap continuations whose endpoints face each other across a transverse ridge. An exact cover joins the ends. Traverse from the specified pixel in the specified direction.
2. Associate each odd visit with the even visit to the same crossing. Compare this sequence with the [visual walk](tracing.json). The [checks](README.md) include three segmentation thresholds and a reversed traversal.
3. Both fresh completed runs and the earlier Opus continuation match all 36 pairs in the required indexing. No rotation or reversal was applied when grading. The continuation had access to earlier files and is excluded from independent trial counts.

## Replay

From the task directory, run `python3 authoring/replay_xhigh.py`. The script checks the file hashes and event records, recreates each submitted file in a fresh directory and invokes the task's own `tests/test.sh`. It skips unscored runs. This is an offline replay of saved answers, not a new model call.

No completed xhigh run in this record earned zero. The earlier direct visual trials used different tool and effort settings.
