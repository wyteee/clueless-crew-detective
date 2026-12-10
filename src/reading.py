"""Exploratory reading analyses E6-E9 on the 74 stories (docs/06_exploratory.md). Not pre-declared.

The model is fixed throughout: the main v3 V+I+C conditional logit (and V for comparison), fitted per
LOSO fold on the full pre-reveal text of the other 73 stories ("train unmasked, test masked"). Only the
held-out story's visible text changes; its roster stays fixed (CLAUDE.md rule 6).

Usage:  python -m src.reading                 # writes outputs/exploratory/e6_* ... e9_*
        python -m src.reading --report-only   # summaries from the saved raw tables

E6  Information-matched prefixes: fixed numbers of pre-reveal words (config.WORD_PREFIXES), next to
    the paragraph-share prefixes of Experiment 1; RR is also related to the number of principal
    mentions visible.
E7  Targeted deletion from the full pre-reveal text, each against random sentence deletion of the
    same number of words (config.MASK_SEEDS draws):
      culprit_half - a random half of the sentences mentioning a principal node;
      detective    - every sentence mentioning the detective proxy (the most-mentioned roster node
                     that is neither principal nor accomplice);
      crime        - every sentence containing a crime-term token.
    Removing all principal sentences is not run: the principal would be invisible, a miss by definition.
E8  Earliest correct: on a dense grid of pre-reveal word shares (config.DENSE_SHARES), the first share
    at which the principal is ranked first alone and stays first for config.E8_MIN_RUN grid points (or up
    to the reveal), and the share from which it stays first to the reveal; compared with the reveal.
E9  Suspicion trajectories on the same grid: softmax probabilities of all candidates, normalised
    entropy, the principal's probability relative to uniform, and "model red herrings" (candidates
    other than principal and accomplices ranked first at some share and outside the top 3 at the end).
    "Ranked first" always means first alone among mentioned candidates (ties do not count). A model red
    herring is the model's misdirection; whether the author intended it needs reading.
"""
import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from scipy.special import softmax

from src import config
from src.aliases import read_paragraphs
from src.evaluate import (COMBOS_V3, culprit_rank_metrics, fit, paired_diff, random_baseline_rows,
                          summarise, within_story_z)
from src.experiments import ROOT
from src.exploratory import POLICE_TITLE, story_groups
from src.features import (_CRIME_RE, _TOKEN_RE, _alias_regex, base_character, eligible_story_ids,
                          get_features, load_story_meta)
from src.masking import full_prefix_mask, prefix_mask, story_units

OUT = ROOT / "outputs" / "exploratory"
MAIN = config.MAIN_MODEL
METHODS = {"V+I+C": COMBOS_V3["V+I+C"], "V": COMBOS_V3["V"]}


# ---------------------------------------------------------------------------------------------------
# masks over sentence units

def pre_reveal(sid):
    units = story_units(sid)
    return units, full_prefix_mask(units, load_story_meta(sid)["reveal_para_idx"])


def word_prefix_mask(units, pre, n_words):
    """Pre-reveal units whose last word lies within the first `n_words` pre-reveal words."""
    w = units.n_words.to_numpy()
    end = np.cumsum(np.where(pre, w, 0))
    return pre & (end <= n_words)


def unit_tags(sid):
    """Per unit: mentions a principal node, mentions the detective proxy, contains a crime token."""
    meta = load_story_meta(sid)
    pat, form_to_char = _alias_regex(meta["aliases"])
    texts = dict(read_paragraphs(sid))
    units, pre = pre_reveal(sid)
    chars, crime = [], []
    for u in units.itertuples():
        t = texts[u.para_idx][u.start:u.end]
        chars.append({form_to_char[m.group(0)] for m in pat.finditer(t)} if pat is not None else set())
        crime.append(any(_CRIME_RE.match(x.group(0).lower()) for x in _TOKEN_RE.finditer(t)))
    full = get_features(sid)
    principal = {c for c in full.character if base_character(c) == meta["principal"]}
    others = full[(full.is_culprit == 0) & (full.is_accomplice == 0)]
    detective = others.sort_values("n_mentions", ascending=False).character.iloc[0]
    return pd.DataFrame({"principal": [bool(c & principal) for c in chars],
                         "detective": [detective in c for c in chars], "crime": crime}), detective


