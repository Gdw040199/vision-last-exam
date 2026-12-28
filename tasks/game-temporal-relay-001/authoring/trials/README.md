# Blind self-evaluation

Both runs used the same task wording, silent AVI, public geometry log and twelve survey depths. Each started once in its own empty workspace, with local computation and image inspection, disabled web search and a network sandbox on the solving tools. The CLI clients used their configured inference services outside Harbor. Neither workspace contained motion capture, labels, solutions, previous conversations or other participants' files.

| Run | Time | Submitted answer | Outcome |
|---|---:|---|---|
| [GPT-6.3 Astra xhigh](astra/audit.json) | 178.88 s | [Original JSON](astra/answer.json) | 1. All 44 counts, both pulse IDs and all 20 lost memberships match. |
| [Claude Opus 5.6 xhigh](opus/audit.json) | 4,137.86 s | None | [Missing-file reward 0](opus/missing-file-grade.json). Interrupted client run. |

Astra's [final response](astra/final.txt) referred to the file. The file is the required submission. Opus reported an API error with a [403 marker](opus/termination.txt) and exited with code 1 before the 7,200 s limit. The raw subtype field reads `success`, but the error flag was set and no file was returned. The exact cause of the service error is unknown. An earlier tool error was followed by further calls.

From the task root, run

    python3 -B authoring/trials/replay.py
    python3 -B authoring/trials/diagnose.py

The first script checks exact input, prompt, artifact and verifier digests, then reproduces both verifier outcomes. The second compares two Opus intermediate pose tables, exported to JSON, with the motion-capture contacts. Optical flow alone gives 102 correct contacts with pulses 53 and 54 absent. The separate per-survey table gives 100 correct, three wrong and one absent. After the run we filled the two missing optical-flow entries from the second table, giving 104 correct contacts. This diagnostic cannot establish which outages Opus would have selected. No synthetic submission was graded.

The CSVs contain tool-event summaries. Astra times are command durations. Opus times are seconds since launch. The launcher added only directory and tool instructions. The Opus prompt uses a JSON string to preserve its exact trailing newlines. Private client logs and billing details are excluded.
