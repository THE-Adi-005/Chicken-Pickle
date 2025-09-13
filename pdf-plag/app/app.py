# app/app.py
import os
import shutil
from typing import List

from fastapi import FastAPI, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlmodel import select

from app.config import S
from app.db import init_db, session, Doc
from app.io import content_mix
from app.text import add_doc as txt_add
from app.code import add_doc as code_add

app = FastAPI(title="PDF Cohort Similarity")

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=S.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve saved PDFs at /files/<name>
os.makedirs(S.UPLOADS_DIR, exist_ok=True)
app.mount("/files", StaticFiles(directory=S.UPLOADS_DIR), name="files")


@app.on_event("startup")
def _startup() -> None:
    os.makedirs("data", exist_ok=True)
    os.makedirs(S.UPLOADS_DIR, exist_ok=True)
    init_db()


@app.get("/health")
async def health():
    return {"ok": True}


@app.post("/api/docs/upload")
async def upload(files: List[UploadFile] = File(...)):
    """
    Accepts multiple PDFs under field name 'files',
    saves to storage, computes content mix, indexes text/code,
    and returns a simplified doc list for the UI.
    """
    out = []
    with session() as ssn:
        for i, f in enumerate(files):
            # Save file
            dst = os.path.join(S.UPLOADS_DIR, f.filename)
            with open(dst, "wb") as g:
                shutil.copyfileobj(f.file, g)

            # Analyze content mix
            cm = content_mix(dst)

            # Persist DB row
            d = Doc(
                name=f.filename,
                path=dst,
                n_pages=cm.get("n_pages", 0),
                n_imgs=cm.get("n_imgs", 0),
                n_diags=cm.get("n_diags", 0),
                n_code_blocks=cm.get("n_code_blocks", 0),
                n_tokens=cm.get("n_tokens", 0),
                pct_text=cm.get("pct_text", 0.0),
                pct_img=cm.get("pct_img", 0.0),
                pct_diag=cm.get("pct_diag", 0.0),
                pct_code=cm.get("pct_code", 0.0),
            )
            ssn.add(d)
            ssn.commit()
            ssn.refresh(d)

            # Best-effort indexing (don't fail the upload)
            try:
                txt_blob = " ".join(cm.get("code_blocks", [])) + " \n " + str(cm.get("n_tokens", ""))
                txt_add(d.id, txt_blob)
                code_add(d.id, cm.get("code_blocks", []))
            except Exception:
                pass

            # Shape for UI
            out.append(
                {
                    "id": d.id,
                    "name": d.name,
                    "about": {
                        "pct_text": d.pct_text,
                        "pct_img": d.pct_img,
                        "pct_diag": d.pct_diag,
                        "pct_code": d.pct_code,
                    },
                }
            )

    return {"docs": out}


@app.get("/api/docs")
async def list_docs():
    """
    Optional: list all docs already in DB in the same shape the UI expects.
    """
    with session() as ssn:
        rows = ssn.exec(select(Doc)).all()

        def _about(r: Doc):
            return {
                "pct_text": r.pct_text,
                "pct_img": r.pct_img,
                "pct_diag": r.pct_diag,
                "pct_code": r.pct_code,
            }

        return {
            "docs": [
                {"id": r.id, "name": r.name, "about": _about(r)}
                for r in rows
            ]
        }
