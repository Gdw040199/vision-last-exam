# Reproduction and scope

The task asks for an exact reconstruction, a fixture modification and a motion plan. The Chinese instruction is intentional. Both model trials used Chinese. The PNG is the only data file available to the solver.

## Reference geometry

Peng Song, Chi-Wing Fu and Daniel Cohen-Or, [Recursive Interlocking Puzzles](https://sutd-cgl.github.io/supp/Publication/projects/2012-SIGAsia-Interlock/index.htm), ACM TOG 31(6), 2012. The geometry check uses [the K=8 cube archive](https://sutd-cgl.github.io/supp/Resource/designs/Interlock_Puzzles/download/Cube_5x5x5_K8.zip). The source site gives access to the models, but I found no explicit open license for the archive. This submission includes only a new plate drawn from discrete occupancy measurements. It does not include the original mesh files or the authors' figures. See NOTICE. Please review the scope before release.

The reference task uses ideal unit cells, ignoring clearance offsets in the printable meshes. For OBJ file number i, transform vertex v to (v+1) × 2.5. Intersect rays parallel to +X from all 125 cell centres with the rectangular faces. The inside cells agree with PUZ label 9−i after reversing its y and z axes. The original OBJ indices map to 0, E, B, G, D, F, A, C. All eight parts agree cell for cell. The source numbers disclose a sequence, so neither the filenames nor the original files enter the solver's environment.

The fixed base, independent scan rotations, permuted panels, erased part, feed port and wall options are task-specific. Only the final occupancy has an external reference. The fixture answer is derived from the stated geometry and verified separately.

## Derivation

1. Read each grid by sampling the interiors of its 25 cells. Each panel has its own lower-left origin. For every possible view triplet, intersect its projected columns, then enumerate face-connected subsets with the specified volume that reproduce all three shadows. B alone admits 674 local shapes for its correct triplet.
2. For each shape, enumerate all proper axis-aligned rotations and translations. Three global assignments of the six visible triplets survive local tests. Only one lets the six parts coexist on the base. Its 14 placements leave four connected complements of the required volume. All four are static solutions, including the correct one.
3. Starting with each filling, pick a candidate last part and search its translation space until the part's minimum x reaches 5. The other installed parts stay fixed. A successful path is reversible. Recurse on the remaining set. A separate forward enumeration in check.py uses pairwise forbidden displacements and reuses only the static layouts. Of 4 × 6 × 7! = 120,960 layout, wall and order combinations, one succeeds. Multiple shortest routes with the same length are equivalent.

### Why grid search decides continuous reachability

For each moving cell and fixed cell, the forbidden translations form an open cube of half-width one centred on an integer displacement. If a nearest integer translation of a safe continuous placement were forbidden, its two cells would coincide there. They would then overlap at the original placement too, since each coordinate differs by at most half a cell. Integer wall bounds are preserved by nearest-integer rounding.

Along a continuous route, the finite set of closed nearest-integer cells intersecting the route is connected by intersections. At a tie, every nearest integer is safe and tied integers can be joined by single-axis unit steps through the other tied integers. Conversely, an axis-aligned unit segment between safe lattice points cannot cross a forbidden open cube with integer boundary planes. The feed coordinate is integral, and a reversed route can stop at its first arrival there. Thus the search excludes continuous detours as well. The reported costs are shortest unit-step counts, not continuous Euclidean distances.

### Failure witness

For the recovered layout, place E, B, G and D. If the +Y wall is moved, the component containing F's final placement has just 61 reachable lattice offsets, all short of the feed plane. With +Z expanded, start F at displacement (5, −3, 3) relative to its final pose and move −X seven times, −Z twice, +Y three times, −Z once and +X twice. This is a 15-step feasible insertion. Moving A ahead of F is possible locally but blocks all six neighbours of F's target. This separates the order, endpoint and path tests.

## Difficulty controls

The grid reader is simple. Most work is in reconstructing an unseen shape and testing paths. A face-on push through the feed port fails for all seven steps of the correct order. A custom classical solver can recover the entire answer in about one second locally, also on half-resolution, JPEG and blurred copies during development. This is one selected instance. In a leave-one-part-out audit of the same underlying design, omitting C or D instead of E left two or eight complete answers respectively. The oracle does not rely on the original file numbers.

Guessing the order alone uniformly has probability 1/5040. A deterministic text-only control fills the volume in label order and guesses a straight five-step insertion for each part. It scores zero. Swapping panels 1 and 5 or panels Q and R also changed only the corresponding oracle matches in a local test. For example, swapping the contents of two visible XZ panels leaves the instruction unchanged while changing the required match.

## Commands

From the task directory, with the environment dependencies installed, run:

    python3 -B authoring/check.py
    python3 -B authoring/regression.py
    python3 -B authoring/replay.py

To check all source occupancies as well, supply a local copy of the original archive to `python3 -B authoring/check.py /path/to/Cube_5x5x5_K8.zip`. The script verifies the archive hash, reads it without extracting or executing it and does not need network access. Trial records and scoring notes are in TRIALS.md.
