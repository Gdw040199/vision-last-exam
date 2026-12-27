# Measurement provenance and sensitivity

The mechanical key comes from Table 1 in the paper cited in NOTICE. The measured center uncertainty is 0.5 mm and the radius uncertainty is 0.05 mm. Convert radii to diameters before matching to the discrete drill set. The candidate spacing exceeds the reported measurement intervals. The omitted vent follows from the single-hole recordings used in the composite. In the filenames, o is open and x is capped. The original frequency column supplies the sweep key. The speed and loss grids are modeling choices, not measured ground truth.

Run `python3 authoring/render.py /tmp/sweep.png` from this directory's parent to reconstruct the figure from the five original OpenWind files. Fonts may change the encoded PNG. No legend or source filenames go into the workspace. The first trace uses the plain reference tube. The second takes the maximum of the four measured magnitudes at each selected frequency. Magnitudes are rounded to 0.05 dB. The horizontal tick labels are sample indices.

The solution locates the red dot centers and uses the labeled zero and 5 dB intervals. With t = i tan(qd), a bore section transforms load z to (z+t)/(1+zt). At a junction add the local branch admittance in parallel, accounting for its area relative to the bore. For a sealed chimney use the lossless rigid-cap admittance. The candidate sweep and drilling residuals are reported separately in audit.json.

Calibration assumes the nominal 2 mm reference radius in the article. The authors' comparison script uses 1.95 mm. The alternative shifts the fitted starting frequency by one hertz, so this datum is essential. The discrete candidate grid is also essential. Even the best fit to the peak envelope can differ from the mechanical reading when positions are swept in 1 mm steps. The apparatus and candidate choices were explored using these same data.

Run `python3 authoring/verify.py` to rescore the previous and shortened prompt trials. Both used the same figure. The shortened prompt omits the pixel-to-dB conversion and pixel locations.
