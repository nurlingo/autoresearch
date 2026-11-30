#!/usr/bin/env python3
"""Compare the two transcripts word by word against the reference.

    python3 -I study4/transcripts.py <release dir> <ref-v3.json> <tilawa run dir> <out.json>

Each reference word (Tilawa's Uthmani words of the recited passage) gets a status
from each transcript:

- OpenAI, read through the human-reviewed gold: `match`, `differ` (inside a
  substitution_mistake), `missing` (inside an omission_mistake). A benign spelling
  counts as match. A corrected event or an insertion adds `extra` material at that
  word, as do repetitions.
- Tilawa: its phonemes (word boundaries ignored) aligned to the passage's reference
  phonemes. `match` when every phoneme of the word is heard; `vowel` when only short
  vowels differ (outside the dataset's transcript-only scope, kept for later);
  `missing` when fewer than a third of its phonemes are heard and nothing replaces
  them; otherwise `differ`. A run of 3+ heard phonemes between two reference words
  that no reference word explains is `extra` at the word after it.

Opening formulas before the first word are ignored on both sides.

Items where the statuses disagree form the listening queue, each with the audio
time Tilawa heard that stretch at.
"""
from __future__ import annotations

import difflib
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from word_map import load_maps  # noqa: E402

VOWELS = {"a", "i", "u", "A", "I", "U"}  # short and long: vowel length is not in an unvowelled transcript
NASAL = {"ں", "ن", "م"}  # a tanween's nasal; ں is nasalization, never a letter of its own


def passage_ref(ref_ayahs, surah, a0, a1):
    words, phon, owner = [], [], []
    for a in range(a0, a1 + 1):
        ay = ref_ayahs[(surah, a)]
        for k, (w, p) in enumerate(zip(ay["w"], ay["p"].split("|")), 1):
            words.append({"ayah": f"{surah:03d}{a:03d}", "word": k, "text": w, "phon": p})
            for c in p:
                phon.append(c)
                owner.append(len(words) - 1)
    return words, phon, owner


