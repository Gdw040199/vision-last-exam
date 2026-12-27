# Recover the sweep and drilling plan

In `/workspace/plates.png` two open-ended cylindrical tubes share a lost frequency axis. Each red marker at index j represents an integer frequency f = start + step × j Hz. The start is an integer in [100,300] and the step is an integer in [7,11]. Magnitude is 20 log10 of the absolute input impedance normalized to the main bore.

A is a plain reference cylinder, length 436 mm, nominal radius 2 mm. B is the pointwise maximum of four measured sweeps of one instrument. One sweep had all side holes sealed at their outer rims. In each other sweep a different single hole was open.

The instrument is 287.5 mm long, with bore radius 2 mm. In order from the input, the four chimneys have heights 1.7, 1.3, 1.5 and 1.4 mm. Their diameters are a permutation of 2.5, 3, 3.5 and 3.5 mm. Axial centers are multiples of 10 mm in [80,110], [120,150], [170,200] and [210,240] respectively.

## Bench specification

Use the exp(+iωt) plane-wave convention with ideal junctions and real characteristic impedance inversely proportional to area. For radius a and height h in mm, let k = 2πf/(1000c) and q = k[1 + (1−i)L/(a√f)]. Each load below is relative to its own duct.

- Distal bore load: i tan(0.61 a q) + (ka)²/4.
- Open chimney input load: i tan((h + 1.27 a) q) + (ka)²/2.
- Sealed chimney: rigid termination, lossless propagation with wavenumber k.

The shared calibration (axis, c, L) minimizes unweighted mean squared dB error on A. The speed c ranges from 342 to 346 m/s by 0.2 and L from 1.5 to 2 by 0.1. The mechanically measured plan minimizes the same error on B at this calibration.

Write `/workspace/answer.json` as a UTF-8 JSON object of at most 4096 bytes, with exactly five unique keys. Use integers for "start_hz", "step_hz", "never_opened" (one-based hole number) and arrays of four numbers for "centers_mm" and "diameters_mm" in axial order. All values must be correct.
