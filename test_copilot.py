# test_copilot.py
# Test grounded answers, escalation behavior, version selection, and input validation.

from fastapi.testclient import TestClient
import pytest

import api

client = TestClient(api.app)


def test_grounded_answer_flow(monkeypatch):
    # Return a mocked grounded response with a valid chunk citation
    def fake_answer_question(question, on_date, top_k=3, min_score=0.55):
        return {
            "answer": "Policy Version: v2\nEffective Date: 2027-02-01\n\nThe late fee is 3,000 naira per week [late_fee_policy_v2-clause-1].",
            "passages": [
                (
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
            ],
            "cited_ids": ["late_fee_policy_v2-clause-1"],
            "uncited_ids": [],
        }

    monkeypatch.setattr(api, "answer_question", fake_answer_question)

    # Send a valid policy question and verify grounded fields
    response = client.post(
        "/ask",
        json={"question": "How much is the late fee per week?", "test_date": "2027-02-10"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["escalated"] is False
    assert "3,000 naira" in data["answer"]
    assert data["cited_ids"] == ["late_fee_policy_v2-clause-1"]
    assert data["uncited_ids"] == []


def test_escalation_flow(monkeypatch):
    # Return an out-of-policy fallback response
    def fake_escalate(question, on_date, top_k=3, min_score=0.55):
        return {
            "answer": "not in the policies",
            "passages": [],
            "cited_ids": [],
            "uncited_ids": [],
        }

    monkeypatch.setattr(api, "answer_question", fake_escalate)

    # Send an unsupported policy question and verify escalation flag
    response = client.post(
        "/ask",
        json={"question": "Can I pay my fees in instalments?", "test_date": "2027-02-10"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["answer"] == "not in the policies"
    assert data["escalated"] is True


def test_version_choice_by_date(monkeypatch):
    # Return version 1 on December 15, 2026 and version 2 on February 10, 2027
    def fake_versioned_answer(question, on_date, top_k=3, min_score=0.55):
        if str(on_date) < "2027-02-01":
            return {
                "answer": "Policy Version: v1\nEffective Date: 2026-12-01\n\nLate fee is 2,000 naira per week [late_fee_policy_v1-clause-1].",
                "passages": [],
                "cited_ids": ["late_fee_policy_v1-clause-1"],
                "uncited_ids": [],
            }
        return {
            "answer": "Policy Version: v2\nEffective Date: 2027-02-01\n\nLate fee is 3,000 naira per week [late_fee_policy_v2-clause-1].",
            "passages": [],
            "cited_ids": ["late_fee_policy_v2-clause-1"],
            "uncited_ids": [],
        }

    monkeypatch.setattr(api, "answer_question", fake_versioned_answer)

    # Check pre-v2 date
    r_v1 = client.post(
        "/ask",
        json={"question": "How much is the late fee per week?", "test_date": "2026-12-15"},
    )
    assert r_v1.status_code == 200
    assert "2,000 naira" in r_v1.json()["answer"]
    assert r_v1.json()["cited_ids"] == ["late_fee_policy_v1-clause-1"]

    # Check post-v2 date
    r_v2 = client.post(
        "/ask",
        json={"question": "How much is the late fee per week?", "test_date": "2027-02-10"},
    )
    assert r_v2.status_code == 200
    assert "3,000 naira" in r_v2.json()["answer"]
    assert r_v2.json()["cited_ids"] == ["late_fee_policy_v2-clause-1"]


def test_invalid_input_validation():
    # Send whitespace-only question and expect 422 validation error
    blank_resp = client.post(
        "/ask",
        json={"question": "   ", "test_date": "2027-02-10"},
    )
    assert blank_resp.status_code == 422

    # Send malformed date and expect 422 validation error
    bad_date_resp = client.post(
        "/ask",
        json={"question": "How much is the late fee per week?", "test_date": "not-a-date"},
    )
    assert bad_date_resp.status_code == 422


@pytest.mark.integration
def test_live_pipeline_end_to_end():
    # Run a live check against real embeddings and Gemini
    resp = client.post(
        "/ask",
        json={"question": "How much is the late fee per week?", "test_date": "2027-02-10"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["escalated"] is False
    assert "3,000 naira" in data["answer"]