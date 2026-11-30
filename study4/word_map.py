#!/usr/bin/env python3
"""Map Tilawa's Uthmani word positions to the dataset's simple-clean tokens.

Tilawa's WordRef {surah, ayah, word} indexes `w` (1-based) in its ref-v3.json.
The dataset tokenizes the Tanzil simple-clean text on whitespace. Both are reduced
to bare letters (marks removed, alif forms unified) and aligned character by
character per ayah; each Uthmani word maps to every token its letters land in.

    from word_map import load_maps
    maps = load_maps(ref_v3_path, quran_reference_path, ayah_ids)
    maps["002189"][24]  # -> [token indices], 0-based, in reference_tokens
"""
from __future__ import annotations

import difflib
import json
import re
import unicodedata

ALIF = str.maketrans({"ٱ": "ا", "أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي"})
DROP = re.compile("[ؐ-ًؚ-ٰٟۖ-ۭـۥۦ]")


def bare(word: str) -> str:
    word = unicodedata.normalize("NFC", word)
    return DROP.sub("", word).translate(ALIF).replace("ء", "")


def map_ayah(uthmani: list[str], tokens: list[str]) -> dict[int, list[int]]:
    """{uthmani word (1-based): [token index (0-based)]}."""
    u_chars, u_owner = [], []
    for i, w in enumerate(uthmani, 1):
        for c in bare(w):
            u_chars.append(c)
            u_owner.append(i)
    t_chars, t_owner = [], []
    for j, t in enumerate(tokens):
        for c in bare(t):
            t_chars.append(c)
            t_owner.append(j)
    hits: dict[int, dict[int, int]] = {i: {} for i in range(1, len(uthmani) + 1)}

    def hit(i: int, j: int) -> None:
        hits[i][j] = hits[i].get(j, 0) + 1

    sm = difflib.SequenceMatcher(None, u_chars, t_chars, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                hit(u_owner[i1 + k], t_owner[j1 + k])
        elif tag == "replace":
            # Spread the replaced run proportionally (spelling variants, e.g. صلوة / صلاة).
            for k in range(i2 - i1):
                hit(u_owner[i1 + k], t_owner[j1 + min(j2 - j1 - 1, (k * (j2 - j1)) // (i2 - i1))])
    # A token counts for a word when it holds more than one of the word's letters, or when
    # that single letter is the token's whole share (one-letter tokens, e.g. و).
    t_len = {j: t_owner.count(j) for j in set(t_owner)}
    out: dict[int, set[int]] = {}
    for i, h in hits.items():
        best = max(h.values(), default=0)
        out[i] = {j for j, n in h.items() if n >= 2 or n == best or n == t_len.get(j)}
    # A token no word claimed goes to the word with the most letters in it.
    claimed = {j for v in out.values() for j in v}
    for j in set(t_owner) - claimed:
        owners = [(h.get(j, 0), i) for i, h in hits.items() if h.get(j)]
        if owners:
            out[max(owners)[1]].add(j)
    # A word whose letters all fell in a deletion inherits its neighbour's tokens.
    for i in range(1, len(uthmani) + 1):
        if not out[i]:
            near = out.get(i - 1) or out.get(i + 1) or set()
            out[i] = set(near)
    return {i: sorted(v) for i, v in out.items()}


def load_maps(ref_v3_path: str, reference_path: str, ayah_ids) -> dict[str, dict[int, list[int]]]:
    ref = json.load(open(ref_v3_path, encoding="utf-8"))
    uth = {f"{a['s']:03d}{a['a']:03d}": a["w"] for a in ref["ayahs"]}
    simple = json.load(open(reference_path, encoding="utf-8"))
    return {aid: map_ayah(uth[aid], simple[aid].split()) for aid in ayah_ids}


if __name__ == "__main__":
    import sys
    ref_v3, reference, release = sys.argv[1:4]
    ids = sorted({u["ayah_id"] for sp in ("train", "test")
                  for line in open(f"{release}/data/{sp}.jsonl", encoding="utf-8")
                  for u in json.loads(line)["units"] if u["ayah_id"]})
    maps = load_maps(ref_v3, reference, ids)
    simple = json.load(open(reference, encoding="utf-8"))
    one_to_one = sum(all(len(v) == 1 for v in m.values()) and len(m) == len(simple[a].split()) for a, m in maps.items())
    uncovered = sum(bool(set(range(len(simple[a].split()))) - {t for v in m.values() for t in v}) for a, m in maps.items())
    print(f"{len(ids)} ayahs: {one_to_one} map word-for-word; {uncovered} leave a token unmapped")
    shown = 0
    for a, m in maps.items():
        if any(len(v) != 1 for v in m.values()) and shown < 6:
            ref = json.load(open(ref_v3, encoding="utf-8"))
            u = next(x["w"] for x in ref["ayahs"] if f"{x['s']:03d}{x['a']:03d}" == a)
            print(a, [(u[i - 1], [simple[a].split()[t] for t in v]) for i, v in m.items() if len(v) != 1])
            shown += 1
