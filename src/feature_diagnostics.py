"""Label-free checks of the v4 feature set (docs/05_feature_revision.md). No evaluation story is scored.

Usage:  CCD_FEATURE_SET=v4 python -m src.feature_diagnostics        # writes outputs/v4_diagnostics/

1. Within-story correlations (full pre-reveal text, 74 eligible stories) of the v3 features and of the
   v4 sets A + T. Uses features only, no labels. Pairs with |r| > MAX_ABS_R are listed.
2. Rejected candidates, kept here so the reasons in docs/05 are reproducible:
   - t_max_gap: longest stretch without the character (start and end included) / visible words;
   - s_union: S computed on one context document per character (all windows joined) instead of the
     mean over mention windows.
3. Feature S: prototype fitted on the pilot stories P1-P5 only (development stories), applied to the
   74 stories; within-story correlation of s_sim with A + T. No evaluation label is read.
4. Leakage check on the pilots: permuting the held-out story's labels leaves its s_sim unchanged.
"""
import numpy as np
import pandas as pd
from sklearn.preprocessing import normalize

from src import config, evaluate as E, experiments as X, features as F
from src.similarity import fit_prototype, fit_text_model, similarity

PILOT = ["P1", "P2", "P3", "P4", "P5"]
MAX_ABS_R = 0.8          # decision rule fixed before any v4 evaluation
OUT = X.ROOT / "outputs" / "v4_diagnostics"


def corr_within_story(df, cols):
    return E.within_story_z(df, cols)[cols].corr()


def flag(c):
    up = c.where(np.triu(np.ones(c.shape, bool), 1)).stack()
    return up[up.abs() > MAX_ABS_R]


def t_max_gap(story_id):
    """Rejected temporal candidate, computed per roster character on the full pre-reveal text."""
    meta = F.load_story_meta(story_id)
    mentions, tokens = F.find_mentions(F.visible_paragraphs(story_id), meta["aliases"])
    n = max(len(tokens), 1)
    pos = dict(tuple(mentions.groupby("character").word_pos))
    out = []
    for c in meta["aliases"]:
        p = np.sort(np.asarray(pos.get(c, [])))
        out.append(1.0 if len(p) == 0 else float(np.diff(np.concatenate([[0], p, [n]])).max() / n))
    return out


def main():
    assert config.FEATURE_SET == "v4", "run with CCD_FEATURE_SET=v4"
    OUT.mkdir(parents=True, exist_ok=True)
    ids = F.eligible_story_ids()
    full = [("full", {"exp": "full", "share": 1.0})]
    tm = X.context_text_model(ids)
    z, raw, _, _, V = X.build_features(PILOT + ids, full, tm)
    raw = raw.set_index(z.index)
    ev = raw[raw.story_id.isin(ids)].copy()
    v3 = E.COMBOS_V3["V+I+C"]
    at = F.V4_SETS["A"] + F.V4_SETS["T"]

    # 1) correlations of the feature sets
    c3, c4 = corr_within_story(ev, v3), corr_within_story(ev, at)
    c3.round(3).to_csv(OUT / "corr_v3.csv")
    c4.round(3).to_csv(OUT / "corr_v4_A_T.csv")
    print(f"v3: {len(flag(c3))} pairs with |r| > {MAX_ABS_R}; v4 A+T: {len(flag(c4))} pairs")
    print(flag(c4).round(2).to_string() if len(flag(c4)) else "  (none in A+T)")

    # 2) rejected candidates
    ev["t_max_gap"] = np.concatenate([t_max_gap(s) for s in ids])
    q_pilot = fit_prototype(V, E.training_rows(z[z.story_id.isin(PILOT)]))
    ev["s_sim"] = similarity(V, ev.index, q_pilot)
    # s_union: one document per character, prototype from the pilots in the same way
    docs = [" ".join(ws) for s in PILOT + ids for ws in F.get_contexts(s)]
    U = normalize(fit_text_model([d for d in docs if d]).transform(docs))
    ev["s_union"] = similarity(U, ev.index, fit_prototype(U, E.training_rows(z[z.story_id.isin(PILOT)])))
    zz = E.within_story_z(ev, at + ["t_max_gap", "s_sim", "s_union"])
    rej = pd.DataFrame({k: zz[at].corrwith(zz[k]) for k in ("t_max_gap", "s_union", "s_sim")})
    rej.round(3).to_csv(OUT / "corr_candidates.csv")
    print("\nwithin-story correlation with the A + T features (74 stories, S prototype from pilots only):")
    print(rej.round(2).to_string())

    # 3) leakage check on the pilots
    pz = z[z.story_id.isin(PILOT)]
    train = pz[pz.condition == "full"]
    for held in PILOT:
        tr, te = train[train.story_id != held], pz[pz.story_id == held]
        perm = np.random.default_rng(config.SEED).permutation(te.is_culprit.to_numpy())
        a = E.add_similarity(tr, te, V)[1][F.SIM_COL]
        b = E.add_similarity(tr, te.assign(is_culprit=perm), V)[1][F.SIM_COL]
        assert np.allclose(a, b), held
    print("\nleakage check passed on P1-P5")
    print(f"wrote {OUT.relative_to(X.ROOT)}/")


if __name__ == "__main__":
    main()
