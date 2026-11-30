---
license: cc-by-4.0
language:
- ar
pretty_name: What Counts as a Mistake? Quran recitation transcript events
size_categories:
- n<1K
task_categories:
- token-classification
tags:
- quran
- recitation
- asr
- error-annotation
- benchmark
configs:
- config_name: default
  data_files:
  - split: train
    path: data/train.parquet
  - split: test
    path: data/test.parquet
- config_name: audio
  data_files:
  - split: train
    path: audio/train.parquet
  - split: test
    path: audio/test.parquet
---

# What Counts as a Mistake? Quran recitation transcript events

ASR transcripts of Quran recitations from a memorization application, compared with
the reference text and annotated as typed, localized **events**. The labels separate
what a teacher would correct from what a teacher would let pass:

| | labels |
|---|---|
| mistake | `substitution_mistake`, `omission_mistake`, `insertion_mistake` |
| corrected | `substitution_corrected`, `omission_corrected` |
| benign | `repetition_benign`, `letters_benign`, `spelling_benign`, `basmala_benign`, `isti3adha_benign` |

A reviewed unit with no event is clean. The full rubric is `ANNOTATION-GUIDE.md`.

## Contents

| file | |
|---|---|
| `data/train.jsonl` | 100 annotated recordings: 697 units (675 ayahs, 22 opening formulas), 290 events |
| `data/test.jsonl` | 100 annotated recordings: 341 units (309 ayahs, 32 opening formulas), 179 events |
| `data/quran-reference.json` | 6,236 ayahs, vowel marks removed, hamza/madda/alif maqsura kept |
| `data/teaching-examples.json` | 20 constructed examples with answers |
| `ANNOTATION-GUIDE.md` | the rubric |
| `evaluate.py` | evaluator v2.3 (label-aware event F1; standard library only) |
| `predict.py` | runs a solution over a split |
| `baselines/plain_diff.py` | the plain-diff baseline |
| `data/{train,test}.parquet` | the same records, for `load_dataset` and the viewer |
| `audio/{train,test}.parquet` | original audio for 162 of the 200 recordings (FLAC bytes, 16 kHz mono, 236 min) with `case_id` and reciter (`R1`, `R2`) |

## Splits

All 200 recordings are released, with their split in the `split` field. The test
split was held out during every experiment in the accompanying paper: no development
environment contained it, and it was read only by the evaluator after a solution was
frozen. It was released afterwards. Use it as you like, including resplitting; to
compare with the paper's numbers, train on `train` and report on `test`. Results on
`test` published from now on are not protected from contamination.

No recording and no event-bearing ayah transcript occurs in both splits. The 200
recordings come from twelve learner accounts, and the splits do not separate them:
one account contributes 131 recordings. A test score therefore measures new
recordings of mostly familiar voices, not new reciters.

## Audio

`audio/` holds the original recordings for 162 of the 200 recordings (both splits),
losslessly converted to FLAC and stored in Parquet. Load them with
`load_dataset("nurlingo/quran-recitation-events", "audio")` and join on `case_id`;
`ds.cast_column("audio", Audio(decode=False))` gives the FLAC bytes unchanged.

Only part of the audio is released, because of consent. The recordings come from
learners using an application. Its privacy policy allows publishing anonymized data,
and a transcript stripped of identifiers is that; a voice is not anonymous. Audio is
therefore released only for reciters who agreed to it individually: two, both
authors of the accompanying work (`R1`, 131 recordings; `R2`, 31). The other ten
accounts' 38 recordings have transcripts and annotations but no audio. The audio
covers two speakers, so it is not a sample of learners in general.

## Record format

Each line is one recording: `case_id`, `split`, `summary`, `transcript`, `units`, `events`.
A unit has `chunk_idx` (`-1` for an opening formula), `ayah_id`, `transcript`,
`transcript_tokens`, `reference_text`, `reference_tokens`, `event_ids`, `summary`.
An event has `label`, `hyp_locations` (every place it occurs: chunk and half-open
token span into `transcript_tokens`), `reference` (ayah id and half-open span into
that ayah's `reference_tokens`), and a `note` explaining the label. A repeated or
repaired attempt lists every occurrence. Empty spans anchor omissions and insertions.

## Quick start

```sh
python3 predict.py --solution baselines/plain_diff.py --corpus data/train.jsonl --out preds.json
python3 evaluate.py --corpus data/train.jsonl --pred preds.json
python3 predict.py --solution baselines/plain_diff.py --corpus data/test.jsonl --out preds-test.json
python3 evaluate.py --corpus data/test.jsonl --pred preds-test.json
```

Plain diff: train micro F1 0.545, test 0.491.

## Related

- [nurlingo/quran-recitation-detect-split](https://huggingface.co/datasets/nurlingo/quran-recitation-detect-split):
  the earlier release from the same application, for ayah detection and splitting.
  Most transcripts here appeared there, with ayah assignments but without these
  annotations.
- Askarbekuly, Al Mdfaa, Helaly, Ferrer, Mazzara. *Autoresearch with Coding Agents:
  Generalizers and Metric-Maximizers on Quran Recitation Data.* AIST 2026, LNCS.
  [doi:10.1007/978-3-032-41546-2_25](https://doi.org/10.1007/978-3-032-41546-2_25)
- Salameh, Al Mdfaa, Askarbekuly, Mazzara. *Quranic Audio Dataset: Crowdsourced and
  Labeled Recitation from Non-Arabic Speakers.* Procedia Computer Science 246, 2024.
  [doi:10.1016/j.procs.2024.09.404](https://doi.org/10.1016/j.procs.2024.09.404)

## Provenance and licence

Transcripts are stored ASR output with vowel marks removed. Learner identities,
recording ids and timestamps are not included. Audio is included only for the two
reciters who agreed to its publication (R1: 131 recordings, R2: 31), both authors of
the accompanying work; it is the recording as stored, losslessly converted to FLAC
with file metadata removed. Audio of the other recordings is not released. Annotations were drafted with
an LLM assistant and every recording was reviewed and approved by one human annotator.

The reference text is the Tanzil Quran Text (Simple Clean, Version 1.1),
Copyright (C) 2007-2026 Tanzil Project, https://tanzil.net, licensed CC BY 3.0.
`data/quran-reference.json` maps each ayah id to that text unchanged, except that
the basmala Tanzil prefixes to the first ayah of 112 surahs is kept as a separate
unit. A verbatim copy with Tanzil's copyright notice and terms of use is
`data/tanzil-quran-simple-clean.txt`; the Tanzil text may not be changed and is
subject to those terms. Everything else is CC BY 4.0. Do not attempt to
re-identify the reciters.
