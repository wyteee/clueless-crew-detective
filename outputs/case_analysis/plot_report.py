"""Build the report figures from the existing case-analysis CSVs."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
FIGURES = ROOT / "figures"
BLUE = "#245c8a"
ORANGE = "#b85327"
GRAY = "#a9b3bc"


def save(fig, name):
    fig.savefig(FIGURES / f"{name}.png", dpi=180)
    plt.close(fig)


def outcomes(audit):
    rank = audit.principal_rank
    bins = [rank.eq(1).sum(), rank.eq(2).sum(), rank.eq(3).sum(),
            rank.between(4, 5).sum(), rank.ge(6).sum()]
    assert audit.tie_slots.eq(1).all() and sum(bins) == 74
    hits = bins[0]
    accomplice = audit.first_has_accomplice.sum()
    investigator = audit.first_has_confirmed_investigator.sum()
    assert not (audit.first_has_accomplice & audit.first_has_confirmed_investigator).any()
    assert not (rank.eq(1) & (audit.first_has_accomplice | audit.first_has_confirmed_investigator)).any()
    remaining = len(audit) - hits - accomplice - investigator
    fig, (left, right) = plt.subplots(1, 2, figsize=(11, 4), layout="constrained")
    bars = left.bar(["1st", "2nd", "3rd", "4th–5th", "6th+"], bins,
                    color=[BLUE, GRAY, GRAY, GRAY, GRAY])
    left.bar_label(bars, padding=3)
    left.set(title="Where did the principal rank?", ylabel="Stories", ylim=(0, 25))
    labels = ["Principal", "Accomplice", "Confirmed investigator / helper", "Other or unclassified"]
    bars = right.barh(labels[::-1], [remaining, investigator, accomplice, hits],
                      color=[GRAY, "#896d9e", ORANGE, BLUE])
    right.bar_label(bars, padding=3)
    right.set(title="Who ranked first?", xlabel="Stories", xlim=(0, 53))
    fig.suptitle("74 held-out stories · Full pre-reveal text · Conditional logit")
    save(fig, "corpus_outcomes")


def features(contributions):
    selected = [("C19", "full", "Mosgorovsky", "Jimmy Thesiger"),
                ("Q03", "full", "Richard Harwell", "Eleanor Le Couteau"),
                ("S08", "full", "James Mair", "Maurice Mair"),
                ("C20", "prefix_80", "Conrad", "Sir James"),
                ("H01", "full", "Halkett", "Jenkins"),
                ("T09", "full", "Marguerite Laidlaw", "Hank Ryder"),
                ("W02", "delete_scattered_20_s4", "Ezza Montano", "Samuel Harrogate")]
    groups = ["visibility", "interaction", "crime"]
    fig, panels = plt.subplots(4, 2, figsize=(12, 11), layout="constrained")
    panels.flat[-1].set_axis_off()
    for ax, (sid, condition, rival, principal) in zip(panels.flat, selected):
        case = contributions[(contributions.story_id == sid) &
                             (contributions.condition == condition) &
                             (contributions.comparator == rival)]
        values = case.groupby("group").contribution.sum().reindex(groups)
        assert values.notna().all()
        bars = ax.barh(["Visibility", "Interaction", "Crime language"], values,
                       color=[ORANGE if x > 0 else BLUE for x in values])
        ax.bar_label(bars, labels=[f"{x:+.2f}" for x in values], padding=4, fontsize=9)
        ax.axvline(0, color="#707070", lw=0.8)
        ax.invert_yaxis()
        context = {"full": "Full pre-reveal", "prefix_80": "80% prefix",
                   "delete_scattered_20_s4": "Scattered deletion, seed 4"}[condition]
        ax.set(xlim=(-3.25, 4), title=f"{sid} · {rival} vs. {principal}\n{context} · Gap {values.sum():+.2f}")
    fig.suptitle("Which features favor the rival or the principal?")
    fig.supxlabel("Contribution to rival score minus principal score · Right favors the rival")
    save(fig, "case_score_gaps")


def rankings(scores):
    cases = {"C19": "The Seven Dials Mystery", "Q03": "At the Bells and Motley",
             "S08": "The Chief Mourner of Marne", "C20": "The Secret Adversary",
             "H01": "The Face in the Target", "T09": "The Crackler",
             "W02": "The Paradise of Thieves"}
    fig, panels = plt.subplots(4, 2, figsize=(12, 13), layout="constrained")
    panels.flat[-1].set_axis_off()
    for ax, (sid, title) in zip(panels.flat, cases.items()):
        frame = scores[(scores.story_id == sid) & (scores.condition == "full")].sort_values("rank")
        principals = frame[(frame.is_culprit == 1) & (frame.n_mentions > 0)].head(1)
        visible = pd.concat([frame.head(4), principals]).drop_duplicates("character").iloc[::-1]
        colors = [BLUE if p else ORANGE if r == 1 else GRAY for p, r in zip(visible.is_culprit, visible["rank"])]
        labels = [f"{r:.0f}. {n}" for r, n in zip(visible["rank"], visible.character)]
        ax.barh(labels, visible.score, color=colors)
        ax.axvline(0, color="#777777", lw=0.8)
        ax.set(title=f"{sid} · {title}", xlabel="Conditional logit score")
    fig.suptitle("Top four candidates and the highest-scoring visible principal")
    save(fig, "case_rankings")


def prefix(scores):
    story = scores[scores.story_id == "C20"]
    shares, ranks, gaps, names, leaders = [], [], [], [], []
    for share in [20, 40, 60, 80]:
        rows = story[story.condition == f"prefix_{share}"].sort_values("score", ascending=False)
        principal = rows[(rows.is_culprit == 1) & (rows.n_mentions > 0)].iloc[0]
        first = rows.iloc[0]
        shares.append(share)
        ranks.append(1 + ((rows.is_culprit == 0) & (rows.score > principal.score)).sum())
        gaps.append(first.score - principal.score)
        names.append("Mr. Brown" if "Brown" in principal.character else "Sir James")
        leaders.append(first.character)
    fig, (left, right) = plt.subplots(1, 2, figsize=(10.5, 4.5), layout="constrained")
    left.plot(shares, ranks, "o-", color=BLUE)
    right.plot(shares, gaps, "o-", color=ORANGE)
    for share, rank, gap, name, leader in zip(shares, ranks, gaps, names, leaders):
        left.annotate(name, (share, rank), xytext=(0, 8), textcoords="offset points", ha="center", fontsize=8)
        right.annotate(leader, (share, gap), xytext=(0, 8), textcoords="offset points", ha="center", fontsize=8)
    left.set(title="Best visible principal identity", ylabel="Evaluation rank", ylim=(14.7, 0.2))
    right.set(title="Who stayed ahead, and by how much?", ylabel="Leader score minus principal score",
              ylim=(-0.06, max(gaps) * 1.25))
    for ax in (left, right):
        ax.set(xlabel="Story paragraphs visible (%)", xticks=shares, xlim=(10, 90))
    fig.suptitle("C20 · The Secret Adversary")
    save(fig, "c20_prefix")


def deletion(draws):
    fig, ax = plt.subplots(figsize=(8, 3.8), layout="constrained")
    for pattern, shift, color in (("scattered", -0.12, ORANGE), ("continuous", 0.12, BLUE)):
        frame = draws[draws.pattern == pattern]
        ax.scatter(frame.seed + shift, frame.principal_rank, color=color,
                   label=f"{pattern.capitalize()} (mean RR {frame.rr.mean():.3f})")
    ax.set(title="W02 · Removing about 20% of words from the 80% prefix",
           xlabel="Mask seed", ylabel="Principal rank",
           xticks=range(10), yticks=range(1, 5), ylim=(4.4, 0.6))
    ax.legend(frameon=False, loc="lower left", bbox_to_anchor=(0, 1.1), ncol=2)
    save(fig, "w02_deletion")


def refits(ablations):
    from matplotlib.colors import BoundaryNorm, ListedColormap

    combos = ["V", "I", "C", "V+I", "V+C", "I+C", "V+I+C"]
    cases = ["C19", "Q03", "S08", "C20", "H01", "T09", "W02"]
    rank = ablations.pivot(index="story_id", columns="combo", values="principal_rank").loc[cases, combos]
    assert rank.notna().all().all()
    palette = ListedColormap(["#1d638e", "#9cc1d6", "#eee3c4", "#efb38d", "#b85327"])
    bounds = [0.5, 1.5, 3.5, 5.5, 10.5, rank.max().max() + 0.5]
    fig, ax = plt.subplots(figsize=(8.5, 5.2), layout="constrained")
    image = ax.imshow(rank, cmap=palette, norm=BoundaryNorm(bounds, palette.N), aspect="auto")
    for row, values in enumerate(rank.to_numpy()):
        for col, value in enumerate(values):
            ax.text(col, row, str(value), ha="center", va="center",
                    color="white" if value == 1 or value >= 11 else "#172733")
    ax.set(xticks=range(len(combos)), xticklabels=combos, yticks=range(len(cases)), yticklabels=cases,
           xlabel="Features included when refitting the model",
           title="Principal rank across seven feature sets")
    colorbar = fig.colorbar(image, ax=ax, ticks=[1, 2.5, 4.5, 8, 16])
    colorbar.ax.set_yticklabels(["1st", "2nd–3rd", "4th–5th", "6th–10th", "11th+"])
    save(fig, "feature_refits")


def c19_terms(contributions, diagnostics):
    case = contributions.query("story_id == 'C19' and condition == 'full'").sort_values("contribution")
    labels = {
        "v_log_mentions": "Log mention count", "v_mention_share": "Mention share",
        "v_first_pos": "First appearance", "v_para_coverage": "Paragraph coverage",
        "i_degree": "Degree centrality", "i_strength_share": "Weighted degree share",
        "i_pagerank": "Weighted PageRank", "c_log_hits": "Log crime-word count",
        "c_hit_share": "Crime-word share", "c_hit_rate": "Crime words per mention",
    }
    fig, (left, right) = plt.subplots(1, 2, figsize=(11.5, 5.2), layout="constrained")
    bars = left.barh(case.feature.map(labels), case.contribution,
                     color=[ORANGE if value > 0 else BLUE for value in case.contribution])
    left.bar_label(bars, labels=[f"{value:+.2f}" for value in case.contribution], padding=4)
    left.axvline(0, color="#777777", lw=0.8)
    left.set(xlim=(-3, 4.15), title="Which terms drive the +1.21 gap?",
             xlabel="Mosgorovsky score minus Jimmy score")
    cuts = diagnostics.set_index("probe").loc[["through_3155", "through_3156"]]
    for column, label, color in [("principal_rank", "Jimmy", BLUE), ("helper_rank", "Mosgorovsky", ORANGE)]:
        right.plot([0, 1], cuts[column], "o-", color=color, label=label)
    right.set(xticks=[0, 1], xticklabels=["Through [3155]", "Through [3156]"],
              yticks=[1, 5, 10, 15, 20], ylim=(21.5, 0), xlim=(-0.2, 1.2),
              ylabel="Candidate rank", title="Add the paragraph clarifying Mosgorovsky's role")
    right.legend(frameon=False, loc="center")
    fig.suptitle("C19 · Score terms and narrative evidence")
    save(fig, "c19_mechanism")


def removal_locations(removed):
    selected = {"delete_continuous_20_s0": ("Continuous · seed 0", BLUE),
                "delete_scattered_20_s4": ("Scattered · seed 4", ORANGE)}
    fig, ax = plt.subplots(figsize=(9.5, 3.1), layout="constrained")
    for i, (condition, (_, color)) in enumerate(selected.items()):
        rows = removed[removed.condition == condition]
        assert not rows.empty
        ax.eventplot(sorted(rows.paragraph.unique()), lineoffsets=i, linelengths=0.42, color=color)
    ax.axvline(61, color="#555555", ls="--", lw=1)
    ax.annotate("Ezza named King of Thieves [0061]", (61, 1.38), ha="center", fontsize=9)
    ax.set(xlim=(1, 100), ylim=(-0.45, 1.6), yticks=range(2),
           yticklabels=[label for label, _ in selected.values()],
           title="W02 · Which paragraphs lost at least one sentence?",
           xlabel="Original story paragraph number")
    save(fig, "w02_removed_passages")


if __name__ == "__main__":
    FIGURES.mkdir(exist_ok=True)
    outcomes(pd.read_csv(ROOT / "story_error_audit.csv"))
    contributions = pd.read_csv(ROOT / "score_contributions.csv")
    features(contributions)
    scores = pd.read_csv(ROOT / "candidate_scores.csv")
    rankings(scores)
    prefix(scores)
    deletion(pd.read_csv(ROOT / "deletion_cases.csv"))
    refits(pd.read_csv(ROOT / "feature_ablation.csv"))
    c19_terms(contributions, pd.read_csv(ROOT / "fixed_model_diagnostics.csv"))
    removal_locations(pd.read_csv(ROOT / "deletion_removed_units.csv"))
