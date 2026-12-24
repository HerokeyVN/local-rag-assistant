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

    def search(self, query_embedding: list, departments: list,
               is_admin: bool, top_k: int) -> list:
        """Return RetrievedChunk list.

        Implementations MUST filter by department inside the query, before
        ranking and before top-k, so unauthorized chunks never enter the
        candidate set at all.
        """
        ...

    def count_chunks(self) -> int: ...


class Embedder(Protocol):
    name: str

    def embed(self, text: str) -> list: ...


class ChatModel(Protocol):
    name: str

    def answer(self, question: str, retrieved: list) -> str: ...
