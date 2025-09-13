# routers/media_router.py
"""
PDF media analysis (code + images) with progress polling.

Endpoints:
- /instance/{id}/pdf-media-similarity
- /instance/{id}/pdf-media-graph
- /instance/{id}/pdf-media-sections
"""

import os, io, re, base64, tempfile, logging
from typing import List, Dict, Any, Optional, Tuple
from collections import defaultdict

from fastapi import APIRouter, HTTPException, Query

# ===== Firestore like your analysis_router =====
import firebase_admin
from firebase_admin import credentials, firestore as fb_fs
from google.cloud import firestore

# ===== PDF / Images / Text =====
from pdfminer.high_level import extract_pages
from pdfminer.layout import LTChar, LTTextContainer, LTTextLine, LTImage, LTRect, LTLine, LTCurve
from pdf2image import convert_from_path
from PIL import Image
import numpy as np

# ===== Similarity / Models =====
from sklearn.metrics.pairwise import cosine_similarity

# Code/Text embeddings (same family as your analysis_router)
from sentence_transformers import SentenceTransformer

# CLIP is optional; we guard it.
try:
    import torch  # noqa: F401
    import clip   # from git+https://github.com/openai/CLIP.git
    _CLIP_AVAIL = True
except Exception:
    _CLIP_AVAIL = False

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx

logger = logging.getLogger(__name__)
router = APIRouter()

# =========================
# Firebase init (copy of your pattern)
# =========================
SERVICE_JSON = os.getenv(
    "GOOGLE_APPLICATION_CREDENTIALS_JSON",
    r"D:\techbiz-backend\techbiz-z-firebase-adminsdk-fbsvc-c7500e827e.json"
)
try:
    if not firebase_admin._apps:
        if os.path.exists(SERVICE_JSON):
            cred = credentials.Certificate(SERVICE_JSON)
            firebase_admin.initialize_app(cred)
        else:
            firebase_admin.initialize_app()
    db: firestore.Client = fb_fs.client()
    print("[media_router] Firestore initialized")
except Exception as e:
    print(f"[media_router] Firestore init failed: {e}")
    db = None

# =========================
# Progress registry (shared semantics)
# =========================
PROGRESS: Dict[str, Dict[str, Any]] = {}
def _pkey(instance_id: str, task: str) -> str: return f"{instance_id}::{task}"
def progress_set(instance_id: str, task: str, pct: int, note: str = ""):
    PROGRESS[_pkey(instance_id, task)] = {"pct": max(0, min(100, pct)), "note": note}
def progress_clear(instance_id: str, task: str): PROGRESS.pop(_pkey(instance_id, task), None)
def progress_get(instance_id: str, task: str) -> Dict[str, Any]:
    return PROGRESS.get(_pkey(instance_id, task), {"pct": 0, "note": "idle"})

@router.get("/instance/{instance_id}/media-progress")
def media_progress(instance_id: str, task: str = Query("media_embed")):
    return {"instance_id": instance_id, "task": task, **progress_get(instance_id, task)}

# =========================
# Global models (load once)
# =========================
TEXT_MODEL = SentenceTransformer(os.getenv("TEXT_EMBED_MODEL", "sentence-transformers/all-MiniLM-L6-v2"))
CODE_MODEL = SentenceTransformer(os.getenv("CODE_EMBED_MODEL", "sentence-transformers/all-MiniLM-L6-v2"))

_CLIP_MODEL = None
_CLIP_PREPROC = None
def _ensure_clip_cpu():
    """Load CLIP on CPU once; return (model, preprocess) or (None, None) if unavailable."""
    global _CLIP_MODEL, _CLIP_PREPROC
    if not _CLIP_AVAIL:
        return None, None
    if _CLIP_MODEL is not None:
        return _CLIP_MODEL, _CLIP_PREPROC
    try:
        model, preprocess = clip.load("ViT-B/32", device="cpu")
        _CLIP_MODEL, _CLIP_PREPROC = model, preprocess
    except Exception as e:
        logger.warning(f"CLIP load failed: {e}")
        _CLIP_MODEL, _CLIP_PREPROC = None, None
    return _CLIP_MODEL, _CLIP_PREPROC

