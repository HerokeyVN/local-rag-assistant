"""Hybrid ranking: BM25 keyword score re-orders vector candidates.

The cosine score remains the refusal gate, so these tests also pin down
that hybrid ranking never inflates ``score`` itself.
"""

from app.adapters.memory_repository import MemoryRepository
from app.domain.models import Chunk, Document, RetrievedChunk
from app.services.ranking import bm25_scores, hybrid_rank


def make_chunk(department, text, embedding, section="Mục"):
    return Chunk(
        document_id="doc-" + department,
        filename=department + ".md",
        department=department,
        section=section,
        page=None,
        text=text,
        embedding=embedding,
    )


def test_bm25_rewards_exact_term_match():
    scores = bm25_scores(
        "sự cố P1",
        [
            "Quy trình xử lý sự cố P1 trong mười lăm phút.",
            "Chính sách nghỉ phép năm cho nhân viên.",
        ],
    )
    assert scores[0] > scores[1]


def test_hybrid_rank_promotes_keyword_match_without_inflating_score():
    vector_winner = RetrievedChunk(
        chunk=make_chunk("hr", "Nội dung chung chung về công ty.", [1.0, 0.0]),
        score=0.90,
    )
    keyword_winner = RetrievedChunk(
        chunk=make_chunk(
            "hr", "Mã lỗi ZX42 xuất hiện khi đồng bộ thất bại.", [0.8, 0.6]
        ),
        score=0.80,
    )

    ranked = hybrid_rank(
        [vector_winner, keyword_winner], "mã lỗi ZX42 đồng bộ"
    )

    assert ranked[0] is keyword_winner
    # Refusal threshold reads cosine, untouched by hybrid ranking.
    assert keyword_winner.score == 0.80
    assert keyword_winner.rank_score > vector_winner.rank_score


def test_memory_search_hybrid_still_isolates_departments():
    repository = MemoryRepository()
    repository.add_document(
        Document(filename="hr.md", department="hr", owner="admin"),
        [make_chunk("hr", "Nghỉ phép năm mười hai ngày.", [1.0, 0.0])],
    )
    repository.add_document(
        Document(
            filename="engineering.md",
            department="engineering",
            owner="admin",
        ),
        [
            make_chunk(
                "engineering",
                "Sự cố P1 phải xử lý trong mười lăm phút.",
                [1.0, 0.0],
            )
        ],
    )

    results = repository.search(
        [1.0, 0.0],
        departments=["hr"],
        is_admin=False,
        top_k=4,
        query_text="sự cố P1 xử lý",
    )

    assert results
    assert all(item.chunk.department == "hr" for item in results)
