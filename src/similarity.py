"""Feature S (v4, docs/05_feature_revision.md): mean cosine similarity between a character's mention
windows and a "principal culprit" prototype learned on the training stories of each fold.

- Mention window (features.get_contexts): the visible tokens within CONTEXT_WINDOW words of one
  mention, roster-name tokens replaced by PERSON. No labels.
- Vocabulary and IDF (`fit_text_model`): from all mention windows of the full pre-reveal texts of the
  evaluated stories, terms in at least CONTEXT_MIN_DF windows. Label-free (transductive in the text
  only), fixed for all folds.
- Character vector (`character_vectors`): mean of the L2-normalised TF-IDF vectors of its windows, so
  that its dot product with a unit prototype is the MEAN cosine over its mentions. A union of all
  windows would make frequent characters look more "average" and correlate the feature with mention
  count (within-story r = 0.92 in the label-free check of src/feature_diagnostics.py).
- Per fold (`fit_prototype`), from the training rows only (evaluate.training_rows: full text, no
  accomplices, stories with a mentioned principal), characters with a visible mention:
  q = mean over training stories of (mean vector of its principal nodes - mean vector of its other
  nodes), L2-normalised. The held-out story's labels are never read.
- s_sim = character vector . q; 0 for a character without a visible mention.
"""
import numpy as np
import scipy.sparse as sp
from sklearn.feature_extraction.text import TfidfVectorizer

from src import config


def fit_text_model(windows):
    """TF-IDF model (vocabulary + IDF) fitted on a flat list of window strings."""
    return TfidfVectorizer(token_pattern=r"\S+", lowercase=False, min_df=config.CONTEXT_MIN_DF,
                           dtype=np.float32).fit(windows)


def character_vectors(windows_per_char, text_model):
    """Sparse matrix, one row per character: mean of its L2-normalised TF-IDF window vectors."""
    flat = [w for ws in windows_per_char for w in ws]
    n_chars = len(windows_per_char)
    if not flat:
        return sp.csr_matrix((n_chars, len(text_model.vocabulary_)), dtype=np.float32)
    W = text_model.transform(flat)                       # rows are L2-normalised
    owner = np.repeat(np.arange(n_chars), [len(ws) for ws in windows_per_char])
    k = np.bincount(owner, minlength=n_chars).astype(np.float32)
    avg = sp.csr_matrix((1.0 / k[owner], (owner, np.arange(len(flat)))), shape=(n_chars, len(flat)))
    return (avg @ W).tocsr()


def fit_prototype(vectors, train_rows):
    """Unit prototype q from the fold's training rows. `train_rows`: DataFrame whose index gives row
    numbers into `vectors`, with columns story_id, is_culprit, n_mentions."""
    m = train_rows[train_rows.n_mentions > 0]
    V = vectors[m.index.to_numpy()]
    sid, cul = m.story_id.to_numpy(), m.is_culprit.to_numpy() == 1
    diffs = []
    for s in dict.fromkeys(sid):                         # one vote per training story
        p, n = np.flatnonzero((sid == s) & cul), np.flatnonzero((sid == s) & ~cul)
        if len(p) and len(n):
            diffs.append(np.asarray(V[p].mean(axis=0) - V[n].mean(axis=0)).ravel())
    q = np.mean(diffs, axis=0) if diffs else np.zeros(V.shape[1], np.float32)
    norm = np.linalg.norm(q)
    return q / norm if norm > 0 else q


def similarity(vectors, rows, q):
    """Mean cosine between each row's mention windows and the prototype q (row numbers `rows`)."""
    return np.asarray(vectors[np.asarray(rows)] @ q).ravel()
