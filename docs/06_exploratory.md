# Step 6: Exploratory analyses (74 stories)

Status: **exploratory.** None of these analyses (E1–E9) was pre-declared. They were run after the v3 and v4 results on the same 74 stories had been seen, so they generate hypotheses and do not confirm any. The main model stays v3 V+I+C (conditional logit). E1–E5 use the full pre-reveal text; E6–E9 change only what the held-out story shows.

Run: `python -m src.exploratory` (E1–E4; `--part e5` for E5) and `python -m src.reading` (E6–E9; `--report-only` redoes the summaries from the saved tables). Both write `outputs/exploratory/`. Every number below comes from those files.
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

## E6–E9: how the model reads a story (`src/reading.py`)

Common setup:
- The model is fixed: v3 V+I+C conditional logit (and V alongside), refitted per LOSO fold on the full pre-reveal text of the other 73 stories. Only the held-out story's visible text changes; its roster stays fixed.
- "Ranked first" means **first alone among mentioned candidates**; ties at the top do not count, as in the main metrics.
- Check: on the dense grid, the 100% point reproduces the main result (MRR 0.435, Top-1 14/74).
- Prefix points of the same story are not independent; the n given is the number of stories.

### E6. Prefixes by amount of information instead of story share

Three ways to cut a prefix:
- by paragraph share, as in Experiment 1;
- by a fixed number of pre-reveal words (1,000 / 2,000 / 4,000 / 8,000);
- by how often the culprit has been mentioned so far, pooling all E6 and E8 prefixes.

`e6_by_level.csv`, `e6_common_sample.csv`, `e6_by_mentions.csv`, `e6_eta2.csv`

![E6](../outputs/exploratory/e6_reading_axes.png)

On the same 67 stories (those with at least 4,000 pre-reveal words):

| Prefix | V+I+C MRR | random |
|---|---|---|
| 20% of paragraphs | 0.210 | 0.190 |
| 40% | 0.375 | 0.293 |
| 60% | 0.382 | 0.328 |
| 80% | 0.400 | 0.328 |
| 1,000 words | 0.140 | 0.127 |
| 2,000 words | 0.309 | 0.242 |
| 4,000 words | 0.403 | 0.305 |

The 8,000-word prefix exists for only 14 stories; its MRR (0.182) describes those long stories, not a later reading point.

By culprit mentions visible (V+I+C, all prefix points):

| Mentions | 0 | 1–2 | 3–5 | 6–10 | 11–20 | 21–40 | >40 |
|---|---|---|---|---|---|---|---|
| MRR | 0 | 0.446 | 0.535 | 0.432 | 0.449 | 0.255 | 0.163 |
| random | 0 | 0.341 | 0.356 | 0.356 | 0.356 | 0.333 | 0.201 |
| stories | 65 | 60 | 63 | 55 | 46 | 21 | 10 |

How much of the reciprocal-rank variance each axis explains (η², quintile bins, V+I+C):

| Axis | all 2,005 points | 1,546 points with the culprit visible |
|---|---|---|
| story position | 0.103 | 0.011 |
| visible words | 0.101 | 0.090 |
| culprit mentions visible | 0.290 | 0.116 |

**Reading:**
- Paragraph share and word count give similar curves: 4,000 words and 80% of paragraphs both reach about 0.40.
- The culprit's mention count is the axis that orders the results best, but mostly through visibility: once the culprit is visible, story position explains almost nothing (0.011) and mention count only a little more than word count (0.116 vs 0.090).
- The relation is not monotone. The model does best when the culprit has been named 3–5 times. When the culprit is a heavily mentioned character (more than 20 mentions), it falls to or below random. Those bins come from only 21 and 10 stories, so this is a pattern to check, not a finding.
- So "more information about the culprit → better guess" holds only up to a point. A culprit who is central to the story is exactly what this count-based model does not single out.

### E7. Targeted deletion

Three kinds of sentence are removed from the full pre-reveal text:
- **culprit:** a random half of the sentences that mention a principal node, 10 draws. Removing all of them would make the culprit invisible and the result a miss by definition.
- **detective proxy:** every sentence that mentions the most-mentioned candidate that is neither principal nor accomplice.
- **crime terms:** every sentence containing a token from the frozen crime-term list.

Each is compared with randomly deleting as many words in whole sentences (10 draws per targeted mask).

`e7_summary.csv`, `e7_per_story.csv`, `e7_story_results.csv`, `e7_detective_proxy.csv`

![E7](../outputs/exploratory/e7_deletion.png)

| Removed | Words removed | V+I+C: targeted − random RR [95% CI] | worse / better / tied |
|---|---|---|---|
| half of the culprit's sentences | 2.1% | −0.076 [−0.118, −0.039] | 53 / 18 / 3 |
| detective-proxy sentences | 11.4% | −0.040 [−0.101, 0.020] | 41 / 29 / 4 |
| crime-term sentences | 12.5% | −0.005 [−0.047, 0.039] | 29 / 31 / 13 |

V alone gives the same picture: −0.078, −0.032 and +0.008.