def random_matched_mask(units, pre, n_words, seed, salt):
    """Hide random pre-reveal sentences until at least `n_words` words are hidden."""
    idx = np.flatnonzero(pre)
    w = units.n_words.to_numpy()[idx]
    rng = np.random.default_rng([config.SEED, seed, salt])
    hide, removed = np.zeros(len(idx), bool), 0
    for j in rng.permutation(len(idx)):
        if removed >= n_words:
            break
        hide[j], removed = True, removed + w[j]
    mask = pre.copy()
    mask[idx[hide]] = False
    return mask


# ---------------------------------------------------------------------------------------------------
# scoring one held-out story under many masks with its fold models

def fold_models(z):
    return {sid: {m: fit(z[z.story_id != sid], cols, config.C_FIXED, MAIN) for m, cols in METHODS.items()}
            for sid in sorted(z.story_id.unique())}


def score_masks(sid, models, masks):
    """[(info, candidate frame with V+I+C scores)] for every (info, mask) in `masks`."""
    meta = load_story_meta(sid)
    units = story_units(sid)
    n_par = units.attrs["n_paragraphs"]
    out = []
    for info, mask in masks:
        f = within_story_z(get_features(sid, mask))
        vis = units[mask] if mask is not None else units[full_prefix_mask(units, meta["reveal_para_idx"])]
        f = f.assign(**{f"score_{m}": f[cols].to_numpy() @ models[m].coef_ for m, cols in METHODS.items()})
        last_par = int(vis.para_idx.max()) if len(vis) else 0
        info = info | {"visible_words": int(vis.n_words.sum()), "story_position": last_par / n_par,
                       "reveal_pct": meta["reveal_para_idx"] / n_par,
                       "principal_mentions": int(f[f.is_culprit == 1].n_mentions.sum())}
        out.append((info, f))
    return out


def rank_rows(sid, scored):
    rows = []
    for info, f in scored:
        vis = ((f.is_culprit == 1) & (f.n_mentions > 0)).to_numpy()
        for m in METHODS:
            top1, rr, kind = culprit_rank_metrics(f[f"score_{m}"], f.is_culprit == 1, vis)
            rows.append({"story_id": sid, **info, "method": m, "top1": top1, "rr": rr, "failure_type": kind,
                         "culprit_visible": bool(vis.any()), "n_candidates": len(f)})
        r = random_baseline_rows(f)[0]
        rows.append({"story_id": sid, **info, "method": "random", "top1": r["top1"], "rr": r["rr"],
                     "failure_type": r["failure_type"], "culprit_visible": r["culprit_visible"],
                     "n_candidates": len(f)})
    return rows


# ---------------------------------------------------------------------------------------------------
# per-story work

