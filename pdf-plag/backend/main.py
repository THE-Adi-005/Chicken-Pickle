from fastapi import FastAPI, UploadFile, File, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from typing import List, Dict, Any, Tuple, Optional
import os, shutil, re, json, math

# Base text extraction (layout counts) and percentages
from pdfminer.high_level import extract_pages
from pdfminer.layout import LTTextContainer, LTTextLine, LTImage, LTRect, LTLine, LTCurve

# Extra text paths (native + OCR)
from PyPDF2 import PdfReader
from pdf2image import convert_from_path
from PIL import Image
import numpy as np

APP_TITLE = "PDF Workspace (OCR + Image Similarity)"
ALLOW_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"]
ROOT = os.path.dirname(__file__)
STORAGE = os.path.join(ROOT, "uploads")
INDEX_PATH = os.path.join(STORAGE, "index.json")
os.makedirs(STORAGE, exist_ok=True)

POPPLER_PATH = os.environ.get("POPPLER_PATH")  # set this on Windows if needed

app = FastAPI(title=APP_TITLE)
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOW_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/files", StaticFiles(directory=STORAGE), name="files")

# ---------------- index helpers ----------------
def _load_index() -> Dict[str, Any]:
    if not os.path.isfile(INDEX_PATH):
        return {"seq": 0, "docs": []}
    with open(INDEX_PATH, "r", encoding="utf-8") as f:
        return json.load(f)

def _save_index(ix: Dict[str, Any]) -> None:
    tmp = INDEX_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(ix, f, ensure_ascii=False, indent=2)
    os.replace(tmp, INDEX_PATH)

def _find_doc(ix: Dict[str, Any], name: str):
    for d in ix["docs"]:
        if d["name"] == name:
            return d
    return None

# ---------------- analysis (percentages) ----------------
_WORD = re.compile(r"[A-Za-z]{2,}")
_CODE_HINT = re.compile(
    r"(#include|using\s+namespace|namespace\s+\w+|class\s+\w+|public:|private:|protected:|"
    r"def\s+\w+|import\s+\w+|from\s+\w+\s+import|try:|except|finally:|return\b|=>|var\s+\w+|let\s+\w+|const\s+\w+|;"
    r"|[{|}]|\bfor\s*\(|\bwhile\s*\(|if\s*\(|elif\b|switch\b|case\b)"
)

def _analyze_layout_for_mix(path: str) -> Dict[str, Any]:
    n_pages = 0
    n_imgs = 0
    n_lines = 0
    n_rects = 0
    n_curves = 0
    tokens = 0
    code_tokens = 0

    for page_layout in extract_pages(path):
        n_pages += 1
        for el in page_layout:
            if isinstance(el, LTImage):
                n_imgs += 1
            elif isinstance(el, LTLine):
                n_lines += 1
            elif isinstance(el, LTRect):
                n_rects += 1
            elif isinstance(el, LTCurve):
                n_curves += 1
            elif isinstance(el, LTTextContainer):
                for line in el:
                    if isinstance(line, LTTextLine):
                        txt = line.get_text() or ""
                        toks = _WORD.findall(txt)
                        t = len(toks)
                        tokens += t
                        if _CODE_HINT.search(txt):
                            code_tokens += t

    # convert to normalized "mass"
    f_text = max(tokens - code_tokens, 0)
    f_code = code_tokens
    f_img  = n_imgs * 400
    f_diag = (n_lines + n_rects + n_curves) * 12
    total = f_text + f_img + f_diag + f_code or 1.0

    return {
        "n_pages": n_pages,
        "n_imgs": n_imgs,
        "n_lines": n_lines,
        "n_rects": n_rects,
        "n_curves": n_curves,
        "n_tokens": tokens,
        "n_code_tokens": code_tokens,
        "pct_text": f_text/total,
        "pct_img":  f_img/total,
        "pct_diag": f_diag/total,
        "pct_code": f_code/total,
    }

def _ui_about(cm: Dict[str, Any]) -> Dict[str, float]:
    return {k: float(cm[k]) for k in ("pct_text","pct_img","pct_diag","pct_code")}

# ---------------- text (native + OCR) ----------------
def _native_text_by_page(pdf_path: str) -> List[str]:
    pages = []
    try:
        reader = PdfReader(pdf_path)
        for p in reader.pages:
            t = p.extract_text() or ""
            pages.append(t)
    except Exception:
        # fallback: empty; OCR can still fill
        pass
    return pages

def _ocr_text_by_page(pdf_path: str, use_easyocr: bool = True) -> List[str]:
    if not use_easyocr:
        return []
    try:
        import easyocr, torch  # optional
    except Exception:
        return []

    try:
        images = convert_from_path(pdf_path, dpi=300, poppler_path=POPPLER_PATH)
    except Exception:
        images = []

    if not images:
        return []

    reader_ocr = easyocr.Reader(['en'], gpu=False)  # keep CPU default for portability
    out = []
    for img in images:
        img_np = np.array(img)
        result = reader_ocr.readtext(img_np)
        page_text = " ".join([res[1] for res in result]) if result else ""
        out.append(page_text)
    return out

