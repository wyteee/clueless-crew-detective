"""Candidate features: one row per roster character per story (frozen interface `get_features`).

Roster = the characters of the hand-built alias table in the manifest (pre-reveal forms). With
config.ALIAS_MODE = "prefix_only" (default, v2) a pseudonym whose link to the real name is stated only
at/after the reveal is a separate node "<name> [as <pseudonym>]" (aliases.prefix_only_aliases); every
node of the principal culprit counts as the culprit, every node of an accomplice as an accomplice.
"full" merges all links (v1 behaviour, kept as a sensitivity run). The roster is fixed for a story;
masks change only the visible text (CLAUDE.md rule 6), so a character can have zero mentions in a
masked text and still be a candidate.

Mentions: exact, case-sensitive alias forms, longest form first and non-overlapping, so
"Miss Turner" claims its "Turner" before the bare "Turner" (John Turner) is matched.

Feature groups (raw values; the model standardises them within each story):
  visibility  v_log_mentions   log(1 + mentions)
              v_mention_share  mentions / all roster mentions in the visible text
              v_first_pos      relative word position of the first mention (1.0 = never mentioned)
              v_para_coverage  share of visible paragraphs mentioning the character
  interaction i_degree         degree centrality in the paragraph co-occurrence network of the roster
              i_strength_share weighted degree / total weighted degree
              i_pagerank       weighted PageRank
  crime       c_log_hits       log(1 + crime-term tokens within CRIME_WINDOW words of any mention)
              c_hit_share      those tokens / all crime tokens near any roster mention
              c_hit_rate       crime tokens near the character per mention

v4 additions (docs/05_feature_revision.md; the v3 columns above are unchanged):
  A (revised set = v_log_mentions, v_first_pos, c_hit_rate and)
              v_top            1 if the character has the most mentions in the visible text (ties: all)
              v_z2             square of the within-story z-score of v_log_mentions (mid vs. extreme)
              i_ppmi_max       max over other roster members d of PPMI(c, d) on visible paragraphs
              i_ppmi_top       max PPMI(c, t) over the most-mentioned characters t != c
              PPMI(c, d) = max(0, log(n_cd * N / (n_c * n_d))) if n_cd >= PPMI_MIN_COOC else 0, with
              N visible paragraphs, n_c paragraphs mentioning c, n_cd paragraphs mentioning both.
  T (temporal, word positions in the visible text of W words)
              t_late_share     share of the character's mentions in the second half of the visible text
              t_since_last     (W - last mention) / W
              No mention: 0 and 1. (A longest-gap feature was dropped before any evaluation: within
              story it correlated -0.81 with v_log_mentions on the 74 stories, a label-free check.)
  S (context similarity) is fitted per fold in src/similarity.py; `get_contexts` supplies the
              mention windows.
"""
import json
import re
from functools import lru_cache
from itertools import combinations
from pathlib import Path

import networkx as nx
import numpy as np
import pandas as pd

from src import config
from src.aliases import load_alias_links, prefix_only_aliases, read_paragraphs
from src.masking import full_prefix_mask, story_units

ROOT = Path(__file__).resolve().parents[1]

GROUPS = {
    "visibility": ["v_log_mentions", "v_mention_share", "v_first_pos", "v_para_coverage"],
    "interaction": ["i_degree", "i_strength_share", "i_pagerank"],
    "crime": ["c_log_hits", "c_hit_share", "c_hit_rate"],
}

# v4 sets (docs/05_feature_revision.md). S is not a column of get_features: it is added per fold.
V4_SETS = {
    "A": ["v_log_mentions", "v_first_pos", "v_top", "v_z2", "i_ppmi_max", "i_ppmi_top", "c_hit_rate"],
    "T": ["t_late_share", "t_since_last"],
}
SIM_COL = "s_sim"
# every raw feature column returned by get_features (the model z-scores all of them within story)
FEATURE_COLS = list(dict.fromkeys([c for cols in GROUPS.values() for c in cols] +
                                  [c for cols in V4_SETS.values() for c in cols]))
PERSON = "PERSON"   # placeholder for roster-name tokens in contexts (other tokens are lower case)

# Word-initial stems; a token counts if it starts with one of them (lower case). Stems are chosen
# not to hit common non-crime words or names (e.g. "rob" would match Robert,
# "forg" forget, "stab" stable, "accus" accustomed; "struck" is mostly "it struck me").
CRIME_STEMS = [
    # violence and death
    "murder", "kill", "slay", "slain", "dead", "death", "died", "dying", "corpse", "body", "blood",
    "wound", "stabbed", "stabbing", "strangl", "shot", "shoot", "violen", "attack", "assault",
    # weapons and means
    "weapon", "pistol", "revolver", "gun", "knife", "dagger", "poison", "arsenic", "rope",
    # (v2: removed the story-specific "harpoon" (M07) and "strychnine" (C12); list frozen)
    # property crime and deceit
    "crime", "criminal", "guilt", "thief", "theft", "steal", "stole", "stolen", "robbe", "robbed", "burglar",
    "fraud", "forger", "forged", "blackmail", "disguis", "lied", "liar", "false", "conceal", "hidden", "hiding",
    # investigation
    "police", "arrest", "suspect", "suspicio", "alibi", "motive", "clue", "evidence", "victim",
    "inquest", "accuse", "accusa", "confess", "escape", "fled", "flight", "footprint", "trace",
]
_CRIME_RE = re.compile(r"^(?:" + "|".join(sorted(CRIME_STEMS, key=len, reverse=True)) + r")")
_TOKEN_RE = re.compile(r"[\w’'\-]+")


