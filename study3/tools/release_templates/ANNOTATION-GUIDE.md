# Annotation guide

This is the rubric every transcript in this dataset was annotated under. It is
also the specification a solution is scored against: `evaluate.py` checks
predictions against annotations made with these rules.

## What you annotate

A learner recites a passage of the Quran from memory into the application; that
is a **recording**. A speech recognizer turns its **audio** into a **transcript**.
Each case gives one transcript, already split into ayah units, each with its ayah
id and the reference text of that ayah. Compare the transcript with the reference
and record every difference as an event with a label and a location.

You annotate the transcript, not the audio. If the recognizer wrote something
other than what was said, the annotation still follows what is written.

Annotate what is written. Do not infer the audio, the reciter's intent, or
whether the recognizer caused a mismatch. Do not remove repeats or repair the
transcript before annotating. Vowels and tajweed are not written in the
transcript and are outside this task.

The ayah assignment is given. Do not re-detect ayahs or move words between
units. Opening formulas (isti'adha, basmala) said before the passage form their
own unit, with no ayah id; each formula there is an `isti3adha_benign` or
`basmala_benign` event.

The reference (`data/quran-reference.json`) is the unvowelled Tanzil
simple-clean text. It keeps hamza, madda and alif maqsura. Transcripts are
unvowelled too.

## Labels

A unit with no events is `clean`. That is a status, not a label: its event list
is empty. Otherwise every difference gets exactly one of ten labels.

| Label | Use when |
|---|---|
| `substitution_mistake` | Reference words are replaced by something else that is not repaired. This includes a correct attempt followed by an incorrect restatement. |
| `omission_mistake` | Reference material is missing and not restored, including at the start or end of a transcript. |
| `insertion_mistake` | Extra transcript words that are neither a repeat nor part of a recognizable repair or restatement. |
| `substitution_corrected` | A wrong attempt is followed by its correct repair. Select both attempts. |
| `omission_corrected` | Skipped material is restored later, within or across ayahs. Link the empty anchor where it was skipped to the restored words. |
| `repetition_benign` | A phrase that matches the reference is said again. Select the original and every extra copy against one reference copy. |
| `letters_benign` | Spoken letter names express the complete letter sequence of the reference (as in the opening letters of some surahs). |
| `spelling_benign` | An accepted contextual spelling difference that remains after normalization. Explain it in the note; see below. |
| `basmala_benign` | A basmala said where it is not the assigned ayah. A basmala that is the assigned ayah is ordinary reference text. |
| `isti3adha_benign` | An isti'adha said where it is not the assigned ayah. |

One unit can have several events. A possible recognizer error never turns a
`substitution_mistake` into a benign label.

## Procedure

1. Read the whole unit and its reference before aligning individual words.
2. Look for attempts, restarts and repairs first. Decide how each attempt ends
   before labelling the replacements, omissions and insertions that remain.
3. Attach the exact transcript words, reference words and spans to every event.
4. Check coverage: do not drop a difference because the unit already has an
   event, and do not label the same attempt twice.
5. Write a note for each event saying why the label was chosen, and a summary
   for the case.

## Attempts and repairs

- A wrong attempt followed by the right one is `substitution_corrected`.
- A right attempt followed by a wrong restatement is `substitution_mistake`
  spanning both attempts.
- A corrected substitution needs evidence of two attempts at the same reference
  target. Repeated matching context is a strong anchor; inside an established
  clause, the aligned surrounding words can also identify the target.
- At the start of an ayah, an extra fragment followed by an intact opening,
  with no such anchor, is `insertion_mistake`. Recognizing the fragment as part
  of another ayah can explain it but does not change the label. This is a rule
  for text that is ambiguous, not a claim that no repair happened.
- Repeated correct context is its own `repetition_benign` event. Do not cover
  it with a broad substitution span.
- Apply granular grouping consistently to repeated passages. If a whole-passage
  reading seems more natural, say so in the note instead of merging events.

## Omissions

A missing beginning, interior or ending is an omission. There is no exemption
for the last ayah of a transcript: position does not show that the reciter meant
to stop. A wholly missing ayah inside the recited passage is an empty unit. Do
not infer omissions from arbitrary gaps in ayah ids or past a completed final
ayah.

## Spans and grouping

Spans index the original whitespace tokens (`transcript_tokens`,
`reference_tokens`), zero-based and half-open: `[start, end]` selects tokens
`start` to `end - 1`. Quoted words must equal the selected tokens joined by
spaces. Standalone punctuation tokens keep their index; comparison may ignore
them, but they are never removed from the token arrays.

- An omission has an empty transcript span at the place the words are missing.
  An insertion has an empty reference span. Do not attach an omitted word to a
  neighbouring token.
- Merge adjacent replacements with the same label only when both sides are
  continuous. Correct words, gaps and attempt boundaries separate events.
- A word whose attached particle changed is selected as a whole word; name the
  differing letters in the note. Character spans are not used.
- An event can have several transcript locations (`hyp_locations`): the
  original and its copies for a repeat, the wrong and the correct words for a
  repair, the correct and the wrong words for a restatement, the empty anchor
  and the restored words for a corrected omission. The evaluator credits such
  an event once, when a prediction matches any of its locations.

## Normalization and spelling

A difference removed by an agreed, context-independent normalization gets no
event. A difference that remains and is acceptable only in its context is
`spelling_benign`, with the reason in the note. Accepted contexts are listed
case by case and are not generalized:

- There is no blanket equivalence between final letters, between ة and ت, or
  between a missing attached particle and its presence.
- Word-boundary spellings are accepted only for the specific joined forms
  approved (for example بئس ما / بئسما, أين ما / أينما, أن لن / ألن). Nothing
  allows joining arbitrary words.
- A letter-name sequence that is incomplete for a one-token reference is a
  `substitution_mistake`, with the missing letter named in the note.

### Hamza

The reference preserves hamza forms. A reference that folds أ, إ and آ into ا
is useful for finding candidate alignments but cannot show that a written
difference is harmless.

1. An explicit initial **أ versus إ**, including after an attached particle, is
   a distinction: they can mark different words or vowels. A transcript إ where
   the reference has أ (or the reverse) is a mistake. Hamza above alif alone
   does not tell /a/ from /u/; do not infer an unwritten vowel.
2. **Madda** is preserved. آ is not in general the same as ا or أ; an accepted
   contextual spelling needs an explicit reason.
3. **Plain alif for a written hamza.** An unvowelled transcript often omits
   hamza notation. Plain ا where the reference writes a hamza on alif is
   `spelling_benign`. Omitted notation does not show that the reciter used a
   wasl pronunciation, and an accepted missing wasl in connected reading does
   not mean a qat' hamza may be dropped elsewhere.
4. **Medial and final hamza seats** (ء ئ ؤ أ) can be benign when they write the
   same hamza and change no written vowel or pronounced segment. This is a
   word-by-word judgement, not a replacement table, and it never applies to
   the initial أ/إ distinction.
5. Writing a different pronounced consonant or vowel is a mistake.

The [Quranic Arabic Corpus orthography model](https://corpus.quran.com/java/orthographymodel.jsp)
represents hamza above and below, madda, wasl and vowel marks separately, and
its [phonetic notes](https://corpus.quran.com/documentation/phonetic.jsp)
stress contextual pronunciation. The decisions above are this dataset's rubric.
They do not claim that every written difference proves an error in the audio.

## Ambiguous cases

If a new context does not fit these rules, record it as an open question
instead of inventing a label or quietly widening a rule. In this dataset, a
case with an open question was left out rather than included with a
hedged label, which is why there is no `uncertain` label.
