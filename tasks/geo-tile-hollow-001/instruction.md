You are given a building-inspection audio-visual compilation (`/workspace/input.mp4`, resolution `960 × 380`, 30 fps, 48 kHz RMS-normalized audio) containing **10 short tapping-test clips** (`Clip 1` through `Clip 10`) performed on unmarked ceramic floor and patio tiles using three different contact implements (metal coin, stone/pebble, and hand knuckle).

Visually, intact solid tiles and debonded hollow ("drummy") tiles are indistinguishable ceramic surfaces with no cracks or markings. Acoustically, the raw spectral centroid and low-to-high frequency energy ratio depend strongly on **both** the tapping implement/substrate shown in the video **and** whether an air void exists beneath the tile (for example, a coin strike on a hollow tile rings at a much higher raw frequency than a knuckle knock on a solid tile).

For each of the **10 clips** below, jointly inspect the tapping implement/tile surface in the video and the contact-impulse acoustic resonance to classify the tapped tile as either `"solid"` (fully bonded mortar bed) or `"hollow"` (debonded/drummy air void underneath).

Count decoded frames from zero at the start of the file, including title cards in the count. The table lists only the footage between cards. Frame ranges include both endpoints. Video times are truncated to milliseconds and exclude the end time. Use the original stream timestamps for audio and video alignment.

| Clip | Video frames | Video interval (s) |
| --- | ---: | --- |
| 1 | 28–69 | `[0.933, 2.333)` |
| 2 | 97–138 | `[3.233, 4.633)` |
| 3 | 166–207 | `[5.533, 6.933)` |
| 4 | 235–276 | `[7.833, 9.233)` |
| 5 | 304–345 | `[10.133, 11.533)` |
| 6 | 373–414 | `[12.433, 13.833)` |
| 7 | 442–483 | `[14.733, 16.133)` |
| 8 | 511–552 | `[17.033, 18.433)` |
| 9 | 580–621 | `[19.333, 20.733)` |
| 10 | 649–690 | `[21.633, 23.033)` |

Write your final answer to `/workspace/answer.json` using the exact JSON schema below:

```json
{
  "clips": [
    {"clip_id": 1, "condition": "<solid|hollow>"},
    {"clip_id": 2, "condition": "<solid|hollow>"}
  ]
}
```

Provide all 10 entries (`clip_id` 1 through 10), each with `"condition"` equal to `"solid"` or `"hollow"`.

Requirements:
- Exact match across all **10 / 10** clips is required for `reward = 1.0`; any error yields `reward = 0.0`.