**Reading:**
- The model relies on what is said around the culprit. Losing a sixth as many words from the culprit's own sentences costs far more than losing a matched random sample.
- Crime-term sentences carry nothing the model uses. This agrees with C adding nothing to V in the main comparison.
- The culprit result is partly mechanical: removing culprit sentences directly lowers the culprit's count features. It shows what the model depends on, not what a human reader needs.
- The detective-proxy effect is not distinguishable from zero.

### E8. When does the model first get it right?

Dense grid: 5%, 10%, …, 100% of the pre-reveal words (not of the story; 100% = all text before the reveal, the main condition).

**The early points are chance level** (`e8_by_level.csv`). Up to 15% of the pre-reveal words, V+I+C is no better than random. This is mostly because the culprit has not appeared yet. The model starts to beat random from about 20–25%.

| Pre-reveal words read | Culprit visible | V+I+C MRR | random MRR |
|---|---|---|---|
| 5% | 17.6% | 0.053 | 0.044 |
| 10% | 28.4% | 0.087 | 0.082 |
| 15% | 39.2% | 0.128 | 0.123 |
| 20% | 45.9% | 0.176 | 0.147 |
| 25% | 58.1% | 0.269 | 0.194 |
| 40% | 81.1% | 0.388 | 0.274 |
| 100% | 100% | 0.435 | 0.347 |

A single grid point with the culprit first is therefore easily luck. A first place counts as the model's guess (**held**) only if it lasts at least `config.E8_MIN_RUN` = 2 consecutive grid points, or runs up to the reveal. For each story, `e8_per_story.csv` records:
- the first single-point hit, for transparency only;
- the first held hit;
- the point from which the culprit stays first up to the reveal ("stable").

Positions are converted to story share (last visible paragraph / paragraphs) and compared with `reveal_pct`.

`e8_per_story.csv`, `e8_summary.csv`, `e8_by_level.csv`, `e9_ever_first_reference.csv`

| | Stories | Ever first (single point) | Held first | First at the reveal | Median held position | Median stable position | Median stable lead |
|---|---|---|---|---|---|---|---|
| Christie | 33 | 21 | 13 | 6 | 0.37 | 0.77 | 0.15 |
| Doyle | 16 | 9 | 6 | 4 | 0.52 | 0.71 | 0.19 |
| Chesterton | 25 | 13 | 11 | 4 | 0.23 | 0.41 | 0.47 |
| all | 74 | 43 | 30 | 14 | 0.29 | 0.71 | 0.21 |

**Reading:**
- 44 of 74 culprits are never held in first place before the reveal.
- Requiring a held hit removes 13 single-point hits. Only 2 held hits start before 20% of the pre-reveal words.
- Even held, first place is not strong evidence:
  - culprit: held first in 40.5% of stories;
  - other mentioned candidates: held first at some point in 31.2% (mean per-story share);
  - single-point hits: 58.1% vs 42.8%.
- Rankings switch between hit and miss a median of once per story (up to 7 times).
- The most meaningful number is the stable one. 14 stories end with the culprit first. In those, the model settles on the culprit at a median of 0.71 of the story, 0.21 of the story before the reveal.
- The author differences rest on 4–6 stable stories per author and are not tested.

### E9. Suspicion trajectories

On the E8 grid, candidate probabilities are the softmax of the V+I+C scores within the story. For each story and grid point it records:
- the normalised entropy (1 = all candidates equally likely);
- the culprit's probability times the number of candidates (1 = a uniform guess).

`e9_trajectories.csv`, `e9_curves.csv`, `e9_per_story.csv`, `e9_model_red_herrings.csv`

![E8 and E9](../outputs/exploratory/e8_e9_reading.png)

**Reading:**
- The model is never confident. Mean normalised entropy stays between 0.88 and 0.97 for every author throughout the story.
- The culprit's probability is about 1.1–1.6 times uniform. It is highest and still rising late in Christie (1.55 at 85% of the words), and lowest in Chesterton.
- **Model red herrings** are non-principal, non-accomplice candidates that are ranked first alone at some grid point before the end, but are outside the top 3 at the end:
  - 106 candidates in 59 stories (Christie 71, Doyle 15, Chesterton 20); 8 are investigators by title or are the detective proxy;
  - 45 candidates in 36 stories lead at three or more grid points.
- These are the model's misdirections. Whether any is a red herring the author planted can only be decided by reading the passages; the list is a starting point for case studies.

## Overall reading (exploratory)

- No added feature set beats v3, whether added to A or to v3 (docs/05; E1).
- The learning curve is flat (E2).
- Some of what the model learns is book-specific (E3).
- Excluding obvious investigators changes little (E4).
- Training that takes the author into account changes little (E5).
- The model's signal comes from the culprit's own mentions, and works best for culprits named a few times rather than central ones (E6, E7). Crime vocabulary contributes nothing (E7).
- Below about 20% of the pre-reveal words the model is at chance. It holds the culprit first in only 30 of 74 stories, and keeps it there up to the reveal in 14, settling a median of 0.21 of the story before the reveal (E8). It stays uncertain throughout (E9).

Together, these point to an information limit of count- and vocabulary-based features on this corpus, rather than too little data or too much redundancy. Testing any of the patterns above (author-specific prototypes, role labels) would need stories that have not been used for development.
