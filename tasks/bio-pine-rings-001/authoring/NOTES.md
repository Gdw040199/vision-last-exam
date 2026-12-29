# F07b sampling lines

## Source and selection

[UruDendro v1](https://doi.org/10.5281/zenodo.15110647) supplies the original background-masked F07b PNG, the pith (879, 814), and the three individual polygon sets C, M and S. See [NOTICE](../NOTICE). The average tracing is excluded. Sorted by enclosed area, the inner edges for A through D have zero-based indices 5, 19, 8 and 3. The next polygon out is the outer edge. All four points are inside their intended bands in all three tracings.

We reused points from the earlier four-disc experiment. A single NumPy default_rng stream with seed 4126 ran through F03e, F07b, L02b and L09b in that order. The sampler considered groups of four bands separated by at least 11.5% in area across annotations. It permuted the labels and rounded radial midpoints on random rays of the aggregate contours. It checked spacing (130 px), clearance (9 px) and the share of near-white pixels in a 21 × 21 window (at most 4%). The first qualifying draw was retained without consulting solver outputs. Disc choice was performance-informed. F07b is a development case.

The earlier L02b exercise used opposite-ray midpoints. During development, simple angular interpolation could recover dense profiles from a few correct anchors. Symmetric offset comparisons also admitted low-order shape approximations. We moved to splitting lines at their perpendicular feet. A jump to a neighbouring year or a gap between intervals can change the longer side even with a plausible overall area.

## Ground truth

From the task directory, run the following reviewer checks. The first requires NumPy, the second additionally requires Shapely. The last uses only the standard library.

```sh
python3 authoring/rebuild.py
python3 authoring/crosscheck.py
python3 authoring/replay.py
```

Pass the original ring_annotations.zip as a positional argument to rebuild.py to verify every selected vertex against the archive. The four area intervals in square pixels, rounded outwards, are C [64688, 67972], B [87276, 89631], A [115162, 118450], D [138737, 152497]. The strict order is invariant to annotator choice.

For each band and each normal at 15° increments, try offsets from 0 to 800 px by 25 px. Skip a repeated zero-offset line after half a turn. Use the first offset where each side guarantees at least 50 px and the winning side's lower bound exceeds the other side's upper bound by at least 20 px. Omit directions without such an offset. All 38 qualifying directions are retained, including 14 for A, 5 for B, 4 for C and 15 for D. The selection reads the three expert tracings and never reads solver predictions.

For each tracing, partition the strip within 2 px of the requested line at polygon vertices and intersections with the strip edges. Project intervals fully covered across the strip for a lower bound and intervals with any coverage for an upper bound. Compare the worst lower bound with the best competing upper bound across tracings. The smallest conservative gap is 20.06 px. A separate Shapely implementation intersects the half-lines directly for each tracing at offsets shifted by −2, −1, 0, 1 and 2 px. All 570 comparisons agree, with minimum cross-tracing separation 21.06 px at these shifts. These are selection checks. Scoring uses the exact strings with no tolerance.

## Reference and controls

The offline oracle unwraps the supplied scan around the pith. It searches for paired green and colour-ratio transitions. A strong edge near D and the bark guide the broader bands. For narrow B and C, the oracle uses coarse search centres estimated from the polar image, with extra anchors near the knot in C. It scores both edges across a range of widths, then follows a continuous path using dynamic programming. The guides and parameters were tuned with the development case and reference available. They are specific to this image. The script reads no archived contours, detector outputs or answers. It computes polygon areas and intersects both boundaries with every line, splitting each interval at the foot before comparing lengths. A tie is an unresolved prediction.

| Control | Ranking | Correct directions | Reward |
|---|---|---:|---:|
| Prompt only, alphabetical and all P | wrong | 23/38 | 0 |
| Coordinates only, radial order and side containing probe | wrong | 17/38 | 0 |
| CS-TRD 1500 | BACD | 32/38 | 0 |
| CS-TRD 1900 | CBAD | 29/38 | 0 |
| Offline image oracle | CBAD | 38/38 | 1 |
| GPT-6.3 Astra xhigh | CBAD | 38/38 | 1 |

[CS-TRD](https://github.com/hmarichal93/cstrd/tree/7f167deaac86058c283b579befb9d080570e13fe) ran with sigma 3 at the indicated square sizes. The first detected contour enclosing the probe and its predecessor define each band. Unresolved comparisons count as misses. A development hybrid with 1900 px contours for B and C returned no intersection for both halves of row 23. A tie-breaking default initially hid this miss. It was counted as unresolved on replay. Combining scales addressed it. The packaged oracle uses a separate self-contained gradient search.

Astra ran once with code and image tools, web_search = 0, solving-tool networking disabled and an isolated workspace. It submitted the exact answer after 1817.43 seconds. There are no missed items. This supplies no evidence of a frontier failure or of human performance. See [the trial record](astra.json) for the prompt, file hashes, output and per-band counts. Harbor packaging added explicit workspace paths to the prompt and wrapped verifier I/O. The three input assets, ground truth and grading rule are unchanged. Replay checks the path-only edits and runs the submitted bytes through the packaged grader. Under uniform independent guesses the chance of full credit is 1 / (24 × 2^38). Actual choices share contours and are correlated.
