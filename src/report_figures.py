"""Figures for docs/05 and docs/06, drawn only from saved CSVs (no model is refitted).

Usage:  python -m src.report_figures
Needs:  outputs/v4/results (CCD_FEATURE_SET=v4 python -m src.experiments --out v4),
        outputs/v4_diagnostics (CCD_FEATURE_SET=v4 python -m src.feature_diagnostics),
        outputs/exploratory (python -m src.exploratory, python -m src.exploratory --part e5,
        python -m src.reading).

Writes:
  outputs/v4_diagnostics/corr_heatmaps.png    within-story feature correlations, v3 vs v4 A+T
  outputs/exploratory/comparisons_forest.png  every tested alternative vs V+I+C (paired RR difference)
  outputs/exploratory/by_author.png           MRR per author for the main variants, with random
  outputs/exploratory/learning_curve.png      E2 (redrawn with direct labels)
  outputs/exploratory/e6_reading_axes.png     E6: MRR against paragraph share, words and principal mentions
  outputs/exploratory/e7_deletion.png         E7: targeted minus matched random deletion
  outputs/exploratory/e8_e9_reading.png       E8 earliest correct and E9 principal probability, by author
"""
from pathlib import Path

import matplotlib
import matplotlib.ticker
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap

ROOT = Path(__file__).resolve().parents[1]
V4 = ROOT / "outputs" / "v4" / "results"
DIAG = ROOT / "outputs" / "v4_diagnostics"
EXPL = ROOT / "outputs" / "exploratory"

# reference palette (light mode): categorical slots 1-3 (validated; direct labels on every series), diverging blue <-> gray <-> red, text inks
BLUE, ORANGE, AQUA, RED, MID = "#257de0", "#f47230", "#00b894", "#ec4647", "#efefef"
INK, INK_2, GRID = "#191919", "#666666", "#e6e6e6"
DIVERGING = LinearSegmentedColormap.from_list("blue_gray_red", [BLUE, MID, RED])

plt.rcParams.update({
    "font.size": 9, "axes.edgecolor": INK_2, "axes.labelcolor": INK, "xtick.color": INK_2,
    "ytick.color": INK_2, "text.color": INK, "axes.spines.top": False, "axes.spines.right": False,
    "axes.titlesize": 10, "axes.titleweight": "bold", "savefig.dpi": 200, "savefig.bbox": "tight",
})


def corr_heatmaps():
    mats = [("v3: 10 features", pd.read_csv(DIAG / "corr_v3.csv", index_col=0)),
            ("v4 A + T: 9 features", pd.read_csv(DIAG / "corr_v4_A_T.csv", index_col=0))]
    fig, axes = plt.subplots(1, 2, figsize=(11, 5), gridspec_kw={"wspace": 0.55})
    for ax, (title, c) in zip(axes, mats):
        im = ax.imshow(c.to_numpy(), cmap=DIVERGING, vmin=-1, vmax=1)
        ax.set_xticks(range(len(c)), c.columns, rotation=60, ha="right")
        ax.set_yticks(range(len(c)), c.index)
        ax.tick_params(length=0)
        for s in ax.spines.values():
            s.set_visible(False)
        n_hi = 0
        for i in range(len(c)):
            for j in range(len(c)):
                r = c.iat[i, j]
                if i != j and abs(r) > 0.8:          # label only the cells the decision rule flags
                    ax.text(j, i, f"{r:.2f}", ha="center", va="center", fontsize=6.5, color="white")
                    n_hi += i < j
        ax.set_title(f"{title}\n{n_hi} pairs with |r| > 0.8", loc="left")
    cb = fig.colorbar(im, ax=axes, shrink=0.7, pad=0.02)
    cb.set_label("within-story correlation r (74 stories, full pre-reveal text)")
    cb.outline.set_visible(False)
    fig.savefig(DIAG / "corr_heatmaps.png")
    plt.close(fig)


