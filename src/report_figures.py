"""Figures for docs/05 and docs/06, drawn only from saved CSVs (no model is refitted).

Usage:  python -m src.report_figures
Needs:  outputs/v4/results (CCD_FEATURE_SET=v4 python -m src.experiments --out v4),
        outputs/v4_diagnostics (CCD_FEATURE_SET=v4 python -m src.feature_diagnostics),
        outputs/exploratory (python -m src.exploratory and python -m src.exploratory --part e5).

Writes:
  outputs/v4_diagnostics/corr_heatmaps.png    within-story feature correlations, v3 vs v4 A+T
  outputs/exploratory/comparisons_forest.png  every tested alternative vs V+I+C (paired RR difference)
  outputs/exploratory/by_author.png           MRR per author for the main variants, with random
  outputs/exploratory/learning_curve.png      E2 (redrawn with direct labels)
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap

ROOT = Path(__file__).resolve().parents[1]
V4 = ROOT / "outputs" / "v4" / "results"
DIAG = ROOT / "outputs" / "v4_diagnostics"
EXPL = ROOT / "outputs" / "exploratory"

# reference palette (light mode): categorical slots 1-2, diverging blue <-> gray <-> red, text inks
BLUE, ORANGE, RED, MID = "#257de0", "#f47230", "#ec4647", "#efefef"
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


def main():
    corr_heatmaps()
    comparisons_forest()
    by_author()
    learning_curve()
    print("wrote corr_heatmaps.png, comparisons_forest.png, by_author.png, learning_curve.png")


if __name__ == "__main__":
    main()
