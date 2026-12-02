# Study 4 findings log

What was found, the evidence, what was done about it, and its status. Facts and
actions only; interpretation belongs in the paper. One entry per finding, numbered
in the order found; an entry is updated in place when its status changes, with the
date of the change.

Terms as in the dataset card: a **recording** is one recitation, its **audio** the
sound, its **transcript** the recognizer's text, a **case** one dataset record.
Case ids are the public ones (`train-NNN`, `test-NNN`). Private outputs (Tilawa runs,
recognizer reruns, clips) are kept outside the repository and named here by path
relative to the study's output folder.

**Status values:** `observed` (seen in data, not yet checked by ear), `confirmed`
(checked by ear or by a direct test), `rejected` (checked, not so), `context` (a
fact about the setup, not a finding about the data).

---

## F1. The OpenAI recognizer skipped 12 recited ayahs in train-026

- **Status:** confirmed by direct test (2026-12-02); listening item #001 pending.
- **Case:** train-026, surah 80, ayahs 1–42; 231 s of audio, reciter R1.
- **Found:** the stored transcript goes from 80:10 straight to 80:23
  ("…فأنت عنه تلهى كلا لما يقض ما أمره…"). 80:11 and 80:23 both begin with كلا.
  The gold annotates 80:11–22 as 12 `omission_mistake` events.
- **Evidence:**
  1. Tilawa in free recitation (no passage given) locked onto 80:11 through 80:22 in
     order, one ayah every 3–6 s, from 57.1 s to 106.1 s; 80:23 at 114.4 s
     (`free/train-026.json`).
  2. Loudness over 57–112 s is −26.5 dB mean, the same as over 113–168 s; no silence
     of 2 s or more anywhere in the recording (ffmpeg `volumedetect`, `silencedetect`
     at −35 dB).
  3. The service sends the whole file to OpenAI in one call, without chunking
     (`follow_my_reading` `asr_service.py`, `OpenAIWhisperASR`), and this case's
     transcript was not among the 32 re-transcribed during cleaning.
  4. Rerun of `gpt-4o-mini-transcribe` through the production worker, same code path:
     on the full audio, 3 of 3 calls skip the same stretch (101, 101 and 99 words);
     on the 50–120 s segment alone, 1 of 1 call transcribes 80:11–22 completely
     (`asr-reruns/train-026-full-x3.json`, `asr-reruns/train-026-50s-120s.json`,
     script `asr-reruns/transcribe.py`).
  5. The full-audio calls write تلهى (the reference spelling) at 80:10; the segment
     call writes توله there.
- **Done:** gold left unchanged. Entered in the correction list below.

## F2. The OpenAI transcript dropped a false start and two words in train-003

- **Status:** observed (2026-11-30); listening pending.
- **Case:** train-003, 2:189, reciter R1.
- **Found:** the transcript ends "…من أبوابها لعلكم تفلحون". The gold annotates
  واتقوا الله as `omission_mistake`.
- **Evidence:** Tilawa's phoneme stream at that point reads
  "…ءaبوAبiهA | لaعa | وaتaقu | لAهa | لaعaلaكuم | تuفلiحUن": a "لعـ" start, then
  واتقوا الله, then لعلكم (`declared/train-003.json`). Tilawa's own checker marked the
  spot `uncertain`.
- **Done:** gold left unchanged. Entered in the correction list as pending.

## F3. All 200 transcripts come from OpenAI gpt-4o-mini-transcribe

- **Status:** context (2026-12-02).
- **Found:** the 200 recordings are from the application's auto-detect mode, made
  2026-02-10 to 2026-09-16. All 200 transcripts in the dataset are
  `gpt-4o-mini-transcribe` output: 168 as production stored them, 32 transcribed
  again with that model during cleaning (June 2026) because the stored transcript was
  missing (12) or had vowel marks (20).
  - 43 recordings were made on 2026-02-10 to 2026-02-12. Before 2026-02-12 05:52 UTC
    the service had only the Tarteel recognizer (`tarteel-ai/whisper-base-ar-quran`).
    30 of the 43 were re-transcribed (19 vowel marks, 11 missing); the other 13 were
    made on 2026-02-12 between 06:20 and 17:08 UTC, after the commit that added the
    OpenAI recognizer (its deployment time is not recorded).
  - 157 recordings are from 2026-02-14 on; 2 of them were re-transcribed (1 missing,
    1 vowel marks).
  - The service docs of 2026-02-15 state that Tarteel always writes full vowel marks
    and that OpenAI output may or may not have them, and that the auto-detect
    recognizer in production is OpenAI. None of the 168 kept transcripts had vowel
    marks at cleaning. The server today has `AUTODETECT_ASR=openai` and no model
    override.
