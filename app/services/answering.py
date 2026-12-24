"""Question answering: retrieve with permission filter, then answer cited.

Refusal rule: if the best retrieved chunk is below the similarity
threshold, the system says it cannot find the answer instead of guessing.
This one rule is what separates a document assistant from a chatbot demo.
"""

import logging

from app.domain.errors import ModelUnavailableError
from app.domain.models import Answer, Citation

logger = logging.getLogger("rag.answering")

REFUSAL_TEXT = (
    "Không tìm thấy thông tin này trong tài liệu bạn được phép truy cập."
)


def answer_question(repository, embedder, chat_model, fallback_chat,
                    settings, *, user, question: str) -> Answer:
    query_embedding = embedder.embed(question)
    retrieved = repository.search(
        query_embedding,
        departments=user.departments,
        is_admin=user.role == "admin",
        top_k=settings.retrieval_top_k,
        query_text=question,
        vector_weight=settings.hybrid_vector_weight,
        keyword_weight=settings.hybrid_keyword_weight,
    )
    relevant = [
        item for item in retrieved
        if item.score >= settings.similarity_threshold
    ]
    logger.info(
        "chat user=%s retrieved=%d relevant=%d best_score=%.3f",
        user.username, len(retrieved), len(relevant),
        retrieved[0].score if retrieved else 0.0,
    )
    if not relevant:
        return Answer(text=REFUSAL_TEXT, citations=[], refused=True,
                      engine="refusal-threshold")

    try:
        text = chat_model.answer(question, relevant)
        engine = chat_model.name
    except ModelUnavailableError:
        text = fallback_chat.answer(question, relevant)
        engine = fallback_chat.name

    citations = [
        Citation(
            filename=item.chunk.filename,
            section=item.chunk.section,
            page=item.chunk.page,
            score=round(item.score, 4),
        )
        for item in relevant
    ]
    return Answer(text=text, citations=citations, refused=False, engine=engine)
