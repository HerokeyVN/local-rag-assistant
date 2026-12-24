"""Measure retrieval quality on a fixed question set.

Two numbers matter: cited-source accuracy for answerable questions, and
correct-refusal rate for out-of-scope and permission-trap questions.
"""

import json

from app.services.answering import answer_question


def run_evaluation(repository, embedder, chat_model, fallback_chat,
                   settings, questions_path: str, users: dict) -> dict:
    with open(questions_path, encoding="utf-8") as handle:
        questions = json.load(handle)

    answerable = [q for q in questions if q["expected_source"]]
    refusals = [q for q in questions if not q["expected_source"]]
    source_hits = 0
    refusal_hits = 0
    failures = []

    for item in questions:
        user = users[item["user"]]
        result = answer_question(
            repository, embedder, chat_model, fallback_chat, settings,
            user=user, question=item["question"],
        )
        if item["expected_source"]:
            cited = [citation.filename for citation in result.citations]
            if item["expected_source"] in cited and not result.refused:
                source_hits += 1
            else:
                failures.append({"id": item["id"], "cited": cited,
                                 "refused": result.refused})
        else:
            if result.refused:
                refusal_hits += 1
            else:
                failures.append({"id": item["id"], "cited": [
                    c.filename for c in result.citations], "refused": False})

    return {
        "total": len(questions),
        "answerable": len(answerable),
        "source_accuracy": round(source_hits / len(answerable), 4) if answerable else 0,
        "refusal_total": len(refusals),
        "refusal_accuracy": round(refusal_hits / len(refusals), 4) if refusals else 0,
        "failures": failures,
    }
