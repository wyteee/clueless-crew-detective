"""Exploratory analyses on the 74 stories (docs/06_exploratory.md). None of them was pre-declared and none
replaces the main model (v3 V+I+C, conditional logit). Full pre-reveal text only.

Usage:  python -m src.exploratory             # E1-E4, writes outputs/exploratory/
        python -m src.exploratory --part e5   # E5 only (author-aware training)

E1  V+I+C+S vs V+I+C (S = fold-wise context similarity, src/similarity.py), paired by story.
E2  Learning curve: inside every LOSO fold, train on k random training stories (config.LC_SIZES x
    config.LC_SEEDS); k = 73 is the ordinary LOSO fit. Each story is averaged over seeds first.
E3  Leave-one-author-out and leave-one-book-out: train on the other groups, test the held-out group;
    compared with LOSO on the same stories, paired by story.
E4  Investigator filter at test time: the LOSO V+I+C scores are kept, and candidates matched by a
    label-free rule are removed from the ranking before scoring:
      police  - a roster node with an alias form containing a police title (POLICE_TITLE);
      police+top - also every most-mentioned node (proxy for the detective; may remove a principal,
                   which then counts as a miss).
    This uses outside knowledge of the genre (titles) and is an upper-bound style sensitivity
    analysis for role information, not a model.
"""
import argparse
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from joblib import Parallel, delayed

from src import config
from src.evaluate import (COMBOS_V3, add_similarity, cross_validate, culprit_rank_metrics, fit, paired_diff,
                          predict, random_baseline_rows, score_stories, summarise)
from src.experiments import ROOT, build_features, context_text_model, feature_comparisons
from src.features import SIM_COL, V4_SETS, eligible_story_ids, load_story_meta
from src.story_list import BOOKS

OUT = ROOT / "outputs" / "exploratory"
MAIN = config.MAIN_MODEL
FULL = [("full", {"exp": "full", "share": 1.0})]
COMBOS = {"V": COMBOS_V3["V"], "V+I+C": COMBOS_V3["V+I+C"],
          "V+I+C+S": COMBOS_V3["V+I+C"] + [SIM_COL], "A+S": V4_SETS["A"] + [SIM_COL]}
LC_COMBOS = ["V", "V+I+C"]                      # S needs a prototype per subset; left out of E2
POLICE_TITLE = re.compile(r"\b(Inspector|Superintendent|Sergeant|Constable|Detective|Commissioner)\b")


def story_groups(ids):
    """story_id -> (author, book) from the Gutenberg id of the candidate list (no other column used)."""
    cand = pd.read_csv(ROOT / "data" / "corpus_candidates.csv", dtype=str).set_index("list_id")
    return pd.DataFrame([(s, *BOOKS[int(cand.loc[s, "gutenberg_id"])]) for s in ids],
                        columns=["story_id", "author", "book"]).set_index("story_id")


def score(train, test, cols, name, vectors=None):
    if SIM_COL in cols:
        train, test = add_similarity(train, test, vectors)
    m = fit(train, cols, config.C_FIXED, MAIN)
    return score_stories(test, predict(m, test[cols].to_numpy()), name)


# E2 ------------------------------------------------------------------------------------------------
def _lc_story(z, stories, i):
    sid = stories[i]
    pool = np.array([s for s in stories if s != sid])
    test = z[z.story_id == sid]
    rows = []
    for k in config.LC_SIZES:
        for seed in config.LC_SEEDS:
            sub = np.random.default_rng([config.SEED, seed, k, i]).choice(pool, size=k, replace=False)
            train = z[z.story_id.isin(sub)]
            for name in LC_COMBOS:
                rows += [r | {"k": k, "seed": seed} for r in score(train, test, COMBOS[name], name)]
    return rows


def learning_curve(z, loso):
    stories = sorted(z.story_id.unique())
    res = Parallel(n_jobs=-1)(delayed(_lc_story)(z, stories, i) for i in range(len(stories)))
    lc = pd.DataFrame([r for rs in res for r in rs])
    per_story = lc.groupby(["method", "k", "story_id"], as_index=False)[["top1", "rr", "culprit_visible"]].mean()
    full = loso[loso.method.isin(LC_COMBOS)].assign(k=len(stories) - 1)[per_story.columns]
    per_story = pd.concat([per_story, full], ignore_index=True)
    return per_story, summarise(per_story, ["method", "k"])


