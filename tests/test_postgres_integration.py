"""Integration test against a real PostgreSQL + pgvector database.

Skipped unless TEST_DATABASE_URL points at a throwaway database, for
example the Compose postgres service:

    docker compose up -d postgres
    TEST_DATABASE_URL=postgresql://rag:ragpass@localhost:55432/rag \
        .venv/bin/python -m pytest tests/test_postgres_integration.py -q

The point of this test is the SQL itself: the department filter must run
inside the query, before vector ranking and LIMIT, on the real database
engine rather than only in the in-memory adapter.
"""

import os

import pytest

from app.adapters.embedders import HashingEmbedder
from app.config import Settings
from app.services.seed import seed_demo

DATABASE_URL = os.getenv("TEST_DATABASE_URL")

pytestmark = pytest.mark.skipif(
    not DATABASE_URL,
    reason="TEST_DATABASE_URL not set; skipping real pgvector test",
)


@pytest.fixture()
def repository():
    from app.adapters.postgres_repository import PostgresRepository

    repo = PostgresRepository(DATABASE_URL)
    seed_demo(repo, HashingEmbedder(dim=768), Settings())
    return repo


def test_pgvector_search_filters_department_inside_query(repository):
    embedder = HashingEmbedder(dim=768)

    hr_results = repository.search(
        embedder.embed("Nhân viên được nghỉ phép năm bao nhiêu ngày?"),
        departments=["hr"],
        is_admin=False,
        top_k=4,
    )
    assert hr_results, "expected HR chunks for an HR question"
    assert all(item.chunk.department == "hr" for item in hr_results)
    assert hr_results[0].score > 0.30

    # The same user asking about an engineering topic must not receive
    # engineering chunks: they are excluded before ranking, so every
    # returned chunk (if any) still belongs to HR.
    trap_results = repository.search(
        embedder.embed("Quy trình xử lý sự cố P1 như thế nào?"),
        departments=["hr"],
        is_admin=False,
        top_k=4,
    )
    assert all(item.chunk.department == "hr" for item in trap_results)

    eng_results = repository.search(
        embedder.embed("Quy trình xử lý sự cố P1 như thế nào?"),
        departments=["engineering"],
        is_admin=False,
        top_k=4,
    )
    assert eng_results, "expected engineering chunks for an engineering user"
    assert all(
        item.chunk.department == "engineering" for item in eng_results
    )


def test_pgvector_seed_and_document_listing(repository):
    assert repository.count_chunks() > 0

    hr_documents = repository.list_documents(["hr"], is_admin=False)
    assert hr_documents
    assert all(document.department == "hr" for document in hr_documents)

    all_documents = repository.list_documents([], is_admin=True)
    departments = {document.department for document in all_documents}
    assert departments == {"hr", "engineering"}