def comparisons_forest():
    """Paired RR difference (alternative - reference) with 95% bootstrap CI and the MDE band."""
    f = pd.read_csv(V4 / "feature_comparisons.csv")
    e1 = pd.read_csv(EXPL / "e1_vic_s.csv")
    e5 = pd.read_csv(EXPL / "e5_comparisons.csv")
    rows = [("F1  A vs V+I+C", f.iloc[0], "pre-declared (docs/05)"),
            ("F2  A+T vs A", f.iloc[1], "pre-declared (docs/05)"),
            ("F3  A+S vs A", f.iloc[2], "pre-declared (docs/05)"),
            ("E1  V+I+C+S vs V+I+C", e1.iloc[0], "exploratory (docs/06)"),
            ("G1  author-balanced vs V+I+C", e5.iloc[0], "exploratory (docs/06)"),
            ("G2  shared + author vs V+I+C", e5.iloc[1], "exploratory (docs/06)"),
            ("G3  G2 with S vs V+I+C", e5.iloc[2], "exploratory (docs/06)")]
    fig, ax = plt.subplots(figsize=(8, 4.2))
    y = np.arange(len(rows))[::-1]
    for yi, (label, r, _) in zip(y, rows):
        ax.add_patch(plt.Rectangle((-r.mde_rr, yi - 0.24), 2 * r.mde_rr, 0.48, color=MID, lw=0, zorder=0))
        ax.plot([r.diff_lo, r.diff_hi], [yi, yi], color=BLUE, lw=2, solid_capstyle="round", zorder=2)
        ax.plot(r["diff"], yi, "o", ms=7, color=BLUE, mec="white", mew=2, zorder=3)
        ax.text(0.205, yi, f"{r['diff']:+.3f}  [{r.diff_lo:+.3f}, {r.diff_hi:+.3f}]", va="center",
                fontsize=8, color=INK_2)
    ax.axvline(0, color=INK_2, lw=1, zorder=1)
    ax.axhline(y[2] - 0.5, color=GRID, lw=1)
    ax.set_yticks(y, [r[0] for r in rows])
    ax.tick_params(axis="y", length=0)
    ax.set_xlim(-0.2, 0.2)
    ax.set_ylim(-0.6, len(rows) - 0.15)
    ax.set_xlabel("paired difference in reciprocal rank (alternative − reference), 95% story bootstrap CI")
    ax.text(-0.197, y[0] + 0.36, "PRE-DECLARED", fontsize=7, color=INK_2, va="center")
    ax.text(-0.197, y[3] + 0.36, "EXPLORATORY", fontsize=7, color=INK_2, va="center")
    ax.set_title("No alternative feature set or training scheme beats V+I+C (74 stories, conditional logit)",
                 loc="left", pad=12)
    ax.text(0.0, -0.22, "Gray band: ± minimal detectable difference (α = 0.05, power 0.8) for that comparison.",
            transform=ax.transAxes, fontsize=7.5, color=INK_2)
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    fig.savefig(EXPL / "comparisons_forest.png")
    plt.close(fig)


