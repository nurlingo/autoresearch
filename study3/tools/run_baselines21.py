#!/usr/bin/env python3
"""Score the fixed baselines (predict nothing, plain diff, oracle) on the frozen
granular-100x100-v1.0 splits with evaluator v2.3 (eval21.py), plus a MIN_SPAN
sweep for the plain diff. Prints aggregate metrics only.

    python3 -I study3/tools/run_baselines21.py <frozen-corpus-dir>

The baselines are our own fixed code, so they run in-process; agent solutions
go through grade_workspace.py instead. Scoring a fixed baseline on the test split
is not a selection over it.
"""
import sys, json
from pathlib import Path
S = Path(__file__).resolve().parents[1]
P = Path(sys.argv[1])
sys.path[:0] = [str(S), str(S / "baselines"), str(S / "tools")]
import eval21, naive_diff19  # noqa: E402
from predict_isolated import input_records  # noqa: E402

KEYS = ("micro_f1", "strict_micro_f1", "macro_f1", "loc_f1", "review_cost", "review_cost_1to1", "clean_flag_rate")
out = {}
for split, fn in (("train", "split-train.jsonl"), ("test", "split-gold.jsonl")):
    corpus = eval21.load_corpus(P / fn)
    eval21.validate_corpus(corpus)
    sol = naive_diff19.Solution()
    diff = {rec["case_id"]: [{"chunk_idx": u["chunk_idx"], **e}
                             for u in rec["units"] for e in sol.detect_events(dict(u))]
            for rec in input_records(corpus)}
    res = {}
    for name, pred in (("empty", {r["case_id"]: [] for r in corpus}), ("diff", diff),
                       ("oracle", eval21.gold_as_predictions(corpus))):
        s = eval21.score(corpus, pred)
        res[name] = {k: s[k] for k in KEYS} | {"counts": s["counts"]}
        if name == "diff":
            res[name]["per_label"] = {l: {k: d[k] for k in ("gold", "pred", "f1")} for l, d in s["per_label"].items()}
    sweep = {}
    for t in (0.05, 0.25, 0.5, 0.75, 1.0):
        eval21.MIN_SPAN = t
        sweep[t] = eval21.score(corpus, diff)["micro_f1"]
    eval21.MIN_SPAN = 0.50
    res["diff_min_span_sweep"] = sweep
    out[split] = res
print(json.dumps(out, indent=1))