# =========================
# Helpers: Firestore docs & file bytes
# =========================
def safe_get_instance(instance_id: str) -> Dict[str, Any]:
    if db is None:
        raise HTTPException(500, "Firestore not initialized")
    doc = db.collection("instances").document(instance_id).get()
    if not doc.exists:
        raise HTTPException(404, f"Instance {instance_id} not found")
    return doc.to_dict()

def get_doc_list(instance_data: Dict[str, Any]) -> List[Dict[str, Any]]:
    return instance_data.get("documents", []) or []

def _pdf_bytes_from_doc(d: Dict[str, Any]) -> Optional[bytes]:
    """
    Try multiple fields commonly used to store PDFs:
      - file_path (server file)
      - content_b64 / file_bytes_b64
    """
    fp = d.get("file_path")
    if fp and os.path.isfile(fp):
        with open(fp, "rb") as f:
            return f.read()
    for key in ("content_b64", "file_bytes_b64", "pdf_b64"):
        b64 = d.get(key)
        if isinstance(b64, str) and b64.strip():
            try:
                return base64.b64decode(b64, validate=True)
            except Exception:
                pass
    return None  # router will skip this doc for media analysis

# =========================
# PDF parsing: code blocks & page images
# =========================
_CODE_HINT = re.compile(
    r"(#include|^\s*import\s+\w+|^\s*from\s+\w+|^\s*def\s+\w+|^\s*class\s+\w+|;|\{|\}|\bfor\b|\bwhile\b|\bswitch\b|\bcase\b|=>)"
)

def _extract_code_from_pdf_bytes(pdf_bytes: bytes) -> str:
    """
    Heuristic code extractor with pdfminer layout info:
    - prefers lines with high punctuation density and indentation
    - looks for common code keywords
    - rewards monospaced fonts if available (LTChar check)
    """
    # write to tmp so pdfminer can read it
    with tempfile.NamedTemporaryFile(delete=True, suffix=".pdf") as tmp:
        tmp.write(pdf_bytes); tmp.flush()
        code_lines: List[str] = []
        for page in extract_pages(tmp.name):
            for el in page:
                if isinstance(el, LTTextContainer):
                    for line in el:
                        if not isinstance(line, LTTextLine):
                            continue
                        txt = (line.get_text() or "").rstrip()
                        if not txt: continue

                        # density scores
                        punct = sum(ch in "{}[]():;#<>=+-/*" for ch in txt)
                        indent = len(txt) - len(txt.lstrip())
                        has_kw = bool(_CODE_HINT.search(txt))
                        # monospaced hint: same x-advance for many LTChar
                        mono_hits, total_chars = 0, 0
                        for ch in line:
                            if isinstance(ch, LTChar):
                                total_chars += 1
                                if ch.size and ch.matrix:  # weak signal
                                    mono_hits += 1
                        mono_ratio = (mono_hits / total_chars) if total_chars else 0.0

                        score = (punct >= 2) + (indent >= 2) + has_kw + (mono_ratio > 0.85)
                        if score >= 2:
                            code_lines.append(txt)

        # de-duplicate long runs of blank-ish lines
        cleaned: List[str] = []
        blank = 0
        for ln in code_lines:
            if ln.strip():
                blank = 0
                cleaned.append(ln)
            else:
                blank += 1
                if blank <= 1:
                    cleaned.append(ln)
        return "\n".join(cleaned).strip()

def _images_from_pdf_bytes(pdf_bytes: bytes, dpi: int = 220) -> List[Image.Image]:
    with tempfile.NamedTemporaryFile(delete=True, suffix=".pdf") as tmp:
        tmp.write(pdf_bytes); tmp.flush()
        poppler = os.environ.get("POPPLER_PATH")
        try:
            pages = convert_from_path(tmp.name, dpi=dpi, poppler_path=poppler)
        except Exception:
            pages = []
    return pages

# =========================
# Embeddings
# =========================
def _embed_code(texts: List[str], batch: int = 12) -> np.ndarray:
    if not texts: return np.zeros((0, CODE_MODEL.get_sentence_embedding_dimension()), dtype=np.float32)
    arrs: List[np.ndarray] = []
    for i in range(0, len(texts), batch):
        part = CODE_MODEL.encode(texts[i:i+batch], convert_to_numpy=True, normalize_embeddings=True)
        if part.ndim == 1: part = part.reshape(1, -1)
        arrs.append(part)
    return np.vstack(arrs).astype("float32")