# combined text by page (native + OCR); caches
TEXT_PAGES: Dict[str, List[str]] = {}
TEXT_JOIN: Dict[str, str] = {}

def _get_pages(name: str) -> List[str]:
    if name in TEXT_PAGES:
        return TEXT_PAGES[name]
    path = os.path.join(STORAGE, name)
    if not os.path.isfile(path):
        raise HTTPException(404, f"file not found: {name}")

    native = _native_text_by_page(path)
    ocr = _ocr_text_by_page(path, use_easyocr=True)

    # merge by index
    n = max(len(native), len(ocr))
    pages = []
    for i in range(n):
        t_native = native[i] if i < len(native) else ""
        t_ocr = ocr[i] if i < len(ocr) else ""
        merged = (t_native + ("\n" if t_native and t_ocr else "") + t_ocr).strip()
        pages.append(merged)

    TEXT_PAGES[name] = pages
    TEXT_JOIN[name] = "\n".join(pages)
    return pages

def _get_text(name: str) -> str:
    if name in TEXT_JOIN:
        return TEXT_JOIN[name]
    _get_pages(name)
    return TEXT_JOIN[name]

# ---------------- embeddings: text & image (lazy) ----------------
# text encoder
def _text_embed(text: str) -> Optional[np.ndarray]:
    try:
        from sentence_transformers import SentenceTransformer
    except Exception:
        return None
    model = _get_text_model()
    if model is None:
        return None
    chunks = _chunk_text(text, size=300, overlap=40)
    if not chunks:
        return None
    vecs = model.encode(chunks, normalize_embeddings=True)
    v = np.mean(np.asarray(vecs, dtype="float32"), axis=0)
    v = v / (np.linalg.norm(v) + 1e-8)
    return v.astype("float32")

_TEXT_MODEL = None
def _get_text_model():
    global _TEXT_MODEL
    if _TEXT_MODEL is not None:
        return _TEXT_MODEL
    try:
        from sentence_transformers import SentenceTransformer
        _TEXT_MODEL = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
    except Exception:
        _TEXT_MODEL = None
    return _TEXT_MODEL

def _chunk_text(text: str, size: int = 300, overlap: int = 40) -> List[str]:
    toks = _WORD.findall(text)
    out = []
    i = 0
    while i < len(toks):
        out.append(" ".join(toks[i:i+size]))
        i += size - overlap if size > overlap else size
    return out

# image encoder: CLIP
def _clip_image_embed(img: Image.Image) -> Optional[np.ndarray]:
    try:
        import clip, torch  # from git+https://github.com/openai/CLIP.git
    except Exception:
        return None
    model, preprocess = _get_clip_model()
    if model is None:
        return None
    image_input = preprocess(img).unsqueeze(0)
    with torch.no_grad():
        emb = model.encode_image(image_input)
        emb = emb / emb.norm(dim=-1, keepdim=True)
    v = emb[0].cpu().numpy().astype("float32")
    return v

_CLIP_STATE = None
def _get_clip_model():
    global _CLIP_STATE
    if _CLIP_STATE is not None:
        return _CLIP_STATE
    try:
        import clip
        import torch
        model, preprocess = clip.load("ViT-B/32", device="cpu")  # keep CPU default
        _CLIP_STATE = (model, preprocess)
    except Exception:
        _CLIP_STATE = (None, None)
    return _CLIP_STATE

def _images_from_pdf(path: str) -> List[Image.Image]:
    try:
        imgs = convert_from_path(path, dpi=200, poppler_path=POPPLER_PATH)
        return imgs
    except Exception:
        return []

# caches
TEXT_EMB: Dict[str, np.ndarray] = {}
IMG_EMB: Dict[str, np.ndarray] = {}
PAGE_IMG_EMB: Dict[str, List[np.ndarray]] = {}

def _ensure_text_emb(name: str) -> Optional[np.ndarray]:
    if name in TEXT_EMB:
        return TEXT_EMB[name]
    text = _get_text(name)
    v = _text_embed(text)
    if v is not None:
        TEXT_EMB[name] = v
    return v

def _ensure_img_emb(name: str) -> Optional[np.ndarray]:
    if name in IMG_EMB:
        return IMG_EMB[name]
    path = os.path.join(STORAGE, name)
    images = _images_from_pdf(path)
    if not images:
        return None
    vecs = []
    for img in images:
        v = _clip_image_embed(img)
        if v is not None:
            vecs.append(v)
    if not vecs:
        return None
    m = np.mean(np.stack(vecs, axis=0), axis=0)
    m = m / (np.linalg.norm(m) + 1e-8)
    IMG_EMB[name] = m.astype("float32")
    PAGE_IMG_EMB[name] = vecs  # keep per-page too (in same order as images_from_pdf)
    return IMG_EMB[name]

