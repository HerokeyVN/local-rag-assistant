"""PostgreSQL + pgvector repository.

The permission filter lives inside the SQL: WHERE department = ANY(...)
runs before ORDER BY embedding distance and LIMIT, so the database never
ranks or returns a chunk the user may not read. psycopg is used directly
(no ORM) to keep that query visible and auditable.
"""

from app.domain.models import Chunk, Document, RetrievedChunk, User
from app.services.ranking import hybrid_rank

SCHEMA_SQL = """
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS users (
    id UUID PRIMARY KEY,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL,
    departments TEXT[] NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS documents (
    id UUID PRIMARY KEY,
    filename TEXT NOT NULL,
    department TEXT NOT NULL,
    owner TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS chunks (
    id UUID PRIMARY KEY,
    document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    filename TEXT NOT NULL,
    department TEXT NOT NULL,
    section TEXT NOT NULL,
    page INTEGER,
    text TEXT NOT NULL,
    embedding vector(768) NOT NULL
);
CREATE INDEX IF NOT EXISTS chunks_department_idx ON chunks (department);
CREATE INDEX IF NOT EXISTS chunks_embedding_idx
    ON chunks USING hnsw (embedding vector_cosine_ops);
"""


def _vector_literal(embedding: list) -> str:
    return "[" + ",".join(f"{value:.6f}" for value in embedding) + "]"


class PostgresRepository:
    def __init__(self, database_url: str):
        import psycopg

        self._psycopg = psycopg
        self.database_url = database_url
        with self._connect() as conn:
            conn.execute(SCHEMA_SQL)

    def _connect(self):
        return self._psycopg.connect(self.database_url)

    def get_user(self, username: str):
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id, username, password_hash, role, departments"
                " FROM users WHERE username = %s",
                (username,),
            ).fetchone()
        if row is None:
            return None
        return User(id=str(row[0]), username=row[1], password_hash=row[2],
                    role=row[3], departments=list(row[4]))

    def add_user(self, user) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO users (id, username, password_hash, role, departments)"
                " VALUES (%s, %s, %s, %s, %s)"
                " ON CONFLICT (username) DO NOTHING",
                (user.id, user.username, user.password_hash,
                 user.role, user.departments),
            )

    def add_document(self, document, chunks: list) -> None:
        with self._connect() as conn:
            with conn.transaction():
                conn.execute(
                    "INSERT INTO documents (id, filename, department, owner)"
                    " VALUES (%s, %s, %s, %s)",
                    (document.id, document.filename,
                     document.department, document.owner),
                )
                for chunk in chunks:
                    conn.execute(
                        "INSERT INTO chunks (id, document_id, filename,"
                        " department, section, page, text, embedding)"
                        " VALUES (%s, %s, %s, %s, %s, %s, %s, %s::vector)",
                        (chunk.id, chunk.document_id, chunk.filename,
                         chunk.department, chunk.section, chunk.page,
                         chunk.text, _vector_literal(chunk.embedding)),
                    )

    def list_documents(self, departments: list, is_admin: bool) -> list:
        with self._connect() as conn:
            if is_admin:
                rows = conn.execute(
                    "SELECT id, filename, department, owner FROM documents"
                    " ORDER BY created_at DESC"
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT id, filename, department, owner FROM documents"
                    " WHERE department = ANY(%s) ORDER BY created_at DESC",
                    (departments,),
                ).fetchall()
        return [
            Document(id=str(row[0]), filename=row[1],
                     department=row[2], owner=row[3])
            for row in rows
        ]

    def get_document(self, document_id: str):
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id, filename, department, owner FROM documents"
                " WHERE id = %s",
                (document_id,),
            ).fetchone()
        if row is None:
            return None
        return Document(id=str(row[0]), filename=row[1],
                        department=row[2], owner=row[3])

    def delete_document(self, document_id: str) -> bool:
        # chunks.document_id is ON DELETE CASCADE, so one statement
        # removes the document and every chunk it produced.
        with self._connect() as conn:
            cursor = conn.execute(
                "DELETE FROM documents WHERE id = %s", (document_id,)
            )
        return cursor.rowcount > 0

    def search(self, query_embedding, departments, is_admin, top_k,
               query_text="", vector_weight=0.65,
               keyword_weight=0.35) -> list:
        vector = _vector_literal(query_embedding)
        # Wider candidate pool for hybrid re-ranking; the permission
        # filter still runs in SQL before any ranking or limit.
        candidate_limit = max(top_k * 5, top_k)
        with self._connect() as conn:
            if is_admin:
                rows = conn.execute(
                    "SELECT id, document_id, filename, department, section,"
                    " page, text, 1 - (embedding <=> %s::vector) AS score"
                    " FROM chunks ORDER BY embedding <=> %s::vector LIMIT %s",
                    (vector, vector, candidate_limit),
                ).fetchall()
            else:
                # Permission filter first, ranking second, limit last.
                rows = conn.execute(
                    "SELECT id, document_id, filename, department, section,"
                    " page, text, 1 - (embedding <=> %s::vector) AS score"
                    " FROM chunks WHERE department = ANY(%s)"
                    " ORDER BY embedding <=> %s::vector LIMIT %s",
                    (vector, departments, vector, candidate_limit),
                ).fetchall()
        results = []
        for row in rows:
            chunk = Chunk(
                id=str(row[0]), document_id=str(row[1]), filename=row[2],
                department=row[3], section=row[4], page=row[5], text=row[6],
            )
            results.append(RetrievedChunk(chunk=chunk, score=float(row[7])))
        ranked = hybrid_rank(
            results, query_text,
            vector_weight=vector_weight, keyword_weight=keyword_weight,
        )
        return ranked[:top_k]

    def count_chunks(self) -> int:
        with self._connect() as conn:
            row = conn.execute("SELECT count(*) FROM chunks").fetchone()
        return int(row[0])