@lru_cache(maxsize=None)
def load_story_meta(story_id):
    """reveal_para_idx, principal culprit, accomplices and alias table from the manifest."""
    for f in ("annotations.csv", "pilot.csv"):
        m = pd.read_csv(ROOT / "manifest" / f, dtype=str, keep_default_na=False)
        if (m.story_id == story_id).any():
            r = m.set_index("story_id").loc[story_id]
            culprits = r.culprit.split("; ")
            aliases = json.loads(r.aliases)
            if config.ALIAS_MODE == "prefix_only":
                links = load_alias_links()
                aliases = prefix_only_aliases(aliases, links[links.story_id == story_id], int(r.reveal_para_idx))
                # a real name known before the reveal only through its pseudonym keeps no forms: drop it
                aliases = {c: fs for c, fs in aliases.items() if fs}
            elif config.ALIAS_MODE != "full":
                raise ValueError(config.ALIAS_MODE)
            return {"reveal_para_idx": int(r.reveal_para_idx), "principal": culprits[0],
                    "accomplices": culprits[1:], "aliases": aliases}
    raise KeyError(story_id)


def base_character(node):
    """Real character of a roster node ("Killer Evans [as Mr. John Garrideb]" -> "Killer Evans")."""
    return node.split(" [as ")[0]


def eligible_story_ids():
    """The 30 eligible main stories (pilot excluded)."""
    return pd.read_csv(ROOT / "manifest" / "annotations.csv").story_id.tolist()


def visible_paragraphs(story_id, text_mask=None):
    """[(para_idx, text)] built from the visible sentence units; never at/after the reveal."""
    meta = load_story_meta(story_id)
    units = story_units(story_id)
    mask = full_prefix_mask(units, meta["reveal_para_idx"]) if text_mask is None else np.asarray(text_mask)
    mask = mask & (units.para_idx < meta["reveal_para_idx"]).to_numpy()
    texts = dict(read_paragraphs(story_id))
    out = []
    for idx, g in units[mask].groupby("para_idx", sort=True):
        t = texts[idx]
        out.append((idx, " ".join(t[a:b] for a, b in zip(g.start, g.end))))
    return out


def _alias_regex(aliases):
    form_to_char = {}
    for char, forms in aliases.items():
        for f in forms:
            form_to_char.setdefault(f, char)
    forms = sorted(form_to_char, key=len, reverse=True)
    if not forms:
        return None, form_to_char
    pat = re.compile(r"(?<![\w\-])(?:" + "|".join(map(re.escape, forms)) + r")(?![\w\-])")
    return pat, form_to_char


def _scan(paragraphs, aliases):
    """Mentions, visible tokens (lower case) and a boolean mask of the tokens inside a roster name."""
    pat, form_to_char = _alias_regex(aliases)
    rows, tokens, name_tok, offset = [], [], [], 0
    for idx, text in paragraphs:
        toks = list(_TOKEN_RE.finditer(text))
        starts = np.array([t.start() for t in toks])
        in_name = np.zeros(len(toks), bool)
        if pat is not None:
            for m in pat.finditer(text):
                w = int(np.searchsorted(starts, m.start(), side="right") - 1) if len(starts) else 0
                rows.append({"para_idx": idx, "character": form_to_char[m.group(0)],
                             "word_pos": offset + max(w, 0)})
                if len(starts):
                    in_name[(starts >= m.start()) & (starts < m.end())] = True
        tokens.extend(t.group(0).lower() for t in toks)
        name_tok.extend(in_name)
        offset += len(toks)
    mentions = pd.DataFrame(rows, columns=["para_idx", "character", "word_pos"])
    return mentions, tokens, np.array(name_tok, bool)


def find_mentions(paragraphs, aliases):
    """DataFrame: para_idx, character, word_pos (global word index in the visible text).

    Also returns the list of all visible tokens (lower case) for the crime-term windows.
    """
    mentions, tokens, _ = _scan(paragraphs, aliases)
    return mentions, tokens


def _windows(positions, n_tokens, width):
    """Boolean mask of the tokens within `width` words of any of `positions` (union)."""
    cover = np.zeros(n_tokens, bool)
    for p in positions:
        cover[max(0, p - width):p + width + 1] = True
    return cover


def _ppmi(roster, coverage, g, n_paras):
    """{(c, d): PPMI} for roster pairs sharing at least PPMI_MIN_COOC visible paragraphs."""
    out = {}
    for a, b, w in g.edges(data="weight"):
        if w >= config.PPMI_MIN_COOC:
            v = max(0.0, float(np.log(w * n_paras / (coverage[a] * coverage[b]))))
            out[(a, b)] = out[(b, a)] = v
    return out


