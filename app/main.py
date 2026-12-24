"""Application factory and dependency wiring.

create_app accepts injected adapters so tests run fully in memory while
production wiring picks PostgreSQL and Ollama from settings.
"""

import logging
import os

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.adapters.chat_models import ExtractiveChatModel, OllamaChatModel
from app.adapters.embedders import FallbackEmbedder, HashingEmbedder, OllamaEmbedder
from app.adapters.memory_repository import MemoryRepository
from app.api.rate_limit import RateLimiter
from app.api.routes import router
from app.config import Settings, load_settings
from app.services.seed import seed_demo

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)

STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")


def build_repository(settings: Settings):
    if settings.database_url:
        from app.adapters.postgres_repository import PostgresRepository

        return PostgresRepository(settings.database_url)
    return MemoryRepository()


def build_embedder(settings: Settings):
    fallback = HashingEmbedder(dim=settings.embedding_dim)
    if settings.use_ollama:
        primary = OllamaEmbedder(
            settings.ollama_base_url, settings.ollama_embed_model,
            dim=settings.embedding_dim,
        )
        return FallbackEmbedder(primary, fallback)
    return fallback


def build_chat_model(settings: Settings):
    if settings.use_ollama:
        return OllamaChatModel(settings.ollama_base_url, settings.ollama_chat_model)
    return ExtractiveChatModel()


def create_app(settings: Settings | None = None, repository=None,
               embedder=None, chat_model=None) -> FastAPI:
    settings = settings or load_settings()
    app = FastAPI(
        title="Local RAG Assistant",
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None,
        openapi_url=None if settings.is_production else "/openapi.json",
    )
    app.state.settings = settings
    app.state.repository = repository or build_repository(settings)
    app.state.embedder = embedder or build_embedder(settings)
    app.state.chat_model = chat_model or build_chat_model(settings)
    app.state.fallback_chat = ExtractiveChatModel()
    app.state.rate_limiter = RateLimiter(settings.rate_limit_per_minute)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    @app.exception_handler(Exception)
    async def unhandled(request: Request, exc: Exception):
        logging.getLogger("rag.api").exception("unhandled error")
        return JSONResponse(status_code=500,
                            content={"detail": "Internal server error"})

    app.include_router(router, prefix="/api")

    @app.get("/")
    def index():
        return FileResponse(os.path.join(STATIC_DIR, "index.html"))

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    if settings.seed_demo:
        seed_demo(app.state.repository, app.state.embedder, settings)
    return app


app = create_app()