# E3 ------------------------------------------------------------------------------------------------
def group_cv(z, groups, vectors):
    rows = []
    for g in sorted(groups.unique()):
        held = groups.index[groups == g]
        train, test = z[~z.story_id.isin(held)], z[z.story_id.isin(held)]
        for name, cols in COMBOS.items():
            rows += [r | {"group": g} for r in score(train, test, cols, name, vectors)]
    return pd.DataFrame(rows)


def compare_to_loso(gcv, loso, label):
    out = []
    for name in COMBOS:
        a, b = gcv[gcv.method == name], loso[loso.method == name]
        out.append({"cv": label, "method": name, "mrr_group_cv": a.rr.mean(), "mrr_loso": b.rr.mean(),
                    **paired_diff(a, b, "rr")})
    return pd.DataFrame(out)


# E4 ------------------------------------------------------------------------------------------------
def investigator_filter(z, loso):
    police = {(s, c) for s in z.story_id.unique() for c, fs in load_story_meta(s)["aliases"].items()
              if any(POLICE_TITLE.search(f) for f in fs)}
    cols = COMBOS["V+I+C"]
    rows = []
    for sid in sorted(z.story_id.unique()):
        train, test = z[z.story_id != sid], z[z.story_id == sid]
        s = predict(fit(train, cols, config.C_FIXED, MAIN), test[cols].to_numpy())
        is_pol = np.array([(sid, c) in police for c in test.character])
        is_top = (test.n_mentions == test.n_mentions.max()).to_numpy() & (test.n_mentions > 0).to_numpy()
        first = int(np.argmax(s))
        for variant, drop in (("none", np.zeros(len(test), bool)), ("police", is_pol),
                              ("police+top", is_pol | is_top)):
            keep = ~drop
            g = test[keep]
            vis = ((g.is_culprit == 1) & (g.n_mentions > 0)).to_numpy()
            top1, rr, kind = culprit_rank_metrics(s[keep], g.is_culprit == 1, vis)
            rnd = random_baseline_rows(g)[0]
            rows.append({"story_id": sid, "variant": variant, "top1": top1, "rr": rr, "failure_type": kind,
                         "culprit_visible": bool(vis.any()), "n_candidates": int(keep.sum()),
                         "n_removed": int(drop.sum()),
                         "principal_removed": bool((test.is_culprit == 1).to_numpy()[drop].any()),
                         "first_removed": bool(drop[first]), "random_rr": rnd["rr"], "random_top1": rnd["top1"]})
    out = pd.DataFrame(rows)
    base = out[out.variant == "none"].set_index("story_id").rr
    ref = loso[loso.method == "V+I+C"].set_index("story_id").rr
    assert np.allclose(base, ref.reindex(base.index)), "unfiltered scores must equal the LOSO run"
    return out


def summarise_filter(f):
    rows = []
    base = f[f.variant == "none"]
    for v, g in f.groupby("variant", sort=False):
        s = summarise(g, ["variant"]).iloc[0].to_dict()
        rows.append(s | {"random_top1": g.random_top1.mean(), "random_mrr": g.random_rr.mean(),
                         "principal_removed": int(g.principal_removed.sum()),
                         "first_removed": int(g.first_removed.sum()), "mean_removed": g.n_removed.mean(),
                         **{f"vs_none_{k}": val for k, val in paired_diff(g, base, "rr").items()}})
    return pd.DataFrame(rows)


# E5 ------------------------------------------------------------------------------------------------
AUTHOR_TAG = {"Agatha Christie": "christie", "Arthur Conan Doyle": "doyle", "G. K. Chesterton": "chesterton"}
# method name -> (feature combination, author-balanced weights, shared + author-specific copies)
E5_VARIANTS = {"V+I+C": ("V+I+C", False, False), "G1": ("V+I+C", True, False),
               "G2": ("V+I+C", False, True), "G3": ("V+I+C+S", False, True)}
E5_COMPARISONS = [("G1", "G1", "V+I+C"), ("G2", "G2", "V+I+C"), ("G3", "G3", "V+I+C")]


