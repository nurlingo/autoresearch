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
    path: data/train.jsonl
- config_name: audio
  data_dir: audio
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
| `data/quran-reference.json` | 6,236 ayahs, vowel marks removed, hamza/madda/alif maqsura kept |
| `data/teaching-examples.json` | 20 constructed examples with answers |
| `ANNOTATION-GUIDE.md` | the rubric |
| `evaluate.py` | evaluator v2.3 (label-aware event F1; standard library only) |
| `predict.py` | runs a solution over a split |
| `baselines/plain_diff.py` | the plain-diff baseline |
| `audio/` | original audio for 87 of the 100 train recordings (FLAC, 16 kHz mono, 170 min), with `metadata.jsonl` linking each file to its `case_id` and reciter (`R1`, `R2`) |

The 100-recording **test split is not released**, neither answers nor inputs, so that it
stays a test. To be scored on it, submit a self-contained `solution.py` (standard
library only, no network); it is run once, in isolation, and aggregate scores are
returned. Contact via the repository's discussion page.

## Audio

`audio/` holds the original recordings for 87 of the 100 train recordings, losslessly
converted to FLAC. Load them with `load_dataset("nurlingo/quran-recitation-events", "audio")`
and join on `case_id`. Only part of the audio is released, for two reasons:

- **Consent.** The recordings come from learners using an application. Its privacy
  policy allows publishing anonymized data, and a transcript stripped of identifiers
  is that; a voice is not anonymous. Audio is therefore released only for reciters who
  agreed to it individually: two, both authors of the accompanying work (`R1`, 78
  recordings; `R2`, 9).
- **The test split stays a test.** These two reciters also have 75 recordings in the
  test split. Their audio is withheld like every other test input, because anyone
  could transcribe it and recover the hidden test transcripts.

The audio covers two speakers, so it is not a sample of learners in general.

## Record format

Each line is one recording: `case_id`, `summary`, `transcript`, `units`, `events`.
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
reciters who agreed to its publication (R1: 78 recordings, R2: 9), both authors of
the accompanying work; it is the recording as stored, losslessly converted to FLAC
with file metadata removed. Audio of the other train recordings and of the test
split is not released. Annotations were drafted with
an LLM assistant and every recording was reviewed and approved by one human annotator.

The reference text is the Tanzil Quran Text (Simple Clean, Version 1.1),
Copyright (C) 2007-2026 Tanzil Project, https://tanzil.net, licensed CC BY 3.0.
`data/quran-reference.json` maps each ayah id to that text unchanged, except that
the basmala Tanzil prefixes to the first ayah of 112 surahs is kept as a separate
unit. A verbatim copy with Tanzil's copyright notice and terms of use is
`data/tanzil-quran-simple-clean.txt`; the Tanzil text may not be changed and is
subject to those terms. Everything else is CC BY 4.0. Do not attempt to
re-identify the reciters.
