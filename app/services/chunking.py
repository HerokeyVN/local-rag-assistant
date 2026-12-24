"""Split document sections into retrieval-sized chunks.

Chunks respect section boundaries first (a chunk never mixes two headings),
then split long sections by length with a small overlap so a sentence cut
at a boundary still appears whole in one of the neighbours.
"""

from app.domain.models import Chunk


def split_long_text(text: str, max_chars: int, overlap: int) -> list:
    text = " ".join(text.split())
    if len(text) <= max_chars:
        return [text] if text else []

    pieces = []
    start = 0
    while start < len(text):
        end = min(start + max_chars, len(text))
        if end < len(text):
            boundary = text.rfind(". ", start, end)
            if boundary > start + max_chars // 2:
                end = boundary + 1
        pieces.append(text[start:end].strip())
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return [piece for piece in pieces if piece]


def build_chunks(document, sections: list, max_chars: int, overlap: int) -> list:
    """sections: list of (section_title, page_or_None, text)."""
    chunks = []
    for section, page, text in sections:
        for piece in split_long_text(text, max_chars, overlap):
            chunks.append(
                Chunk(
                    document_id=document.id,
                    filename=document.filename,
                    department=document.department,
                    section=section,
                    page=page,
                    text=piece,
                )
            )
    return chunks