# ---------------- similarity primitives ----------------
def _cos(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-8))

def _shingles(s: str, k: int = 5) -> set:
    toks = [t.lower() for t in _WORD.findall(s)]
    if len(toks) < k:
        return set(toks)
    return set(" ".join(toks[i:i+k]) for i in range(len(toks) - k + 1))

def _jaccard(a: set, b: set) -> float:
    if not a and not b: return 0.0
    inter = len(a & b); union = len(a | b)
    return inter / union if union else 0.0

# ---------------- routes ----------------
@app.get("/")
def root(): return {"ok": True, "msg": "server running"}

@app.get("/health")
def health(): return {"ok": True}

@app.post("/api/docs/upload")
async def upload(files: List[UploadFile] = File(...)):
    ix = _load_index()
    for f in files:
        dst = os.path.join(STORAGE, f.filename)
        with open(dst, "wb") as g:
            shutil.copyfileobj(f.file, g)

        # analyze layout for percentages
        cm = _analyze_layout_for_mix(dst)

        row = _find_doc(ix, f.filename)
        if row:
            row["about"] = _ui_about(cm)
        else:
            ix["seq"] += 1
            ix["docs"].append({
                "id": ix["seq"], "name": f.filename, "about": _ui_about(cm)
            })

        # clear caches for this file
        TEXT_PAGES.pop(f.filename, None)
        TEXT_JOIN.pop(f.filename, None)
        TEXT_EMB.pop(f.filename, None)
        IMG_EMB.pop(f.filename, None)
        PAGE_IMG_EMB.pop(f.filename, None)

    _save_index(ix)
    return {"docs": ix["docs"]}

@app.get("/api/docs")
def list_docs():
    ix = _load_index()
    existing = {n for n in os.listdir(STORAGE) if n.lower().endswith(".pdf")}
    ix["docs"] = [d for d in ix["docs"] if d["name"] in existing]
    _save_index(ix)
    return {"docs": ix["docs"]}

# Compare two docs with fusion (text + image)
@app.get("/api/compare")
def compare(src: str = Query(...), dst: str = Query(...), text_w: float = 0.7, image_w: float = 0.3):
    if text_w < 0 or image_w < 0:
        raise HTTPException(400, "weights must be >= 0")
    if text_w + image_w <= 0:
        raise HTTPException(400, "weights cannot both be zero")

    # Text similarity: prefer embeddings, fallback to shingle Jaccard
    ts = 0.0
    va, vb = _ensure_text_emb(src), _ensure_text_emb(dst)
    if va is not None and vb is not None:
        ts = _cos(va, vb)
    else:
        sa, sb = _shingles(_get_text(src), 5), _shingles(_get_text(dst), 5)
        ts = _jaccard(sa, sb)

    # Image similarity: CLIP if available
    is_ = 0.0
    ia, ib = _ensure_img_emb(src), _ensure_img_emb(dst)
    if ia is not None and ib is not None:
        is_ = _cos(ia, ib)

    # Fuse (normalize weights)
    Z = text_w + image_w
    fused = (text_w*ts + image_w*is_) / Z
    return {"src": src, "dst": dst, "s_text": ts, "s_image": is_, "s_fuse": fused, "weights": {"text_w": text_w, "image_w": image_w}}

# Matrix across all docs using fused similarity
@app.get("/api/similarity/matrix")
def similarity_matrix(text_w: float = 0.7, image_w: float = 0.3):
    ix = _load_index()
    names = [d["name"] for d in ix["docs"]]
    n = len(names)
    M = [[0.0]*n for _ in range(n)]

    # ensure embeddings if possible (lazy)
    for nm in names:
        _ensure_text_emb(nm)
        _ensure_img_emb(nm)

    # precompute fallbacks
    texts = {nm: _get_text(nm) for nm in names}
    sh = {nm: _shingles(texts[nm], 5) for nm in names}

    for i in range(n):
        for j in range(i, n):
            if i == j:
                M[i][j] = 1.0
                continue
            # text
            ts = 0.0
            va, vb = TEXT_EMB.get(names[i]), TEXT_EMB.get(names[j])
            if va is not None and vb is not None:
                ts = _cos(va, vb)
            else:
                ts = _jaccard(sh[names[i]], sh[names[j]])
            # image
            is_ = 0.0
            ia, ib = IMG_EMB.get(names[i]), IMG_EMB.get(names[j])
            if ia is not None and ib is not None:
                is_ = _cos(ia, ib)

            Z = max(text_w + image_w, 1e-8)
            fused = (text_w*ts + image_w*is_) / Z
            M[i][j] = M[j][i] = float(fused)
    return {"docs": names, "matrix": M}

