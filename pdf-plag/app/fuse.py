# app/fuse.py
from app.config import S


def fuse(s_txt: float, s_img: float, s_code: float) -> float:
    v = (
        S.FUSION_W_TEXT * s_txt
        + S.FUSION_W_IMG * s_img
        + S.FUSION_W_CODE * s_code
    )
    return float(min(max(v, 0.0), 1.0))
