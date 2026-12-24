"""Chat model adapters: Ollama when available, extractive fallback offline.

Both receive only the retrieved, permission-filtered chunks. The model can
never see a document the user is not allowed to read, because filtering
already happened inside retrieval.
"""

import re

from app.domain.errors import ModelUnavailableError
from app.services.text import tokenize

PROMPT_TEMPLATE = """You answer questions using ONLY the context below.
If the context does not contain the answer, say you cannot find it in the documents.
Cite every claim with its source in the form [filename - section].

Context:
{context}

Question: {question}
Answer in the language of the question."""


def build_context(retrieved: list) -> str:
    blocks = []
    for item in retrieved:
        chunk = item.chunk
        blocks.append(f"[{chunk.filename} - {chunk.section}]\n{chunk.text}")
    return "\n\n".join(blocks)


class OllamaChatModel:
    name = "ollama"

    def __init__(self, base_url: str, model: str):
        self.base_url = base_url.rstrip("/")
        self.model = model

    def answer(self, question: str, retrieved: list) -> str:
        import httpx

        prompt = PROMPT_TEMPLATE.format(
            context=build_context(retrieved), question=question
        )
        try:
            response = httpx.post(
                f"{self.base_url}/api/generate",
                json={"model": self.model, "prompt": prompt, "stream": False},
                timeout=120,
            )
            response.raise_for_status()
            return response.json()["response"].strip()
        except Exception as exc:
            raise ModelUnavailableError(f"Ollama chat unavailable: {exc}")


class ExtractiveChatModel:
    """Offline fallback: quote the most relevant sentences with citations.

    It cannot invent text, which makes it a safe degradation mode and a
    deterministic engine for tests and evaluation.
    """

    name = "extractive-fallback"

    def answer(self, question: str, retrieved: list) -> str:
        question_tokens = set(tokenize(question))
        scored = []
        for item in retrieved:
            chunk = item.chunk
            for sentence in re.split(r"(?<=[.!?])\s+", chunk.text):
                sentence = sentence.strip()
                if len(sentence) < 15:
                    continue
                overlap = len(question_tokens & set(tokenize(sentence)))
                if overlap:
                    scored.append((overlap, item.score, sentence, chunk))
        scored.sort(key=lambda row: (row[0], row[1]), reverse=True)

        lines = []
        seen = set()
        for _, _, sentence, chunk in scored[:3]:
            if sentence in seen:
                continue
            seen.add(sentence)
            lines.append(f"{sentence} [{chunk.filename} - {chunk.section}]")
        if not lines and retrieved:
            top = retrieved[0].chunk
            lines.append(f"{top.text[:300]} [{top.filename} - {top.section}]")
        return "\n".join(lines)
