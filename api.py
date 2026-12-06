# api.py
# Expose grounded policy Q&A and escalation status through a FastAPI endpoint.

from datetime import date, datetime, timezone
from typing import Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, field_validator

from answer import MIN_SCORE, TOP_K, answer_question
from version_filter import load_chunks

app = FastAPI(
    title="Grounded School Policy Copilot API",
    description="Answers school policy questions strictly from date-eligible policy clauses.",
    version="0.2.0",
)

CHUNKS_CACHE = load_chunks()


class AskRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=500, description="Policy question to answer.")
    test_date: Optional[date] = Field(default=None, description="Effective evaluation date (YYYY-MM-DD).")
    top_k: int = Field(default=TOP_K, ge=1, le=5, description="Maximum number of policy chunks to retrieve.")
    min_score: float = Field(default=MIN_SCORE, ge=0.0, le=1.0, description="Minimum cosine similarity threshold.")

    @field_validator("question")
    @classmethod
    def validate_question_not_blank(cls, value: str) -> str:
        # Strip surrounding whitespace and reject blank inputs
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Question cannot be empty or whitespace only.")
        return cleaned


class SourceChunk(BaseModel):
    chunk_id: str
    document: str
    version: int
    effective_date: str
    clause: int
    text: str
    score: float


class AskResponse(BaseModel):
    question: str
    effective_as_of: str
    answer: str
    escalated: bool
    cited_ids: list[str]
    uncited_ids: list[str]
    sources: list[SourceChunk]
    timestamp: str


@app.get("/health")
def health_check():
    # Return service health and count of loaded policy chunks
    return {"status": "ok", "loaded_chunks": len(CHUNKS_CACHE)}


@app.post("/ask", response_model=AskResponse)
def ask_policy(payload: AskRequest):
    # Resolve target evaluation date and run grounded answering pipeline
    eval_date = payload.test_date or date.today()
    try:
        result = answer_question(
            question=payload.question,
            on_date=eval_date,
            top_k=payload.top_k,
            min_score=payload.min_score,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Answering error: {exc}") from exc

    answer_text = result["answer"]
    escalated = answer_text.strip().lower() == "not in the policies"

    # Format retrieved passages into response source items
    sources = [
        SourceChunk(
            chunk_id=chunk["chunk_id"],
            document=chunk["document"],
            version=chunk["version"],
            effective_date=chunk["effective_date"],
            clause=chunk["clause"],
            text=chunk["text"],
            score=round(score, 4),
        )
        for chunk, score in result["passages"]
    ]

    return AskResponse(
        question=payload.question,
        effective_as_of=eval_date.isoformat(),
        answer=answer_text,
        escalated=escalated,
        cited_ids=result["cited_ids"],
        uncited_ids=result["uncited_ids"],
        sources=sources,
        timestamp=datetime.now(timezone.utc).isoformat(),
    )