def _clip_embed_images(images: List[Image.Image]) -> Optional[np.ndarray]:
    model, preprocess = _ensure_clip_cpu()
    if model is None or not images:
        return None
    vecs = []
    for img in images:
        try:
            x = preprocess(img).unsqueeze(0)  # CPU tensor
            with torch.no_grad():
                v = model.encode_image(x)
                v = v / v.norm(dim=-1, keepdim=True)
            vecs.append(v[0].cpu().numpy())
        except Exception:
            continue
    if not vecs: return None
    v = np.mean(np.stack(vecs, axis=0), axis=0)
    v = v / (np.linalg.norm(v) + 1e-8)
    return v.astype("float32")

def _cos(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-8))

# =========================
# Cache (per instance doc name)
# =========================
DOC_MEDIA: Dict[str, Dict[str, Any]] = {}  # name -> {"code": str, "code_emb": np.ndarray, "img_emb": np.ndarray}

def _ensure_doc_media(name: str, pdf_bytes: bytes, progress_key: str):
    """Compute & cache code string, code embedding, image embedding."""
    if name in DOC_MEDIA:
        return DOC_MEDIA[name]

    progress_set(progress_key, "media_embed", 5, f"{name}: parsing")
    code_text = _extract_code_from_pdf_bytes(pdf_bytes)
    images = _images_from_pdf_bytes(pdf_bytes)

    progress_set(progress_key, "media_embed", 45, f"{name}: embeddings")
    code_emb = _embed_code([code_text])[0] if code_text else None
    img_emb = _clip_embed_images(images)

    DOC_MEDIA[name] = {"code": code_text, "code_emb": code_emb, "img_emb": img_emb, "n_pages": len(images)}
    progress_set(progress_key, "media_embed", 100, f"{name}: done")
    return DOC_MEDIA[name]

# =========================
# Utilities for responses
# =========================
def _graph_png(nodes: List[str], edges: List[Tuple[int,int,float]]) -> str:
    G = nx.Graph()
    for i, nm in enumerate(nodes): G.add_node(i, label=nm)
    for i, j, w in edges: G.add_edge(i, j, weight=w)

    pos = nx.spring_layout(G, seed=42)
    ws = [G[u][v]["weight"] for u, v in G.edges()]
    plt.figure(figsize=(8,6))
    nx.draw_networkx_nodes(G, pos, node_size=520)
    nx.draw_networkx_labels(G, pos, font_size=8)
    if ws:
        nx.draw_networkx_edges(G, pos, width=[2.0*w for w in ws], alpha=0.6)
    plt.axis("off")
    buf = io.BytesIO()
    plt.tight_layout(); plt.savefig(buf, format="png"); plt.close(); buf.seek(0)
    return "data:image/png;base64," + base64.b64encode(buf.read()).decode("utf-8")

# =========================
# Routes
# =========================
@router.get("/instance/{instance_id}/pdf-media-similarity")
def pdf_media_similarity(
    instance_id: str,
    text_weight: float = Query(0.0, ge=0.0, le=1.0),  # keep 0 by default (we're focused on code+image here)
    code_weight: float = Query(0.7, ge=0.0, le=1.0),
    image_weight: float = Query(0.3, ge=0.0, le=1.0),
):
    inst = safe_get_instance(instance_id)
    docs = get_doc_list(inst)
    names, blobs = [], []
    for i, d in enumerate(docs):
        if (d.get("mimeType") or d.get("mime_type") or "").lower() not in ("application/pdf", "pdf"):
            continue
        data = _pdf_bytes_from_doc(d)
        if not data: continue
        names.append(d.get("name") or d.get("file_name") or f"doc_{i}")
        blobs.append(data)

    n = len(names)
    if n == 0:
        return {"instance_id": instance_id, "docs": [], "matrix": [], "status": "no-pdfs"}

    # build media vectors
    for i in range(n):
        _ensure_doc_media(names[i], blobs[i], instance_id)

    # similarity matrix (fused)
    M = np.zeros((n, n), dtype=float)
    for i in range(n):
        for j in range(i, n):
            if i == j:
                M[i, j] = 1.0
                continue
            s_code = 0.0
            if DOC_MEDIA[names[i]].get("code_emb") is not None and DOC_MEDIA[names[j]].get("code_emb") is not None:
                s_code = _cos(DOC_MEDIA[names[i]]["code_emb"], DOC_MEDIA[names[j]]["code_emb"])

            s_img = 0.0
            if DOC_MEDIA[names[i]].get("img_emb") is not None and DOC_MEDIA[names[j]].get("img_emb") is not None:
                s_img = _cos(DOC_MEDIA[names[i]]["img_emb"], DOC_MEDIA[names[j]]["img_emb"])

            # optional text channel (e.g., if you integrate OCR later)
            s_text = 0.0

            Z = max(text_weight + code_weight + image_weight, 1e-8)
            fused = (text_weight*s_text + code_weight*s_code + image_weight*s_img) / Z
            M[i, j] = M[j, i] = float(fused)

    return {"instance_id": instance_id, "docs": names, "matrix": M.tolist(), "status": "success"}

