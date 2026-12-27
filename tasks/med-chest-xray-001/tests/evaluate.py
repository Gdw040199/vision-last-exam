#!/usr/bin/env python3
import argparse, json
from pathlib import Path


def unique_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON key")
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gt", required=True)
    ap.add_argument("--pred", required=True)
    ap.add_argument("--reward", required=True)
    ap.add_argument("--report", required=True)
    args = ap.parse_args()

    gt = json.loads(Path(args.gt).read_text(encoding="utf-8"))
    cases = gt["cases"]
    min_ok = int(gt.get("pass_min_correct", len(cases)))

    pred_p = Path(args.pred)
    if not pred_p.exists():
        Path(args.reward).write_text("0\n")
        Path(args.report).write_text(json.dumps({"error": "missing answer.json", "reward": 0}, indent=2))
        return
    try:
        pred = json.loads(pred_p.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
        if not isinstance(pred, dict) or set(pred) != {"diagnoses"}:
            raise ValueError("expected only the 'diagnoses' field")
        dmap = pred["diagnoses"]
        if not isinstance(dmap, dict) or dmap.keys() != cases.keys():
            raise ValueError("expected exactly the listed IDs")
        if not all(isinstance(label, str) for label in dmap.values()):
            raise ValueError("labels must be strings")
    except Exception as e:
        Path(args.reward).write_text("0\n")
        Path(args.report).write_text(json.dumps({"error": f"invalid answer: {e}", "reward": 0}, indent=2))
        return

    ok_n = 0
    details = {}
    for cid, exp in cases.items():
        got = dmap[cid].strip().lower().replace(" ", "_").replace("-", "_")
        ok = (got == exp)
        if ok: ok_n += 1
        details[cid] = {"expected": exp, "got": got, "ok": ok}

    reward = 1 if ok_n >= min_ok else 0
    Path(args.reward).write_text(f"{reward}\n")
    Path(args.report).write_text(json.dumps({"correct": ok_n, "total": len(cases), "reward": reward, "details": details}, indent=2))

if __name__ == "__main__":
    main()
