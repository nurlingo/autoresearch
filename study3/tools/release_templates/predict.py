#!/usr/bin/env python3
"""Run a solution over a split and write predictions for evaluate.py.

    python3 predict.py --solution baselines/plain_diff.py --corpus data/train.jsonl --out preds.json
    python3 evaluate.py --corpus data/train.jsonl --pred preds.json

A solution is a file defining `class Solution` with `detect_events(self, chunk) -> list[dict]`,
called once per unit with the fields listed in README.md. Test-split scoring runs this same
interface on submitted code; see README.md.
"""
import argparse
import importlib.util
import json
from pathlib import Path

INPUT_FIELDS = ("chunk_idx", "ayah_id", "transcript", "transcript_tokens", "reference_text", "reference_tokens")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--solution", type=Path, required=True)
    ap.add_argument("--corpus", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    spec = importlib.util.spec_from_file_location("solution", a.solution)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    sol = mod.Solution()
    preds = {}
    for line in a.corpus.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        n = sum(u["chunk_idx"] >= 0 for u in rec["units"])
        rows = []
        for u in rec["units"]:
            chunk = {k: u[k] for k in INPUT_FIELDS} | {"case_id": rec["case_id"], "n_chunks": n}
            for e in sol.detect_events(chunk) or []:
                rows.append({"chunk_idx": u["chunk_idx"], "label": e.get("label"),
                             "hyp_span": e.get("hyp_span"), "ref_span": e.get("ref_span")})
        preds[rec["case_id"]] = rows
    a.out.write_text(json.dumps(preds, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