def by_author():
    loso = pd.read_csv(EXPL / "loso_story_results.csv")
    e5 = pd.read_csv(EXPL / "e5_story_results.csv")
    d = pd.concat([loso[loso.method.isin(["V+I+C", "V", "V+I+C+S", "random", "mention_freq"])],
                   e5[e5.method.isin(["G1", "G2", "G3"])]])
    order = ["V+I+C", "V", "V+I+C+S", "G1", "G2", "G3", "mention_freq"]
    names = {"V+I+C": "V+I+C (main)", "V": "V only", "V+I+C+S": "V+I+C+S", "G1": "G1 author-balanced",
             "G2": "G2 shared + author", "G3": "G3 G2 with S", "mention_freq": "mention count"}
    authors = ["Agatha Christie", "Arthur Conan Doyle", "G. K. Chesterton"]
    n = d[d.method == "V+I+C"].groupby("author").size()
    fig, axes = plt.subplots(1, 3, figsize=(10, 3.6), sharey=True, gridspec_kw={"wspace": 0.08})
    y = np.arange(len(order))[::-1]
    for ax, a in zip(axes, authors):
        g = d[d.author == a].groupby("method").rr.mean()
        rnd = g["random"]
        ax.axvline(rnd, color=INK_2, lw=1, ls=(0, (3, 2)))
        ax.text(rnd, len(order) - 0.45, f"random {rnd:.2f}", fontsize=7.5, color=INK_2, ha="center",
                bbox={"fc": "white", "ec": "none", "pad": 1})
        for yi, m in zip(y, order):
            ax.plot([rnd, g[m]], [yi, yi], color=GRID, lw=2, solid_capstyle="round", zorder=1)
            ax.plot(g[m], yi, "o", ms=7, color=BLUE if m != "mention_freq" else INK_2, mec="white", mew=2,
                    zorder=2)
            right = g[m] >= rnd
            ax.text(g[m] + (0.014 if right else -0.014), yi, f"{g[m]:.2f}", va="center", fontsize=7.5,
                    color=INK_2, ha="left" if right else "right")
        ax.set_title(f"{a} ({n[a]} stories)", loc="left")
        ax.set_xlim(0.13, 0.62)
        ax.grid(axis="x", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        ax.set_xlabel("MRR (LOSO)")
    axes[0].set_yticks(y, [names[m] for m in order])
    axes[0].tick_params(axis="y", length=0)
    axes[0].set_ylim(-0.6, len(order) - 0.1)
    fig.suptitle("MRR by author: gains for Christie and Doyle come with losses for Chesterton (exploratory)",
                 x=0.01, ha="left", fontsize=10, fontweight="bold", y=1.04)
    fig.savefig(EXPL / "by_author.png")
    plt.close(fig)


def learning_curve():
    t = pd.read_csv(EXPL / "learning_curve.csv")
    fig, ax = plt.subplots(figsize=(6.2, 3.8))
    for name, color, dx in (("V+I+C", BLUE, -0.7), ("V", ORANGE, 0.7)):
        g = t[t.method == name].sort_values("k")
        ax.vlines(g.k + dx, g.mrr_lo, g.mrr_hi, color=color, lw=1.2, alpha=0.55)
        ax.plot(g.k, g.mrr, color=color, lw=2, marker="o", ms=6, mec="white", mew=1.5, label=name)
        last = g.iloc[-1]
        ax.text(last.k + 1.5, last.mrr, f"{name}  {last.mrr:.3f}", va="center", fontsize=8, color=INK)
    rnd = pd.read_csv(EXPL / "loso_summary.csv").set_index("method").loc["random", "mrr"]
    ax.axhline(rnd, color=INK_2, lw=1, ls=(0, (3, 2)))
    ax.text(75, rnd - 0.004, f"random {rnd:.3f}", fontsize=7.5, color=INK_2, va="top")
    ax.set_xticks([10, 20, 40, 60, 73])
    ax.set_xlim(8, 88)
    ax.set_xlabel("training stories per LOSO fold (10 random subsets per size; 73 = all)")
    ax.set_ylabel("MRR (whiskers: 95% story bootstrap CI)")
    ax.set_title("Learning curve: flat from about 20–40 training stories", loc="left")
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="upper left")
    fig.savefig(EXPL / "learning_curve.png")
    plt.close(fig)


def _style(ax, grid="y"):
    ax.grid(axis=grid, color=GRID, lw=0.8)
    ax.set_axisbelow(True)


