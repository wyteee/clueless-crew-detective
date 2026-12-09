"""Run from the 69681a1 snapshot with PYTHONPATH set to that snapshot."""
from pathlib import Path

import numpy as np
import pandas as pd

from src import config
from src.aliases import read_paragraphs
from src.evaluate import COMBOS, fit, predict, within_story_z
from src.features import GROUPS, eligible_story_ids, get_features
from src.masking import deletion_mask, hidden_word_share, prefix_mask, story_units

OUT = Path(__file__).resolve().parent
CASES = {"C19", "Q03", "S08", "C20", "H01", "T09", "W02"}


def ranking(features, scores):
    ranked = features.assign(score=scores).sort_values("score", ascending=False)
    positive = ranked[(ranked.is_culprit == 1) & (ranked.n_mentions > 0)]
    best = positive.iloc[0]
    negatives = ranked[ranked.is_culprit == 0].score
    rank = 1 + int((negatives > best.score).sum())
    tied = 1 + int((negatives == best.score).sum())
    top3 = np.clip((4 - rank) / tied, 0, 1)
    return ranked, best, rank, tied, top3


def main():
    audit = pd.read_csv(OUT / "corpus_audit.csv").set_index("story_id")
    ids = eligible_story_ids()
    assert len(ids) == 74 and set(ids) == set(audit.index)
    roles = pd.read_csv(OUT / "investigators.csv").set_index(["story_id", "character"])
    raw = pd.concat([get_features(sid) for sid in ids])
    training = within_story_z(raw)
    columns = COMBOS["V+I+C"]
    groups = {col: name for name, cols in GROUPS.items() for col in cols}
    reference = pd.read_csv(OUT / "story_results.csv")
    overview, details, scores, ablations, removed_units, diagnostics = [], [], [], [], [], []
    deletions = {}
    for sid in ids:
        train = training[training.story_id != sid]
        original = raw[raw.story_id == sid]
        full = within_story_z(original)
        model = fit(train, columns, 1.0, "clogit")
        ranked, principal, rank, ties, top3 = ranking(full, predict(model, full[columns]))
        top = ranked[ranked.score == ranked.score.iloc[0]]
        visibility = COMBOS["V"]
        v_model = fit(train, visibility, 1.0, "clogit")
        _, _, v_rank, v_ties, v_top3 = ranking(full, predict(v_model, full[visibility]))
        _, _, mention_rank, mention_ties, mention_top3 = ranking(full, full.n_mentions)
        investigators = [name for name in top.character if (sid, name) in roles.index]
        overview.append(dict(story_id=sid, batch=audit.at[sid, "batch"], author=audit.at[sid, "author"],
                             principal_node=principal.character, first_candidates=" | ".join(top.character),
                             principal_rank=rank, tie_slots=ties, top3_expected=top3,
                             visibility_rank=v_rank, visibility_tie_slots=v_ties, visibility_top3_expected=v_top3,
                             mention_rank=mention_rank, mention_tie_slots=mention_ties,
                             mention_top3_expected=mention_top3, first_has_accomplice=bool(top.is_accomplice.any()),
                             first_has_confirmed_investigator=bool(investigators)))
        if sid not in CASES:
            continue
        if sid == "C19":
            coverage = full.v_para_coverage * model.coef_[columns.index("v_para_coverage")]
            probes = {"full_without_coverage_term": (full, predict(model, full[columns]) - coverage)}
            units = story_units(sid)
            for last_paragraph in (3155, 3156):
                frame = within_story_z(get_features(sid, units.para_idx.le(last_paragraph).to_numpy()))
                probes[f"through_{last_paragraph}"] = (frame, predict(model, frame[columns]))
            for probe, (frame, values) in probes.items():
                order, _, place, _, _ = ranking(frame, values)
                helper_score = order.loc[order.character.eq("Mosgorovsky"), "score"].iat[0]
                diagnostics.append(dict(story_id=sid, probe=probe, principal_rank=place,
                                        helper_rank=1 + order.score.gt(helper_score).sum(),
                                        first_candidate=order.character.iat[0]))
        conditions = {"full": original}
        if sid == "C20":
            conditions.update({f"prefix_{int(share * 100)}": get_features(sid, prefix_mask(story_units(sid), share))
                               for share in (0.2, 0.4, 0.6, 0.8)})
        if sid == "W02":
            units = story_units(sid)
            base = prefix_mask(units, 0.8)
            conditions["prefix_80"] = get_features(sid, base)
            paragraphs = dict(read_paragraphs(sid))
            for pattern in config.DELETE_PATTERNS:
                for seed in config.MASK_SEEDS:
                    condition = f"delete_{pattern}_20_s{seed}"
                    mask = deletion_mask(units, 0.2, pattern, seed)
                    conditions[condition] = get_features(sid, mask)
                    deletions[condition] = dict(condition=condition, pattern=pattern, seed=seed,
                                                hidden_share=hidden_word_share(units, mask))
                    for unit in units[base & ~mask].itertuples():
                        removed_units.append(dict(condition=condition, paragraph=unit.para_idx,
                                                  start=unit.start, end=unit.end,
                                                  text=paragraphs[unit.para_idx][unit.start:unit.end]))
        for condition, condition_raw in conditions.items():
            frame = within_story_z(condition_raw)
            ranked, principal, rank, tied, _ = ranking(frame, predict(model, frame[columns]))
            winner = ranked.iloc[0]
            if condition.startswith("delete_"):
                deletions[condition].update(
                    principal_rank=rank, first_candidate=winner.character,
                    rr=np.mean(1 / np.arange(rank, rank + tied)))
            scores.append(ranked.assign(condition=condition, rank=ranked.score.rank(method="min", ascending=False)))
            raw_by_name = condition_raw.set_index("character")
            comparators = [winner]
            if sid == "C20":
                ranked_by_name = ranked.set_index("character", drop=False)
                comparators += [ranked_by_name.loc["Conrad"]] if winner.character != "Conrad" else []
            if winner.character == principal.character:
                comparators = [ranked[ranked.is_culprit == 0].iloc[0]]
            if sid == "W02" and all(other.character != "Ezza Montano" for other in comparators):
                comparators.append(ranked.set_index("character", drop=False).loc["Ezza Montano"])
            for other in comparators:
                gap = 0.0
                for col, coef in zip(columns, model.coef_.ravel()):
                    contribution = coef * (other[col] - principal[col])
                    gap += contribution
                    details.append(dict(story_id=sid, condition=condition, group=groups[col], feature=col,
                                        comparator=other.character, principal=principal.character,
                                        comparator_raw=raw_by_name.at[other.character, col],
                                        principal_raw=raw_by_name.at[principal.character, col],
                                        comparator_z=other[col], principal_z=principal[col],
                                        coefficient=coef, contribution=contribution))
                assert np.isclose(gap, other.score - principal.score)
            if condition == "full":
                for combo in COMBOS:
                    cols = COMBOS[combo]
                    fitted = fit(train, cols, 1.0, "clogit")
                    order, _, place, tied, _ = ranking(frame, predict(fitted, frame[cols]))
                    ablations.append(dict(story_id=sid, combo=combo, top_candidate=order.iloc[0].character,
                                          principal_rank=place, tie_slots=tied))
    summary = pd.DataFrame(overview)
    main_results = reference.query("model == 'clogit' and method == 'V+I+C'")
    joined = summary.merge(main_results.query("condition == 'full'"), on="story_id", validate="one_to_one")
    expected_rr = [np.mean(1 / np.arange(rank, rank + ties)) for rank, ties in
                   zip(joined.principal_rank, joined.tie_slots)]
    assert len(joined) == 74 and np.allclose(expected_rr, joined.rr)
    summary.to_csv(OUT / "story_error_audit.csv", index=False)
    pd.concat(scores).to_csv(OUT / "candidate_scores.csv", index=False)
    pd.DataFrame(details).to_csv(OUT / "score_contributions.csv", index=False)
    pd.DataFrame(ablations).to_csv(OUT / "feature_ablation.csv", index=False)
    deletion_table = pd.DataFrame(deletions.values())
    checked = deletion_table.merge(main_results.query("story_id == 'W02'"), on="condition", validate="one_to_one")
    assert len(checked) == 20 and np.allclose(checked.rr_x, checked.rr_y)
    deletion_table.to_csv(OUT / "deletion_cases.csv", index=False)
    pd.DataFrame(removed_units).to_csv(OUT / "deletion_removed_units.csv", index=False)
    pd.DataFrame(diagnostics).to_csv(OUT / "fixed_model_diagnostics.csv", index=False)


if __name__ == "__main__":
    main()
