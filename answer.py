# answer.py
# Retrieves date-eligible policy clauses above a score threshold, generates grounded answers,
# and escalates when the answer is not supported by retrieved clauses.

from datetime import date, datetime, timezone
import json
import os
from pathlib import Path
import re

from dotenv import load_dotenv
from google import genai
from google.genai import types
import numpy as np

from version_filter import eligible_chunks, load_chunks

load_dotenv()

EMBED_MODEL = "gemini-embedding-001"
ANSWER_MODEL = "gemini-3.5-flash-lite"
TOP_K = 3
MIN_SCORE = 0.55
ESCALATION_TEXT = "not in the policies"
ESCALATIONS_FILE = Path("escalations.jsonl")
CITATION_PATTERN = re.compile(r"[a-z0-9_]+_v\d+-clause-\d+")

SYSTEM_INSTRUCTION = """You are a school policy assistant.
Answer only from the provided policy clauses. Do not use outside knowledge or guess.
Cite the exact chunk_id in square brackets, such as [late_fee_policy_v2-clause-1], for every claim.
Include the policy version and effective date in your answer.
If the provided clauses do not answer the question, reply with exactly: not in the policies"""

client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY"),
    http_options=types.HttpOptions(timeout=20000),
)

CHUNKS = load_chunks()
_DOC_EMBED_CACHE = {}


def embed_texts(texts, task_type):
    # Request embeddings from Gemini and normalize vectors to unit length
    response = client.models.embed_content(
        model=EMBED_MODEL,
        contents=texts,
        config=types.EmbedContentConfig(task_type=task_type),
    )
    vectors = np.array([e.values for e in response.embeddings], dtype=np.float32)
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    return vectors / np.clip(norms, a_min=1e-12, a_max=None)


def get_doc_vectors(active_chunks):
    # Reuse document embeddings for the same set of active chunks and texts within the process
    cache_key = tuple((c["chunk_id"], c["text"]) for c in active_chunks)
    if cache_key not in _DOC_EMBED_CACHE:
        _DOC_EMBED_CACHE[cache_key] = embed_texts(
            [c["text"] for c in active_chunks],
            "RETRIEVAL_DOCUMENT",
        )
    return _DOC_EMBED_CACHE[cache_key]


def retrieve_passages(question, on_date, top_k=TOP_K, min_score=MIN_SCORE):
    # Keep only chunks in force on on_date, then score them against the question
    active_chunks = eligible_chunks(CHUNKS, on_date)
    if not active_chunks:
        return []

    doc_vectors = get_doc_vectors(active_chunks)
    query_vector = embed_texts([question], "RETRIEVAL_QUERY")[0]
    scores = doc_vectors @ query_vector

    qualified = [
        (active_chunks[i], float(scores[i]))
        for i in range(len(active_chunks))
        if float(scores[i]) >= min_score
    ]
    qualified.sort(key=lambda item: item[1], reverse=True)
    return qualified[:top_k]


def is_escalation_reply(text):
    # Treat a reply as an escalation when it matches the required phrase, ignoring case, spacing and punctuation
    cleaned = re.sub(r"[^a-z ]", "", text.lower())
    cleaned = " ".join(cleaned.split())
    return cleaned == ESCALATION_TEXT


def log_escalation(question, on_date, reason, top_score=None):
    # Append unanswered or unsupported questions to the escalation log with a UTC timestamp
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "question": question,
        "effective_as_of": on_date.isoformat(),
        "reason": reason,
        "top_score": round(top_score, 4) if top_score is not None else None,
    }
    with ESCALATIONS_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def build_prompt(question, on_date, passages):
    # Format qualified clauses and metadata into the prompt context
    formatted_clauses = []
    for chunk, score in passages:
        formatted_clauses.append(
            f"[{chunk['chunk_id']}] ({chunk['document']}, v{chunk['version']}, "
            f"effective {chunk['effective_date']}, score={score:.4f}): {chunk['text']}"
        )
    clauses_block = "\n".join(formatted_clauses)
    return (
        f"As of date: {on_date.isoformat()}\n"
        f"Question: {question}\n\n"
        f"Policy clauses:\n{clauses_block}"
    )


def escalation_result(passages=None, uncited_ids=None):
    # Build the standard escalation response
    return {
        "answer": ESCALATION_TEXT,
        "passages": passages or [],
        "cited_ids": [],
        "uncited_ids": sorted(uncited_ids or []),
    }


def answer_question(question, on_date, top_k=TOP_K, min_score=MIN_SCORE):
    # Retrieve clauses at or above min_score; escalate if none qualify
    passages = retrieve_passages(question, on_date, top_k=top_k, min_score=min_score)
    if not passages:
        log_escalation(question, on_date, "no_qualified_chunks")
        return escalation_result()

    top_score = passages[0][1]

    response = client.models.generate_content(
        model=ANSWER_MODEL,
        contents=build_prompt(question, on_date, passages),
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            temperature=0,
        ),
    )
    answer_text = (response.text or "").strip()

    # Escalate when the model reports that the clauses do not answer the question
    if is_escalation_reply(answer_text):
        log_escalation(question, on_date, "not_covered_by_clauses", top_score=top_score)
        return escalation_result(passages=passages)

    # Require at least one citation, and require every citation to be a retrieved clause
    retrieved_ids = {chunk["chunk_id"] for chunk, _ in passages}
    cited_ids = set(CITATION_PATTERN.findall(answer_text))
    uncited_ids = cited_ids - retrieved_ids

    if not cited_ids or uncited_ids:
        log_escalation(question, on_date, "ungrounded_answer", top_score=top_score)
        return escalation_result(passages=passages, uncited_ids=uncited_ids)

    return {
        "answer": answer_text,
        "passages": passages,
        "cited_ids": sorted(cited_ids),
        "uncited_ids": [],
    }


if __name__ == "__main__":
    # Run sample checks across grounded, versioned, and out-of-policy questions
    samples = [
        ("How much is the late fee per week?", date(2026, 12, 15)),
        ("How much is the late fee per week?", date(2027, 2, 10)),
        ("Can I pay my fees in instalments?", date(2027, 2, 10)),
    ]
    for q, d in samples:
        result = answer_question(q, d)
        print(f"Date: {d} | Question: {q}")
        print(result["answer"])
        print("Cited:", result["cited_ids"] or "none")
        print("Cited but not retrieved:", result["uncited_ids"] or "none")
        print("-" * 50)