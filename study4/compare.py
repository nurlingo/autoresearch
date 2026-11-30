#!/usr/bin/env python3
"""Compare Tilawa's decisions with the transcript-based gold, per recording.

    python3 -I study4/compare.py <release dir> <ref-v3.json> <tilawa out dir> <out.json>

Both sides are placed on the dataset's reference tokens (ayah, token index):
- gold: each event's reference span; an insertion (empty span) sits at the token
  before and after its anchor;
- Tilawa: each checker decision's final state, its Uthmani word mapped with word_map.

Families: sub, om, ins (mistakes), corrected, benign. Tilawa has no benign class:
wrong_word -> sub, omitted_word / skipped_passage -> om, added_word -> ins, and a
`resolved` decision -> corrected. Two events match when they share an ayah and their
token sets touch within one token (the evaluator's anchor slack).

Each item gets an audio time from Tilawa's tracker (when it first reached that word),
so a listener can go straight to it. Output: summary counts and every item.
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from word_map import load_maps  # noqa: E402

GOLD_FAMILY = {"substitution_mistake": "sub", "omission_mistake": "om", "insertion_mistake": "ins",
               "substitution_corrected": "corrected", "omission_corrected": "corrected"}
TILAWA_FAMILY = {"wrong_word": "sub", "omitted_word": "om", "skipped_passage": "om", "added_word": "ins"}
MISTAKE = {"sub", "om", "ins"}


def gold_items(rec):
    out = []
    for e in rec["events"]:
        ref = e["reference"]
        if not ref.get("ayah_id"):
            continue  # opening formulas: no reference position
        s, t = ref["span"]
        toks = set(range(s, t)) if t > s else {s - 1, s}
        out.append({"side": "gold", "family": GOLD_FAMILY.get(e["label"], "benign"), "label": e["label"],
                    "ayah": ref["ayah_id"], "tokens": toks, "ref_words": ref.get("words", ""),
                    "heard_words": " / ".join(l["words"] for l in e["hyp_locations"]), "note": e["note"]})
    return out


def tilawa_items(run, maps):
    final = {}
    for e in run["events"]:
        if e["type"] == "checker":
            final[e["id"]] = e  # events arrive in order; the last one is the decision
    first_time = {}
    for e in run["events"]:
        if e["type"] == "position" and e.get("best") and e["state"] == "locked":
            w = e["best"]["word"]
            first_time.setdefault((w["surah"], w["ayah"], w["word"]), e["timeMs"])
    out = []
    for e in final.values():
        loc = e["location"]
        aid = f"{loc['surah']:03d}{loc['ayah']:03d}"
        if e["state"] == "suspected" or aid not in maps:
            continue
        fam = "corrected" if e["state"] == "resolved" else TILAWA_FAMILY.get(e["errorClass"], e["errorClass"])
        toks = set(maps[aid].get(loc["word"], []))
        out.append({"side": "tilawa", "family": fam, "state": e["state"], "class": e["errorClass"], "ayah": aid,
                    "tokens": toks, "word": loc["word"], "expected": e.get("expected"), "observed": e.get("observed"),
                    "confidence": round(e["confidence"], 3), "timeMs": e["timeMs"],
                    "reachedMs": first_time.get((loc["surah"], loc["ayah"], loc["word"]))})
    return out, first_time


def touches(a, b):
    return a["ayah"] == b["ayah"] and any(abs(x - y) <= 1 for x in a["tokens"] for y in b["tokens"])


def main() -> int:
    release, ref_v3, runs_dir, out_path = sys.argv[1:5]
    recs = {}
    for sp in ("train", "test"):
        for line in open(f"{release}/data/{sp}.jsonl", encoding="utf-8"):
            r = json.loads(line)
            recs[r["case_id"]] = r
    runs = {p.stem: json.loads(p.read_text()) for p in Path(runs_dir).glob("*.json")}
    ayahs = {u["ayah_id"] for c in runs for u in recs[c]["units"] if u["ayah_id"]}
    maps = load_maps(ref_v3, f"{release}/data/quran-reference.json", ayahs)

    items, counts = [], Counter()
    for case, run in sorted(runs.items()):
        rec = recs[case]
        gold = gold_items(rec)
        til, first_time = tilawa_items(run, maps)
        used = set()
        for g in gold:
            if g["family"] == "benign":
                hits = [i for i, t in enumerate(til) if t["family"] in MISTAKE and touches(g, t)]
                for i in hits:
                    used.add(i)
                    items.append({"case": case, "kind": "tilawa_flags_gold_benign", "gold": g, "tilawa": til[i]})
                    counts["tilawa_flags_gold_benign"] += 1
                continue
            match = next((i for i, t in enumerate(til) if i not in used and touches(g, t)
                          and (t["state"] == "confirmed" or t["family"] == "corrected")), None)
            near = next((i for i, t in enumerate(til) if i not in used and touches(g, t)), None)
            if match is not None:
                used.add(match)
                t = til[match]
                kind = "agree" if (t["family"] == g["family"] or {t["family"], g["family"]} <= MISTAKE) else "agree_place_differ_kind"
                items.append({"case": case, "kind": kind, "gold": g, "tilawa": t})
            else:
                kind = "gold_only" + ("_tilawa_uncertain" if near is not None else "")
                if near is not None:
                    used.add(near)
                # time: when Tilawa reached the first token's word, if known
                items.append({"case": case, "kind": kind, "gold": g, "tilawa": til[near] if near is not None else None})
            counts[f"{g['family']}:{items[-1]['kind']}"] += 1
        for i, t in enumerate(til):
            if i in used or t["state"] == "uncertain":
                continue
            kind = "tilawa_only" if t["family"] in MISTAKE else "tilawa_only_corrected"
            items.append({"case": case, "kind": kind, "gold": None, "tilawa": t})
            counts[f"{t['family']}:{kind}"] += 1
        counts["recordings"] += 1
        counts["gold_events_in_ayahs"] += len(gold)
        counts["tilawa_decisions"] += len(til)

    for it in items:  # sets are not JSON
        for side in ("gold", "tilawa"):
            if it.get(side):
                it[side]["tokens"] = sorted(it[side]["tokens"])
    Path(out_path).write_text(json.dumps({"counts": dict(sorted(counts.items())), "items": items},
                                         ensure_ascii=False, indent=1))
    for k, v in sorted(counts.items()):
        print(f"{k:45s} {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
