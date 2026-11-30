# What Counts as a Mistake? — benchmark paper (post-MusIML resubmission)

The MusIML @ NeurIPS 2026 version (`../musiml/`) was accepted but not presented
(no travel funding). This is the rewrite for a new venue, built on the frozen
`granular-100x100-v1.0` corpus (200 recordings, 1,038 units, 469 events). The old
gold100 numbers and the eight pilots are not reported here; they stay in `../musiml/`
under their own data and evaluator versions.

Venue not chosen: neutral 11pt layout, anonymous. Reformat to the venue template.

```sh
pdflatex -interaction=nonstopmode main.tex && bibtex main \
  && pdflatex -interaction=nonstopmode main.tex && pdflatex -interaction=nonstopmode main.tex
```

Where the numbers come from:

- corpus counts — the private frozen snapshot, aggregated (see `../../study3/CURRENT-STATE.md`)
- baselines and MIN_SPAN sweep — `../../study3/BASELINES-v21.md`
- deployed component, agent runs, bootstrap, failure families, encoded word lists — `../../study3/RUNS.md`

Planned, not done: second annotator on 30 test recordings; repeated runs under a
fixed protocol with every solution version saved and scored once after freezing.


Production history used in the paper (see `../../study3/BASELINES-v21.md`): hand-built
components 0.483 → pilot agent detector (rubric + 20 constructed examples, deployed
2026-09-10) 0.784 → run 3 (annotated train split, deployed 2026-09-17) 0.945.

Public release: https://huggingface.co/datasets/nurlingo/quran-recitation-events
(v1 train only, 2026-11-29; v2 with the test split and the audio of the two consenting
reciters, 2026-11-30, after all experiments). Build: `python3 -I study3/tools/build_public_release.py --frozen <snapshot>
--out <dir>` builds the bundle (both splits; add `--audio <dir>` for the consenting reciters'
audio), then `study3/tools/build_parquet.py <dir>` (needs `datasets`) adds the Parquet
files the Hugging Face configs load. The public annotation guide is
`study3/tools/release_templates/ANNOTATION-GUIDE.md` (same rules as the internal
working guide, without process history). The reference is Tanzil simple-clean,
verified identical on all 6,236 ayahs apart from the surah-initial basmala kept as
its own unit; a verbatim copy is pinned in `study3/tanzil/`.
Citations checked against the web on 2026-11-29; Tarteel (2021) has no known venue.
