# Acquisition and review notes

[HO-Cap](https://irvlutd.github.io/HOCap/) subject 6, sequence
`20231025_111357`, object `G06_1`. See [NOTICE](../NOTICE) for attribution
and CC BY 4.0 licensing. The participant's face is outside the crops. The
illustrations on the book cover are part of the scene.

## Source timeline

Each output frame k, indexed from zero, comes from source frame start + 3k
for k in 0 through 9. HO-Cap uses synchronized cameras at 30 fps. These
are fixed crops of actual colour frames. The two cameras use the same
time base. No overlay, artificial tracker, audio or source timestamps were
added. Each clip has its own zero-based MP4 timeline.

| Camera | Serial | Crop origin (x, y) | Clip 1 start | Clip 2 start | Clip 3 start |
|---|---|---|---:|---:|---:|
| A | 105322251564 | (129, 54) | 2198 | 1972 | 2054 |
| B | 108222250342 | (105, 24) | 2240 | 2054 | 2276 |

Only A3 and B2 share a start. Both run from frame 2054 through 2081.
The ground truth comes from these source indices, independently of any
motion estimate or hand-labelled feature.

- [Images, fixed revision](https://huggingface.co/datasets/pablovela5620/hocap-original/tree/d9a562638bc4eda48451ce1211385371bbd17be0). Read
  `subject_6/20231025_111357/<serial>/color_<frame>.jpg` in `subject_6.zip`,
  with six digits per frame number. Check the archive CRC, decode BGR with
  OpenCV, crop 448 by 360 pixels, and encode the ten frames at 10 fps with
  FFmpeg 7.1, libx264, CRF 14, fast preset, two threads, yuv420p,
  `-map_metadata -1 -an -movflags +faststart`.
- [Calibration, fixed revision](https://huggingface.co/datasets/JWRoboticsVision/HO-Cap-Dataset/tree/2b24836d5e51ad39e56ed4db3fc0c166e755332e).
  Use the colour intrinsics from `calibration.tar`, subtract the crop
  origin from the principal point, then multiply K by the first three
  rows of `inverse(T_camera) @ T_tag_1` from `extrinsics_20231014.yaml`.
  Multiply each resulting projection matrix by one million and round
  to integers. Both matrices are supplied to the solver.

## Independent geometric check

Run `python3 authoring/verify.py` from the task directory. This reviewer
check uses manually read pixel locations from frames 1, 5 and 10, numbered
from one. The centres refer to the approximate physical middle of the
book, including when it is nearly edge-on. For the spine, use the two
ends of the narrow printed strip and allow both endpoint assignments.

Given an observed pixel (u, v) and a projection matrix with rows p, q, r,
a compatible homogeneous world point lies in the null space of the two
rows p − ur and q − vr. Stack those rows from both cameras. The resulting
4 by 4 determinant must vanish. It is affine separately in each of the
four pixel coordinates. If the determinant has the same strict sign at
all 16 corners of the two pixel boxes, no point can satisfy both views.

With a tolerance of ±16 pixels per axis, these are example contradictions.

| Pair | Frame | Feature |
|---|---:|---|
| A1+B1 | 10 | Spine, either endpoint order |
| A1+B2 | 10 | Spine, either endpoint order |
| A1+B3 | 10 | Centre |
| A2+B1 | 1 | Centre |
| A2+B2 | 1 | Spine, either endpoint order |
| A2+B3 | 10 | One corner versus all four corners |
| A3+B1 | 1 | Spine, either endpoint order |
| A3+B3 | 10 | Centre |

For example, the tip near (349, 55) in A1 at frame 10 is incompatible
with both tips near (291, 61) and (277, 168) in B2. The centre alone
does not eliminate this alternative at that tolerance.

For A2+B3 the centre test stops ruling the pair out at ±13 px.
Instead use the visible corner near (256, 68) in A2 at frame 10.
None of the four corners in B3 can correspond, even at ±16 px.
These are conditional exclusions. The pixel boxes are an authoring
assumption about localization and camera error. The geometry does not
prove that all observers will pick points within those boxes. Passing a
necessary epipolar test alone would not prove synchronization.

## Metric target

Run `python3 authoring/trajectory.py` with NumPy to reproduce the
manual triangulation check. Optionally pass the source `sequence_labels.tar`
as its first argument to rebuild the eight reference coordinates with SciPy.
The pose archive comes from the same pinned revision as the calibration.
The script verifies its SHA-256 before reading the relevant array.

G06_1 is object 0 in the sequence metadata. Its local model in the
[models.zip archive](https://huggingface.co/datasets/pablovela5620/hocap-original/tree/d9a562638bc4eda48451ce1211385371bbd17be0)
spans approximately 142 × 192 × 25 mm. We approximate it with a
140 × 190 mm rectangle through the middle of the pages. The printed
spine is at local x = −70 mm. Its mid-thickness endpoints are
(−70, −95, 0) and (−70, 95, 0) mm. Transform them by the supplied
object-to-world quaternion (x, y, z, w) and translation at source
frames 2054, 2063, 2075 and 2081, and round to nearest millimetres.
These reference positions come from fitted poses. There is no
separate motion capture measurement of the endpoint positions. The choice of frames and tolerance was informed
by development measurements on this recording.

The rounded 3D endpoints project within 5 px per axis of the approximate
visual readings in trajectory.py. Triangulating those readings by
homogeneous least squares recovers every endpoint within 10.1 mm.
Perturbing both image coordinates in each camera independently by all
integer offsets from −2 through +2 px gives a worst error of 22.1 mm
or less after rounding. The ±3 px grid includes errors above 29 mm.
These checks cover discrete perturbations around the listed readings.
They cannot bound every source of camera or pose error.

Either endpoint order is accepted independently in each frame.
For the closest two frames, the smallest possible maximum endpoint
displacement under the two assignments exceeds 54 mm. This is more
than twice the 25 mm acceptance radius. No one segment can pass two
frames. Even a guesser given the four exact segments without their
frame numbers and choosing the segment order and clip pair uniformly
and independently would pass with probability 1/(24 × 9).

## Reference solution and controls

The oracle uses only decoded MP4s and camera matrices. It compares
dense optical flow distributions over epipolar planes, then locates
the spine endpoints using colour, the page edge and a temporal median
background, and triangulates them in the matched views. The thresholds
and regions are tuned for this recording. The flow ranking is sensitive
to parameters. The pair was screened against simpler baselines. A
first-frame local feature matcher found the pair in earlier tests.
That observation motivated requiring a measured trajectory as well.

`python3 authoring/tracking.py` gives a Lucas–Kanade tracker both the
correct pair and the manually read starting points. Across six window
sizes it recovers one or two of four segments. This is a tracking
control with privileged initialization.

Run `python3 authoring/regression.py` with the environment dependencies
on PATH. It exercises both shell wrappers and checks the missing
answer, all nine choices, all 24 time orders, 16 independent endpoint
orders, inclusive and just-outside boundaries, malformed input, duplicate
keys, the size limit and a cyclic permutation of both sets of filenames.

## Blind trials

Both clients returned valid JSON in single-turn development trials with high effort requested. The first Opus call produced only a reasoning event before the wrapper stopped automatic continuation. It is excluded. The completed retry used a more explicit timing note. Both scored calls requested a roughly 3,000-token reasoning budget in text. Actual token use was not independently capped or measured.

| Model | Pair selected | Correct spine segments | Reward |
|---|---|---:|---:|
| Claude Opus 5.6 | A1+B2 | 0/4 | 0 |
| DeepSeek V4.1 Flash | A3+B3 | 0/4 | 0 |

The correct pair is A3+B2. The clients received the instruction, calibration and all 60 decoded frames. Each clip was supplied as one five-row, two-column lossless PNG at native frame resolution, without marks or frame selection. Their delivery notes are in `authoring/trials.json`. The clients may resize images. Neither had search, file or execution tools. These tests measure direct visual estimation and do not establish difficulty in a tool-enabled Harbor run. The task itself still supplies only the original MP4s and camera file.

Run `python3 authoring/replay.py` with the environment dependencies to verify
the MP4, prompt and camera hashes, regenerate each sheet, check decoded BGR
pixels and rescore the saved responses offline. The message was the instruction,
a newline, the recorded delivery note, the camera JSON and six image attachments
ordered A1, A2, A3, B1, B2, B3.
