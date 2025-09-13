# app/db.py
import os
from typing import Optional
from contextlib import contextmanager

from sqlmodel import SQLModel, Field, create_engine, Session

DB_URL = os.getenv("DB_URL", "sqlite:///./data/app.db")
engine = create_engine(
    DB_URL,
    echo=False,
    connect_args={"check_same_thread": False} if DB_URL.startswith("sqlite") else {},
)


class Doc(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    path: str
    n_pages: int = 0
    n_imgs: int = 0
    n_diags: int = 0
    n_code_blocks: int = 0
    n_tokens: int = 0
    pct_text: float = 0.0
    pct_img: float = 0.0
    pct_diag: float = 0.0
    pct_code: float = 0.0


class Edge(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    a: int   # Doc.id
    b: int   # Doc.id
    s_txt: float = 0.0
    s_img: float = 0.0
    s_code: float = 0.0
    s_fuse: float = 0.0


def init_db() -> None:
    os.makedirs("data", exist_ok=True)
    SQLModel.metadata.create_all(engine)


@contextmanager
def session() -> Session:
    with Session(engine) as s:
        yield s
