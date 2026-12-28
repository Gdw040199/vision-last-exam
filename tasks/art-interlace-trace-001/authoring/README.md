# Six passages through a woodcut

## Reproduction

Run `python3 -B authoring/check.py` from the task directory with the packages pinned in the Dockerfile. This recomputes both geometric crossing codes, compares the pixel solver with seven ablations, checks trial hashes and grades the submitted files with both the frozen trial grader and the repository verifier. Only the two files in `environment/assets` are available to the solver at run time.

## Source and construction

[The Sixth Knot](https://www.metmuseum.org/art/collection/search/388375) is a woodcut. The task PNG preserves the decoded RGB pixels in the box (2015, 1470, 2750, 2060) of DP816466.jpg. The right and bottom limits are exclusive. The JPEG SHA-256 is `3eeb99d14a90fb7865c0e0da430aafeeabe05445f272795680a1101491ffb419`.

A clearer [impression of the same block](https://www.metmuseum.org/art/collection/search/388790) provided a check on which ink edges continue through gaps. Its box in DP816473.jpg is (2030, 1580, 2810, 2220), with JPEG SHA-256 `addd766004424b174240cf7e72a583da64a77d324baeb4d84580d5303811876f`. See [NOTICE](../NOTICE). Neither source bears official crossing labels.

[traces.json](traces.json) contains authoring polylines in A–F order. The alternate curves follow the magnified second impression. The registered curves transfer these lines to the task scan by affine alignment and optical flow. The two traces share the same annotation. They test registration stability. The independent check on the submitted image uses ridge geometry in [solve.py](../solution/solve.py), without either trace or the second image. The reference was frozen before the blind trials.

Intersect nonadjacent straight segments and sort hits by distance along each directed walk. Each hit labels two visits, even when both belong to the same walk. Both coordinate systems give 30 self-crossings and 59 crossings between walks. Switching all initial over/under phases preserves every partner. The exit is fixed by the first numbered stop. Projection error at each endpoint is below five pixels and the scored quantities are discrete.

| Walk | Stop | Visits | Self-crossings |
|---|---:|---:|---:|
| A | 4 | 60 | 15 |
| B | 1 | 28 | 3 |
| C | 5 | 18 | 3 |
| D | 2 | 27 | 3 |
| E | 6 | 18 | 3 |
| F | 3 | 27 | 3 |

## Inspecting the difficult joins

- At the upper curl near (342, 97), follow F across B to the small bend below it. The solver blends a less blurred threshold into the upper patch, then checks for mutually nearest loose ends with a crossing ridge near the midpoint of a long gap.
- At the left X near (151, 288), the NW–SE band is continuous. The NE and SW tips lead across it. Blurring fuses the NE tip to the continuous band. The solver trims an 8 by 10 pixel patch of the derived mask. Without this repair all six stops are correct but E visits only 16 crossings instead of 18.
- Without the loose-end pass, F breaks and B loses a visit. Without the upper patch, B and F both break. The full solver matches all 178 entries. These are plate-specific choices made during development against a known reference. The ablations measure sensitivity to these choices. Agreement between methods does not prove uniqueness over arbitrary imagined lines behind the ink.

## Single-attempt offline trials

Each fresh client received the same PNG, gates and [trial wording](trials/instruction.md). The packaged instruction makes the three paths absolute under /workspace/. Local shell and image tools were available with external network access disabled for solving. Neither client received the verifier, reference, other print or earlier conversation. The CLI trials ran outside Harbor with a 7200 s timeout. The folders contain prompts, tool event summaries, run metadata and the unmodified answer files.

| Model | Seconds | Stops | Counts | Pairs | Reward |
|---|---:|---:|---:|---:|---:|
| [GPT-6.3 Astra xhigh](trials/astra) | 332.87 | 6/6 | 6/6 | 89/89 | 1 |
| [Claude Opus 5.6 xhigh](trials/opus) | 4922.47 | 2/6 | 0/6 | 2/89 | 0 |

Opus reported partial skeleton tracing and estimated lengths. Its saved file pairs consecutive visits throughout. All its lengths are even, so this predicts zero crossings between walks. Only four pairs agree even after relabeling by walk and local visit index. Two global matches can be accidental. One tool error was followed by further calls and a normal end of turn. Astra's CSV gives command durations. Opus's CSV gives elapsed time at invocation.

The [Opus file](trials/opus/answer.json) has 178 valid partner values. Its [final chat message](trials/opus/final.txt) has only 177. The separate [editorial transcription](trials/opus/corrected-transcript.json) inserts 171 at position 172 and reverses each of the last three pairs to match the saved file. The replay verifies both originals and this reconciliation. Only the original submitted file determines reward.