@router.get("/instance/{instance_id}/pdf-media-graph")
def pdf_media_graph(
    instance_id: str,
    threshold: float = Query(0.35, ge=0.0, le=1.0),
    code_weight: float = Query(0.7, ge=0.0, le=1.0),
    image_weight: float = Query(0.3, ge=0.0, le=1.0),
):
    sim_payload = pdf_media_similarity(instance_id, 0.0, code_weight, image_weight)
    if sim_payload.get("status") != "success":
        return sim_payload
    names = sim_payload["docs"]
    M = np.array(sim_payload["matrix"], dtype=float)
    n = len(names)
    edges: List[Tuple[int,int,float]] = []
    for i in range(n):
        for j in range(i+1, n):
            w = float(M[i, j])
            if w >= threshold:
                edges.append((i, j, w))

    png = _graph_png(names, edges) if edges else None
    return {
        "instance_id": instance_id,
        "threshold": threshold,
        "graph": {
            "nodes": [{"id": i, "label": names[i]} for i in range(n)],
            "edges": [{"source": i, "target": j, "weight": round(w, 4)} for (i, j, w) in edges],
        },
        "preview_png": png,
        "status": "success",
    }

@router.get("/instance/{instance_id}/pdf-media-sections")
def pdf_media_sections(
    instance_id: str,
    top: int = Query(8, ge=1, le=50)
):
    """
    Page-level matches based on image similarity only (works for scans/handwriting).
    If you wire OCR later, you can blend text here like your analysis_router does.
    """
    inst = safe_get_instance(instance_id)
    docs = get_doc_list(inst)

    # gather all pdfs and their page image embeddings
    names, page_vecs, page_counts = [], [], []
    model, preprocess = _ensure_clip_cpu()
    if model is None:
        return {"instance_id": instance_id, "status": "clip-unavailable"}

    for i, d in enumerate(docs):
        if (d.get("mimeType") or d.get("mime_type") or "").lower() not in ("application/pdf", "pdf"):
            continue
        data = _pdf_bytes_from_doc(d)
        if not data: continue
        nm = d.get("name") or d.get("file_name") or f"doc_{i}"
        pages = _images_from_pdf_bytes(data, dpi=220)
        vecs = []
        for img in pages:
            try:
                x = preprocess(img).unsqueeze(0)
                with torch.no_grad():
                    v = model.encode_image(x); v = v / v.norm(dim=-1, keepdim=True)
                vecs.append(v[0].cpu().numpy())
            except Exception:
                vecs.append(None)
        names.append(nm); page_vecs.append(vecs); page_counts.append(len(pages))

    if not names:
        return {"instance_id": instance_id, "status": "no-pdfs"}

    # pairwise best page matches
    matches = []
    for i in range(len(names)):
        for j in range(i+1, len(names)):
            best = []
            for pi, vi in enumerate(page_vecs[i]):
                if vi is None: continue
                for pj, vj in enumerate(page_vecs[j]):
                    if vj is None: continue
                    s = _cos(vi, vj)
                    best.append((pi+1, pj+1, float(s)))
            best.sort(key=lambda x: x[2], reverse=True)
            for k in best[:top]:
                matches.append({
                    "doc_i": names[i], "page_i": k[0],
                    "doc_j": names[j], "page_j": k[1],
                    "score": round(k[2], 4)
                })

    matches.sort(key=lambda m: m["score"], reverse=True)
    return {"instance_id": instance_id, "matches": matches[:top*max(1, len(names)-1)], "status": "success"}
