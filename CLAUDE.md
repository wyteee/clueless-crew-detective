# CLAUDE.md – project context for Claude Code

## What this repo is
Course project (Data Mining) "Predicting Culprits in Detective Fiction Under Incomplete Information". See README.md for the design. Team members mostly write in Chinese; reply in the language the user uses. Code, comments and docs stay in English.

## Current phase
Annotation done (74 eligible stories, guideline v0.14; no reliability re-annotation); features, prediction and masking experiments run on all 74 stories (`docs/02_features_and_experiments.md`, changes from v1 in `docs/03_revision_plan.md`). The main model is still the v3 feature set (V+I+C conditional logit, MRR 0.435); the v4 feature revision (`docs/05_feature_revision.md`, `CCD_FEATURE_SET=v4`) did not beat it. Exploratory analyses E1–E9 (`src/exploratory.py`, `src/reading.py`, `docs/06_exploratory.md`) are not pre-declared and must be reported as exploratory. Changes are logged in `CHANGELOG.md`. Read `docs/01_data_annotation.md` and `docs/annotation_guideline.md` before touching data.

## Hard rules
1. `data/raw/` is immutable. Never edit or regenerate by hand.
2. `data/processed/<story_id>.txt` has fixed paragraph numbers `[0001]`. Never renumber, merge or split paragraphs after annotation starts; annotations depend on them.
3. **Ground truth comes only from reading the text.** `data/corpus_candidates.csv` contains culprit names recalled from memory (`expected_culprit_from_memory`); they are unverified and must not be copied into `manifest/annotations.csv`. When asked to annotate, locate evidence in the text and quote it.
4. `reveal_pct` is computed by code (`reveal_para_idx / n_paragraphs`), never typed by hand. So is the exclusion `other:reveal_before_80pct` (reveal_para_idx ≤ 0.8 × n_paragraphs). Write annotation rows with `python -m src.annotate spec.json`, which also checks quotes and aliases against the text.
5. Alias surface forms and the character roster come only from text **before** the reveal paragraph. Exception (guideline v0.3): a pseudonym is merged into the real name whenever the text states they are the same person, even if only at/after the reveal; `manifest/alias_links.csv` records the linking paragraph and quote so the feature pipeline can use prefix-only evidence. Since v2 the feature pipeline uses `prefix_only_aliases` by default (`config.ALIAS_MODE`); the full merge is a sensitivity run only.
6. In the masking experiments the character roster is fixed from the unmasked prefix; only features are recomputed.
7. No random seeds outside `src/config.py`. Pilot stories (P1–P5) are development-only and excluded from the leave-one-story-out evaluation. The crime-term list in `src/features.py` is frozen; do not tune it on the evaluation stories.
8. Gutenberg: download once with a descriptive User-Agent and a delay, per its robot access policy; then read local files.
9. Do not claim or report numbers that were not produced by code in this repo.

## Conventions
- Manifest = three CSVs with the same columns: `manifest/annotations.csv` (74 eligible main stories), `manifest/pilot.csv` (P1–P5), `manifest/excluded.csv` (screened out). `src.annotate` routes each row by story_id/exclusion_reason; never edit them by hand.
- Manifest columns: `story_id,title,annotator,culprit,reveal_para_idx,reveal_pct,reveal_quote,aliases,culprit_before_reveal,exclusion_reason,notes`.
- `exclusion_reason` ∈ `multiple_culprits | non_criminal | unresolved | non_human | culprit_unnamed | other:<text>`.
- One annotator (`wyte`) does all annotation; there is no reliability re-annotation (dropped 2026-11-03, stated as a limitation).
- Roster = the alias table of each story, which includes investigators (detective, sidekick/narrator, police). A principal with no name before the reveal is represented by the pre-reveal handle that refers only to them (guideline v0.12).
- Notebooks are numbered `NN_name.ipynb`, run top to bottom, outputs cleared before commit.

- `docs/story_list.md` lists only the eligible main stories (no culprits); regenerate it with `python -m src.story_list` whenever the manifest changes.

## Commands
```bash
pip install -r requirements.txt && python -m spacy download en_core_web_sm
jupyter lab            # or open notebooks in VS Code
```

## Next after annotation
Feature pipeline in `src/features.py` with a frozen interface `get_features(story_id, text_mask=None) -> DataFrame`, then evaluation (`src/evaluate.py`) and masking (`src/masking.py`).
