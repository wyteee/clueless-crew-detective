# Changelog

Changes to data, annotation guideline, pipeline and results, newest first. Details of each analysis version are in `docs/`; the full history is in `git log`.

## 2026-12-09 (later) — Reading analyses E6–E9, docs refreshed (branch `feature-revision-v4`)

Exploratory only; the main model and its results are unchanged.

**Added**
- `src/reading.py` (`python -m src.reading`; `--report-only` redoes the summaries). Writes `outputs/exploratory/e6_*` to `e9_*`; see docs/06_exploratory.md.
  - E6: prefixes by pre-reveal word count, and results by culprit mentions visible;
  - E7: targeted deletion (half the culprit's sentences, detective-proxy sentences, crime-term sentences) against matched random deletion;
  - E8: the first held point (first alone at ≥ 2 consecutive grid points, `E8_MIN_RUN`) and the stable point at which the culprit is ranked first, on a 5%–100% grid of pre-reveal words. The grid is at chance level below about 20%, so single-point hits are not counted;
  - E9: candidate probabilities on the same grid (entropy, culprit probability relative to uniform, model red herrings).
  - The full-text point reproduces the main result (MRR 0.435, Top-1 14/74).
- Config constants `WORD_PREFIXES`, `DENSE_SHARES`, `E8_MIN_RUN`.
- Figures `e6_reading_axes.png`, `e7_deletion.png`, `e8_e9_reading.png` (`src/report_figures.py`).

**Changed**
- README.md and CLAUDE.md: the current phase now says 74 stories, v3 V+I+C as the main model, v4 as a comparison, and E1–E9 as exploratory.
- `features.eligible_story_ids` docstring no longer says 30 stories.

**Not done**
- LLM memorisation test (original vs anonymised text vs title and roster only): it needs an external LLM API; waiting for a decision.

## 2026-12-09 — Feature revision v4 and exploratory analyses (branch `feature-revision-v4`)

The main model is unchanged: v3 features, V+I+C, conditional logit. Without `CCD_FEATURE_SET`, every script reproduces v3 exactly. This was checked against `main`: identical features on the 74 stories and P1–P5, and identical LOSO results on P1–P5.

**Added**
- **Feature set v4** (`CCD_FEATURE_SET=v4`, docs/05_feature_revision.md):
  - A: deduplicated visibility, PPMI interaction, crime rate;
  - T: temporal profile;
  - S: mean cosine between a character's mention windows and a fold-wise principal prototype (`src/similarity.py`).
- New config constants: `FEATURE_SET`, `PPMI_MIN_COOC`, `CONTEXT_WINDOW`, `CONTEXT_MIN_DF`, `LC_SIZES`, `LC_SEEDS`, `COEF_BOOT`.
- `src/feature_diagnostics.py`: label-free checks of the v4 features (collinearity, rejected candidates, S vs mention count, leakage test). Output in `outputs/v4_diagnostics/`.
- `src/exploratory.py`: E1–E5 (docs/06_exploratory.md). Output in `outputs/exploratory/`.
  - E1: V+I+C+S;
  - E2: learning curve;
  - E3: leave one author out and leave one book out;
  - E4: removing titled police at test time;
  - E5: author-balanced and shared + author-specific training.
- `src/report_figures.py`: four figures drawn from the saved CSVs.
  - `corr_heatmaps.png`
  - `comparisons_forest.png`
  - `by_author.png`
  - `learning_curve.png`
- `outputs/v4/`: the single pre-declared v4 run on the 74 stories, including `feature_comparisons.csv` (F1–F3).

**Changed**
- `features.get_features` returns 6 extra columns (v4); the v3 columns are unchanged. New `features.get_contexts`.
- `evaluate`:
  - `COMBOS` depends on `FEATURE_SET`;
  - `within_story_z` standardises every feature column;
  - `cross_validate` and `c_sensitivity` take `vectors` (needed only for S);
  - `ConditionalLogit.fit` and `fit` take optional story weights (default 1).
- `experiments`:
  - `build_features` returns a fifth value, the context vectors (`None` without S);
  - the v4 run writes `feature_comparisons.csv`.

**Results**
- None of the pre-declared v4 comparisons (F1–F3) or the exploratory variants (E1, G1–G3) differs detectably from V+I+C.
- The v4 set removes the v3 collinearity: within-story |r| > 0.8 pairs drop from 14 to 0.
- The learning curve is flat from about 20–40 training stories.
- Excluding titled police changes MRR by +0.010.

**Caveat:** v4 was designed after the v3 results on the same 74 stories had been seen. Its comparisons were declared before the single v4 run. Everything in docs/06 is exploratory.

## 2026-12-08 — 74-story evaluation and case studies (Kayla, branch `revision-feedback`)

- v3 pipeline rerun on the 74 stories: V+I+C conditional logit MRR 0.435, Top-1 14/74.
- Seven passage-level case studies, a rank and role audit, and figures in `outputs/case_analysis/`.

## 2026-12-05 — Second annotation batch: 74 eligible stories (guideline v0.14)

- 44 new eligible main stories from Doyle, Chesterton and Christie (books and IDs in `docs/story_list.md`); 74 in total. Pilot P1–P5 and the excluded list updated.
- Guideline v0.14:
  - two-chapter cases merged before annotation (T04, T13);
  - an impersonated real person kept separate (S06, C22);
  - title-only sobriquets not listed;
  - false in-story confessions or accusations are not the reveal (C18, C20, C22).
- New rows brought up to v0.13: investigators in every roster; 7 new `alias_links.csv` rows (T02, T09, T11, T15).
- `src/story_list.py` regenerates `docs/story_list.md`.

## 2026-11-03 — Guideline v0.13 and v3 results (PR #1)

- Handles for unnamed principals.
- Investigators (detective, sidekick or narrator, police seen before the reveal) in every roster.
- M20 and M23 confirmed.
- Blind re-annotation dropped: one annotator, stated as a limitation.
- v2 code rerun on the v0.13 annotations as `outputs/v3/` (30 stories).

## 2026-11-02 — v2 after the proposal feedback

- Prefix-only alias merging, frozen crime lexicon, conditional logit as main model, leave-one-story-out with a fixed C, failure types and prefix information. Details in docs/03_revision_plan.md.
- Full-alias sensitivity run, and comparison with v1.
- First-run outputs archived as `outputs/v1_initial/`.

## 2026-10-04 to 2026-10-06 — Corpus and first annotation

- Corpus downloaded and split into the main list (M01–M30) and reserves; Christie added (C01–C12). Pilot P1–P5 annotated (guideline v0.3).
- Screening of the main list and reserves (guideline v0.5–v0.11).
- Full annotation of the first 30 eligible stories.
- Manifest split into main, pilot and excluded.
- Single-annotator plan.
