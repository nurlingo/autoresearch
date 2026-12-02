# Study 4: what the recognizer hides

**Status (2026-12-01): steps 1–3 run on the 162 recordings with public audio; listening queue built, not yet judged.**

Focus: the transcripts, not Tilawa's mistake checker. Its phoneme stream is compared
with the OpenAI transcript word by word against the reference (`transcripts.py`).

| Code | Does |
|---|---|
| `make_manifest.py` | recordings with audio and their annotated passage |
| `runner/run.mjs` | runs `@tilawa/core` 2.0.0 (declared passage or free recitation), saves events and phonemes |
| `word_map.py` | Tilawa's Uthmani word positions to the dataset's simple-clean tokens |
| `compare.py` | Tilawa's checker decisions vs the gold events |
| `transcripts.py` | per reference word: OpenAI (via gold) vs Tilawa (phonemes) — match / differ / missing, plus pause, vowel and one-consonant levels |
| `listen.py`, `listen_template.html` | local page: each disagreement as an audio clip with both transcripts and verdict keys |

Outputs (run files, clips, verdicts) stay outside the repository.

Findings and what was done about each: [FINDINGS.md](FINDINGS.md).

### First results (before listening)

- **The phoneme stream is the same in both modes** on all 162 recordings: the
  transcript comparison does not depend on whether the passage is declared.
- **Per reference word (9,528 words):** both match 8,850; OpenAI shows a mistake where
  Tilawa hears the reference 256; Tilawa shows one where OpenAI matches 84; both show
  one 382. Pause endings, vowel length and single-consonant differences are kept apart
  (348 words differ by one consonant: pronunciation or recognizer noise).
- **Listening queue:** 425 items (137 OpenAI-only, 78 Tilawa-only, 210 extra material).
- **One dropped stretch:** in one recording the OpenAI transcript is empty for 12
  consecutive ayahs (about 55 s of speech at normal loudness); Tilawa hears all 12 in
  order. The gold records them as omissions. To be confirmed by ear; if confirmed, the
  cause is likely how the audio reached the recognizer, not recognition.
- **Free recitation (Tilawa finds the place itself):** 98.4% of the recited ayahs
  found, 94.1% of reported ayahs right; 123 of 162 recordings exactly right. Misses
  are surahs opening with letter names (7:1, 19:1, 42:1); wrong additions are mostly
  a neighbouring ayah, or 2:67 locked during the isti'adha. Free mode ran about 2.7x
  faster than real time on an M4, declared mode about 14x.

## Question

The study 3 annotations (`granular-100x100-v1.0`, published as
[nurlingo/quran-recitation-events](https://huggingface.co/datasets/nurlingo/quran-recitation-events))
describe the OpenAI transcript, not the audio. A text recognizer with a language
model can write the expected word where the reciter made a mistake: the gold then
calls that place clean, and every detector inherits the miss. The paper lists this
as a limitation ("any error the recognizer silently corrects"). Study 4 measures it.

How often does the stored transcript hide a real mistake, or invent one?

## Second opinion: Tilawa

[yazinsai/tilawa](https://github.com/yazinsai/tilawa) 1.0 preview (`@tilawa/core@next`):

- A streaming phoneme recognizer (Zipformer2 + CTC, 68 MB, int8 ONNX), distilled from
  `obadx/muaalem-model-v3_2`. It outputs phonemes, vowels included, not text, so no
  language model rewrites what it heard. Its own lab found Whisper "writes down the
  verse it expects, not what was said" (`docs/benchmarks/lab-review-asr-v1.md`).
- A checker in the SDK matches the phonemes to the passage and reports `wrong_word`,
  `omitted_word`, `added_word`, `skipped_passage`, with `resolved` for
  self-corrections. These map to our substitution / omission / insertion and
  `_corrected` labels. It has no benign labels.
- Runs offline in Node, about 1/18 of real time on an M4. Code MIT, weights CC BY 4.0.
- Its learner-audio evaluation is small: 87.5% recall, 81% precision on 64 mistakes,
  and no learner examples of added words or skipped passages.

## Data

- 162 recordings with public audio (reciters R1, R2; both splits).
- The other 38 recordings' audio stays private. Tilawa runs locally, so they can be
  processed without the audio leaving the machine; only aggregates are reported.

## Pilot

1. **Run.** `startMemorization` with each recording's annotated ayah range,
   `recordEvidence: true`. Keep checker events, positions and phoneme evidence.
2. **Map.** Tilawa locates words in the Uthmani Hafs text; the dataset uses Tanzil
   simple-clean tokens. Build a word map per ayah (they differ at a few boundaries,
   e.g. يا أيها). Convert Tilawa events to the dataset's event format.
3. **Compare** per reference word:
   - Tilawa flags a mistake, gold is clean: candidate **hidden by the transcript**.
   - Gold has a mistake, Tilawa does not flag it: candidate **transcript artefact**
     or Tilawa miss.
   - Also score Tilawa with `evaluate.py` on the mistake and corrected labels, next
     to the transcript pipeline (plain diff, run 3 detector at 0.945).
4. **Listen.** A human listens only to the disagreements and records what the audio
   contains: `audio_mistake`, `audio_clean`, `unclear`.

## Outcomes

- **Measured:** the share of gold-clean words that hide a real mistake, and of gold
  mistakes the audio does not support.
- **If that share matters:** a new paper. Contributions: an audio-verified layer on the
  162 public recordings, the auto-correction rate of a text recognizer on learner
  recitation, and the text pipeline vs the phoneme pipeline vs both together.
  The study 3 paper and its gold stay unchanged.
- **If it is small:** a dataset update and one sentence answering the limitation.
- **Either way:**
  - the dataset gains an `audio_verified` flag per event and the hidden mistakes;
  - the recitation API service can run Tilawa beside the OpenAI transcript and mark
    disagreements as uncertain instead of trusting the transcript.

If Tilawa is too weak on learner audio, try its teacher, `obadx/muaalem-model-v3_2`
(w2v-BERT 2.0, also outputs tajweed attributes).
