# app/config.py
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field
from typing import List

class Settings(BaseSettings):
    # CORS / server
    CORS_ORIGINS: List[str] = Field(
        default=["http://localhost:5173", "http://127.0.0.1:5173"]
    )
    UPLOADS_DIR: str = Field(default="storage")

    # Fusion weights (used by fuse.py, etc.)
    FUSION_W_TEXT: float = 0.60
    FUSION_W_IMG: float = 0.40
    FUSION_W_CODE: float = 0.00

    # (add more thresholds as you need)
    # TEXT_COS_T: float = 0.83
    # IMG_CLIP_COS_T: float = 0.80
    # ...

    # Load from .env if present, ignore unknown env vars
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

S = Settings()
