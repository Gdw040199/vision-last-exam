# Sampling a pine cross section

Use only the supplied files in `/workspace/` and offline computation. In `scan.png`, x increases rightward and y downwards from the top-left pixel centre (0,0). The centre O and four points in `probes.json` are in original pixels. Each point identifies a different annual growth band. A band includes both light and dark wood between consecutive annual boundaries. Continue the same boundaries across cracks and stains without subtracting damaged regions.

Rank A, B, C, D by increasing whole-band area. Then compare the two halves of each straight sampling line in `cuts.json`. All cuts are independent.

A row [label, angle, offset] specifies a band and a line. Let n be the unit vector pointing at the given angle in degrees clockwise from the positive x axis. Let t be n turned another 90 degrees clockwise. From F = O + offset × n, one half-line extends along t (P), the other along −t (N).

On each half-line, find the length of its longest uninterrupted interval within the specified band, starting anywhere on that half-line. Intervals cannot cross F. If a half-line leaves the band and re-enters it, take only the longest piece. Which half-line gives the longer piece? There are no ties.

Write `/workspace/answer.json` as one UTF-8 JSON object of at most 512 bytes with exactly two unique fields. Use `order` for the four-letter area ranking, smallest first. Use `choices` for a string of 38 uppercase P or N letters in file order, one per row. Full credit requires both strings to be exactly correct.