# Page-level section matches (text + optional image tie-break)
@app.get("/api/compare_sections")
def compare_sections(src: str = Query(...), dst: str = Query(...), top: int = 6):
    pa, pb = _get_pages(src), _get_pages(dst)

    # text shingles per page
    def psh(pages: List[str], k=8): return [_shingles(t, k) for t in pages]
    A, B = psh(pa), psh(pb)

    # optional image page embeddings (lazy)
    # compute on demand if not done yet
    def page_img_emb(name: str) -> List[Optional[np.ndarray]]:
        if name in PAGE_IMG_EMB:
            # already have per-page img embeddings (if computed during doc img emb)
            vlist = PAGE_IMG_EMB[name]
            # If lengths mismatch with pdf2image pages for text, recompute fresh:
            return vlist
        path = os.path.join(STORAGE, name)
        imgs = _images_from_pdf(path)
        out = []
        for img in imgs:
            out.append(_clip_image_embed(img))
        PAGE_IMG_EMB[name] = [v for v in out if v is not None]
        return PAGE_IMG_EMB[name]

    va = page_img_emb(src)
    vb = page_img_emb(dst)

    matches = []
    for i, Sa in enumerate(A):
        best_j, best_s = -1, 0.0
        for j, Sb in enumerate(B):
            s = _jaccard(Sa, Sb)
            if s > best_s:
                best_s, best_j = s, j

        # if image embeddings exist for both pages, blend
        if best_j >= 0 and i < len(va) and best_j < len(vb):
            if isinstance(va[i], np.ndarray) and isinstance(vb[best_j], np.ndarray):
                img_s = _cos(va[i], vb[best_j])
                best_s = 0.7*best_s + 0.3*img_s

        a_snip = (pa[i] or "").strip().replace("\n"," ")
        a_snip = a_snip[:180] + ("..." if len(a_snip) > 180 else "")
        b_snip = (pb[best_j] if best_j>=0 else "").strip().replace("\n"," ")
        b_snip = b_snip[:180] + ("..." if len(b_snip) > 180 else "")

        if best_j >= 0 and best_s > 0:
            matches.append({
                "src_page": i+1, "dst_page": best_j+1,
                "score": float(best_s),
                "src_snippet": a_snip,
                "dst_snippet": b_snip
            })

    matches.sort(key=lambda x: x["score"], reverse=True)
    return {"src": src, "dst": dst, "matches": matches[:max(1, top)]}

# Boilerplate & summary (unchanged but now include OCR text)
@app.get("/api/boilerplate")
def boilerplate(min_docs: int = 0, top: int = 8):
    ix = _load_index()
    names = [d["name"] for d in ix["docs"]]
    if not names:
        return {"items": []}
    N = len(names)
    need = N if min_docs <= 0 else min_docs

    def doc_phrases(name: str, k=7):
        text = _get_text(name)
        toks = [t.lower() for t in _WORD.findall(text)]
        seen = set()
        step = max(1, k//2)
        for i in range(0, max(0, len(toks)-k+1), step):
            seen.add(" ".join(toks[i:i+k]))
        return seen

    freq: Dict[str, int] = {}
    for name in names:
        for ph in doc_phrases(name):
            freq[ph] = freq.get(ph, 0) + 1

    items = [ph for ph, c in freq.items() if c >= need]
    items.sort(key=lambda s: (len(s), s), reverse=True)
    items = items[:top]
    return {"items": items, "docs": names, "min_docs": need}

@app.get("/api/summarize")
def summarize(name: str = Query(...), max_words: int = 70):
    text = _get_text(name)
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not lines:
        return {"name": name, "summary": ""}
    title = lines[0]
    body = " ".join(lines[1:6])
    body = re.sub(r"\s+", " ", body)
    raw = f"{title}. {body}".strip()
    words = raw.split()
    if len(words) > max_words:
        raw = " ".join(words[:max_words]) + "..."
    return {"name": name, "summary": raw}

# Delete endpoint (from previous step)
from urllib.parse import unquote
@app.delete("/api/docs/{name}")
def delete_doc(name: str):
    name = unquote(name)
    path = os.path.join(STORAGE, name)
    if os.path.isfile(path):
        try: os.remove(path)
        except Exception as e:
            raise HTTPException(500, f"Failed to delete file: {e}")
    ix = _load_index()
    ix["docs"] = [d for d in ix["docs"] if d["name"] != name]
    _save_index(ix)
    # clear caches
    for store in (TEXT_PAGES, TEXT_JOIN, TEXT_EMB, IMG_EMB, PAGE_IMG_EMB):
        store.pop(name, None)
    return {"ok": True, "docs": ix["docs"]}
