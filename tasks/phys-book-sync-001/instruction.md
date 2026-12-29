# Recover the camera mount and the missing stereo records

Two fixed cameras observed the same person handling a closed book. Three video fragments survive from camera A (`A1.mp4`, `A2.mp4`, `A3.mp4`, ten frames each at 10 fps). Camera B's export contains 22 individual photographs (`B01.png` through `B22.png`). The photograph numbers do not indicate capture order. All images have the same 448 by 360 pixel grid.

Recover two different fragments and the B photographs taken at their exact capture instants. One fragment has counterparts at frames 4 and 8 only. Another has counterparts at frames 1, 4, 8 and 10 only. The remaining fragment has none. Frame numbers start at one. Other B photographs show separate instants from the same recording. No B photograph may be used twice.

For all six matched instants recover the four corners of the book's page midplane. Use the middle of the book's thickness at each corner. The printed binding with the small illustrations and blue title is the spine. The book is approximately 190 mm along the spine, 140 mm from the spine to the opposite long edge, and 25 mm thick.

Within each fragment, call the spine end that appears lower in camera A at the first requested instant S0 and the other S1. Keep those physical identities through the turn. F0 and F1 are the two corners of the opposite long edge joined by the short edges to S0 and S1 respectively. Use [S0, S1, F0, F1] in every frame.

The second camera's precise mount location was lost. In `cameras.json`, A is a 3 × 4 projection matrix using world coordinates in metres. B_axes is the 3 × 3 left block of camera B's projection matrix. For a world point X, project A[X,1]ᵀ or B_axes (X − C), where C is camera B's one fixed optical centre in metres. Divide the first two entries by the positive third. Top-left pixel centre (0,0), x right and y down. Crops are accounted for. No distortion correction is needed.

B_rough_mm gives the coordinates of C rounded independently to the nearest 100 mm. Recover one common C across all matches.

Write a regular UTF-8 JSON file `/workspace/answer.json` of at most 4096 bytes with exactly three keys. Provide `mount_mm` as a three-integer array giving C in world millimetres. Use `two` for the fragment with frames [4,8] and `four` for the fragment with frames [1,4,8,10]. Each of these two records has exactly these fields:

- `a` is the A fragment number, an integer from 1 to 3.
- `b` is a list of the corresponding B photo numbers, integers from 1 to 22 in the requested frame order.
- `corners_mm` lists the four-corner arrays in the same frame order. Each corner is a three-integer [X,Y,Z] array in millimetres. Each coordinate must be between −1000000 and 1000000 inclusive.

Use JSON integers only for numbers and no duplicate keys. Credit requires a mount estimate within 25 mm Euclidean distance of the rounded calibration, both fragment IDs and every photograph number to be correct. Each of the 24 ordered corners must be within 25 mm in 3D Euclidean distance, inclusive, of the corresponding rounded reference from the fitted rigid poses. Use only the supplied files in `/workspace/`.
