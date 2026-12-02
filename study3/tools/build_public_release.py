#!/usr/bin/env python3
"""Build the public release of granular-100x100-v1.0: both annotated splits,
reference, rubric, teaching examples, evaluator and a baseline.

    python3 -I study3/tools/build_public_release.py \
        --frozen <private frozen snapshot dir> \
        --out <fresh output dir> [--audio <dir of case_id.flac + reciters.json>]

The test split was held out during every experiment and is released after them
(2026-11-30). Internal test ids rNNN become test-NNN (same number). Fields are
allowlisted, so a new private field in the source never leaks. Aborts if an
internal id, a recording UUID, a long digit run (account ids), an absolute path
or internal review wording appears in the output.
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
    (re.compile(r"^User adjudication: t"), "T"),
    (re.compile(r"New benign representation label for user review; unlike"), "Unlike"),
    (re.compile(r", rendered انا in titles\.clean\."), ", rendered انا in a hamza-folded text."),
    (re.compile(r"Same 2:221 ending intrusion as new-002 but"), "Same 2:221 ending intrusion as in another recording, but"),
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


def public_id(text: str) -> str:
    return re.sub(r"\br(\d{3})\b", r"test-\1", text)


def release_record(rec: dict, split: str, audio_cases: set[str] = frozenset()) -> dict:
    rec = json.loads(public_id(json.dumps(rec, ensure_ascii=False)))  # notes may cite test cases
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
    return {"case_id": rec["case_id"], "split": split, "has_audio": rec["case_id"] in audio_cases, "summary": clean(rec.get("summary") or ""),
            "transcript": rec["transcript"], "units": units, "events": events}


FORBIDDEN = [re.compile(p) for p in (r"\br\d{3}\b", r"\bgold-?\d", r"[0-9a-f]{8}-[0-9a-f]{4}-",
                                     r"\d{7,}", r"/Users/", r"/home/", r"\bowner\b",
                                     r"\badjudicat", r"quran\.json", r"titles\.", r"\blegacy\b", r"study3",
                                     r"needs (?:review|confirmation)", r"\bdraft\b",
                                     r"\bnew-\d{3}\b")]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--frozen", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--audio", type=Path, help="dir of <case_id>.flac + reciters.json {case_id: R1|R2}; "
                    "recordings of reciters who agreed to publication only")
    a = ap.parse_args()
    if a.out.exists():
        ap.error("--out must not exist")
    train = [json.loads(l) for l in (a.frozen / "split-train.jsonl").read_text().splitlines() if l.strip()]
    test = [json.loads(l) for l in (a.frozen / "split-gold.jsonl").read_text().splitlines() if l.strip()]
    for name, recs in (("train", train), ("test", test)):
        if len(recs) != 100 or any(r.get("review_status") != "approved" for r in recs):
            raise SystemExit(f"expected 100 approved {name} records")
    if {r["case_id"] for r in test} & {r["case_id"] for r in train}:
        raise SystemExit("train/test case ids overlap")

    out = a.out
    (out / "data").mkdir(parents=True)
    (out / "baselines").mkdir()
    audio_cases = set()
    if a.audio:
        audio_cases = {public_id(k) for k in json.loads((a.audio / "reciters.json").read_text())}
    rows = [release_record(r, "train", audio_cases) for r in train]
    test_rows = [release_record(r, "test", audio_cases) for r in test]
    (out / "data/train.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    (out / "data/test.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in test_rows))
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
        reciters = {public_id(k): v for k, v in json.loads((a.audio / "reciters.json").read_text()).items()}
        if not set(reciters) <= {r["case_id"] for r in rows + test_rows}:
            raise SystemExit("audio for a case outside the release")
        # Hugging Face audiofolder layout: one directory per split, each with its metadata.jsonl.
        split_of = {r["case_id"]: r["split"] for r in rows + test_rows}
        meta = {"train": [], "test": []}
        for case, who in sorted(reciters.items()):
            src = a.audio / f"{case}.flac"
            if not src.exists():  # audio dir may still use internal test ids
                src = a.audio / f"{case.replace('test-', 'r')}.flac"
            dest = out / "audio" / split_of[case]
            dest.mkdir(parents=True, exist_ok=True)
            shutil.copy(src, dest / f"{case}.flac")
            meta[split_of[case]].append({"file_name": f"{case}.flac", "case_id": case, "reciter": who})
        for sp, m in meta.items():
            (out / "audio" / sp / "metadata.jsonl").write_text("".join(json.dumps(x) + "\n" for x in m))

    for path in out.rglob("*"):
        if path.is_file() and path.suffix in {".jsonl", ".json", ".md", ".py"} and path.name not in {"quran-reference.json", "tanzil-quran-simple-clean.txt"}:
            text = path.read_text()
            for pat in FORBIDDEN:
                m = pat.search(text)
                if m:
                    raise SystemExit(f"forbidden pattern {pat.pattern!r} in {path.relative_to(out)}: {m.group(0)!r}")
    sums = [f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(out)}"
            for p in sorted(out.rglob("*")) if p.is_file()]
    (out / "SHA256SUMS").write_text("\n".join(sums) + "\n")
    allr = rows + test_rows
    print(f"wrote {out}: {len(rows)}+{len(test_rows)} cases (transcripts), {sum(len(r['units']) for r in allr)} units, "
          f"{sum(len(r['events']) for r in allr)} events"
          + (f", {len(reciters)} audio files" if a.audio else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