def augment(df, cols, groups):
    """Shared features plus author-specific copies x * 1[author = a] (frustratingly easy domain adaptation)."""
    author = df.story_id.map(groups.author)
    new = {f"{c}@{t}": df[c] * (author == a).astype(float) for c in cols for a, t in AUTHOR_TAG.items()}
    return df.assign(**new), cols + list(new)


def balanced_weights(train, groups):
    """{story: N / (n_authors * n_author)} over the training stories: equal total weight per author."""
    sids = train.story_id.unique()
    author = groups.author.reindex(sids)
    n = author.value_counts()
    return {s: len(sids) / (len(n) * n[author[s]]) for s in sids}


def _e5_story(z, groups, vectors, sid):
    train, test = z[z.story_id != sid], z[z.story_id == sid]
    train_s, test_s = add_similarity(train, test, vectors)
    rows = []
    for name, (combo, weighted, aug) in E5_VARIANTS.items():
        cols = COMBOS[combo]
        tr, te = (train_s, test_s) if SIM_COL in cols else (train, test)
        if aug:
            tr, cols_used = augment(tr, cols, groups)
            te, _ = augment(te, cols, groups)
        else:
            cols_used = cols
        m = fit(tr, cols_used, config.C_FIXED, MAIN, balanced_weights(tr, groups) if weighted else None)
        rows += [r | {"model": MAIN} for r in score_stories(te, predict(m, te[cols_used].to_numpy()), name)]
    same = train[train.story_id.map(groups.author) == groups.author[sid]]        # this author alone
    m = fit(same, COMBOS["V+I+C"], config.C_FIXED, MAIN)
    rows += [r | {"model": MAIN} for r in score_stories(test, predict(m, test[COMBOS["V+I+C"]].to_numpy()),
                                                        "V+I+C author-only")]
    return rows


def _coef_boot(z, cols, b):
    rng = np.random.default_rng([config.SEED, b])
    stories = sorted(z.story_id.unique())
    pick = rng.choice(stories, size=len(stories), replace=True)
    sample = pd.concat([z[z.story_id == s].assign(story_id=f"{s}#{j}") for j, s in enumerate(pick)])
    return fit(sample, cols, config.C_FIXED, MAIN).coef_


def author_coefficients(z, groups):
    """G2 coefficients on all 74 stories, with a story-bootstrap interval (descriptive only)."""
    za, cols = augment(z, COMBOS["V+I+C"], groups)
    coef = fit(za, cols, config.C_FIXED, MAIN).coef_
    boot = np.array(Parallel(n_jobs=-1)(delayed(_coef_boot)(za, cols, b) for b in range(config.COEF_BOOT)))
    return pd.DataFrame({
        "feature": [c.split("@")[0] for c in cols],
        "part": [c.split("@")[1] if "@" in c else "shared" for c in cols],
        "coef": coef, "boot_lo": np.quantile(boot, 0.025, axis=0), "boot_hi": np.quantile(boot, 0.975, axis=0),
        "same_sign_share": (np.sign(boot) == np.sign(coef)).mean(axis=0)})


def run_e5(z, groups, vectors, loso):
    res = Parallel(n_jobs=-1)(delayed(_e5_story)(z, groups, vectors, s) for s in sorted(z.story_id.unique()))
    e5 = pd.DataFrame([r for rs in res for r in rs]).join(groups, on="story_id")
    ref = loso[loso.method == "V+I+C"].set_index("story_id").rr
    mine = e5[e5.method == "V+I+C"].set_index("story_id").rr
    assert np.allclose(mine, ref.reindex(mine.index)), "E5 reference must equal the LOSO V+I+C run"
    e5.to_csv(OUT / "e5_story_results.csv", index=False)
    summary = summarise(e5, ["method"])
    summary.to_csv(OUT / "e5_summary.csv", index=False)
    comp = feature_comparisons(e5, E5_COMPARISONS)
    comp.to_csv(OUT / "e5_comparisons.csv", index=False)
    by_author = e5.pivot_table(index="method", columns="author", values="rr")
    by_author.to_csv(OUT / "e5_by_author_mrr.csv")
    coefs = author_coefficients(z, groups)
    coefs.to_csv(OUT / "e5_author_coefficients.csv", index=False)
    print("E5  summary (MRR, Top-1):")
    print(summary[["method", "top1", "mrr", "mrr_lo", "mrr_hi"]].round(3).to_string(index=False))
    print("\nE5  comparisons vs V+I+C (Holm over G1-G3):")
    print(comp.round(3).to_string(index=False))
    print("\nE5  MRR by author:")
    print(by_author.round(3).to_string())
    stable = coefs[(coefs.part != "shared") & ((coefs.boot_lo > 0) | (coefs.boot_hi < 0))]
    print("\nE5  author-specific G2 coefficients whose bootstrap interval excludes 0:")
    print(stable.round(3).to_string(index=False) if len(stable) else "  none")


