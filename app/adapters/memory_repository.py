"""In-memory repository for tests and the offline demo.

Search filters by department BEFORE scoring, mirroring the SQL adapter:
unauthorized chunks never enter the candidate set, so they cannot leak
through ranking, counts or citations.
"""

import math

from app.domain.models import RetrievedChunk
from app.services.ranking import hybrid_rank


def cosine(left: list, right: list) -> float:
    if not left or not right:
        return 0.0
    dot = sum(a * b for a, b in zip(left, right))
    norm_left = math.sqrt(sum(a * a for a in left))
    norm_right = math.sqrt(sum(b * b for b in right))
    if norm_left == 0 or norm_right == 0:
        return 0.0
    return dot / (norm_left * norm_right)


class MemoryRepository:
    def __init__(self):
        self.users = {}
        self.documents = {}
        self.chunks = []

    def get_user(self, username: str):
        return self.users.get(username)

    def add_user(self, user) -> None:
        self.users[user.username] = user

    def add_document(self, document, chunks: list) -> None:
        self.documents[document.id] = document
        self.chunks.extend(chunks)

    def list_documents(self, departments: list, is_admin: bool) -> list:
        return [
            document
            for document in self.documents.values()
            if is_admin or document.department in departments
        ]

    def get_document(self, document_id: str):
        return self.documents.get(document_id)

    def delete_document(self, document_id: str) -> bool:
        if document_id not in self.documents:
            return False
        del self.documents[document_id]
        self.chunks = [
            chunk for chunk in self.chunks
            if chunk.document_id != document_id
        ]
        return True

    def search(self, query_embedding, departments, is_admin, top_k,
               query_text="", vector_weight=0.65,
               keyword_weight=0.35) -> list:
        allowed = [
            chunk
            for chunk in self.chunks
            if is_admin or chunk.department in departments
        ]
        scored = [
            RetrievedChunk(chunk=chunk, score=cosine(query_embedding, chunk.embedding))
            for chunk in allowed
        ]
        ranked = hybrid_rank(
            scored, query_text,
            vector_weight=vector_weight, keyword_weight=keyword_weight,
        )
        return ranked[:top_k]

    def count_chunks(self) -> int:
        return len(self.chunks)
