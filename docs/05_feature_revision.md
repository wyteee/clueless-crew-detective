# Step 5: Feature revision (v4)

Status: **implemented on branch `feature-revision-v4` and evaluated once on the 74 stories (`outputs/v4/`, §6).** The v3 pipeline is unchanged and stays the default. The comparisons in §4 were fixed before that run and must not be changed after it.

## 1. Why

Within each story, 14 of the 45 pairs among the 10 v3 features correlate above |r| = 0.8 on the full pre-reveal text of the 74 stories (`outputs/v4_diagnostics/corr_v3.csv`). Most of them measure how prominent a character is:
- mention share and paragraph coverage;
- strength share and PageRank;
- crime-hit counts, which grow with mentions.

This explains why I and C add no detectable signal to V: on the 74 stories V alone reaches MRR 0.453 and V+I+C 0.435 (`outputs/exploratory/loso_summary.csv`). It also explains the opposite-signed coefficients on nearly identical features in Kayla's C19 case. And the linear model can express "the principal is mid-prominent; the most prominent is usually the detective" only through such opposite-signed collinear terms.

## 2. Feature sets

Features are computed by `get_features(story_id, text_mask=None)` (unchanged interface, extra columns), except S, which is fitted inside each fold. All columns are z-scored within (condition, story) as before.

| Set | Feature | Definition |
|---|---|---|
| **A** (revised V, I, C) | `v_log_mentions` | kept from v3 |
| | `v_first_pos` | kept from v3 |
| | `v_top` | 1 if the character has the most mentions in the visible text (ties: all) |
| | `v_z2` | square of the within-story z-score of `v_log_mentions`; high for both extremes |
| | `i_ppmi_max` | max over other roster members d of PPMI(c, d) |
| | `i_ppmi_top` | max PPMI(c, t) over the most-mentioned characters t ≠ c (a label-free proxy for "the detective's attention") |
| | `c_hit_rate` | kept from v3 (crime-term list unchanged and frozen) |
| **T** (temporal) | `t_late_share` | share of the character's mentions in the second half of the visible text |
| | `t_since_last` | (visible words − position of last mention) / visible words |
| **S** (context similarity) | `s_sim` | mean cosine between the character's mention windows and a fold-wise "principal" prototype (§3) |

PPMI(c, d) = max(0, log(n_cd · N / (n_c · n_d))), where:
- N is the number of visible paragraphs;
- n_c is the number of visible paragraphs mentioning c;
- n_cd is the number of visible paragraphs mentioning both c and d.

It is set to 0 unless n_cd ≥ `PPMI_MIN_COOC` (2). Characters without a visible mention get `t_late_share` = 0 and `t_since_last` = 1.

Dropped from v3 in A: `v_mention_share`, `v_para_coverage`, `i_degree`, `i_strength_share`, `i_pagerank`, `c_log_hits`, `c_hit_share`. The v3 columns are still computed, so v3 runs reproduce exactly.

## 3. Feature S

- **Mention window:** for each visible mention, the visible tokens within `CONTEXT_WINDOW` (15) words, lower case, with every token inside a roster name replaced by `PERSON` (`features.get_contexts`).
- **Text model:** TF-IDF vocabulary and IDF from all mention windows of the full pre-reveal texts of the evaluated stories. A term must occur in at least `CONTEXT_MIN_DF` (2) windows. This uses no labels: it is transductive in the text only, and fixed across folds.
- **Character vector:** the mean of the L2-normalised window vectors. Its dot product with a unit vector is the mean cosine over the character's mentions.
- **Prototype, per fold:** computed from that fold's training rows only, using the same rule as model training: full text, no accomplices, only stories with a mentioned principal, and only characters with a visible mention. q = mean over training stories of (mean vector of the principal nodes − mean vector of the other nodes), normalised. Each story gets one vote, so novels do not dominate.
- **`s_sim` = character vector · q.** It is 0 without a visible mention, then z-scored within (condition, story).
- **Train unmasked, test masked:** as before. The prototype always comes from the training stories' full pre-reveal text, and the held-out story's vectors come from its masked text.
- **No pretrained embeddings in the main run:** a pretrained model may have seen these well-known stories or their plot summaries.

## 4. Pre-declared comparisons (fixed before the v4 run)

All comparisons use the conditional logit on the full pre-reveal text, LOSO, with paired RR: story-bootstrap 95% CI, Wilcoxon signed-rank test (Pratt) and exact McNemar test on Top-1 (`experiments.feature_comparisons`). The family is corrected with Holm.

| ID | Comparison | Question |
|---|---|---|
| F1 | A − v3 V+I+C | Does the deduplicated set rank the principal better than v3? |
| F2 | (A+T) − A | Does the temporal profile add to A? |
| F3 | (A+S) − A | Does context similarity add to A? |