def tilawa_status(run, ref_ayahs):
    pas = run["passage"]
    words, ref, owner = passage_ref(ref_ayahs, pas["surah"], pas["fromAyah"], pas["toAyah"])
    heard, frames = [], []
    for ev in run["evidence"]:
        for p in ev["phonemes"]:
            for c in p["p"]:
                if c != "|":
                    heard.append(c)
                    frames.append(p["start"] * ev["frameMs"])
    state = [None] * len(ref)  # per reference phoneme: eq / sub / del
    got = [[] for _ in words]  # heard phonemes attributed to each word
    first_ms = [None] * len(words)
    extra = [[] for _ in words]  # heard runs not explained, placed before word i
    sm = difflib.SequenceMatcher(None, ref, heard, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                state[i1 + k] = "eq"
                w = owner[i1 + k]
                got[w].append(heard[j1 + k])
                if first_ms[w] is None:
                    first_ms[w] = frames[j1 + k]
        elif tag == "replace":
            for k in range(i1, i2):
                state[k] = "sub"
            for k in range(j1, j2):
                got[owner[min(i2 - 1, i1 + (k - j1) * (i2 - i1) // (j2 - j1))]].append(heard[k])
            if first_ms[owner[i1]] is None:
                first_ms[owner[i1]] = frames[j1]
            if (j2 - j1) - (i2 - i1) >= 3:
                extra[owner[i1]].append(("".join(heard[j1:j2]), frames[j1]))
        elif tag == "delete":
            for k in range(i1, i2):
                state[k] = "del"
        elif tag == "insert" and j2 - j1 >= 3:
            w = owner[i1] if i1 < len(ref) else len(words) - 1
            extra[w].append(("".join(heard[j1:j2]), frames[j1]))
    out, pos = [], 0
    for i, w in enumerate(words):
        ph = w["phon"]
        st_ph = state[pos:pos + len(ph)]
        pos += len(ph)
        tanween = any("\u064b" <= c <= "\u064d" for c in w["text"])
        cons_n = cons_err = cons_eq = other = 0
        for k, (c, sp) in enumerate(zip(ph, st_ph)):
            # stopping on a word drops its final short vowel, and a tanween's nasal with it
            pause = k >= len(ph) - 2 and (c in VOWELS or (tanween and c in NASAL))
            if c in VOWELS or c == "ں" or pause:
                other += sp != "eq"
                continue
            cons_n += 1
            cons_eq += sp == "eq"
            cons_err += sp != "eq"
        if cons_err == 0:
            st = "match" if other == 0 else "vowel"
        elif cons_eq == 0 or (cons_eq < cons_n / 3 and all(sp != "sub" for sp in st_ph)):
            st = "missing"
        elif cons_err == 1 and cons_n >= 3:
            st = "pron"  # one consonant: pronunciation or recognizer noise, not a different word
        else:
            st = "differ"
        ex = [] if i == 0 else extra[i]  # before the first word: the opening formula
        out.append({**w, "tilawa": st, "heard": "".join(got[i]), "cons_err": cons_err,
                    "tilawa_extra": [e[0] for e in ex],
                    "ms": first_ms[i] if first_ms[i] is not None else (ex[0][1] if ex else None)})
    return out


def openai_status(rec, words, maps):
    """Per Uthmani word, from the gold events on the matching simple-clean tokens."""
    tok_status, tok_extra = {}, Counter()
    for e in rec["events"]:
        ref = e["reference"]
        if not ref.get("ayah_id"):
            continue
        s, t = ref["span"]
        lab = e["label"]
        if lab == "substitution_mistake":
            for k in range(s, t):
                tok_status[(ref["ayah_id"], k)] = "differ"
        elif lab == "omission_mistake":
            for k in range(s, t):
                tok_status[(ref["ayah_id"], k)] = "missing"
        elif lab in ("insertion_mistake", "repetition_benign", "substitution_corrected", "omission_corrected"):
            tok_extra[(ref["ayah_id"], s)] += 1
    for w in words:
        toks = maps[w["ayah"]].get(w["word"], [])
        sts = {tok_status.get((w["ayah"], k), "match") for k in toks}
        w["openai"] = "differ" if "differ" in sts else "missing" if "missing" in sts else "match"
        w["openai_extra"] = sum(tok_extra[(w["ayah"], k)] for k in toks)
        w["tokens"] = toks


def main() -> int:
    release, ref_v3, runs_dir, out_path = sys.argv[1:5]
    ref = json.load(open(ref_v3, encoding="utf-8"))
    ref_ayahs = {(a["s"], a["a"]): a for a in ref["ayahs"]}
    recs = {}
    for sp in ("train", "test"):
        for line in open(f"{release}/data/{sp}.jsonl", encoding="utf-8"):
            r = json.loads(line)
            recs[r["case_id"]] = r
    runs = {p.stem: json.loads(p.read_text()) for p in sorted(Path(runs_dir).glob("*.json"))}
    ayahs = {u["ayah_id"] for c in runs for u in recs[c]["units"] if u["ayah_id"]}
    maps = load_maps(ref_v3, f"{release}/data/quran-reference.json", ayahs)

    counts, queue, per_case = Counter(), [], {}
    for case, run in runs.items():
        words = tilawa_status(run, ref_ayahs)
        rec = recs[case]
        present = {u["ayah_id"] for u in rec["units"] if u["ayah_id"]}
        words = [w for w in words if w["ayah"] in present]  # ayahs inside the range but not recited
        openai_status(rec, words, maps)
        per_case[case] = words
        for w in words:
            o, t = w["openai"], w["tilawa"]
            t_mem = "match" if t in ("vowel", "pron") else t
            counts[f"words {o}/{t}"] += 1
            disagree = (o == "match") != (t_mem == "match")
            extra_disagree = bool(w["tilawa_extra"]) != bool(w["openai_extra"])
            if disagree or extra_disagree:
                queue.append({"case": case, "ayah": w["ayah"], "word": w["word"], "text": w["text"],
                              "openai": o, "tilawa": t, "openai_extra": w["openai_extra"],
                              "tilawa_extra": w["tilawa_extra"], "ref_phon": w["phon"], "ms": w["ms"],
                              "kind": ("word" if disagree else "") + ("+extra" if extra_disagree else "")})
        counts["recordings"] += 1
        counts["words"] += len(words)
    Path(out_path).write_text(json.dumps({"counts": dict(sorted(counts.items())), "queue": queue,
                                          "words": per_case}, ensure_ascii=False))
    for k, v in sorted(counts.items()):
        print(f"{k:28s} {v}")
    print(f"queue: {len(queue)} items in {len({q['case'] for q in queue})} recordings")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
