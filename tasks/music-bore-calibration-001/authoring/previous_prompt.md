# The lost sweep scale

An impedance bench recorded two tubes on exactly the same linear frequency axis. Only the sample indices survived on these plots. Restore the sweep and recover the drilling plan of the second tube, including the hole that never opened.

The upper trace in plates.png is the measured input impedance magnitude of a plain open cylinder, 436 mm long with nominal internal radius 2 mm. The lower trace is a peak-hold display. At each frequency it shows the largest magnitude among four measured sweeps of the same second tube. One sweep had all four tone holes capped at their outer rims. Each remaining sweep opened exactly one hole, a different one each time. The winning sweep can change at every sample. Both tubes have open distal ends.

The original frequencies in Hz were f = start + step times j. The start is an integer from 100 through 300 and the step is an integer from 7 through 11. Index j runs from 0 through 344. The ordinate is 20 log10 of the absolute input impedance divided by the tube's characteristic impedance. Red dot centers are at pixel column 120 + 5j. Zero dB corresponds to row 700 in the upper panel and 1820 in the lower, with 20 pixels per dB upward, rounded to the nearest pixel. Coordinates start at zero.

The specimen has a cylindrical bore of length 287.5 mm and radius 2 mm. Number the side holes 1 to 4 downstream from the input. Their chimney heights in that order are 1.7, 1.3, 1.5 and 1.4 mm. The drill diameters were 2.5, 3.0, 3.5 and 3.5 mm in unknown order. The candidate axial centers, in mm from the input, are

- Hole 1 at 80, 90, 100 or 110
- Hole 2 at 120, 130, 140 or 150
- Hole 3 at 170, 180, 190 or 200
- Hole 4 at 210, 220, 230 or 240

## Bench conventions

Use a one-dimensional plane-wave model with exp(+i omega t), pressure continuity and volume-flow conservation at ideal junctions. Lengths are in mm. Characteristic impedances are real and inversely proportional to cross-sectional area. With k = 2 pi f / (1000 c), the complex wavenumber in a tube of radius a is q(a) = k [1 + (1-i) L / (a sqrt(f))]. The bench's effective sound speed c in m/s is on the grid 342.0, 342.2, ... , 346.0 and the loss parameter L on 1.5, 1.6, ... , 2.0. They are shared by the two records.

The normalized load at the far end of either main tube is i tan(0.61 a q(a)) + (k a)^2/4. A capped side chimney is a lossless duct of its stated height with wavenumber k and a rigid cap. For an open chimney of height h use its equivalent input load i tan((h + 1.27 a) q(a)) + (k a)^2/2. Each load is normalized in its own duct.

These records have experimental error. For reproducible calibration choose the frequency axis and shared parameters with the least mean squared dB error on the reference alone. Keep this calibration fixed for the specimen and compare its predicted peak-hold magnitudes to the lower trace by the same criterion. Every dot has equal weight. The target geometry comes from independent mechanical measurements.

Write answer.json as a JSON object with exactly these keys. Use integer values for "start_hz", "step_hz" and "never_opened" (one-based hole number). Use arrays of four numbers for "centers_mm" and "diameters_mm" in station order. Only a fully correct answer earns credit.