def e6_reading_axes():
    """Same 67 stories on the paragraph and word axes; mention bins pool the E6 and E8 prefixes."""
    c = pd.read_csv(EXPL / "e6_common_sample.csv")
    m = pd.read_csv(EXPL / "e6_by_mentions.csv")
    fig, axes = plt.subplots(1, 3, figsize=(10.5, 3.6), sharey=True, gridspec_kw={"wspace": 0.12})
    series = (("V+I+C", BLUE, "-"), ("random", INK_2, (0, (3, 2))))
    for ax, axis, xlab in ((axes[0], "paragraph_share", "share of story paragraphs read"),
                           (axes[1], "words", "pre-reveal words read")):
        for name, color, ls in series:
            g = c[(c.axis == axis) & (c.method == name)].sort_values("level")
            if name != "random":
                ax.fill_between(g.level, g.mrr_lo, g.mrr_hi, color=color, alpha=0.12, lw=0)
            ax.plot(g.level, g.mrr, color=color, ls=ls, lw=2, marker="o" if name != "random" else None,
                    ms=6, mec="white", mew=1.5)
            ax.text(g.level.iloc[-1], g.mrr.iloc[-1] + 0.025, name, fontsize=8, ha="right", color=INK)
        ax.set_xticks(sorted(c[c.axis == axis].level.unique()))
        ax.set_xlabel(xlab)
        _style(ax)
    axes[0].set_xticklabels(["20%", "40%", "60%", "80%"])
    axes[1].set_xticklabels(["1,000", "2,000", "4,000"])
    axes[0].set_ylabel("MRR (band: 95% story bootstrap CI)")
    axes[0].set_title("A  by paragraph share", loc="left")
    axes[1].set_title("B  by words (same 67 stories)", loc="left")
    ax = axes[2]
    order = ["0", "1-2", "3-5", "6-10", "11-20", "21-40", ">40"]
    for name, color, ls in series:
        g = m[m.method == name].set_index("mention_bin").reindex(order)
        ax.plot(range(len(order)), g.mrr, color=color, ls=ls, lw=2, marker="o" if name != "random" else None,
                ms=6, mec="white", mew=1.5)
    g = m[m.method == "V+I+C"].set_index("mention_bin").reindex(order)
    for i, (v, n) in enumerate(zip(g.mrr, g.n_stories)):
        ax.text(i, -0.06, f"{int(n)}", ha="center", fontsize=7, color=INK_2)
    ax.text(2, g.mrr.iloc[2] + 0.03, "V+I+C", fontsize=8, ha="center", color=INK)
    ax.text(4, 0.385, "random", fontsize=8, ha="center", color=INK)
    ax.set_xticks(range(len(order)), [o.replace("-", "–") for o in order], fontsize=7.5)
    ax.set_xlabel("culprit mentions visible (gray: stories per bin)")
    ax.set_title("C  by culprit mentions seen", loc="left")
    ax.set_ylim(-0.1, 0.65)
    _style(ax)
    fig.suptitle("Reading more helps up to a point; the model does best when the culprit has 3–5 mentions",
                 x=0.075, ha="left", fontsize=10, fontweight="bold", y=1.03)
    fig.savefig(EXPL / "e6_reading_axes.png")
    plt.close(fig)


def e7_deletion():
    t = pd.read_csv(EXPL / "e7_summary.csv")
    kinds = [("culprit_half", "half of the culprit's sentences"), ("detective", "all detective-proxy sentences"),
             ("crime", "all crime-term sentences")]
    fig, ax = plt.subplots(figsize=(8, 3.0))
    for k, (kind, label) in enumerate(kinds):
        for name, color, dy in (("V+I+C", BLUE, 0.13), ("V", ORANGE, -0.13)):
            r = t[(t.deletion == kind) & (t.method == name)].iloc[0]
            y = len(kinds) - 1 - k + dy
            ax.plot([r.diff_lo, r.diff_hi], [y, y], color=color, lw=2, solid_capstyle="round")
            ax.plot(r["diff"], y, "o", ms=7, color=color, mec="white", mew=2)
            ax.text(0.075, y, f"{name}  {r['diff']:+.3f} [{r.diff_lo:+.3f}, {r.diff_hi:+.3f}]  "
                    f"worse in {int(r.b_better)}, better in {int(r.a_better)}", va="center", fontsize=7.5,
                    color=INK_2)
    ax.axvline(0, color=INK_2, lw=1)
    shares = [t[t.deletion == k].share_removed.iloc[0] for k, _ in kinds]
    ax.set_yticks(range(len(kinds))[::-1], [f"{lab}\n({sh:.1%} of pre-reveal words)" for (_, lab), sh
                                            in zip(kinds, shares)])
    ax.tick_params(axis="y", length=0)
    ax.set_xlim(-0.155, 0.07)
    ax.set_ylim(-0.6, len(kinds) - 0.4)
    ax.set_xlabel("RR after targeted deletion − RR after random deletion of as many words (95% CI)")
    ax.set_title("Removing the culprit's own sentences hurts; removing crime-term sentences does not",
                 loc="left")
    _style(ax, "x")
    fig.savefig(EXPL / "e7_deletion.png")
    plt.close(fig)