Prefix and deletion results for these sets are exploratory. Each comparison also reports its minimal detectable RR difference (α = 0.05, power 0.8; 0.05–0.14 here). A null result is reported as "no detectable difference", with that MDE.

Run: `CCD_FEATURE_SET=v4 python -m src.experiments --out v4`. With `CCD_FEATURE_SET=v4`, `evaluate.COMBOS` holds only these four sets (V+I+C, A, A+T, A+S) instead of the seven v3 combinations.

## 5. Checks done before any evaluation

Reproduce with `CCD_FEATURE_SET=v4 python -m src.feature_diagnostics` (writes `outputs/v4_diagnostics/`). No evaluation story is scored and no evaluation label is read.

![Within-story feature correlations, v3 vs v4 A+T](../outputs/v4_diagnostics/corr_heatmaps.png)

| Check | Result |
|---|---|
| v3 features unchanged | v3 columns of `get_features` identical to `main` on the 74 stories and P1–P5 (full text, 40% prefix, one deletion draw). v3 LOSO results identical to `main` on P1–P5 |
| Collinearity, v3 | 14 pairs with within-story \|r\| > 0.8 |
| Collinearity, v4 A+T | 0 pairs with \|r\| > 0.8 |
| Rejected: `t_max_gap` (longest absence) | r = −0.81 with `v_log_mentions`; dropped by the rule fixed in advance (\|r\| > 0.8) |
| Rejected: S on one context document per character | r = 0.92 with `v_log_mentions`; replaced by the mean over mention windows |
| `s_sim` (prototype from P1–P5 only, applied to the 74) | \|r\| ≤ 0.12 with every A and T feature |
| Leakage | permuting the held-out story's labels leaves its `s_sim` unchanged (P1–P5, every fold) |
| End-to-end | v4 LOSO runs on P1–P5 for all four sets and all conditions; building all 74 × 65 conditions takes about 1 minute |

## 6. Results of the v4 run (74 stories, LOSO, conditional logit, full pre-reveal text)

Source: `outputs/v4/results/feature_comparisons.csv`, `exp0_full_text.csv` and `exp1_prefix.csv`. The V+I+C reference reproduces Kayla's 74-story v3 run story by story (MRR 0.435, Top-1 14/74).

| ID | Comparison | Paired RR difference [95% CI] | better / worse / tied | Wilcoxon p (Holm) | Top-1 discordant (a only / b only), McNemar p | MDE |
|---|---|---|---|---|---|---|
| F1 | A − V+I+C | −0.030 [−0.085, 0.023] | 21 / 26 / 27 | 0.40 (0.97) | 3 / 5, 0.73 | 0.077 |
| F2 | (A+T) − A | −0.001 [−0.035, 0.033] | 11 / 17 / 46 | 0.32 (0.97) | 3 / 2, 1.00 | 0.048 |
| F3 | (A+S) − A | +0.024 [−0.068, 0.119] | 33 / 28 / 13 | 0.65 (0.97) | 14 / 9, 0.41 | 0.135 |

MRR (Top-1): V+I+C 0.435 (18.9%), A 0.405 (16.2%), A+T 0.404 (17.6%), A+S 0.430 (23.0%); random 0.347 (13.7%), mention frequency 0.286 (4.1%).

**Reading.**
- None of the three pre-declared comparisons shows a detectable difference.
- The deduplicated set A removes the collinearity (§5) without ranking the principal better than v3.
- S changes many rankings in both directions: principal first in 17 stories (V+I+C 14) but sixth or lower in 20 (V+I+C 11).

**Exploratory, not tested.**
- By author (MRR, A → A+S): Christie 0.392 → 0.482, Doyle 0.421 → 0.493, Chesterton 0.414 → 0.321 (random 0.386).
- On prefixes, A and A+T have higher MRR than V+I+C at 40% and 60% (0.424 / 0.432 vs 0.367; 0.440 / 0.441 vs 0.408) and lower on the full text.
- These patterns were found after the run. Any follow-up (e.g. an author-aware prototype) is a new hypothesis and cannot be confirmed on the same 74 stories.

## 7. Code

| File | Change |
|---|---|
| `src/config.py` | `FEATURE_SET` (env `CCD_FEATURE_SET`, default `v3`), `PPMI_MIN_COOC`, `CONTEXT_WINDOW`, `CONTEXT_MIN_DF` |
| `src/features.py` | new columns for A and T; `V4_SETS`, `FEATURE_COLS`; `get_contexts`; v3 columns unchanged |
| `src/similarity.py` | new: text model, character vectors, fold prototype, similarity |
| `src/evaluate.py` | `COMBOS_V3` / `COMBOS_V4`; `add_similarity` inside each LOSO fold; `vectors` argument |
| `src/experiments.py` | builds context vectors when a set uses S and passes them to cross-validation |
| `src/feature_diagnostics.py` | new: the label-free checks of §5 |
