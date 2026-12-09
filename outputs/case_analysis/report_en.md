# Why the culprit ranker misses first place

## Executive summary

The conditional-logit model with all three feature groups ranked the principal culprit first in **14 of 74 stories (18.9%)** and in the top three in **43 of 74 (58.1%)**. The often-quoted **27.0%** is **20 of 74** under a broader criterion that also counts a first-ranked accomplice. The earlier 30-story v3 evaluation separately reported **8 of 30 (26.7%)** for the principal-only criterion. These figures describe different evaluation conditions.

The expanded evaluation shows a model that can narrow a shortlist but frequently cannot choose the principal culprit from it. Every principal was mentioned somewhere in the full pre-reveal text. All 60 first-place misses were therefore ranking errors under the project's visibility rule. In 17 stories, the principal was already second. In six, the model's first choice was a confirmed accomplice. In nine, it was a manually confirmed investigator or helper. The remaining 45 first-place misses are not uniformly classified by narrative role. The seven cases below show how those errors can arise and where the same features can help.

## 1. Evaluation setup

The expanded corpus consists of 74 eligible stories from commit `69681a1` with v0.14 annotations. Each fold trains on the other 73 stories and tests the held-out story. Unless a prefix is explicitly named, the input ends immediately before the annotated reveal paragraph. The model uses a fixed, manually annotated roster and alias map. Aliases whose equivalence is only revealed later remain separate candidate identities. The principal receives credit through their highest-scoring visible identity. Accomplice nodes are excluded from model fitting and remain candidates at test time.

The main model is conditional logit with L2 regularization and `C=1`. It combines three groups of features. **V (visibility)** covers mention frequency, share, first position and paragraph coverage. **I (interaction)** describes same-paragraph character co-occurrence. **C (crime language)** counts nearby matches to a fixed crime and investigation vocabulary. The model standardizes features within each story. It then ranks candidates by their weighted sum.

**Top-1** measures first-place identification of the principal. **Top-3** measures whether the principal is in the first three. **MRR** averages the reciprocal rank across stories. Rank 1 contributes 1, rank 2 contributes 0.5, and rank 20 contributes 0.05. For comparators with ties, Top-3 uses the expected result under random tie-breaking. The all-feature model had no ties at the evaluated principal ranks in this run. [Corpus audit](corpus_audit.csv) · [Story-level audit](story_error_audit.csv) · [Original predictions](story_results.csv)

## 2. Where the first-place errors occur

| Criterion or method | Result on full pre-reveal text |
|---|---:|
| Principal ranked first, 74-story V+I+C conditional logit | 14/74 (18.9%) |
| Principal or annotated accomplice ranked first, same 74 predictions | 20/74 (27.0%) |
| Principal ranked first, earlier 30-story v3 run | 8/30 (26.7%) |

| Method on the 74-story evaluation | Top-1 | Top-3 | MRR |
|---|---:|---:|---:|
| Conditional logit, V+I+C | 18.9% | 58.1% | 0.435 |
| Conditional logit, V only | 23.0% | 56.8% | 0.453 |
| Mention frequency | 4.1% | 33.8% | 0.286 |
| Uniform random ranking | 13.7% | — | 0.347 |

The bootstrap 95% interval for the all-feature model's Top-1 rate is **10.8%–28.4%**. The all-feature variant puts one more principal in the top three than the visibility-only model, while the visibility-only model puts three more principals first. This reflects the observed trade-off on this corpus. The rate change from the earlier 30-story run also involves a different training pool and story mix. [Full-text metrics](exp0_full_text.csv) · [Earlier v3 results](../v3/results/exp0_full_text.csv)

![Principal rank distribution and identity of the top-ranked candidate](figures/corpus_outcomes.png)

*Figure 1. Left: all 74 principal ranks. Right: identity of the first-ranked candidate. The nine investigator or helper cases are manually confirmed examples and should be read as a lower bound.*

Among the 60 first-place misses, **17** place the principal second, **12** place the principal third, **20** place the principal fourth or fifth, and **11** place the principal sixth or lower. The 17 second places identify a practical diagnostic question: which rival took first place, and what evidence pushed that rival ahead? The cases below trace that comparison back to individual features and identifiable passages. [Rank and role audit](story_error_audit.csv) · [Investigator evidence](investigators.csv)

## 3. Seven passage-level case studies

