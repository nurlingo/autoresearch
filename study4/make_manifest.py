#!/usr/bin/env python3
"""Manifest for runner/run.mjs: each recording with audio, and its annotated passage.

    python3 -I study4/make_manifest.py <release dir> <flac dir> <out manifest.json>

<release dir> is a built public release (data/{train,test}.jsonl). <flac dir> holds
<case_id>.flac; test audio may still be named by internal id (test-NNN -> rNNN).
The passage is the surah and the first and last annotated ayah of the recording.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path


def main() -> int:
    release, flac, out = map(Path, sys.argv[1:4])
    items = []
    for split in ("train", "test"):
        for line in (release / f"data/{split}.jsonl").read_text().splitlines():
            rec = json.loads(line)
            case = rec["case_id"]
            audio = next((p for p in (flac / f"{case}.flac", flac / f"{case.replace('test-', 'r')}.flac") if p.exists()), None)
            if audio is None:
                continue
            ayahs = sorted(u["ayah_id"] for u in rec["units"] if u["ayah_id"])
            surahs = {a[:3] for a in ayahs}
            if len(surahs) != 1:
                raise SystemExit(f"{case}: spans surahs {sorted(surahs)}")
            items.append({"case_id": case, "split": split, "audio": str(audio), "surah": int(ayahs[0][:3]),
                          "fromAyah": int(ayahs[0][3:]), "toAyah": int(ayahs[-1][3:])})
    out.write_text(json.dumps(items, indent=1))
    print(f"{len(items)} recordings with audio")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
