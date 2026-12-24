"""Turn uploaded files into sections, then chunks with embeddings."""

import io
import os

from app.domain.errors import ValidationError
from app.domain.models import Document
from app.services.chunking import build_chunks

ALLOWED_EXTENSIONS = {".md", ".markdown", ".txt", ".pdf"}


def safe_filename(raw_name: str) -> str:
    """Keep only the base name: uploads must never carry a path."""
    name = os.path.basename(raw_name or "").strip()
    if not name:
        raise ValidationError("Filename is empty")
    return name


def parse_markdown(content: bytes) -> list:
    text = content.decode("utf-8", errors="replace")
    sections = []
    title = "Introduction"
    buffer = []

    def flush():
        body = "\n".join(buffer).strip()
        if body:
            sections.append((title, None, body))

    for line in text.splitlines():
        if line.startswith("#"):
            flush()
            buffer = []
            title = line.lstrip("#").strip() or title
        else:
            buffer.append(line)
    flush()
    return sections


def parse_pdf(content: bytes) -> list:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(content))
    sections = []
    for index, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        if text:
            sections.append((f"Page {index}", index, text))
    return sections


def ingest(repository, embedder, settings, *, filename, content,
           department, owner) -> Document:
    name = safe_filename(filename)
    extension = os.path.splitext(name)[1].lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise ValidationError(f"Unsupported file type: {extension or 'none'}")
    if len(content) > settings.max_upload_mb * 1024 * 1024:
        raise ValidationError("File is larger than the upload limit")
    if not department.strip():
        raise ValidationError("Department is required")

    sections = parse_pdf(content) if extension == ".pdf" else parse_markdown(content)
    if not sections:
        raise ValidationError("No readable text found in the file")

    document = Document(filename=name, department=department.strip(), owner=owner)
    chunks = build_chunks(
        document, sections, settings.chunk_max_chars, settings.chunk_overlap_chars
    )
    for chunk in chunks:
        chunk.embedding = embedder.embed(chunk.section + " " + chunk.text)
    repository.add_document(document, chunks)
    return document