def e8_e9_reading():
    per = pd.read_csv(EXPL / "e8_per_story.csv")
    cur = pd.read_csv(EXPL / "e9_curves.csv")
    authors = [("Agatha Christie", BLUE), ("Arthur Conan Doyle", ORANGE), ("G. K. Chesterton", AQUA)]
    fig, (a, b) = plt.subplots(1, 2, figsize=(10.5, 3.8), gridspec_kw={"width_ratios": [1.1, 1], "wspace": 0.3})
    rows = []
    for name, _ in authors:
        g = per[per.author == name]
        rows.append((name, len(g), int((~g.held_first).sum()), int((g.held_first & ~g.first_at_end).sum()),
                     int(g.first_at_end.sum())))
    labels = ["never held first", "held first for a while, lost it", "first at the reveal"]
    colors = [MID, "#84b9f3", BLUE]
    y = np.arange(len(rows))[::-1]
    for i, (name, n, *parts) in enumerate(rows):
        left = 0
        for v, col in zip(parts, colors):
            a.barh(y[i], v / n, left=left, color=col, height=0.55, edgecolor="white", lw=2)
            if v:
                a.text(left + v / n / 2, y[i], str(v), ha="center", va="center", fontsize=8,
                       color="white" if col == BLUE else INK)
            left += v / n
    a.set_yticks(y, [f"{r[0]} ({r[1]})" for r in rows])
    a.tick_params(axis="y", length=0)
    a.set_xlim(0, 1)
    a.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    a.set_xlabel("share of stories (held = first alone at ≥ 2 consecutive points of the 5% grid)")
    a.set_title("E8  Does the model hold the culprit in first place?", loc="left")
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in colors]
    a.legend(handles, labels, frameon=False, fontsize=7.5, loc="upper center", bbox_to_anchor=(0.45, -0.2),
             ncol=3, handlelength=1, columnspacing=1)
    for name, color in authors:
        g = cur[cur.author == name].sort_values("level")
        b.plot(g.level, g.principal_prob_x_n, color=color, lw=2)
        b.text(1.02, g.principal_prob_x_n.iloc[-1], name.split()[-1], va="center", fontsize=8, color=INK)
    b.axhline(1, color=INK_2, lw=1, ls=(0, (3, 2)))
    b.text(1.0, 0.99, "uniform guess", fontsize=7.5, color=INK_2, va="top", ha="right")
    b.set_ylim(0.93, None)
    b.set_xlim(0.03, 1.12)
    b.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    b.set_xlabel("pre-reveal words read")
    b.set_ylabel("culprit probability × number of candidates")
    b.set_title("E9  Culprit probability relative to uniform", loc="left")
    _style(b)
    fig.savefig(EXPL / "e8_e9_reading.png")
    plt.close(fig)


def main():
    corr_heatmaps()
    comparisons_forest()
    by_author()
    learning_curve()
    e6_reading_axes()
    e7_deletion()
    e8_e9_reading()
    print("wrote corr_heatmaps.png, comparisons_forest.png, by_author.png, learning_curve.png")


if __name__ == "__main__":
    main()