def _temporal(pos, n_words):
    """(t_late_share, t_since_last) for word positions in a text of n_words."""
    if len(pos) == 0:
        return 0.0, 1.0
    pos = np.asarray(pos)
    return float((pos >= n_words / 2).mean()), float((n_words - pos.max()) / n_words)


def get_features(story_id, text_mask=None):
    """Feature rows for every roster character of `story_id` under `text_mask`
    (boolean array over `masking.story_units(story_id)`; None = full pre-reveal text)."""
    meta = load_story_meta(story_id)
    roster = list(meta["aliases"])
    paras = visible_paragraphs(story_id, text_mask)
    mentions, tokens = find_mentions(paras, meta["aliases"])
    n_words, n_paras = max(len(tokens), 1), max(len(paras), 1)

    counts = mentions.character.value_counts()
    first = mentions.groupby("character").word_pos.min()
    coverage = mentions.groupby("character").para_idx.nunique()

    # paragraph co-occurrence network over the roster
    g = nx.Graph()
    g.add_nodes_from(roster)
    for _, chars in mentions.groupby("para_idx").character:
        for a, b in combinations(sorted(set(chars)), 2):
            w = g[a][b]["weight"] + 1 if g.has_edge(a, b) else 1
            g.add_edge(a, b, weight=w)
    degree = nx.degree_centrality(g) if len(roster) > 1 else {c: 0.0 for c in roster}
    strength = dict(g.degree(weight="weight"))
    total_strength = sum(strength.values())
    pagerank = nx.pagerank(g, weight="weight") if g.number_of_edges() else {c: 1 / len(roster) for c in roster}

    # crime tokens within the window of each character's mentions (union, so no double counting)
    is_crime = np.array([bool(_CRIME_RE.match(t)) for t in tokens], bool)
    near = {char: _windows(pos, len(tokens), config.CRIME_WINDOW)
            for char, pos in mentions.groupby("character").word_pos}
    any_near = np.logical_or.reduce(list(near.values())) if near else np.zeros(len(tokens), bool)
    total_hits = int((is_crime & any_near).sum())

    # v4: prominence shape, PPMI interaction, temporal profile
    n_by = np.array([int(counts.get(c, 0)) for c in roster])
    log_n = np.log1p(n_by)
    z = (log_n - log_n.mean()) / log_n.std() if log_n.std() > 0 else np.zeros(len(roster))
    z2 = dict(zip(roster, z ** 2))
    top = [c for c, n in zip(roster, n_by) if n > 0 and n == n_by.max()]
    ppmi = _ppmi(roster, coverage, g, n_paras)
    positions = dict(tuple(mentions.groupby("character").word_pos))

    rows = []
    for c in roster:
        n = int(counts.get(c, 0))
        hits = int((is_crime & near[c]).sum()) if c in near else 0
        late, since_last = _temporal(positions.get(c, []), n_words)
        rows.append({
            "story_id": story_id, "character": c,
            "is_culprit": int(base_character(c) == meta["principal"]),
            "is_accomplice": int(base_character(c) in meta["accomplices"]),
            "n_mentions": n,
            "v_log_mentions": np.log1p(n),
            "v_mention_share": n / len(mentions) if len(mentions) else 0.0,
            "v_first_pos": first[c] / n_words if n else 1.0,
            "v_para_coverage": coverage.get(c, 0) / n_paras,
            "i_degree": degree[c],
            "i_strength_share": strength[c] / total_strength if total_strength else 0.0,
            "i_pagerank": pagerank[c],
            "c_log_hits": np.log1p(hits),
            "c_hit_share": hits / total_hits if total_hits else 0.0,
            "c_hit_rate": hits / n if n else 0.0,
            "v_top": int(c in top),
            "v_z2": float(z2[c]),
            "i_ppmi_max": max((ppmi.get((c, d), 0.0) for d in roster if d != c), default=0.0),
            "i_ppmi_top": max((ppmi.get((c, t), 0.0) for t in top if t != c), default=0.0),
            "t_late_share": late,
            "t_since_last": since_last,
        })
    return pd.DataFrame(rows)


def get_contexts(story_id, text_mask=None):
    """Mention windows of every roster character (same order as get_features): for each visible
    mention, the visible tokens within CONTEXT_WINDOW words of it, lower case, with every token inside a
    roster name replaced by PERSON, joined by spaces. One list of window strings per character (empty
    for a character without a visible mention). Uses no labels."""
    meta = load_story_meta(story_id)
    mentions, tokens, name_tok = _scan(visible_paragraphs(story_id, text_mask), meta["aliases"])
    toks = np.array(tokens, dtype=object)
    toks[name_tok] = PERSON
    positions = dict(tuple(mentions.groupby("character").word_pos))
    w = config.CONTEXT_WINDOW
    return [[" ".join(toks[max(0, p - w):p + w + 1]) for p in positions.get(c, [])] for c in meta["aliases"]]
