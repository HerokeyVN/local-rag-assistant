"""Text normalization shared by embedding and extractive answering."""

import re
import unicodedata

STOPWORDS = {
    "la", "cua", "va", "cho", "trong", "duoc", "khong", "co", "cac",
    "mot", "nhung", "thi", "de", "voi", "khi", "nao", "gi", "bao",
    "nhieu", "the", "hay", "hoac", "neu", "da", "se", "bi", "o",
    "the", "a", "an", "is", "are", "of", "to", "in", "for",
}


def strip_accents(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text)
    plain = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return plain.replace("đ", "d").replace("Đ", "D")


def tokenize(text: str) -> list:
    words = re.findall(r"[a-z0-9]+", strip_accents(text.lower()))
    return [word for word in words if word not in STOPWORDS and len(word) > 1]
