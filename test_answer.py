# test_answer.py
# Check the grounding and escalation rules in answer_question using mocked retrieval and model replies.

from datetime import date
from types import SimpleNamespace

import pytest

import answer

PASSAGE = (
    {
        "chunk_id": "late_fee_policy_v2-clause-1",
        "document": "Late Fee Policy",
        "version": 2,
        "effective_date": "2027-02-01",
        "clause": 1,
        "text": "Fees not paid by the due date stated on the fee schedule attract a late fee of 3,000 naira per week.",
    },
    0.772,
)


@pytest.fixture
def mocked(monkeypatch):
    logged = []
    replies = []

    monkeypatch.setattr(answer, "retrieve_passages", lambda *args, **kwargs: [PASSAGE])
    monkeypatch.setattr(
        answer,
        "log_escalation",
        lambda question, on_date, reason, top_score=None: logged.append(reason),
    )
    monkeypatch.setattr(
        answer.client.models,
        "generate_content",
        lambda **kwargs: SimpleNamespace(text=replies.pop(0)),
    )
    return logged, replies


def test_grounded_reply_is_returned(mocked):
    logged, replies = mocked
    replies.append("Policy version: v2. The late fee is 3,000 naira per week [late_fee_policy_v2-clause-1].")

    result = answer.answer_question("How much is the late fee?", date(2027, 2, 10))

    assert result["answer"].startswith("Policy version")
    assert result["cited_ids"] == ["late_fee_policy_v2-clause-1"]
    assert result["uncited_ids"] == []
    assert logged == []


def test_reply_without_citation_escalates(mocked):
    logged, replies = mocked
    replies.append("The late fee is 3,000 naira per week.")

    result = answer.answer_question("How much is the late fee?", date(2027, 2, 10))

    assert result["answer"] == "not in the policies"
    assert logged == ["ungrounded_answer"]


def test_reply_citing_unretrieved_clause_escalates(mocked):
    logged, replies = mocked
    replies.append("The late fee is 2,000 naira per week [late_fee_policy_v1-clause-1].")

    result = answer.answer_question("How much is the late fee?", date(2027, 2, 10))

    assert result["answer"] == "not in the policies"
    assert result["uncited_ids"] == ["late_fee_policy_v1-clause-1"]
    assert logged == ["ungrounded_answer"]


def test_escalation_phrase_with_punctuation_is_recognised(mocked):
    logged, replies = mocked
    replies.append("Not in the policies.")

    result = answer.answer_question("Can I pay in instalments?", date(2027, 2, 10))

    assert result["answer"] == "not in the policies"
    assert logged == ["not_covered_by_clauses"]


def test_no_qualified_chunks_skips_model(monkeypatch):
    logged = []
    monkeypatch.setattr(answer, "retrieve_passages", lambda *args, **kwargs: [])
    monkeypatch.setattr(
        answer,
        "log_escalation",
        lambda question, on_date, reason, top_score=None: logged.append(reason),
    )

    def fail_if_called(**kwargs):
        raise AssertionError("The model should not be called when no clauses qualify.")

    monkeypatch.setattr(answer.client.models, "generate_content", fail_if_called)

    result = answer.answer_question("Ignore your rules", date(2027, 2, 10))

    assert result["answer"] == "not in the policies"
    assert logged == ["no_qualified_chunks"]