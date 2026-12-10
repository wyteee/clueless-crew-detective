# Step 6: Exploratory analyses (74 stories)

Status: **exploratory.** None of these analyses was pre-declared. They were run after the v3 and v4 results on the same 74 stories had been seen, so they generate hypotheses and do not confirm any. The main model stays v3 V+I+C (conditional logit). All analyses use the full pre-reveal text.

Run: `python -m src.exploratory` (writes `outputs/exploratory/`; about 5 minutes). Every number below comes from those files.
Figures: `python -m src.report_figures` (drawn from the saved CSVs only).

![Every tested alternative vs V+I+C](../outputs/exploratory/comparisons_forest.png)

![MRR by author](../outputs/exploratory/by_author.png)

## E1. v3 features plus context similarity (V+I+C+S)

`e1_vic_s.csv`, `loso_summary.csv`, `by_author_mrr.csv`

| Method | MRR | Top-1 |
|---|---|---|
| V+I+C (main) | 0.435 | 18.9% |
| V+I+C+S | 0.431 | 21.6% |
| V | 0.453 | 23.0% |
| random | 0.347 | 13.7% |

- **Paired difference** (V+I+C+S − V+I+C): RR −0.004, 95% CI [−0.091, 0.088]. Better / worse / tied: 30 / 29 / 15 stories. Wilcoxon p = 0.93; McNemar for Top-1 (11 vs 9) p = 0.82.
- **By author** (MRR, V+I+C → V+I+C+S): Christie 0.420 → 0.478, Doyle 0.476 → 0.485, Chesterton 0.429 → 0.335. Random for Chesterton is 0.386.
- **Reading:** S is no better added to v3 than added to A (docs/05 F3). The gains in Christie and Doyle are offset in Chesterton.

## E2. Learning curve

`learning_curve.csv`, `learning_curve.png` (below). Inside every LOSO fold, the model is trained on k random training stories (10 subsets per k, seeds in `config.LC_SEEDS`). Each story is averaged over subsets before the bootstrap.

| Training stories k | 10 | 20 | 40 | 60 | 73 |
|---|---|---|---|---|---|
| V+I+C MRR | 0.391 | 0.411 | 0.422 | 0.440 | 0.435 |
| V MRR | 0.382 | 0.434 | 0.443 | 0.448 | 0.453 |

**Reading:**
- V is flat from about 20 training stories. V+I+C gains about 0.01–0.02 between 40 and 73, well inside the confidence intervals.
- More stories of the same kind are unlikely to change the picture. With these features, the limit is the information they carry, not the number of training stories.
- Subsets at k = 60 and 73 overlap heavily, so the curve is not used to extrapolate beyond 73.

![Learning curve](../outputs/exploratory/learning_curve.png)

## E3. Leave-one-author-out and leave-one-book-out

`group_cv_vs_loso.csv`, `leave_one_author_out_story_results.csv`, `leave_one_book_out_story_results.csv`. The same stories are scored with LOSO, paired by story.

| CV | Method | MRR (group CV) | MRR (LOSO) | Difference [95% CI] |
|---|---|---|---|---|
| leave one author out | V | 0.420 | 0.453 | −0.033 [−0.068, 0.001] |
| | V+I+C | 0.421 | 0.435 | −0.014 [−0.069, 0.042] |
| | V+I+C+S | 0.442 | 0.431 | +0.011 [−0.039, 0.061] |
| | A+S | 0.414 | 0.430 | −0.016 [−0.062, 0.028] |
| leave one book out | V | 0.426 | 0.453 | −0.026 [−0.055, −0.006] |
| | V+I+C | 0.410 | 0.435 | −0.025 [−0.056, −0.001] |
| | V+I+C+S | 0.438 | 0.431 | +0.006 [−0.020, 0.034] |
| | A+S | 0.442 | 0.430 | +0.012 [−0.013, 0.036] |

V+I+C by held-out author (MRR, leave one author out vs LOSO): Christie 0.436 vs 0.420, Doyle 0.358 vs 0.476, Chesterton 0.442 vs 0.429.

**Reading:**
- Removing a whole book from training lowers V and V+I+C by about 0.025, and the CIs just exclude 0. Part of what these models learn is specific to a book (same detective, narrator and format).
- Removing a whole author has a similar but less certain effect. The only large drop is Doyle under V+I+C.
- Variants with S do not lose under group CV.

## E4. Removing investigators at test time (sensitivity for role information)

`investigator_filter.csv`, `investigator_filter_story.csv`.
- The LOSO V+I+C scores are kept; candidates matched by a label-free rule are removed from the ranking before scoring.
- **police:** an alias form contains Inspector, Superintendent, Sergeant, Constable, Detective or Commissioner. 28 roster nodes match.
- **police+top:** also every most-mentioned node, as a proxy for the detective.
- This uses genre knowledge (titles) and is a sensitivity analysis, not a model.

