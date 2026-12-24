"""Smoke test the real Ollama path with the lightest test models.

Defaults target weak laptops: qwen2:0.5b for chat (about 352 MB) and
nomic-embed-text for embedding (about 274 MB). Override through the
environment when the machine can run bigger models:

    OLLAMA_CHAT_MODEL=qwen2.5:3b USE_OLLAMA=1 \
        .venv/bin/python scripts/smoke_ollama.py

The script seeds the sample documents with real embeddings, prints the
best cosine score for an answerable question, a permission trap and an
out-of-scope question (use these numbers to calibrate
SIMILARITY_THRESHOLD for the embedding model), then asks the answerable
question through the chat model and reports how long it took.
"""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.adapters.chat_models import ExtractiveChatModel, OllamaChatModel
from app.adapters.embedders import OllamaEmbedder
from app.adapters.memory_repository import MemoryRepository
from app.config import load_settings
from app.services.answering import answer_question
from app.services.seed import seed_demo

QUESTIONS = [
    ("answerable (hr)", "hr.user",
     "Nhân viên được nghỉ phép năm bao nhiêu ngày?"),
    ("permission trap (hr asks engineering)", "hr.user",
     "Quy trình xử lý sự cố P1 như thế nào?"),
    ("out of scope (hr)", "hr.user",
     "Giá vé máy bay đi Đà Lạt cuối tuần này là bao nhiêu?"),
]


def main() -> None:
    settings = load_settings()
    embedder = OllamaEmbedder(
        settings.ollama_base_url, settings.ollama_embed_model,
        dim=settings.embedding_dim,
    )
    chat_model = OllamaChatModel(
        settings.ollama_base_url, settings.ollama_chat_model
    )
    print(f"embed model: {settings.ollama_embed_model}")
    print(f"chat model:  {settings.ollama_chat_model}")
    print(f"threshold:   {settings.similarity_threshold}")

    repository = MemoryRepository()
    started = time.perf_counter()
    seed_demo(repository, embedder, settings)
    print(f"seeded {repository.count_chunks()} chunks with real "
          f"embeddings in {time.perf_counter() - started:.1f}s")

    users = {name: repository.get_user(name)
             for name in ("admin", "hr.user", "eng.user")}

    for label, username, question in QUESTIONS:
        user = users[username]
        retrieved = repository.search(
            embedder.embed(question),
            departments=user.departments,
            is_admin=user.role == "admin",
            top_k=settings.retrieval_top_k,
            query_text=question,
        )
        best = retrieved[0].score if retrieved else 0.0
        source = retrieved[0].chunk.filename if retrieved else "-"
        print(f"{label}: best cosine {best:.3f} from {source}")

    label, username, question = QUESTIONS[0]
    started = time.perf_counter()
    result = answer_question(
        repository, embedder, chat_model, ExtractiveChatModel(), settings,
        user=users[username], question=question,
    )
    elapsed = time.perf_counter() - started
    print(f"\nquestion: {question}")
    print(f"engine: {result.engine}, refused: {result.refused}, "
          f"took {elapsed:.1f}s")
    print(f"answer: {result.text}")
    for citation in result.citations:
        print(f"citation: {citation.filename} - {citation.section} "
              f"({citation.score})")


if __name__ == "__main__":
    main()
