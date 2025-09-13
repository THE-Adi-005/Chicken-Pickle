# app/io.py
import os, io, re, hashlib
import fitz  # PyMuPDF
import numpy as np
from pdfminer.high_level import extract_text
from PIL import Image
import cv2


# quick diagram heuristic: lots of edges, low color entropy
def _color_entropy(img: np.ndarray) -> float:
    hist = cv2.calcHist([img], [0], None, [256], [0, 256]).flatten()
    p = hist / (hist.sum() + 1e-9)
    p = p[p > 0]
    return float(-(p * np.log2(p)).sum())


def _edge_density(img: np.ndarray) -> float:
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    e = cv2.Canny(g, 100, 200)
    return float(e.mean())


def classify_img_kind(pil_img: Image.Image) -> str:
    bgr = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
    e = _edge_density(bgr)
    ce = _color_entropy(cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY))
    # simple rule: diagrams = high edges + low entropy
    return "diagram" if (e > 40 and ce < 4.5) else "photo"


def extract_images(pdf_path: str):
    doc = fitz.open(pdf_path)
    imgs = []  # (page, pil, kind)
    try:
        for i in range(len(doc)):
            p = doc[i]
            for img in p.get_images(full=True):
                xref = img[0]
                pix = fitz.Pixmap(doc, xref)
                if pix.alpha:
                    pix = fitz.Pixmap(pix, 0)  # drop alpha
                pil = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                kind = classify_img_kind(pil)
                imgs.append((i, pil, kind))
    finally:
        doc.close()
    return imgs


def extract_text_blocks(pdf_path: str):
    # fast baseline: page text via pdfminer; you can switch to layout-aware later
    txt = extract_text(pdf_path) or ""

    # detect code blocks via fence or indentation heuristic
    code_blocks = []
    lines = txt.splitlines()
    buf = []
    for ln in lines:
        if ln.startswith("    ") or ln.startswith("\t") or re.match(r"^\s*if |^\s*for |^\s*class ", ln):
            buf.append(ln)
        else:
            if buf:
                code_blocks.append("\n".join(buf))
                buf = []
    if buf:
        code_blocks.append("\n".join(buf))
    return txt, code_blocks


def content_mix(pdf_path: str):
    txt, code_blocks = extract_text_blocks(pdf_path)
    imgs = extract_images(pdf_path)

    n = max(len(txt.split()), 1)
    n_code = sum(len(cb.splitlines()) for cb in code_blocks)
    n_img = len([1 for _, _, k in imgs if k == "photo"])
    n_diag = len([1 for _, _, k in imgs if k == "diagram"])

    # normalize into pseudo-percent shares
    mass = n + n_code * 3 + (n_img + n_diag) * 50
    pct_text = n / mass
    pct_code = (n_code * 3) / mass
    pct_img = (n_img * 50) / mass
    pct_diag = (n_diag * 50) / mass

    return {
        "n_tokens": n,
        "n_code_blocks": len(code_blocks),
        "n_imgs": n_img,
        "n_diags": n_diag,
        "pct_text": round(pct_text, 3),
        "pct_code": round(pct_code, 3),
        "pct_img": round(pct_img, 3),
        "pct_diag": round(pct_diag, 3),
        "code_blocks": code_blocks,
        "images": imgs,
    }
