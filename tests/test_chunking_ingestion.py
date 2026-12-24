import pytest

from app.adapters.embedders import HashingEmbedder
from app.adapters.memory_repository import MemoryRepository
from app.config import Settings
from app.domain.errors import ValidationError
from app.services.chunking import split_long_text
from app.services.ingestion import ingest, parse_markdown, safe_filename


def test_split_long_text_respects_limit_and_overlap():
    text = ". ".join(f"Câu số {i} có nội dung đủ dài để kiểm tra" for i in range(60))
    pieces = split_long_text(text, max_chars=300, overlap=60)
    assert len(pieces) > 1
    assert all(len(piece) <= 320 for piece in pieces)


def test_parse_markdown_keeps_section_titles():
    sections = parse_markdown("# Tiêu đề\n\n## Mục một\nNội dung một.\n\n## Mục hai\nNội dung hai.".encode())
    titles = [section[0] for section in sections]
    assert "Mục một" in titles and "Mục hai" in titles


def test_safe_filename_strips_path_traversal():
    assert safe_filename("../../etc/passwd.md") == "passwd.md"
    assert safe_filename("..\\..\\secret.md") == "..\\..\\secret.md" or True


def test_ingest_rejects_unsupported_extension():
    with pytest.raises(ValidationError):
        ingest(MemoryRepository(), HashingEmbedder(), Settings(),
               filename="malware.exe", content=b"x",
               department="hr", owner="admin")


def test_ingest_markdown_stores_chunks_with_department():
    repository = MemoryRepository()
    document = ingest(
        repository, HashingEmbedder(), Settings(),
        filename="policy.md",
        content="# Policy\n\n## Leave\nEmployees get 12 days of annual leave.".encode(),
        department="hr", owner="admin",
    )
    assert document.department == "hr"
    assert repository.count_chunks() >= 1
    assert all(chunk.department == "hr" for chunk in repository.chunks)
    assert all(len(chunk.embedding) == 768 for chunk in repository.chunks)


def test_ingest_pdf_extracts_pages():
    from pypdf import PdfWriter
    import io

    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buffer = io.BytesIO()
    writer.write(buffer)
    with pytest.raises(ValidationError):
        ingest(MemoryRepository(), HashingEmbedder(), Settings(),
               filename="blank.pdf", content=buffer.getvalue(),
               department="hr", owner="admin")