- **Evidence:** production database (read-only): no recognizer field per record;
  creation times. `follow_my_reading`: commit ac8f947 (2026-02-12) added the OpenAI
  recognizer; `SCORING.md` at 1e90d65; `bot_rerun_openai.jsonl` lists the 60
  re-transcriptions of the earlier export (all `gpt-4o-mini-transcribe`), 32 of them
  dataset recordings.
- **Developer's account (2026-12-02):** every transcript of these recordings was
  produced by OpenAI; OpenAI occasionally returned vowel marks; Google was tried for
  a while and then dropped in favour of OpenAI. This is from memory, not from a log:
  no record shows which recognizer produced each stored transcript, and the 13
  recordings of 2026-02-12 have no evidence beyond it and the absence of vowel marks.
- **Done:** the dataset card names the recognizer and the 168/32 split (release
  2026-12-02).

## F4. A prior observation in the service code: OpenAI models drop repetitions

- **Status:** context (recorded in `follow_my_reading` on 2026-09-16; not re-tested here).
- **Found:** a comment in `asr_service.py` records that on one 107.7 s recording of
  2:221 with four repetitions, `gpt-4o-mini-transcribe`, `gpt-4o-transcribe`,
  `gpt-transcribe` and `whisper-1` each returned none of the repetitions in 11 of 11
  full-length calls, and that Gemini asked to transcribe verbatim returned all four.
  The Gemini provider exists in the service but production auto-detect uses OpenAI.
- **Done:** nothing yet. Candidate for the recognizer comparison (see "Next").

## F5. Word-level comparison of the two transcripts (before listening)

- **Status:** observed (2026-12-01).
- **Found:** over the 162 cases with audio, 9,528 reference words. Per word, OpenAI
  (as read by the gold) vs Tilawa (phonemes aligned to the reference):

  | OpenAI \ Tilawa | match (incl. vowel or one consonant off) | differ / missing |
  |---|---:|---:|
  | match | 8,850 | 84 |
  | differ / missing | 256 | 382 |

  Separately: 197 words where only vowels differ, 348 (OpenAI match) plus 39 (OpenAI
  mistake) where exactly one consonant differs. Listening queue: 425 items (137 where
  only OpenAI shows a mistake, 78 where only Tilawa does, 210 extra material in one
  only).
- **Evidence:** `transcripts-declared.json`, `listen/items.json`; code
  `transcripts.py`, `listen.py`.
- **Done:** listening page built (`listen/index.html`). Verdicts pending.

## F6. Tilawa's phoneme stream does not depend on the session mode

- **Status:** observed (2026-12-01).
- **Found:** for all 162 cases, the decoded phoneme sequence is identical in the
  declared-passage and free-recitation runs.
- **Done:** the comparison uses the declared run; the result holds for both.

## F7. Tilawa locates the recited ayahs without being told the passage

- **Status:** observed (2026-12-01).
- **Found:** free recitation over 162 cases: 744 of 756 recited ayahs located
  (98.4%); 744 of 791 located ayahs were recited (94.1%); 123 of 162 cases exact.
  Missed: 7:1, 19:1, 42:1 (surah openings recited as letter names). Wrongly located:
  mostly the ayah next to the passage; 2:67 during the isti'adha in two cases.
  Speed on an Apple M4: about 2.7x faster than real time in free mode, about 14x in
  declared mode.
- **Done:** nothing.

## F8. The shared phrase of 2:149 and 2:150 is placed differently (train-079)

- **Status:** observed (2026-12-01).
- **Found:** 2:149 and 2:150 share the opening ومن حيث خرجت فول وجهك شطر المسجد
  الحرام. The transcript has it once. The gold assigns it to 2:150 and annotates the
  end of 2:149 and the start of 2:150 as omissions (its note records that a whole
  omitted 2:149 was the alternative). Tilawa's alignment puts the heard phrase and
  the following words in 2:149 (17 words in the queue, item #002).
- **Done:** nothing; listening item #002.

---

## Gold corrections pending

Changes to the annotations that the evidence supports, to apply in the next dataset
version. The released v2 data and the paper's numbers are not changed in place.

| Case | Gold now | Proposed | Evidence | Status |
|---|---|---|---|---|
| train-026 | 12 `omission_mistake`, 80:11–22 | remove; the transcript is wrong there, so the case needs a corrected transcript or must be marked as not matching its audio | F1 | confirmed by direct test |
| train-003 | `omission_mistake` واتقوا الله, 2:189 | a corrected event, if listening confirms | F2 | pending |

## Next

- Listening verdicts on the queue; each confirmed or rejected item becomes an entry
  or a correction above.
- Recognizer comparison on cases whose spoken content is settled by listening:
  OpenAI `gpt-4o-mini-transcribe` (full file and in segments), Gemini verbatim,
  Tilawa. Measure dropped stretches, dropped repetitions and false starts, and
  word accuracy against what was said.
