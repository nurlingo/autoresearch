#!/usr/bin/env python3
"""Build a local listening page for the transcript disagreements.

    python3 -I study4/listen.py <release dir> <transcripts.json> <flac dir> <out dir>

Neighbouring disagreeing words of one recording (same direction, gap of at most one
word) become one item, so a dropped stretch is one clip, not forty. Each item gets an
audio clip (1.5 s before to 2.5 s after, from Tilawa's timing), the reference words,
the OpenAI transcript of those ayahs with the gold labels, and what Tilawa heard.
Verdicts are kept in the browser (localStorage) and exported as JSON.

Directions:
- openai_problem: the OpenAI transcript (gold) has a mistake there, Tilawa heard the reference.
- tilawa_problem: Tilawa heard a different or missing word, the OpenAI transcript matches.
- extra: one transcript has extra material (repeat, false start, insertion) the other lacks.
"""
from __future__ import annotations

import html
import json
import subprocess
import sys
from pathlib import Path

SHORT = str.maketrans({"a": "", "i": "", "u": "", "A": "ا", "I": "ي", "U": "و", "ں": "ن", "|": " "})


def readable(phon: str) -> str:
    """Tilawa phonemes as unvowelled letters: long vowels as letters, short ones dropped."""
    return phon.translate(SHORT)


def direction(w):
    o_bad = w["openai"] != "match"
    t_bad = w["tilawa"] in ("differ", "missing")
    if o_bad and not t_bad:
        return "openai_problem"
    if t_bad and not o_bad:
        return "tilawa_problem"
    if bool(w["tilawa_extra"]) != bool(w["openai_extra"]):
        return "extra"
    return None


def main() -> int:
    release, tr_path, flac_dir, out = map(Path, sys.argv[1:5])
    recs = {}
    for sp in ("train", "test"):
        for line in (release / f"data/{sp}.jsonl").read_text().splitlines():
            r = json.loads(line)
            recs[r["case_id"]] = r
    data = json.loads(tr_path.read_text())
    items = []
    for case, words in data["words"].items():
        cur = None
        for idx, w in enumerate(words):
            d = direction(w)
            if d and cur and cur["dir"] == d and idx - cur["last"] <= 2:
                cur["words"].append(w)
                cur["last"] = idx
                continue
            if d:
                cur = {"case": case, "dir": d, "words": [w], "last": idx, "first": idx}
                items.append(cur)
        # timing for each item: Tilawa's time of its first and last word, else the neighbours'
        for it in (i for i in items if i["case"] == case):
            lo = next((words[k]["ms"] for k in range(it["first"], -1, -1) if words[k]["ms"] is not None), 0)
            hi = next((words[k]["ms"] for k in range(it["last"] + 1, len(words)) if words[k]["ms"] is not None), None)
            it["start"] = max(0, lo / 1000 - 1.5)
            it["end"] = (hi / 1000 + 1.0) if hi is not None else it["start"] + 8
            it["end"] = max(it["end"], it["start"] + 3)
    order = {"openai_problem": 0, "tilawa_problem": 1, "extra": 2}
    items.sort(key=lambda i: (order[i["dir"]], -len(i["words"]), i["case"]))

    (out / "clips").mkdir(parents=True, exist_ok=True)
    rows = []
    for n, it in enumerate(items, 1):
        case = it["case"]
        src = next(p for p in (flac_dir / f"{case}.flac", flac_dir / f"{case.replace('test-', 'r')}.flac") if p.exists())
        clip = f"clips/{n:03d}-{case}.m4a"
        if not (out / clip).exists():
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{it['start']:.2f}", "-t",
                            f"{it['end'] - it['start']:.2f}", "-i", str(src), "-c:a", "aac", "-b:a", "64k",
                            str(out / clip)], check=True)
        rec = recs[case]
        ayahs = sorted({w["ayah"] for w in it["words"]})
        units = [u for u in rec["units"] if u["ayah_id"] in ayahs]
        labels = [f"{e['label']}: {e['reference']['words'] or '∅'} ← {' / '.join(l['words'] or '∅' for l in e['hyp_locations'])}"
                  for e in rec["events"] if e["reference"].get("ayah_id") in ayahs]
        a0, a1 = it["words"][0], it["words"][-1]
        rows.append({
            "id": f"{n:03d}", "case": case, "dir": it["dir"], "clip": clip,
            "span": f"{int(a0['ayah'][:3])}:{int(a0['ayah'][3:])}:{a0['word']}"
                    + ("" if a0 is a1 else f" – {int(a1['ayah'][:3])}:{int(a1['ayah'][3:])}:{a1['word']}"),
            "time": f"{it['start']:.1f}–{it['end']:.1f} s", "n_words": len(it["words"]),
            "reference": " ".join(w["text"] for w in it["words"]),
            "openai": " | ".join(u["transcript"] or "∅ (empty)" for u in units),
            "gold": labels,
            "tilawa": " ".join(readable(w["heard"]) or "∅" for w in it["words"]),
            "tilawa_phon": " ".join(w["heard"] or "∅" for w in it["words"]),
            "tilawa_extra": [readable(x) for w in it["words"] for x in w["tilawa_extra"]],
            "status": ", ".join(f"{w['text']}: openai {w['openai']}, tilawa {w['tilawa']}" for w in it["words"][:6])
                      + (" …" if len(it["words"]) > 6 else ""),
        })
    (out / "items.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1))
    page = (Path(__file__).parent / "listen_template.html").read_text()
    (out / "index.html").write_text(page.replace("/*ITEMS*/[]", json.dumps(rows, ensure_ascii=False)))
    counts = {d: sum(r["dir"] == d for r in rows) for d in order}
    print(f"{len(rows)} items: {counts}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
