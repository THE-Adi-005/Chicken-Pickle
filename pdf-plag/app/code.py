# app/code.py
import re
from datasketch import MinHash, MinHashLSH

_lsh = MinHashLSH(threshold=0.5, num_perm=128)
_bank: dict[str, MinHash] = {}


def _tokens(s: str):
    # simple code tokenization
    s = re.sub(r"//.*|/\*.*?\*/", " ", s, flags=re.S)   # strip // and /* */ comments
    s = re.sub(r"#[^\n]*", " ", s)                      # strip # comments
    return re.findall(r"[A-Za-z_][A-Za-z0-9_]*|\S", s)


def sig(s: str) -> MinHash:
    m = MinHash(num_perm=128)
    toks = _tokens(s)
    for i in range(len(toks) - 4):
        m.update(" ".join(toks[i : i + 5]).encode())
    return m


def add_doc(doc_id: int, blocks: list[str]) -> None:
    for i, b in enumerate(blocks):
        m = sig(b)
        key = f"{doc_id}:{i}"
        _bank[key] = m
        _lsh.insert(key, m)


def most_similar(doc_id: int, blocks: list[str]) -> float:
    # returns max Jaccard approximation across pairs
    best = 0.0
    for i, b in enumerate(blocks):
        m = sig(b)
        cand = _lsh.query(m)
        for c in cand:
            j = m.jaccard(_bank[c])
            if j > best:
                best = j
    return float(best)
