"""Run the 30-question evaluation, optionally comparing two configurations.

Usage:
    python scripts/run_evaluation.py
    python scripts/run_evaluation.py --compare
"""

import argparse
import dataclasses
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.adapters.chat_models import ExtractiveChatModel
from app.adapters.embedders import HashingEmbedder
from app.adapters.memory_repository import MemoryRepository
from app.config import Settings
from app.services.evaluation import run_evaluation
from app.services.seed import seed_demo

QUESTIONS = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "evaluation", "questions.json",
)


def evaluate(settings: Settings) -> dict:
    repository = MemoryRepository()
    embedder = HashingEmbedder(dim=settings.embedding_dim)
    seed_demo(repository, embedder, settings)
    users = {name: repository.get_user(name)
             for name in ("admin", "hr.user", "eng.user")}
    chat = ExtractiveChatModel()
    return run_evaluation(repository, embedder, chat, chat,
                          settings, QUESTIONS, users)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--compare", action="store_true",
                        help="compare baseline chunking against tuned chunking")
    args = parser.parse_args()

    if args.compare:
        baseline = Settings(chunk_max_chars=1200, chunk_overlap_chars=0,
                            retrieval_top_k=2, similarity_threshold=0.08)
        tuned = Settings(chunk_max_chars=700, chunk_overlap_chars=120,
                         retrieval_top_k=4)
        print("baseline chunk=1200 overlap=0 top_k=2 threshold=0.08")
        print(json.dumps(evaluate(baseline), ensure_ascii=False, indent=2))
        print("tuned chunk=700 overlap=120 top_k=4 threshold=0.30")
        print(json.dumps(evaluate(tuned), ensure_ascii=False, indent=2))
    else:
        print(json.dumps(evaluate(Settings()), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
