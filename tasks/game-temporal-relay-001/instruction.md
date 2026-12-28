# Two silent outages

A moving camera acts as a virtual relay. Its two probes connect pairs of stationary caches. Can two exchanges that are harmless to miss individually cause a large loss together, even though every link still exists?

Use only `/workspace/scan.avi`, `/workspace/log.json` and `/workspace/depth/`. The caches, probes and exchanges are virtual. They do not appear in the recording.

## Geometry

The log contains 44 cache locations in world meters. Each of the 104 pulses gives a zero-based video frame and the two probe tips in camera meters at that instant. Camera axes point right, down and forward. At that frame each tip selects the nearest cache in 3D Euclidean distance. Ignore walls and visibility. The two selected IDs are distinct. There are no distance ties.

Twelve survey frames have camera-to-world rotations R and optical centers C. A camera point p has world coordinates R p + C. K and the five OpenCV distortion coefficients describe the RGB camera. Each survey depth PNG is registered to the color view and gives optical-axis depth in units of 1/5000 meter. Zero is invalid. The nearest depth frame is used. Use decoded video order. Log times are capture times relative to frame zero.

## Exchanges

Cache IDs and record IDs run from 0 to 43. Cache i starts with only record i. Pulses occur in the listed order, numbered **1 through 104**. At each pulse the two selected caches both keep the union of their records. The relay itself retains nothing. There are no other exchanges.

Find the unique pair of pulses whose cancellation maximizes the number of missing (receiving cache, record) pairs at the end relative to the intact run, subject to all three conditions.

- Canceling either pulse alone leaves every final record set unchanged.
- The two pulses involve four distinct caches.
- After canceling both pulses, every unordered link in the intact run still occurs at least once.

A cancellation skips only that exchange. All other poses, probe positions, times and cache selections stay fixed.

## Answer

Write `/workspace/answer.json` as a UTF-8 JSON object of at most 8192 bytes with exactly these unique keys.

- `counts` gives the intact final record counts in cache ID order.
- `pair` gives the two canceled pulse numbers in increasing order.
- `missing` lists every lost [receiving cache, record] pair once, in any order.

Use JSON arrays and integer numbers only. Floats and booleans are invalid. The score is one for an exact answer and zero otherwise.
