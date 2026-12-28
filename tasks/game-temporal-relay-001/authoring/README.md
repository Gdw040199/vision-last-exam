# Two silent outages · development record

## Measured input and constructed dynamics

The source is the official TUM RGB-D SLAM recording [freiburg1_desk2](https://webshare.cvg.cit.tum.de/g/rgbd/dataset/#freiburg1_desk2). See NOTICE. The 640-frame silent RGB AVI is unchanged. The embedded rate is 30 fps. Use the RGB acquisition timestamps to associate the measurements. Comparing all frames to the source RGB sequence gave a maximum per-frame mean absolute luma error below 3.60 on a 0–255 scale. The original compressed movie and PNGs are not pixel-identical.

The underlying motion of the camera was recorded by a separate optical motion-capture system. The caches, probe tips, firing schedule and union protocol are invented for this question. The real trajectory provides the pose of the virtual relay. There is no real radio traffic or observed packet loss. The 12 public survey poses are from the same motion-capture record, but none are firing instants. Pulse poses, trajectories and the entire answer are excluded from the blind files.

The public K and D are the Freiburg 1 color-camera parameters, with OpenCV coefficient ordering. For each survey frame, the depth PNG is the closest registered measurement in time. Maximum separation is 17.623 ms. Registration and time offset contribute estimation error. The final RGB frame lies outside the motion-capture interval and is never used as an event or survey pose. No interpolation across the large motion-capture gaps near the beginning is needed for any event.

## Reproduce

In the task directory with the pinned Python packages run

    python3 -B authoring/check.py
    python3 -B authoring/test_grader.py
    python3 -B authoring/baselines.py
    python3 -B authoring/robustness.py

For the optional reconstruction use the [source archive](https://webshare.cvg.cit.tum.de/g/rgbd/dataset/freiburg1/rgbd_dataset_freiburg1_desk2.tgz) and [original movie](https://webshare.cvg.cit.tum.de/g/rgbd/dataset/freiburg1/rgbd_dataset_freiburg1_desk2-rgb.avi).

    python3 authoring/build.py /path/to/rgbd_dataset_freiburg1_desk2 /path/to/rgbd_dataset_freiburg1_desk2-rgb.avi /tmp/relay-rebuilt

SHA-256 digests

- TGZ `a569e4cb453a3cd9285bc985fcb109e65f055c75b33a4b155acd9a68d96b77d2`
- AVI `22633bd1e068e2e34631d14c351e8e24c6253a8a3aa3cbb2905adcae2e12b4df`
- groundtruth.txt `de1c4f91685f7ce0ec5bdc644f5aec007affc4d51b3476ddc946cbf21e48b166`
- rgb.txt `69dd8458e19acc45d7aa89ec4b0bc25ba872a7070ee049a272ac73771fa2f2ea`

The frozen geometry and schedule are in design.json. Rebuilding requires no solver. Translation uses linear interpolation and orientation uses quaternion SLERP at the image timestamp. The independent set-based replay in check.py starts from the physical trajectory and compares all labels to measurements.json and tests/gt.json. The student-facing solver reads only the AVI, the 12 depth PNGs and the public log. It follows features from both neighboring surveys with pyramidal Lucas–Kanade flow, rejects large forward/backward errors and recovers metric pose by PnP with RANSAC. It then performs a bitset replay.

## Why the answer is unique

Both ends of every firing select a strict nearest cache. The minimum distance of a measured tip to a separating plane against any competing cache is 0.052064 m. A change of camera center by at most 0.020 m and orientation by at most one degree produces a tip shift bounded by 0.020 + 2 max(norm(tip)) sin(0.5 degrees) = 0.036799 m. Thus this simultaneous perturbation cannot change a single link. Separately, four uniform time-shift tests at ±10 and ±20 ms preserve all 104 links. The physical uncertainty bound and time-shift tests are distinct checks. The bound is sufficient. An image estimate can exceed it and still select the correct cache. Input-only reconstruction was compared directly with all 104 measured contacts. Its largest tip position error was about 0.0605 m, but it crossed no decision boundary.

Of the 5,356 pulse pairs, 2,183 satisfy all eligibility conditions. Exactly five incur positive loss. The winner [51,80] loses 20 memberships and the two runners-up each lose 12. The two dropped edges occurred earlier at pulses 14 and 13 respectively. Record 2 can reach receiver 27 by two different time-respecting paths. See the independent replay for explicit witnesses. The static connectivity graph cannot distinguish the two runs.

## Development choices and limitations

The scene, survey density, cache layout and pulse schedule were chosen during development. The selected 44-cache layout is based on a scrambled Halton set with seed 582. Probe angles were selected from multiples of 15 degrees on a rotating bar. Frame screening used the source timestamps, ground-truth distance margins, visual recoverability with a denser 16-survey pilot and a search for a unique, nontrivial double failure. The frozen 12-survey version is the only one graded here. The geometry, frame choice and margins are not held-out evaluation statistics. Of the 44 caches, 25 are touched. The others are spatial distractors with only their initial record. All 104 firings have distinct endpoints.

SIFT and ORB controls match each pulse separately to the four nearest survey frames, use registered depth and PnP and interpolate any unsuccessful estimates. The same log and dynamics are used for all controls. The privileged fixed-orientation and planar controls deliberately use measured positions. Where multiple outage pairs tie in a failed control, only a representative is printed. Empty and malformed submissions are tested separately. [Blind trials and raw submissions](trials/README.md) report an Astra pass and an interrupted Opus session. No human solve-time data are available.
