"""Ports: the interfaces the business logic depends on.

Adapters (PostgreSQL, in-memory, Ollama, hashing fallback) implement these
protocols. Swapping storage or the model never touches service code.
"""

from typing import Protocol


class Repository(Protocol):
    def get_user(self, username: str): ...

    def add_user(self, user) -> None: ...

    def add_document(self, document, chunks: list) -> None: ...

    def list_documents(self, departments: list, is_admin: bool) -> list: ...

    def get_document(self, document_id: str): ...

    def delete_document(self, document_id: str) -> bool:
        """Delete a document and its chunks. False when not found."""
        ...

    def search(self, query_embedding: list, departments: list,
               is_admin: bool, top_k: int, query_text: str = "",
               vector_weight: float = 0.65,
               keyword_weight: float = 0.35) -> list:
        """Return RetrievedChunk list, hybrid-ranked.

        Implementations MUST filter by department inside the query, before
        ranking and before top-k, so unauthorized chunks never enter the
        candidate set at all. BM25 statistics are likewise computed only
        over the filtered candidate set.
        """
        ...

    def count_chunks(self) -> int: ...


class Embedder(Protocol):
    name: str

    def embed(self, text: str) -> list: ...


class ChatModel(Protocol):
    name: str

    def answer(self, question: str, retrieved: list) -> str: ...