def story_reading(sid, models):
    units, pre = pre_reveal(sid)
    pre_words = int(units.n_words[pre].sum())
    masks = [({"analysis": "E6", "axis": "paragraph_share", "level": s}, prefix_mask(units, s) & pre)
             for s in config.PREFIX_SHARES]
    masks += [({"analysis": "E6", "axis": "words", "level": w}, word_prefix_mask(units, pre, w))
              for w in config.WORD_PREFIXES if w <= pre_words]
    masks += [({"analysis": "E8", "axis": "word_share", "level": q},
               None if q >= 1 else word_prefix_mask(units, pre, q * pre_words)) for q in config.DENSE_SHARES]
    scored = score_masks(sid, models, masks)
    ranks = rank_rows(sid, scored)

    # E9: candidate probabilities on the dense grid
    traj = []
    for info, f in scored:
        if info["analysis"] != "E8":
            continue
        p = softmax(f["score_V+I+C"].to_numpy())
        traj.append(f[["character", "is_culprit", "is_accomplice", "n_mentions"]]
                    .assign(story_id=sid, level=info["level"], prob=p,
                            rank=pd.Series(-f["score_V+I+C"].to_numpy()).rank(method="min").to_numpy()))

    # E7: targeted deletion from the full pre-reveal text
    tags, detective = unit_tags(sid)
    w = units.n_words.to_numpy()
    dmasks = []
    for salt, kind in enumerate(("culprit_half", "detective", "crime")):
        if kind == "culprit_half":
            pidx = np.flatnonzero(pre & tags.principal.to_numpy())
            draws = []
            for seed in config.MASK_SEEDS:
                rng = np.random.default_rng([config.SEED, seed, 99])
                hide = rng.choice(pidx, size=len(pidx) // 2, replace=False)
                m = pre.copy()
                m[hide] = False
                draws.append((seed, m))
        else:
            m = pre & ~tags[kind].to_numpy()
            draws = [(None, m)]
        for seed, m in draws:
            removed = int(w[pre].sum() - w[m].sum())
            dmasks.append(({"analysis": "E7", "deletion": kind, "pattern": "targeted", "seed": seed,
                            "words_removed": removed, "share_removed": removed / pre_words}, m))
            for rs in config.MASK_SEEDS:
                rm = random_matched_mask(units, pre, removed, rs if seed is None else 100 * (seed + 1) + rs,
                                         salt + 10)
                dmasks.append(({"analysis": "E7", "deletion": kind, "pattern": "random_matched", "seed": rs,
                                "target_seed": seed, "words_removed": int(w[pre].sum() - w[rm].sum()),
                                "share_removed": (w[pre].sum() - w[rm].sum()) / pre_words}, rm))
    dranks = rank_rows(sid, score_masks(sid, models, dmasks))
    return ranks, pd.concat(traj, ignore_index=True), dranks, detective


# ---------------------------------------------------------------------------------------------------
# summaries

def eta_squared(x, y, bins=5):
    """Share of the variance of y explained by quantile bins of x (descriptive)."""
    b = pd.qcut(pd.Series(x).rank(method="first"), bins, labels=False)
    df = pd.DataFrame({"b": b.to_numpy(), "y": np.asarray(y, float)})
    return float(df.groupby("b").y.transform("mean").var(ddof=0) / df.y.var(ddof=0))


def summarise_e6(r):
    """MRR by prefix level; a common-sample check for the word axis; MRR by principal mentions visible;
    and how much of the RR variance each reading axis explains (eta squared over quintile bins)."""
    out = {"by_level": summarise(r[r.analysis == "E6"], ["axis", "level", "method"])}
    # every story is long enough for the word prefixes up to 4000: compare the axes on that sample
    w = r[(r.analysis == "E6") & (r.axis == "words")]
    common = set(w[w.level == max(config.WORD_PREFIXES[:3])].story_id)
    same = r[(r.analysis == "E6") & r.story_id.isin(common) &
             ((r.axis == "paragraph_share") | (r.level <= max(config.WORD_PREFIXES[:3])))]
    out["common_sample"] = summarise(same, ["axis", "level", "method"])
    bins = [-1, 0, 2, 5, 10, 20, 40, np.inf]
    labels = ["0", "1-2", "3-5", "6-10", "11-20", "21-40", ">40"]
    pts = r[r.analysis.isin(["E6", "E8"])].assign(
        mention_bin=lambda d: pd.cut(d.principal_mentions, bins, labels=labels))
    g = pts.groupby(["method", "mention_bin"], observed=True)
    out["by_mentions"] = g.agg(n_points=("rr", "size"), n_stories=("story_id", "nunique"),
                               mrr=("rr", "mean"), top1=("top1", "mean")).reset_index()
    rows = []
    for subset, d in (("all points", pts), ("principal visible", pts[pts.principal_mentions > 0])):
        d = d[d.method == "V+I+C"]
        for axis, col in (("story position", "story_position"), ("visible words", "visible_words"),
                          ("principal mentions visible", "principal_mentions")):
            rows.append({"subset": subset, "axis": axis, "n_points": len(d), "eta2": eta_squared(d[col], d.rr)})
    out["eta2"] = pd.DataFrame(rows)
    return out


def summarise_e7(d):
    per = d.groupby(["method", "deletion", "pattern", "story_id"], as_index=False)[
        ["top1", "rr", "share_removed"]].mean().round(12)   # seed means: avoid float noise in sign counts
    rows = []
    for (m, kind), g in per.groupby(["method", "deletion"]):
        t, rnd = g[g.pattern == "targeted"], g[g.pattern == "random_matched"]
        rows.append({"method": m, "deletion": kind, "mrr_targeted": t.rr.mean(), "mrr_random": rnd.rr.mean(),
                     "share_removed": t.share_removed.mean(), **paired_diff(t, rnd, "rr")})
    return per, pd.DataFrame(rows)


def held_start(hit):
    """Index of the first run of True that lasts config.E8_MIN_RUN points or reaches the end, else None."""
    hit, n, k = np.asarray(hit, bool), len(hit), 0
    while k < n:
        if hit[k]:
            e = k
            while e + 1 < n and hit[e + 1]:
                e += 1
            if e - k + 1 >= config.E8_MIN_RUN or e == n - 1:
                return k
            k = e + 1
        else:
            k += 1
    return None


def summarise_e8(r, groups):
    """Earliest correct guess on the dense grid (V+I+C).

    A single grid point ranked first is easily chance: up to 15% of the pre-reveal words the model does
    not beat random (e8_by_level.csv), mostly because the culprit has not appeared yet. A hit therefore
    counts as "held" only if it lasts config.E8_MIN_RUN consecutive grid points or runs to the reveal.
    The first single-point hit is kept as `first_any_share` for transparency.
    """
    d = r[r.analysis == "E8"]
    by_level = d.pivot_table(index="level", columns="method", values=["rr", "top1"], aggfunc="mean")
    by_level.columns = [f"{m}_{v}" for v, m in by_level.columns]
    by_level["culprit_visible"] = d[d.method == "V+I+C"].groupby("level").culprit_visible.mean()
    by_level = by_level.reset_index()
    d = d[d.method == "V+I+C"].sort_values(["story_id", "level"])
    rows = []
    for sid, g in d.groupby("story_id"):
        hit = (g.top1 == 1).to_numpy()
        n = len(hit)
        h = held_start(hit)
        held = g.iloc[h] if h is not None else None
        stable = None
        if hit[-1]:
            k = n - 1
            while k > 0 and hit[k - 1]:
                k -= 1
            stable = g.iloc[k]
        reveal = g.reveal_pct.iloc[0]
        rows.append({"story_id": sid, "author": groups.author[sid], "reveal_pct": reveal,
                     "ever_first": bool(hit.any()), "held_first": held is not None, "first_at_end": bool(hit[-1]),
                     "first_any_share": g[hit].level.iloc[0] if hit.any() else np.nan,
                     "held_share": held.level if held is not None else np.nan,
                     "held_position": held.story_position if held is not None else np.nan,
                     "held_lead": reveal - held.story_position if held is not None else np.nan,
                     "stable_share": stable.level if stable is not None else np.nan,
                     "stable_position": stable.story_position if stable is not None else np.nan,
                     "stable_lead": reveal - stable.story_position if stable is not None else np.nan,
                     "n_switches": int(np.abs(np.diff(hit.astype(int))).sum())})
    per = pd.DataFrame(rows)
    agg = dict(n=("story_id", "size"), ever_first=("ever_first", "sum"), held_first=("held_first", "sum"),
               first_at_end=("first_at_end", "sum"), median_held_position=("held_position", "median"),
               median_held_lead=("held_lead", "median"), median_stable_position=("stable_position", "median"),
               median_stable_lead=("stable_lead", "median"), median_reveal=("reveal_pct", "median"))
    summ = pd.concat([per.groupby("author").agg(**agg).reset_index(),
                      per.assign(author="all").groupby("author").agg(**agg).reset_index()], ignore_index=True)
    return per, summ, by_level


def sole_first(t):
    """Per trajectory row: the candidate is ranked first alone (ties at the top do not count, as in
    culprit_rank_metrics) and is mentioned in the visible text."""
    top = t.groupby(["story_id", "level"]).prob.transform("max")
    n_top = (t.prob == top).groupby([t.story_id, t.level]).transform("sum")
    return (t.prob == top) & (n_top == 1) & (t.n_mentions > 0)


def summarise_e9(traj, groups, detectives):
    t = traj.assign(n=lambda d: d.groupby(["story_id", "level"]).character.transform("size"),
                    first=sole_first)
    ent = t.groupby(["story_id", "level"]).apply(
        lambda g: float(-(g.prob * np.log(g.prob)).sum() / np.log(len(g))), include_groups=False
    ).rename("norm_entropy").reset_index()
    pc = t[t.is_culprit == 1].groupby(["story_id", "level"]).agg(p=("prob", "sum"), n=("n", "first")).reset_index()
    pc["principal_prob_x_n"] = pc.p * pc.n
    per = ent.merge(pc[["story_id", "level", "principal_prob_x_n"]], on=["story_id", "level"])
    per["author"] = per.story_id.map(groups.author)
    curves = per.groupby(["author", "level"]).agg(norm_entropy=("norm_entropy", "mean"),
                                                  principal_prob_x_n=("principal_prob_x_n", "mean")).reset_index()
    # reference for "ever first": the same rate for each mentioned non-principal, non-accomplice candidate
    last = t.level.max()
    o = t[(t.is_culprit == 0) & (t.is_accomplice == 0)]
    def rates(d):
        d = d.sort_values("level").groupby(["story_id", "character"]).agg(
            ever=("first", "any"), held=("first", lambda x: held_start(x.to_numpy()) is not None),
            m=("n_mentions", "max"))
        return d[d.m > 0].groupby("story_id")[["ever", "held"]].mean()
    ro = rates(o)
    # the principal counts as one candidate: first if any of its nodes is first
    rp = rates(t[t.is_culprit == 1].groupby(["story_id", "level"], as_index=False).agg(
        first=("first", "any"), n_mentions=("n_mentions", "sum")).assign(character="principal"))
    ref = pd.DataFrame([{"who": "principal", "n_stories": len(rp), "share_ever_first": rp.ever.mean(),
                         "share_held_first": rp.held.mean()},
                        {"who": "other mentioned candidate (mean of per-story shares)", "n_stories": len(ro),
                         "share_ever_first": ro.ever.mean(), "share_held_first": ro.held.mean()}])
    # model red herrings: ranked first alone before the end, outside the top 3 at the end
    end = o[o.level == last].set_index(["story_id", "character"])
    mid = o[o.level < last]
    peak = mid.sort_values("prob").groupby(["story_id", "character"]).tail(1).set_index(["story_id", "character"])
    times = mid[mid["first"]].groupby(["story_id", "character"]).size()
    herr = pd.DataFrame({"peak_prob": peak.prob, "peak_share": peak.level,
                         "times_first": times.reindex(peak.index).fillna(0).astype(int),
                         "final_prob": end.prob.reindex(peak.index), "final_rank": end["rank"].reindex(peak.index)})
    herr = herr[(herr.times_first > 0) & (herr.final_rank > 3)].reset_index()
    herr["author"] = herr.story_id.map(groups.author)
    det = detectives.set_index("story_id").detective_proxy
    herr["investigator_like"] = [bool(POLICE_TITLE.search(c)) or det.get(sid) == c
                                 for sid, c in zip(herr.story_id, herr.character)]
    return per, curves, ref, herr.sort_values(["story_id", "peak_prob"], ascending=[True, False])


def run():
    """Score every mask and write the raw per-story and trajectory tables."""
    OUT.mkdir(parents=True, exist_ok=True)
    ids = eligible_story_ids()
    groups = story_groups(ids)
    z = within_story_z(pd.concat([get_features(s) for s in ids], ignore_index=True))
    models = fold_models(z)
    res = Parallel(n_jobs=-1)(delayed(story_reading)(s, models[s]) for s in ids)
    ranks = pd.DataFrame([r for x in res for r in x[0]]).assign(author=lambda d: d.story_id.map(groups.author))
    ranks.to_csv(OUT / "e6_e8_story_results.csv", index=False)
    pd.concat([x[1] for x in res], ignore_index=True).to_csv(OUT / "e9_trajectories.csv", index=False)
    pd.DataFrame([r for x in res for r in x[2]]).to_csv(OUT / "e7_story_results.csv", index=False)
    pd.DataFrame({"story_id": ids, "detective_proxy": [x[3] for x in res]}).to_csv(
        OUT / "e7_detective_proxy.csv", index=False)


def report():
    """Summaries from the raw tables written by run()."""
    ranks = pd.read_csv(OUT / "e6_e8_story_results.csv")
    traj = pd.read_csv(OUT / "e9_trajectories.csv")
    dranks = pd.read_csv(OUT / "e7_story_results.csv")
    detectives = pd.read_csv(OUT / "e7_detective_proxy.csv")
    groups = story_groups(sorted(ranks.story_id.unique()))
    pd.set_option("display.width", 200)

    # sanity: the full pre-reveal point of the dense grid reproduces LOSO V+I+C (MRR 0.435 in docs/05)
    end = ranks[(ranks.analysis == "E8") & (ranks.level == 1.0) & (ranks.method == "V+I+C")]
    print(f"check: dense grid at 100% -> V+I+C MRR {end.rr.mean():.3f}, Top-1 {int(end.top1.sum())}/{len(end)}")

    e6 = summarise_e6(ranks)
    for k, v in e6.items():
        v.to_csv(OUT / f"e6_{k}.csv", index=False)
    print("\nE6  MRR by prefix level (n stories per level in e6_by_level.csv):")
    print(e6["by_level"].pivot_table(index=["axis", "level"], columns="method", values="mrr").round(3).to_string())
    print(f"\nE6  same {e6['common_sample'].n_stories.max()} stories on both axes:")
    print(e6["common_sample"].pivot_table(index=["axis", "level"], columns="method", values="mrr").round(3).to_string())
    print("\nE6  MRR by principal mentions visible (E6 + E8 points):")
    print(e6["by_mentions"].pivot_table(index="mention_bin", columns="method", values=["mrr", "n_stories"],
                                        observed=True).round(3).to_string())
    print(e6["eta2"].round(3).to_string(index=False))

    per7, e7 = summarise_e7(dranks)
    per7.to_csv(OUT / "e7_per_story.csv", index=False)
    e7.to_csv(OUT / "e7_summary.csv", index=False)
    print("\nE7  targeted vs matched random deletion (RR):")
    print(e7[["method", "deletion", "share_removed", "mrr_targeted", "mrr_random", "diff", "diff_lo", "diff_hi",
              "a_better", "b_better", "ties"]].round(3).to_string(index=False))

    per8, e8, lev8 = summarise_e8(ranks, groups)
    per8.to_csv(OUT / "e8_per_story.csv", index=False)
    e8.to_csv(OUT / "e8_summary.csv", index=False)
    lev8.to_csv(OUT / "e8_by_level.csv", index=False)
    print("\nE8  MRR and Top-1 by grid point, with random:")
    print(lev8.round(3).to_string(index=False))
    print(f"\nE8  earliest correct (V+I+C; held = >= {config.E8_MIN_RUN} consecutive points or up to the reveal):")
    print(e8.round(3).to_string(index=False))
    print("switches between hit and miss per story:", per8.n_switches.describe().round(2).to_dict())

    per9, curves, ref, herrings = summarise_e9(traj, groups, detectives)
    per9.to_csv(OUT / "e9_per_story.csv", index=False)
    curves.to_csv(OUT / "e9_curves.csv", index=False)
    ref.to_csv(OUT / "e9_ever_first_reference.csv", index=False)
    herrings.to_csv(OUT / "e9_model_red_herrings.csv", index=False)
    print("\nE9  ranked first alone at some grid point:")
    print(ref.round(3).to_string(index=False))
    print("\nE9  mean normalised entropy and principal probability x n, by author:")
    print(curves.pivot_table(index="level", columns="author", values=["norm_entropy", "principal_prob_x_n"])
          .round(2).iloc[::4].to_string())
    pers = herrings[herrings.times_first >= 3]
    print(f"\nE9  model red herrings: {len(herrings)} candidates in {herrings.story_id.nunique()} stories "
          f"({int(herrings.investigator_like.sum())} investigator-like); first at >= 3 grid points: {len(pers)} "
          f"in {pers.story_id.nunique()} stories")
    print(herrings.groupby("author").agg(n=("character", "size"), stories=("story_id", "nunique"),
                                         investigator_like=("investigator_like", "sum")).to_string())


if __name__ == "__main__":
    import sys
    if "--report-only" not in sys.argv:
        run()
    report()
