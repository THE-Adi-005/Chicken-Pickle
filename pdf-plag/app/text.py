# app/text.py
import os, re
import numpy as np
from sentence_transformers import SentenceTransformer
import faiss

from app.config import S

_e5 = None
_ix = None
_meta = []  # (doc_id, chunk_id)


def _load():
    global _e5, _ix
    if _e5 is None:
        _e5 = SentenceTransformer(S.TEXT_EMB)
    if _ix is None:
        os.makedirs("data", exist_ok=True)
        _ix = faiss.IndexFlatIP(1024)  # E5-large dims=1024


def chunk_text(txt: str, w: int = 120, stride: int = 80):
    toks = re.findall(r"\S+", txt)
    out = []
    i = 0
    k = 0
    while i < len(toks):
        c = " ".join(toks[i : i + w])
        out.append((k, c))
        i += stride
        k += 1
    return out


def add_doc(doc_id: int, txt: str):
    _load()
    ch = chunk_text(txt)
    if not ch:
        return 0
    X = _e5.encode([c for _, c in ch], normalize_embeddings=True)
    global _meta, _ix
    _ix.add(np.array(X, dtype=np.float32))
    _meta += [(doc_id, i) for i, _ in ch]
    return len(ch)


def sim(doc_id: int, topk: int = 5):
    # returns mean text similarity to each other doc via top-k chunk match
    if len(_meta) == 0:
        return {}
    # TODO: collect per-doc vector ranges and compute all-vs-all efficiently.
    return {}


def pairwise_text_score(A: np.ndarray, B: np.ndarray) -> float:
    # cosine sims mean of top-k aligns; placeholder for brevity
    if len(A) == 0 or len(B) == 0:
        return 0.0
    sims = A @ B.T
    m = float(np.clip(np.sort(sims, axis=1)[:, -3:].mean(), 0, 1))
    return m
