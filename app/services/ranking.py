"""Hybrid ranking: vector similarity plus BM25 keyword score.

The vector score stays the gatekeeper for the refusal threshold, because
that threshold was calibrated on cosine scores. BM25 only re-orders the
candidate set, which helps exact terms (codes, names, numbers) that a
pure embedding search can rank too low.

BM25 statistics are computed over the permission-filtered candidate set
only, so document frequency never leaks information about chunks the
user may not read.
"""

import math
from collections import Counter

from app.services.text import tokenize

BM25_K1 = 1.5
BM25_B = 0.75


def bm25_scores(query_text: str, documents: list) -> list:
    """Return one BM25 score per document text, in input order."""
    query_tokens = tokenize(query_text)
    if not query_tokens or not documents:
        return [0.0] * len(documents)

    tokenized = [tokenize(document) for document in documents]
    lengths = [len(tokens) for tokens in tokenized]
    average_length = sum(lengths) / len(lengths) if lengths else 0.0
    if average_length == 0:
        return [0.0] * len(documents)

    document_frequency = Counter()
    for tokens in tokenized:
        document_frequency.update(set(tokens))

    total = len(documents)
    idf = {}
    for token in set(query_tokens):
        frequency = document_frequency.get(token, 0)
        idf[token] = math.log(
            1 + (total - frequency + 0.5) / (frequency + 0.5)
        )

    scores = []
    for tokens, length in zip(tokenized, lengths):
        counts = Counter(tokens)
        score = 0.0
        for token in query_tokens:
            count = counts.get(token, 0)
            if count == 0:
                continue
            denominator = count + BM25_K1 * (
                1 - BM25_B + BM25_B * length / average_length
            )
            score += idf[token] * count * (BM25_K1 + 1) / denominator
        scores.append(score)
    return scores


def hybrid_rank(retrieved: list, query_text: str,
                vector_weight: float = 0.65,
                keyword_weight: float = 0.35) -> list:
    """Re-order RetrievedChunk items by combined vector + BM25 score.

    Each item keeps its cosine score in ``score`` (the refusal threshold
    reads that field) and gains a ``rank_score`` used only for ordering.
    """
    if not retrieved or not query_text:
        for item in retrieved:
            item.rank_score = item.score
        return retrieved

    texts = [
        item.chunk.section + " " + item.chunk.text for item in retrieved
    ]
    keyword_scores = bm25_scores(query_text, texts)
    best_keyword = max(keyword_scores) if keyword_scores else 0.0

    for item, keyword_score in zip(retrieved, keyword_scores):
        normalized_keyword = (
            keyword_score / best_keyword if best_keyword > 0 else 0.0
        )
        item.rank_score = (
            vector_weight * max(item.score, 0.0)
            + keyword_weight * normalized_keyword
        )

    return sorted(retrieved, key=lambda item: item.rank_score, reverse=True)
