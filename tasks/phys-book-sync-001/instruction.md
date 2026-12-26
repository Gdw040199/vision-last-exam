# Synchronize two views and reconstruct the moving book spine

Two fixed cameras recorded a person rotating a closed book. Camera A produced
`/workspace/A1.mp4`, `/workspace/A2.mp4` and `/workspace/A3.mp4`.
Camera B produced `/workspace/B1.mp4`, `/workspace/B2.mp4` and `/workspace/B3.mp4`.

Exactly one of the nine cross-camera pairs shows the **same ten capture
instants**. Find that pair. Compare frames in order, starting with frame 1
of each clip. There is no time offset, reversal or speed change. All clips
are silent, 448 × 360 pixels and sampled at 10 fps. Similar motion can recur
at different times.

For that synchronized pair, reconstruct the **two ends of the printed
spine in 3D** at frames **1, 4, 8 and 10**. The spine is the narrow, printed
binding strip along a long edge, with a blue title and small illustrations.
Use the midpoint across the book's thickness at each end of the strip,
where it meets a short edge. The spine is about 190 mm long. Trace it
through the turn, including when the book is nearly edge-on.

Use only the six clips and `/workspace/cameras.json`. Its keys `A` and `B`
give 3 × 4 projection matrices in a shared world coordinate system.
For a point in **metres**, multiply the column (X, Y, Z, 1) by the
corresponding matrix to get (U, V, W). A point in front of the camera has
W > 0 and projects to (U/W, V/W). Pixel (0, 0) is the centre of the
top-left pixel. Coordinates increase rightwards and downwards. The
matrices include the fixed crops. Use the supplied pinhole approximation
without further distortion correction.

Write `/workspace/answer.json` as a UTF-8 JSON object of at most 4096 bytes.
Use unique keys and exactly these two fields:

- "match" is the string "Ai+Bj" with i and j each replaced by a digit from
  1 to 3. Use uppercase letters, A first, with no spaces.
- "spine_mm" is an object with exactly the keys "1", "4", "8" and "10".
  Each value is an array of two [X, Y, Z] arrays in the shared world
  coordinate system, in **millimetres**. Use signed JSON integers,
  including zero, without floats or booleans. Either endpoint order
  is accepted independently in each frame.

Reward is 1 only for the correct synchronized pair and all four correct
reconstructions. In each frame the two estimates must match two distinct
reference ends one-to-one, each at most **25 mm** away in 3D Euclidean
distance, inclusive. Reference points use the reconstructed rigid pose
of the book. Otherwise the reward is 0.
