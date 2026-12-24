"""Runtime settings loaded from environment variables.

One place reads the environment so the rest of the code receives a plain
dataclass and stays easy to test.
"""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    app_env: str = "development"
    jwt_secret: str = "dev-only-secret-change-me"
    jwt_expire_minutes: int = 60
    database_url: str = ""
    ollama_base_url: str = "http://localhost:11434"
    ollama_chat_model: str = "llama3.2:3b"
    ollama_embed_model: str = "nomic-embed-text"
    use_ollama: bool = False
    seed_demo: bool = True
    cors_origins: tuple = ("http://localhost:8000",)
    rate_limit_per_minute: int = 60
    max_upload_mb: int = 5
    chunk_max_chars: int = 700
    chunk_overlap_chars: int = 120
    retrieval_top_k: int = 4
    # Calibrated on the 30-question set with the hashing embedder:
    # answerable questions scored >= 0.359, refusal cases <= 0.224.
    # Recalibrate when switching to a real embedding model.
    similarity_threshold: float = 0.30
    # Hybrid ranking weights: BM25 re-orders candidates, cosine stays
    # the refusal gate. See app/services/ranking.py.
    hybrid_vector_weight: float = 0.65
    hybrid_keyword_weight: float = 0.35
    embedding_dim: int = 768

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"


def load_settings() -> Settings:
    origins = os.getenv("CORS_ORIGINS", "http://localhost:8000")
    return Settings(
        app_env=os.getenv("APP_ENV", "development"),
        jwt_secret=os.getenv("JWT_SECRET", "dev-only-secret-change-me"),
        jwt_expire_minutes=int(os.getenv("JWT_EXPIRE_MINUTES", "60")),
        database_url=os.getenv("DATABASE_URL", ""),
        ollama_base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
        ollama_chat_model=os.getenv("OLLAMA_CHAT_MODEL", "llama3.2:3b"),
        ollama_embed_model=os.getenv("OLLAMA_EMBED_MODEL", "nomic-embed-text"),
        use_ollama=os.getenv("USE_OLLAMA", "0") == "1",
        seed_demo=os.getenv("SEED_DEMO", "1") == "1",
        cors_origins=tuple(item.strip() for item in origins.split(",") if item.strip()),
        rate_limit_per_minute=int(os.getenv("RATE_LIMIT_PER_MINUTE", "60")),
        max_upload_mb=int(os.getenv("MAX_UPLOAD_MB", "5")),
    )