def plot_lc(t, path):
    fig, ax = plt.subplots(figsize=(6, 4))
    for name, g in t.groupby("method"):
        g = g.sort_values("k")
        ax.plot(g.k, g.mrr, marker="o", label=name)
        ax.fill_between(g.k, g.mrr_lo, g.mrr_hi, alpha=.15)
    ax.set_xlabel("training stories per fold")
    ax.set_ylabel("MRR (95% story bootstrap CI)")
    ax.set_title(f"Learning curve ({MAIN}, full pre-reveal text)")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)


def main(part="all"):
    OUT.mkdir(parents=True, exist_ok=True)
    ids = eligible_story_ids()
    groups = story_groups(ids)
    z, _, _, _, vectors = build_features(ids, FULL, context_text_model(ids))

    loso = cross_validate(z, z, models=[MAIN], combos=COMBOS, vectors=vectors)
    loso = loso.join(groups, on="story_id")
    if part == "e5":
        run_e5(z, groups, vectors, loso)
        return
    loso.to_csv(OUT / "loso_story_results.csv", index=False)
    summarise(loso, ["model", "method"]).to_csv(OUT / "loso_summary.csv", index=False)

    e1 = feature_comparisons(loso, [("E1", "V+I+C+S", "V+I+C")])
    e1.to_csv(OUT / "e1_vic_s.csv", index=False)
    by_author = loso.pivot_table(index="method", columns="author", values="rr")
    by_author.to_csv(OUT / "by_author_mrr.csv")
    print("E1  V+I+C+S - V+I+C (exploratory):")
    print(e1.round(3).to_string(index=False))
    print("\nMRR by author (LOSO):")
    print(by_author.round(3).to_string())

    per_story, lc = learning_curve(z, loso)
    per_story.to_csv(OUT / "learning_curve_story.csv", index=False)
    lc.to_csv(OUT / "learning_curve.csv", index=False)
    plot_lc(lc, OUT / "learning_curve.png")
    print("\nE2  learning curve (MRR):")
    print(lc.pivot_table(index="k", columns="method", values="mrr").round(3).to_string())

    cmp = []
    for label, col in (("leave_one_author_out", "author"), ("leave_one_book_out", "book")):
        gcv = group_cv(z, groups[col], vectors)
        gcv.to_csv(OUT / f"{label}_story_results.csv", index=False)
        cmp.append(compare_to_loso(gcv, loso, label))
        if col == "author":
            print("\nE3  MRR by held-out author (LOAO):")
            print(gcv.pivot_table(index="method", columns="group", values="rr").round(3).to_string())
    cmp = pd.concat(cmp, ignore_index=True)
    cmp.to_csv(OUT / "group_cv_vs_loso.csv", index=False)
    print("\nE3  group CV - LOSO, paired by story:")
    print(cmp[["cv", "method", "mrr_group_cv", "mrr_loso", "diff", "diff_lo", "diff_hi"]].round(3).to_string(index=False))

    f = investigator_filter(z, loso)
    f.to_csv(OUT / "investigator_filter_story.csv", index=False)
    fs = summarise_filter(f)
    fs.to_csv(OUT / "investigator_filter.csv", index=False)
    print("\nE4  investigator filter (V+I+C LOSO scores):")
    print(fs[["variant", "top1", "mrr", "mrr_lo", "mrr_hi", "random_top1", "random_mrr", "principal_removed",
              "first_removed", "mean_removed", "vs_none_diff", "vs_none_diff_lo", "vs_none_diff_hi"]]
          .round(3).to_string(index=False))
    print(f"\nwrote {OUT.relative_to(ROOT)}/")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--part", choices=["all", "e5"], default="all",
                    help="all: E1-E4 (and not E5); e5: only the author-aware training of docs/06 E5")
    main(ap.parse_args().part)
