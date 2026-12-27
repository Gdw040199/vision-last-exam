# Stereo book reconstruction · solving and replay

## Observed xhigh runs

| Run ID | Tested commit | Session | Recorded operations | Wall seconds | Outcome | Reward |
| --- | --- | --- | --- | ---: | --- | ---: |
| astra | `44cbf57` | fresh | 14 shell events | 240.02 | completed | 1 |
| opus | `44cbf57` | fresh | 6 shell / 15 view | 163.71 | completed | 1 |

[Run settings, input and verifier hashes, answers and reports](xhigh.json) · [Ordered tool events](tool_events.csv) · [Earlier direct visual trials](trials.json)

The logs distinguish GPT-6.3 Astra (Codex CLI) and Claude Opus 5.6 (Claude Code). Both clients requested xhigh. Fresh runs used separate temporary workspaces with only the prompt and public inputs. Tool workers could run local analysis and inspect images. Network access in the workers and web search were disabled. Inference used the configured remote services.

The event table records observable operations in order within each session. For Opus the available fields are elapsed time at tool invocation and tool type (run or view). For Astra the retained events are shell durations and exit status. Empty timing fields mean the client did not supply that measurement. Counts from the two clients are not comparable. The log omits command text, local paths, private reasoning and intermediate files.

## Reproducible solution and answer checks

The steps below document the reference implementation and checks on the submitted files. The tool logs alone cannot establish which algorithms a model used.

### Pair selection and endpoint errors

1. Check the center, corner and spine correspondences in [the geometric exclusions](SOURCE.md#independent-geometric-check). The listed boxes rule out eight pairings. The remaining pair is consistent with the synchronized acquisition.
2. The [oracle](../solution/solve.py) compares motion across epipolar planes, locates the spine tips in both views and triangulates them at the four specified frames. [trajectory.py](trajectory.py) separately checks against the pose-derived landmarks.
3. For each submitted segment, take the smaller of the two possible maximum endpoint errors. Each entry below is in mm, rounded here only for display. The grader compares squared integer distances to 625. The later Linux threshold adjustment changed the oracle, while the input and grading files remained identical.

| Run | Frame 1 | Frame 4 | Frame 8 | Frame 10 |
| --- | ---: | ---: | ---: | ---: |
| astra | 8.31 | 9.80 | 7.81 | 7.48 |
| opus | 8.25 | 7.55 | 7.68 | 6.40 |

## Replay

From the task directory, run `python3 authoring/replay_xhigh.py`. The script checks the file hashes and event records, recreates each submitted file in a fresh directory and invokes the task's own `tests/test.sh`. It skips unscored runs. This is an offline replay of saved answers, not a new model call.

No completed xhigh run in this record earned zero. The earlier direct visual trials used different tool and effort settings.
