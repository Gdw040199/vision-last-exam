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
    grades = gt["ordinal_grades"]
    g2i = {g: i for i, g in enumerate(grades)}
    bldgs = gt["buildings"]
    min_exact = int(gt.get("pass_min_exact", len(bldgs)))
    max_ord = int(gt.get("pass_max_ordinal_error", 0))

    pred_p = Path(args.pred)
    if not pred_p.exists():
        Path(args.reward).write_text("0\n")
        Path(args.report).write_text(json.dumps({"error": "missing answer.json", "reward": 0}, indent=2))
        return
    try:
        pred = json.loads(pred_p.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
        if not isinstance(pred, dict) or set(pred) != {"damage_grades"}:
            raise ValueError("expected only the 'damage_grades' field")
        dmap = pred["damage_grades"]
        if not isinstance(dmap, dict) or dmap.keys() != bldgs.keys():
            raise ValueError("expected exactly the listed IDs")
        if not all(isinstance(label, str) for label in dmap.values()):
            raise ValueError("labels must be strings")
    except Exception as e:
        Path(args.reward).write_text("0\n")
        Path(args.report).write_text(json.dumps({"error": f"invalid answer: {e}", "reward": 0}, indent=2))
        return

    exact = 0
    worst_err = 0
    details = {}
    for bid, info in bldgs.items():
        exp = info["grade"]
        got = dmap[bid].strip().lower().replace("_", "-")
        if got not in g2i:
            err = 99
        else:
            err = abs(g2i[got] - g2i[exp])
        if err == 0: exact += 1
        worst_err = max(worst_err, err)
        details[bid] = {"expected": exp, "got": got, "ord_err": err}

    reward = 1 if (exact >= min_exact and worst_err <= max_ord) else 0
    Path(args.reward).write_text(f"{reward}\n")
    Path(args.report).write_text(json.dumps({
        "exact": exact, "total": len(bldgs), "worst_ordinal_error": worst_err,
        "reward": reward, "details": details
    }, indent=2))

if __name__ == "__main__":
    main()
