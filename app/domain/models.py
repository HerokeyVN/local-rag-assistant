"""Core domain objects.

This module is pure Python: no FastAPI, no database, no HTTP. Every other
layer may depend on it, it depends on nothing.
"""

from dataclasses import dataclass, field
import uuid


def new_id() -> str:
    """Public ids are random UUIDs so they cannot be guessed or counted."""
    return str(uuid.uuid4())


@dataclass
class User:
    username: str
    password_hash: str
    role: str  # "admin" or "user"
    departments: list
    id: str = field(default_factory=new_id)

    def can_access(self, department: str) -> bool:
        return self.role == "admin" or department in self.departments


@dataclass
class Document:
    filename: str
    department: str
    owner: str
    id: str = field(default_factory=new_id)


@dataclass
class Chunk:
    document_id: str
    filename: str
    department: str
    section: str
    page: int | None
    text: str
    embedding: list = field(default_factory=list)
    id: str = field(default_factory=new_id)


@dataclass
class RetrievedChunk:
    chunk: Chunk
    score: float  # cosine similarity; the refusal threshold reads this
    rank_score: float = 0.0  # hybrid ordering score, set during search


@dataclass
class Citation:
    filename: str
    section: str
    page: int | None
    score: float


@dataclass
class Answer:
    text: str
    citations: list
    refused: bool
    engine: str  # "ollama" or "extractive-fallback"
