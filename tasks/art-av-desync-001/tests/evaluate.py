#!/usr/bin/env python3
"""Deterministic verifier for art-av-desync-001."""
import argparse
import json
import math
from decimal import Decimal, InvalidOperation
from pathlib import Path
from statistics import mean


def unique_keys(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON key")
    return obj


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gt", required=True)
    ap.add_argument("--pred", required=True)
    ap.add_argument("--reward", required=True)
    ap.add_argument("--report", required=True)
    args = ap.parse_args()
    gt_d = json.loads(Path(args.gt).read_text(encoding="utf-8"))
    gt = gt_d["offsets_ms"]
    tol = Decimal(str(gt_d["abs_tol_ms"]))
    ans_p = Path(args.pred)
    if not ans_p.exists():
        Path(args.reward).write_text("0\n", encoding="utf-8")
        Path(args.report).write_text(json.dumps({"reward": 0, "error": "missing answer.json"}, indent=2) + "\n", encoding="utf-8")
        return
    try:
        data = json.loads(
            ans_p.read_text(encoding="utf-8"), parse_float=Decimal, object_pairs_hook=unique_keys
        )
        if not isinstance(data, dict) or set(data) != {"offsets_ms"}:
            raise ValueError("expected only offsets_ms")
        pred = data["offsets_ms"]
        if not isinstance(pred, dict) or pred.keys() != gt.keys():
            raise ValueError("expected exactly the six clip keys")
        if any(type(v) not in (int, Decimal) or not math.isfinite(float(v)) for v in pred.values()):
            raise ValueError("offsets must be finite JSON numbers")
    except (OSError, ValueError, InvalidOperation, OverflowError, RecursionError) as e:
        Path(args.reward).write_text("0\n", encoding="utf-8")
        Path(args.report).write_text(json.dumps({"reward": 0, "error": f"parse error: {e}"}, indent=2) + "\n", encoding="utf-8")
        return
    # Compare against the inclusive endpoints before rounding for diagnostics.
    within = {k: ref - tol <= pred[k] <= ref + tol for k, ref in gt.items()}
    passed = sum(within.values())
    pred = {k: float(v) if isinstance(v, Decimal) else v for k, v in pred.items()}
    errs = {k: abs(float(pred[k]) - ref) for k, ref in gt.items()}
    mae = mean(errs.values())
    rew = 1 if passed == len(gt) else 0
    Path(args.reward).write_text(f"{rew}\n", encoding="utf-8")
    Path(args.report).write_text(json.dumps({
        "reward": rew, "continuous_score": round(passed / len(gt), 4),
        "mae_ms": round(mae, 2), "abs_errors_ms": {k: round(v, 2) for k, v in errs.items()},
        "pred": pred, "gt": gt, "within_tolerance": within
    }, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