| Variant | MRR [95% CI] | Top-1 | Random MRR | Principals removed | First places removed | Candidates removed per story | MRR change vs none [95% CI] |
|---|---|---|---|---|---|---|---|
| none | 0.435 [0.368, 0.505] | 18.9% | 0.347 | 0 | 0 | 0 | — |
| police | 0.445 [0.377, 0.517] | 20.3% | 0.356 | 0 | 2 | 0.38 | +0.010 [0.001, 0.026] |
| police+top | 0.443 [0.373, 0.515] | 20.3% | 0.374 | 3 | 2 | 1.39 | +0.007 [−0.008, 0.026] |

**Reading:**
- The model already rarely ranks titled police first: only 2 of 74 first places, C13 (Japp) and M05 (Lestrade), are removed by the rule.
- Most investigator-type first places in the case analysis (`outputs/case_analysis/investigators.csv` on branch `revision-feedback`) are helpers, narrators and amateur detectives without a police title: Watson, Father Brown, Harold March, Harley Quin, Mr. Aarons, Mosgorovsky, M. Lemoine. The title rule cannot find them.
- The "most-mentioned" proxy removes the principal in 3 stories (H02, M16, M18), so it is not a safe stand-in for the detective.
- Gains from role information would therefore need real role labels. Even then they are bounded by how often an investigator, rather than a suspect, is ranked above the principal.

## E5. Author-aware training (declared here before running, then run; exploratory)

The idea was prompted by the author splits above, so E5 cannot confirm it on these 74 stories. To limit selection after the fact, the comparisons are fixed now. Run: `python -m src.exploratory --part e5`.

All rows use the conditional logit on the full pre-reveal text with LOSO. Each comparison is against V+I+C, paired by story, tested as in docs/05 §4 (Holm over G1–G3).

| ID | Variant | Change |
|---|---|---|
| G1 | V+I+C, author-balanced | Each training story's term in the objective gets weight N / (3 · n_author), so the three authors carry equal total weight in each fold |
| G2 | V+I+C, shared + author-specific | Every feature x gets three copies x · 1[author = a] next to the shared x (Daumé 2007). The L2 penalty pulls the author-specific parts to 0 unless the data support a difference. The held-out story uses its own author's copy (author is metadata, not a label) |
| G3 | V+I+C+S, shared + author-specific | As G2, with S fitted per fold before the copies are made |

Descriptive only, no test:
- each author trained alone (V+I+C, same-author training stories only; Doyle folds have 15 training stories);
- G2 coefficients fitted on all 74 stories, with a story bootstrap (`config.COEF_BOOT` refits) of each author-specific coefficient. Per docs/03 these are not interpreted as effects; they show where author-specific parts differ stably from 0.

**Results** (`e5_summary.csv`, `e5_comparisons.csv`, `e5_by_author_mrr.csv`, `e5_author_coefficients.csv`; the V+I+C reference reproduces the LOSO run story by story):

| Method | MRR [95% CI] | Top-1 | Christie | Doyle | Chesterton |
|---|---|---|---|---|---|
| V+I+C | 0.435 [0.368, 0.505] | 18.9% | 0.420 | 0.476 | 0.429 |
| G1 author-balanced | 0.451 [0.382, 0.532] | 23.0% | 0.446 | 0.541 | 0.400 |
| G2 shared + author-specific | 0.440 [0.369, 0.515] | 20.3% | 0.448 | 0.529 | 0.373 |
| G3 G2 with S | 0.429 [0.355, 0.507] | 23.0% | 0.502 | 0.494 | 0.290 |
| each author alone (descriptive) | 0.446 [0.375, 0.517] | 20.3% | 0.466 | 0.494 | 0.387 |

| ID | Paired RR difference vs V+I+C [95% CI] | better / worse / tied | Wilcoxon p (Holm) | MDE |
|---|---|---|---|---|
| G1 | +0.016 [−0.015, 0.053] | 11 / 10 / 53 | 0.83 (1.0) | 0.047 |
| G2 | +0.005 [−0.047, 0.055] | 22 / 25 / 27 | 0.77 (1.0) | 0.072 |
| G3 | −0.007 [−0.097, 0.085] | 28 / 29 / 17 | 0.77 (1.0) | 0.130 |

**Reading:**
- None of G1–G3 differs detectably from V+I+C.
- All author-aware variants raise Doyle and Christie a little and lower Chesterton. Shifting weight toward one author trades off against another; it does not add information.
- Author-specific copies of S (G3) do not repair S for Chesterton (0.290).

**Descriptive coefficients:** three author-specific G2 coefficients have a bootstrap interval excluding 0:
- paragraph coverage, Christie: −0.68 [−1.20, −0.15];
- paragraph coverage, Doyle: −0.38 [−1.02, −0.05];
- strength share, Christie: +0.68 [0.27, 1.21].

Paragraph coverage and strength share are among the most collinear v3 features (docs/05 §1). The split of weight between them and their collinear partners is therefore not well identified, and these signs should not be read as author differences in writing.

## Overall reading (exploratory)

- No added feature set beats v3, whether added to A or to v3 (docs/05; E1).
- The learning curve is flat (E2).
- Some of what the model learns is book-specific (E3).
- Excluding obvious investigators changes little (E4).
- Training that takes the author into account changes little (E5).

Together, these point to an information limit of count- and vocabulary-based features on this corpus, rather than too little data or too much redundancy. Testing any of the patterns above (author-specific prototypes, role labels) would need stories that have not been used for development.
