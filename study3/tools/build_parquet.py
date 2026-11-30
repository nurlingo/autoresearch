#!/usr/bin/env python3
"""Add Hugging Face Parquet files to a bundle made by build_public_release.py.

    <venv with datasets>/python study3/tools/build_parquet.py <bundle dir>

The `datasets` library infers one loader for the whole repository from its
first config, so a JSON transcript config and an audio-folder config cannot
coexist (the audio config is then read as JSON and fails). Both configs are
therefore Parquet:

- data/{split}.parquet  — the same records as data/{split}.jsonl (kept for the scripts)
- audio/{split}.parquet — case_id, reciter and the FLAC bytes as an Audio column;
  replaces audio/{split}/*.flac and its metadata.jsonl

Needs `datasets` (not the standard library), so it is a separate step.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path

import pyarrow as pa
from datasets import Audio, Dataset, DatasetInfo, Features, Value


def main() -> int:
    out = Path(sys.argv[1])
    for split in ("train", "test"):
        rows = [json.loads(l) for l in (out / f"data/{split}.jsonl").read_text().splitlines() if l.strip()]
        Dataset.from_list(rows).to_parquet(str(out / f"data/{split}.parquet"))

        folder = out / "audio" / split
        if not folder.is_dir():
            continue
        meta = [json.loads(l) for l in (folder / "metadata.jsonl").read_text().splitlines() if l.strip()]
        # Built from an Arrow table so the FLAC bytes are stored as-is (no re-encoding,
        # which would also need torchcodec); the Audio feature tells readers to decode.
        table = pa.table({
            "case_id": [m["case_id"] for m in meta],
            "reciter": [m["reciter"] for m in meta],
            "audio": pa.array([{"bytes": (folder / m["file_name"]).read_bytes(), "path": m["file_name"]} for m in meta],
                              type=pa.struct([("bytes", pa.binary()), ("path", pa.string())])),
        })
        feats = Features({"case_id": Value("string"), "reciter": Value("string"), "audio": Audio(sampling_rate=16000)})
        ds = Dataset(table, info=DatasetInfo(features=feats))
        ds.to_parquet(str(out / f"audio/{split}.parquet"))
        shutil.rmtree(folder)
        print(f"{split}: {len(rows)} records, {len(meta)} audio files")
    sums = [f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(out)}"
            for p in sorted(out.rglob("*")) if p.is_file() and p.name != "SHA256SUMS"]
    (out / "SHA256SUMS").write_text("\n".join(sums) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
