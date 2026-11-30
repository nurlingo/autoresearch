#!/usr/bin/env python3
"""Build the public release of granular-100x100-v1.0: the annotated TRAIN split,
reference, rubric, teaching examples, evaluator and a baseline.

    python3 -I study3/tools/build_public_release.py \
        --frozen <private frozen snapshot dir> \
        --out <fresh output dir> [--audio <dir of case_id.flac + reciters.json>]

Test answers and test inputs are not written: the test split is scored on
submitted code (see the generated README). Fields are allowlisted, so a new
private field in the source never leaks. Aborts if a test case id, a recording
UUID, a long digit run (account ids) or an absolute path appears in the output.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]

# Internal review vocabulary -> neutral wording. Dates of approval are dropped.
REWRITES = [
    (re.compile(r",? (?:approved|confirmed) by the owner on \d{4}-\d{2}-\d{2}"), ""),
    (re.compile(r"; extension approved by the owner on \d{4}-\d{2}-\d{2}"), "; approved extension"),
    (re.compile(r"\bOwner-approved\b"), "Approved"),
    (re.compile(r"\bowner-approved\b"), "approved"),
    (re.compile(r"\bThe owner\b"), "The annotator"),
    (re.compile(r"\bthe owner\b"), "the annotator"),
    (re.compile(r"\bOwner\b"), "The annotator"),
    (re.compile(r"\bowner\b"), "annotator"),
    (re.compile(r"\bapproved by the user\b"), "approved"),
]
# Draft wording left in two notes of cases that were later approved as they stand,
# and references to the internal source files of the reference text.
STALE = [
    (re.compile(r"\s*Needs (?:owner|annotator) adjudication\.?"), ""),
    (re.compile(r" against vocalized quran\.json\. The legacy clean reference lost this distinction; "
                r"both original text fields remain intact\."),
     ". A reference that folds hamza forms together would lose this distinction."),
    (re.compile(r"; titles\.clean renders the latter الن\."), "; a hamza-folded text renders the latter الن."),
    # Auto-generated summaries written before review; the approved events settle each point.
    (re.compile(r" in this draft"), ""),
    (re.compile(r"; new example, draft\."), "; new example."),
    (re.compile(r"; current draft respects the supplied two-ayah split\."), "; the annotation keeps the supplied two-ayah split."),
    (re.compile(r"Keep as a reviewable spelling draft, not an unrestricted character-normalization rule\."),
     "Accepted in this context only, not as a general character-normalization rule."),
    (re.compile(r"\s*A spelling or passage interpretation still needs review\."), ""),
    (re.compile(r"Whether the absent 77:44 is an omission still needs confirmation of continuous passage intent\."),
     "The absent 77:44 is not annotated as an omission, since an intended continuous passage was not established."),
    (re.compile(r": it currently yields "), ": it yields "),
    (re.compile(r"\s*It may instead be a whole omitted 149 followed by 150; that split still needs review\."), ""),
    (re.compile(r"خلى / خلا remains a spelling draft for review\."), "خلى / خلا is accepted as a contextual spelling."),
    (re.compile(r";?\s*owner review required\.?"), "."),
    (re.compile(r"^Candidate "), ""),
]


def clean(text: str) -> str:
    for pat, sub in STALE + REWRITES:
        text = pat.sub(sub, text or "")
    return re.sub(r"\.\.$", ".", text).strip()


def release_record(rec: dict) -> dict:
    units = [{k: u[k] for k in ("chunk_idx", "ayah_id", "transcript", "transcript_tokens",
                                "reference_text", "reference_tokens", "event_ids")}
             | {"summary": clean(u.get("summary") or "")} for u in rec["units"]]
    events = []
    for e in rec.get("events") or []:
        ref = e.get("reference") or {}
        events.append({
            "event_id": e["event_id"], "label": e["label"],
            "anchor_chunk_idx": e.get("anchor_chunk_idx"),
            "hyp_locations": [{"chunk_idx": l["chunk_idx"], "span": list(l["span"]), "words": l.get("words", "")}
                              for l in e.get("hyp_locations") or []],
            "reference": {"ayah_id": ref.get("ayah_id"), "span": list(ref.get("span") or [0, 0]),
                          "words": ref.get("words", "")},
            "note": clean(e.get("note") or ""),
        })
    return {"case_id": rec["case_id"], "summary": clean(rec.get("summary") or ""),
            "transcript": rec["transcript"], "units": units, "events": events}


FORBIDDEN = [re.compile(p) for p in (r"\btest-\d{3}\b", r"\bgold-?\d", r"[0-9a-f]{8}-[0-9a-f]{4}-",
                                     r"\d{7,}", r"/Users/", r"/home/", r"\bowner\b",
                                     r"\badjudicat", r"quran\.json", r"titles\.", r"\blegacy\b", r"study3",
                                     r"needs (?:review|confirmation)", r"\bdraft\b")]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--frozen", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--audio", type=Path, help="dir of <case_id>.flac + reciters.json {case_id: R1|R2}; "
                    "train recordings of reciters who agreed to publication only")
    a = ap.parse_args()
    if a.out.exists():
        ap.error("--out must not exist")
    train = [json.loads(l) for l in (a.frozen / "split-train.jsonl").read_text().splitlines() if l.strip()]
    test_ids = {json.loads(l)["case_id"] for l in (a.frozen / "split-gold.jsonl").read_text().splitlines() if l.strip()}
    if len(train) != 100 or any(r.get("review_status") != "approved" for r in train):
        raise SystemExit("expected 100 approved train records")
    if test_ids & {r["case_id"] for r in train}:
        raise SystemExit("train/test case ids overlap")

    out = a.out
    (out / "data").mkdir(parents=True)
    (out / "baselines").mkdir()
    rows = [release_record(r) for r in train]
    (out / "data/train.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    shutil.copy(HERE / "quran-reference.json", out / "data/quran-reference.json")
    teach = json.loads((HERE / "calibration/teaching-current.json").read_text())
    teach["status"] = "constructed teaching examples"
    teach["reference"] = "quran-reference.json"
    for ex in teach["examples"]:
        ex["provenance"] = ("constructed example, adapted from an earlier human-approved example; "
                            "the adaptation to the current reference was checked by an LLM assistant")
        ex["summary"] = clean(ex.get("summary") or "")
        for e in ex.get("events") or []:
            e["note"] = clean(e.get("note") or "")
    (out / "data/teaching-examples.json").write_text(json.dumps(teach, ensure_ascii=False, indent=1) + "\n")
    shutil.copy(HERE / "tanzil/quran-simple-clean.txt", out / "data/tanzil-quran-simple-clean.txt")
    shutil.copy(HERE / "tools/release_templates/ANNOTATION-GUIDE.md", out / "ANNOTATION-GUIDE.md")
    shutil.copy(HERE / "eval21.py", out / "evaluate.py")
    shutil.copy(HERE / "baselines/naive_diff19.py", out / "baselines/plain_diff.py")
    shutil.copy(HERE / "tools/release_templates/README.md", out / "README.md")
    shutil.copy(HERE / "tools/release_templates/predict.py", out / "predict.py")

    if a.audio:
        reciters = json.loads((a.audio / "reciters.json").read_text())
        train_ids = {r["case_id"] for r in rows}
        if not set(reciters) <= train_ids:
            raise SystemExit("audio for a case outside the train split")
        (out / "audio").mkdir()
        meta = []
        for case, who in sorted(reciters.items()):
            shutil.copy(a.audio / f"{case}.flac", out / "audio" / f"{case}.flac")
            meta.append({"file_name": f"{case}.flac", "case_id": case, "reciter": who})
        (out / "audio/metadata.jsonl").write_text("".join(json.dumps(m) + "\n" for m in meta))

    for path in out.rglob("*"):
        if path.is_file() and path.suffix in {".jsonl", ".json", ".md", ".py"} and path.name not in {"quran-reference.json", "tanzil-quran-simple-clean.txt"}:
            text = path.read_text()
            for pat in FORBIDDEN:
                m = pat.search(text)
                if m and not (path.name == "evaluate.py" and pat.pattern == r"\btest-\d{3}\b"):
                    raise SystemExit(f"forbidden pattern {pat.pattern!r} in {path.relative_to(out)}: {m.group(0)!r}")
    sums = [f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(out)}"
            for p in sorted(out.rglob("*")) if p.is_file()]
    (out / "SHA256SUMS").write_text("\n".join(sums) + "\n")
    events = sum(len(r["events"]) for r in rows)
    print(f"wrote {out}: {len(rows)} recordings, {sum(len(r['units']) for r in rows)} units, {events} events"
          + (f", {len(reciters)} audio files" if a.audio else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
