# app/image.py
import numpy as np
import cv2
from PIL import Image
import imagehash
import open_clip
import torch

from app.config import S

_clip_m = None
_preprocess = None
_device = "cuda" if torch.cuda.is_available() else "cpu"


def _clip_load():
    global _clip_m, _preprocess
    if _clip_m is None:
        # create_model_and_transforms returns (model, preprocess_train, preprocess_val)
        model, _, preprocess_val = open_clip.create_model_and_transforms(
            S.IMG_EMB_MODEL, pretrained=S.IMG_EMB_PRETRAIN
        )
        _clip_m = model.to(_device).eval()
        _preprocess = preprocess_val


def img_phash(pil: Image.Image) -> int:
    return int(str(imagehash.phash(pil)), 16)


def hd(a: int, b: int) -> int:
    # Hamming distance between two phashes
    return (a ^ b).bit_count()


def img_clip_emb(pil: Image.Image) -> np.ndarray:
    _clip_load()
    with torch.no_grad():
        x = _preprocess(pil).unsqueeze(0).to(_device)
        z = _clip_m.encode_image(x)
        z = torch.nn.functional.normalize(z, dim=-1)
    return z.cpu().numpy().astype(np.float32)  # shape (1, d)


def orb_match(a: Image.Image, b: Image.Image) -> float:
    A = cv2.cvtColor(np.array(a), cv2.COLOR_RGB2GRAY)
    B = cv2.cvtColor(np.array(b), cv2.COLOR_RGB2GRAY)

    orb = cv2.ORB_create()
    ka, da = orb.detectAndCompute(A, None)
    kb, db = orb.detectAndCompute(B, None)
    if da is None or db is None:
        return 0.0

    bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
    m = bf.match(da, db)
    if not m:
        return 0.0

    m = sorted(m, key=lambda x: x.distance)
    inl = sum(1 for _ in m[:50])  # top-50 matches as a quick proxy
    r = inl / max(len(m), 1)
    return r
