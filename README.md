# Predicting Culprits in Detective Fiction Under Incomplete Information

**Team: Clueless Crew** · Course project, Data Mining (Text Mining / NLP / Predictive Modeling)

Can we predict the culprit of a detective story *before* the solution is revealed, and which kinds of evidence survive when part of the text is missing?

## Research design (from the proposal)
- **Corpus:** English detective stories from Project Gutenberg (Sherlock Holmes first). 5 pilot stories + 74 eligible main stories by three authors (Conan Doyle, Chesterton, Christie; list in [docs/story_list.md](docs/story_list.md)). Main evaluation uses stories with **one identifiable human principal culprit**; named accomplices are annotated too. Stories with no clear principal (`multiple_culprits`), non-criminal, and unresolved cases are documented separately.
- **Annotation (human, one annotator):** culprit, earliest explicit reveal, character aliases; Claude-assisted drafts checked by code and by the annotator. No second annotator and no reliability re-annotation (stated as a limitation). Principals without a name before the reveal get their pre-reveal handle as an alias; rosters include investigators (guideline v0.13).
- **Features (code):** visibility (mention frequency, first appearance), interaction (paragraph co-occurrence network degree), crime language (crime-term frequency near each character). 7 feature-group combinations.
- **Model (v2):** penalised conditional logit over the candidates of each story (main); L2 logistic regression as comparison; baselines = random ranking, mention frequency. C fixed at 1.0 with a sensitivity table.
- **Experiments:** (1) reveal-free prefix at 20/40/60/80% (stories whose reveal is not after 80% of the paragraphs are excluded, `other:reveal_before_80pct`); (2) at 80%, remove ~10/20/30% of words as scattered sentences vs. one continuous passage, fixed seeds; roster held fixed; train unmasked, test masked.
- **Evaluation (v2):** leave-one-story-out over the eligible stories (pilot excluded; all 74 stories since 2026-12-08; the earlier v2/v3 runs in `outputs/v2`, `outputs/v3` used the first 30), Top-1 and MRR scored against the principal culprit, paired comparisons and story-level bootstrap CIs, coverage and metrics conditional on a visible culprit reported (absent culprit = failure). Aliases use only pre-reveal evidence (pseudonyms linked at/after the reveal stay separate nodes). Every change from v1 is listed in [docs/03_revision_plan.md](docs/03_revision_plan.md).

## Repo layout
```
data/raw/            Gutenberg downloads (never edited)
data/processed/      cleaned, paragraph-numbered texts: [0001] ...
data/corpus_candidates.csv   candidate story list (pilot/main/reserve)
manifest/annotations.csv     annotations of the eligible main stories (source of truth)
manifest/pilot.csv           pilot P1–P5 annotations (development only)
manifest/excluded.csv        screened-out candidates with exclusion_reason
manifest/alias_links.csv     pseudonym / maiden-name links (paragraph + quote)
docs/                guideline, step docs, story list
notebooks/           numbered notebooks (01_prepare_corpus, ...)
src/                 reusable code (features, masking, evaluate, experiments, exploratory, reading)
outputs/v4/          74-story run of the v3 and v4 feature sets (CCD_FEATURE_SET=v4 python -m src.experiments)
outputs/v4_diagnostics/  feature correlations and the leakage check (python -m src.feature_diagnostics)
outputs/exploratory/ exploratory analyses E1-E9 (python -m src.exploratory, python -m src.reading)
outputs/v3/          v3 results on the first 30 stories (v2 code + guideline v0.13 annotations)
outputs/v3_full_alias/  sensitivity run with all alias links merged
outputs/v2/, outputs/v2_full_alias/  v2 results before the annotation changes
outputs/v1_initial/  first run (5-fold, logistic regression, full alias merges), kept for comparison
```

## Setup
```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m spacy download en_core_web_sm
```
Open the folder **at the repo root** in VS Code and select the `.venv` kernel for notebooks.

## Status
| Phase | Weeks | Status |
|---|---|---|
| Step 1 – Data annotation (pilot → corpus) | 1–4 | **main annotation done**: 74 eligible stories (30 + second batch of 44 added 2026-12-05); guideline v0.14 (handles for unnamed principals, investigators in rosters) – see [docs/01_data_annotation.md](docs/01_data_annotation.md) |
| Features & prediction | 5–8 | **done on 74 stories**: v3 features (V+I+C conditional logit) are the main model; the v4 feature revision did not beat it and is kept as a documented comparison – see [docs/02_features_and_experiments.md](docs/02_features_and_experiments.md), [docs/03_revision_plan.md](docs/03_revision_plan.md), [docs/05_feature_revision.md](docs/05_feature_revision.md) |
| Masking experiments | 9–10 | **done on 74 stories** (`python -m src.experiments`); exploratory follow-ups E1–E9 (learning curve, author-wise evaluation, information-matched prefixes, targeted deletion, earliest correct guess, suspicion trajectories) in [docs/06_exploratory.md](docs/06_exploratory.md) |
| Analysis & report | 11–12 | in progress; changes are logged in [CHANGELOG.md](CHANGELOG.md) |

## Collaboration rules
- Annotation and preprocessing are done by one person, committing directly to `main`.
- Annotation rows are written with `python -m src.annotate spec.json` (checks quotes and aliases against the text, computes `reveal_pct`).
- Clear notebook outputs before committing (`nbstripout --install`).
- All random seeds live in one `src/config.py`.

## Data policy
Texts come from Project Gutenberg and follow its [robot access policy](https://www.gutenberg.org/policy/robot_access.html): download once, throttle, work from local copies.

## Limitations (stated up front)
Small corpus, a single annotator with no reliability check, extraction errors, artificial text removal. Findings describe this corpus; prediction accuracy is not a measure of literary quality.
