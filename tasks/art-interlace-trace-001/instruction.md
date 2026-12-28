# Six passages through a woodcut

Read /workspace/plate.png and /workspace/gates.json only. The gate coordinates are zero-based pixel centres, with x to the right and y down. Each letter A through F marks a point on a pale strand. The vector from its point to toward specifies the initial heading. The six numbered points are stops. The doubled pale outlines of one ribbon are a single stroke. Count the outer circular line as a strand where it enters the weave.

Start separately at each letter and follow the strand in the indicated direction until the first numbered stop. At a crossing, continue through the intersection on the same strand. An underpass may have a gap. Do not merge the two sides of a crossing. Ignore the unrelated decoration outside these six traced sections. They are six sections of the printed design. They need not be six distinct closed cords in the full artwork.

Record all crossings among the six sections, including self-crossings, consecutive visits in a tight loop, and crossings between sections. Do not simplify the curves. A crossing gives one visit on each of its two passes. The six walks cover 89 crossings, 178 visits in total. Alternate over and under within each section. Number the visits globally from 1, taking A first and proceeding through F without resetting the count.

Return exactly one UTF-8 JSON object in /workspace/answer.json, at most 8192 bytes, with the following three keys and no duplicates.

- exit is the six-element array of stop numbers reached from A through F, in that order. Use each number 1 to 6 once.
- visits is the six-element array of visit counts in that same order.
- partner is the 178-element array in global visit order. At visit i, write the one-based visit number of the other pass at the same physical crossing. Every visit must be matched to a different visit, and following two partner links must return to the starting visit.

Use JSON integers only in the arrays. The score is 1 for an exact match on every field and 0 otherwise.