C19 and Q03 illustrate two types of error: selecting a member of the investigation and ranking an accomplice above the principal. S08 is a positive comparison selected from the added 44 stories because the full model ranks the principal first and visibility alone gives the lowest reciprocal rank among those successes. C20 was selected for its large improvement from the 20% to the 80% prefix among added stories whose principal was visible at all four prefixes. H01 examines the largest reciprocal-rank drop among additional stories already won by visibility. T09 provides a success across several feature sets, and W02 illustrates the largest observed disadvantage for scattered deletion at 20%. The cases illustrate mechanisms. Their selection favors informative examples, so the corpus-wide audit is the source for frequencies.

![Rankings for the seven case studies](figures/case_rankings.png)

*Figure 2. The top four candidates and the highest-scoring visible principal, highlighted in blue. This chart shows the full pre-reveal condition for all seven stories.*

![Feature contributions to the rival's score advantage](figures/case_score_gaps.png)

*Figure 3. Each bar sums feature coefficients multiplied by the difference in standardized feature values between the named rival and the visible principal. Bars to the right favor the rival. The totals reproduce the score differences. Each panel identifies its text condition. In the two successes, S08 and T09, the rival is the runner-up.*

### C19 · *The Seven Dials Mystery*: the model rewards a misleading pattern of appearances

**Outcome:** Mosgorovsky ranks first. Jimmy Thesiger, the principal, ranks **20th of 24**. Jimmy is mentioned **439 times across 425 paragraphs**; Mosgorovsky is mentioned **32 times across 31 paragraphs**.

Paragraph **[1401]** presents Mosgorovsky through Bundle's suspicions about the club. Paragraph **[3156]** changes the meaning of those appearances: Battle identifies Mosgorovsky as his lieutenant in the investigation. The model can see this paragraph. Battle explicitly names Jimmy at **[3177]**, outside the evaluation input. A reader can update Mosgorovsky's role based on what Battle says. The model registers mentions and co-occurrences from the same passage, with no feature that represents the relationship Battle describes.

The fitted model gives Mosgorovsky a **+1.206** score advantage over Jimmy. His narrower paragraph coverage contributes **+3.380**, and his later first appearance contributes **+1.080**. Jimmy's larger raw mention count works in his favor through the log-count term (**−2.072** for Mosgorovsky), and interaction features collectively favor Jimmy (**−2.332**). The visibility group's net contribution is still **+3.084** for Mosgorovsky. In a fixed-weight diagnostic, setting only the paragraph-coverage contribution to zero moved Jimmy from 20th to second and Mosgorovsky from first to tenth. This identifies a sensitive term in this specific fitted prediction. It does not estimate what happens if a model without paragraph coverage is trained and tested on the full corpus.

A second diagnostic holds the fitted model fixed and extends the input one paragraph, from **[3155]** through **[3156]**. Mosgorovsky moves from second to first as the clarification enters the input, while Jimmy stays 20th. Adding a paragraph can change mention counts, edges in the co-occurrence graph, crime-word windows and the standards against which each candidate is measured. The observed rank change reflects their combined update. [Fixed-model diagnostics](fixed_model_diagnostics.csv) · [Candidate scores](candidate_scores.csv) · [Feature contributions](score_contributions.csv)

![The ten C19 score terms and ranks before and after the clarification](figures/c19_mechanism.png)

*Figure 4. Left: the ten weighted differences that sum to Mosgorovsky's score advantage. Right: the two ranks before and after one paragraph enters the input, with the fitted model held fixed.*

### Q03 · *At the Bells and Motley*: the investigation's focal figure is an accomplice

**Outcome:** Richard Harwell, an annotated accomplice, ranks first. Eleanor Le Couteau, the principal, ranks **second of nine**.

In **[0140]–[0144]**, Satterthwaite and Quin discuss the disappearance of Captain Harwell. Paragraph **[0141]** explicitly draws attention to how visible and suspicious Harwell appears. Paragraph **[0174]**, the held-out reveal, redirects attention to Eleanor and explains how the staged disappearance facilitated the sale of stolen objects. Harwell's identity as John Mathias is confirmed later, at **[0186]**, so his two candidate identities remain separate under the default evaluation rule.

The alias matcher finds Harwell with Quin in **[0141]**. In **[0144]**, both of Harwell’s identities appear alongside Eleanor, Bradburn and Satterthwaite. Those identities are separate graph nodes, and the undirected edges register shared paragraphs without identifying the planner or the accomplice. The decisive score difference is the interaction group. Harwell has **23.2%** of the roster's weighted co-occurrence degree, compared with **14.6%** for Eleanor. Interaction contributes **+0.886** to Harwell's advantage, overcoming modest contributions in Eleanor's favor from visibility and crime language. The total margin is **+0.552**. In a separate refit using visibility alone, Eleanor ranks third and Stephen Grant ranks first. Adding interactions can therefore improve Eleanor's position among all candidates while still pushing Harwell ahead of her. Under principal-only Top-1 the result is a miss. Under the broader first-ranked-involvement criterion, it is a hit. [Feature contributions](score_contributions.csv) · [Feature-set refits](feature_ablation.csv)

### S08 · *The Chief Mourner of Marne*: interaction evidence also helps in some stories

**Outcome:** Maurice Mair rises from **third** with visibility only to **first** with all features. The visibility-only model ranks James Mair first.

In **[0087]**, an eyewitness reports seeing Maurice shot. In **[0089]**, the account connects Maurice to Hugo Romaine, who acted as his second. The reveal at **[0148]** attributes the shot to Maurice. The early testimony and eventual attribution assign different roles to the same people.

The matcher finds both cousins with Outram in **[0087]**, then Maurice with Romaine in **[0089]** without James. Those paragraphs illustrate how Maurice acquires connections even when the overt story casts him as the victim. In the all-feature model, James has a **+0.232** visibility advantage over Maurice, but interaction contributes **−0.328** to the gap, enough to reverse it once all features are summed. Maurice's weighted co-occurrence degree share is about **25.0%** compared with James's **21.9%**. A visibility-plus-interaction refit also ranks Maurice first, whereas visibility plus crime language ranks him second. This case exposes a benefit of interaction features within the same evaluation protocol used for Q03. [Feature contributions](score_contributions.csv) · [Feature-set refits](feature_ablation.csv)

### C20 · *The Secret Adversary*: more text improves the shortlist, while an immediate threat stays ahead

**Outcome:** across the four reading prefixes, the best visible principal identity moves from **13th at 20%** to **second at 40%, 60% and 80%**. At 20% the scored identity is Mr. Brown. From 40% onward it is Sir James Peel Edgerton. The default alias rule keeps these identities separate until the text supplies a link. The scoring rule credits either visible identity as the principal.

![C20 rank and score gap as the prefix grows](figures/c20_prefix.png)

*Figure 5. Left: evaluation rank of the best visible principal identity. Right: score gap to the leader, annotated with the leader's name. The leader at 40% is Julius Hersheimmer. Conrad leads at 60% and 80%. Features are re-standardized at each prefix, so each margin describes a separate within-prefix comparison.*

Paragraphs **[1952]–[1954]** put Conrad at the scene of an immediate threat to Tommy. Tommy's internal narration attributes the discovery of his bluff to Mr. Brown. These are distinct narrative roles, immediate actor and possible organizer. By the 80% prefix, Conrad leads the principal by **+0.496**. Visibility contributes **+0.748** and crime language **+0.349** to Conrad's advantage. Interaction favors the principal by **−0.601**. At 40% the principal had been only about **0.030** behind the leader. As more text became available, the principal remained second while the leading competitor and the margin changed. [Prefix candidate scores](candidate_scores.csv) · [Feature contributions](score_contributions.csv)

### H01 · *The Face in the Target*: extra features overturn a correct ranking

Jenkins ranks **first with V and V+C**, second with V+I, and **fourth of seven with the full model**. Among added stories won by V, this is the largest drop in reciprocal rank. Halkett leads by only **0.115**, with Major Burke and Horne Fisher also between him and Jenkins.

Paragraphs **[0088]–[0092]** put Halkett, Burke and firearms in the same discussion and present Jenkins as a poor shot. In **[0100]–[0105]**, Jenkins stiffens and screams at the luminous target while the others laugh. The reveal in **[0107]** explains Fisher's test. The distinguishing evidence is a character's reaction and its context. The features count names, nearby gun-related words and shared paragraphs, all of which also occur in the shooting-party conversation.

Halkett has six mentions to Jenkins's 15. Log mention count favors Jenkins (**−0.951** on the Halkett-minus-Jenkins scale), but sparse paragraph coverage (**+0.660**) and later appearance (**+0.220**) favor Halkett. Crime language adds **+0.408** overall. The per-mention hit rate contributes **+0.380** because its fitted coefficient is negative and Jenkins has twice Halkett's rate. Interaction favors Jenkins by **−0.444** in this fixed pairwise comparison. In the V+I refit, however, Burke overtakes Jenkins. Refitting changes the coefficients and the entire ordering. The pairwise decomposition explains Halkett's margin in the full fit, while the refits show which competitors move as the model changes. [Candidate scores](candidate_scores.csv) · [Feature contributions](score_contributions.csv) · [Seven feature-set refits](feature_ablation.csv)

### T09 · *The Crackler*: several feature sets identify the principal

Hank Ryder ranks **first in six of seven feature-set refits**, including V alone, C alone and the full combination. With interaction alone Tommy Beresford leads and Ryder is fourth. In the full model Ryder leads Marguerite Laidlaw by **0.224**. Tommy has 65 mentions against Ryder's 23, so raw frequency would favor the investigator.

The story introduces Ryder in **[0097]** as Marguerite's wealthy admirer. In **[0113]**, Tommy suspects that Marguerite helps circulate forged notes. Ryder appears to be drunk in **[0121]**, then repeatedly steers Tommy through the streets and into the alley in **[0140]–[0149]**. The reveal in **[0167]** and the explanation in **[0173]** and **[0180]** reinterpret that sequence as a trap and a planned response. The repeated joint appearances of Tommy and Ryder give the model a measurable signal before that explanation is available.

Ryder has fewer distinct co-occurrence neighbors than Marguerite (degree centrality **0.25 vs. 0.50**) but a higher share of weighted degree (**0.150 vs. 0.133**). The distinction is repeated contact with a narrower set of people. Marguerite's net visibility contribution is **+0.026** relative to Ryder. Interaction and crime language contribute **−0.171** and **−0.079**, respectively, to her margin. Both candidates have one nearby crime-vocabulary hit. The crime-language difference arises from the rate per mention and its fitted weight. This is a success under several specifications, even though the full model's runner-up is the character the story makes explicitly suspicious. [Candidate scores](candidate_scores.csv) · [Feature contributions](score_contributions.csv) · [Seven feature-set refits](feature_ablation.csv)

### W02 · *The Paradise of Thieves*: deleting different sentences changes a near tie

W02 has the largest disadvantage for scattered deletion at 20% in the observed 74 stories. Across ten draws of each pattern, scattered deletion gives mean RR **0.608** with four first places, and continuous deletion gives **0.900** with eight first places. Samuel Harrogate remains visible in all twenty draws. On the original 80% prefix he leads Ezza Montano by just **0.012**. On full pre-reveal text he trails by **0.021**.

Paragraph **[0061]** gives Ezza the overt role of the King of Thieves, and **[0073]–[0077]** center the inquiry on him. At the reveal in **[0106]** the police arrest Samuel for embezzlement. In scattered draw 4, sentences removed include news of the banker entering **[0019]**, the letter handed back to him **[0049]**, Ezza's explanation that the coachman works for him **[0056]**, and parts of the demand for money and Ezza's conversation with Samuel **[0066]**, **[0075]**. The announcement in **[0061]** remains. A continuous draw removing about the same number of words deletes sentences in **[0016]–[0037]** and leaves those later passages in the input.

| Condition | Words hidden | Samuel / Ezza mentions | Samuel / Ezza weighted-degree share | Ezza minus Samuel score | Samuel rank |
|---|---:|---:|---:|---:|---:|
| Original 80% prefix | 0% | 15 / 21 | 20.5% / 24.4% | −0.012 | 1 |
| Continuous, seed 0 | 19.95% | 10 / 14 | 20.6% / 20.6% | −0.154 | 1 |
| Scattered, seed 4 | 20.00% | 8 / 17 | 15.9% / 27.3% | +0.798 | 4 |

In the scattered draw, Ezza's interaction contribution rises from **+0.460** to **+1.045**, and his crime-language contribution changes from **−0.129** to **+0.153**. Father Brown and Ethel also overtake Samuel. The contrast holds the fitted model fixed and changes the visible sentences and the resulting within-story standardized features. Multiple sentences change together, so the comparison does not identify an isolated sentence effect. The full-corpus scattered-minus-continuous difference is approximately **−0.005** at 20% deletion, with a 95% interval of **[−0.029, 0.016]**. W02 illustrates story-specific sensitivity to the placement of missing text. [Corpus-level paired deletion comparison](exp2_paired.csv) · [Deletion draws](deletion_cases.csv) · [Removed sentences](deletion_removed_units.csv) · [Feature contributions](score_contributions.csv)

![Principal rank across the twenty W02 deletion draws](figures/w02_deletion.png)

*Figure 6. Rank across ten draws per deletion pattern. Seed numbers label draws within each pattern.*

![Location of removed sentences in two W02 deletion draws](figures/w02_removed_passages.png)

*Figure 7. Each mark indicates a paragraph that lost at least one sentence. Paragraph [0061] remains in both draws. It is marked as a story reference point.*

## 4. What the evaluation supports

**The observed first-place errors concern responsibility and competition within the shortlist.** In this full-pre-reveal condition, the correct person was present in every story, so lack of a recognized mention cannot explain the 60 misses. A second-ranked principal is a substantially closer prediction than C19's twentieth-ranked principal. Top-1 treats both as misses; reporting rank distribution and MRR preserves that distinction. Q03 also shows why the broader involvement criterion can be useful alongside the principal-only endpoint.

### How the scoring rule turns passages into ranks

For a rival and a principal, the score difference is the sum of their feature differences multiplied by the weights fitted on the other 73 stories. Each difference is scaled by that feature's spread among the current story's candidates. Three consequences explain the seven cases:

1. **A feature group can contain competing clues.** In C19, frequent mentions help Jimmy through log count, while extensive paragraph coverage hurts him through a separate negative coefficient. In H01, the crime-word rate leans toward Halkett even though Jenkins has the higher raw rate, because that term has a negative coefficient in the fitted model. The group label summarizes the input measurement. Its contribution to a particular prediction depends on the fitted weights and the rival.
2. **A narrative connection can carry several meanings.** Co-occurrence edges record names sharing a paragraph. Q03's edge weights reflect attention to Harwell's disappearance. S08's edges help distinguish Maurice from James despite misleading testimony. T09 shows why the number of neighbors and the total weight of those connections can point in different directions. The same structural measurement can support either the correct principal or a plausible rival. The training procedure also gives the model no direct rank-below-principal examples for annotated accomplices because those nodes are omitted from fitting. Their influence at test time, as in Q03 and W02, remains a separate empirical question.
3. **Text changes can shift both the evidence and its reference point.** C20 changes which alias of the principal can receive credit, as well as which rival leads. In W02, the placement of deleted sentences changes who is mentioned together and therefore changes relative network prominence. The remaining paragraphs are then used to recompute standardization. A score change can reflect more than the removal of an isolated clue.

### What a refit tests

A fixed-model score decomposition holds the coefficients constant and explains a particular prediction. A feature-set refit learns new coefficients on the same training fold and can reorder every candidate. The heatmap shows why that distinction matters: S08 improves from third to first when interaction is added to V, H01 falls from first to second, and T09 stays first despite interaction alone placing the principal fourth. Across these seven selected cases the rank depends on both the feature set and the narrative structure.

![Principal ranks under seven feature-set refits in all seven stories](figures/feature_refits.png)

*Figure 8. Each cell is the principal's evaluation rank after fitting that feature set on the other 73 stories. All cells use the full pre-reveal input for their held-out story.*

A follow-up evaluation could consistently tag first-ranked candidates as principal, accomplice, investigator/helper, victim or another role and report how often each error occurs. Candidate-role or event-role features could then be tested with the same held-out-story protocol, with paired changes in Top-1 and MRR alongside Top-3. Against visibility alone, the full model improves reciprocal rank in 30 stories, lowers it in 23 and ties in 21. It adds eight first-place hits and loses eleven. H01 and S08 show both directions of this trade-off. The single-annotator labels, late-reveal selection, manually supplied rosters and three-author corpus constrain the interpretation. The detailed cases were selected after inspecting results and are illustrative diagnostics.

## 5. Artifacts and reproduction

- [Corpus-level rank and error audit](story_error_audit.csv)
- [Per-candidate scores for the seven cases](candidate_scores.csv)
- [Per-feature score contributions](score_contributions.csv)
- [Feature-set refits](feature_ablation.csv)
- [Figure script](plot_report.py)

Run `python outputs/case_analysis/plot_report.py` with pandas, NumPy and Matplotlib available to regenerate the figures from the saved CSVs. For the full underlying case fits, see the reproduction instructions in the [case analysis README](README.md). Paragraph IDs refer to the processed texts in commit `69681a1`.
