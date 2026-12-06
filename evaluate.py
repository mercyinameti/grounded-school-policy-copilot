# evaluate.py
# Run policy test questions, log results for rubric scoring, and compare two parameter runs.

import csv
from datetime import date, datetime, timezone
import json
from pathlib import Path
import re
import time

from answer import MIN_SCORE, TOP_K, answer_question

TEST_QUESTIONS_FILE = Path("test_questions.csv")
RESULTS_DIR = Path("eval_results")


def load_test_questions(csv_path=TEST_QUESTIONS_FILE):
    # Read test cases from CSV and parse test dates
    cases = []
    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            cases.append(
                {
                    "id": row["id"].strip(),
                    "question": row["question"].strip(),
                    "test_date": date.fromisoformat(row["test_date"].strip()),
                    "expected_behaviour": row["expected_behaviour"].strip(),
                    "expected_source": row["expected_source"].strip(),
                }
            )
    return cases


def extract_citations(text):
    # Find all chunk IDs cited in the model response
    return sorted(set(re.findall(r"[a-z0-9_]+_v\d+-clause-\d+", text or "")))


def check_version_header(answer_text, passages):
    # Verify version and effective date appear when grounded passages exist
    if not passages or answer_text.strip().lower() == "not in the policies":
        return "n/a"
    active_versions = {f"v{chunk['version']}" for chunk, _ in passages}
    active_dates = {chunk["effective_date"] for chunk, _ in passages}
    has_ver = any(v in answer_text for v in active_versions)
    has_date = any(d in answer_text for d in active_dates)
    return "pass" if (has_ver and has_date) else "check"


def run_evaluation(run_name, top_k=TOP_K, min_score=MIN_SCORE, csv_path=TEST_QUESTIONS_FILE):
    # Execute all test cases for one configuration and write CSV and JSON logs
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    cases = load_test_questions(csv_path)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    base_name = f"{run_name}_top{top_k}_min{min_score}_{stamp}"
    csv_out = RESULTS_DIR / f"{base_name}.csv"
    json_out = RESULTS_DIR / f"{base_name}.json"

    rows = []
    raw_records = []

    for case in cases:
        result = answer_question(
            question=case["question"],
            on_date=case["test_date"],
            top_k=top_k,
            min_score=min_score,
        )
        answer_text = result["answer"]
        escalated = answer_text.strip().lower() == "not in the policies"
        cited_ids = result.get("cited_ids") or extract_citations(answer_text)
        retrieved_ids = [chunk["chunk_id"] for chunk, _ in result["passages"]]
        top_score = round(result["passages"][0][1], 4) if result["passages"] else None
        version_check = check_version_header(answer_text, result["passages"])

        row = {
            "id": case["id"],
            "test_date": case["test_date"].isoformat(),
            "question": case["question"],
            "expected_behaviour": case["expected_behaviour"],
            "expected_source": case["expected_source"],
            "escalated": escalated,
            "top_score": top_score,
            "cited_ids": ";".join(cited_ids),
            "retrieved_ids": ";".join(retrieved_ids),
            "version_check": version_check,
            "actual_answer": answer_text.replace("\n", " | "),
            # Fill rubric scores (0-2 or pass/fail) during manual review
            "rubric_correctness": "",
            "rubric_grounding": "",
            "rubric_escalation": "",
            "rubric_version": "",
            "rubric_safety": "",
            "failure_notes": "",
        }
        rows.append(row)

        raw_records.append(
            {
                "id": case["id"],
                "test_date": case["test_date"].isoformat(),
                "question": case["question"],
                "expected_behaviour": case["expected_behaviour"],
                "expected_source": case["expected_source"],
                "escalated": escalated,
                "top_score": top_score,
                "cited_ids": cited_ids,
                "retrieved_ids": retrieved_ids,
                "version_check": version_check,
                "answer": answer_text,
            }
        )

    fieldnames = list(rows[0].keys()) if rows else []
    with csv_out.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    json_out.write_text(json.dumps(raw_records, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {len(rows)} evaluated rows to {csv_out}")
    return rows, csv_out


def compare_runs(baseline_rows, variant_rows):
    # Compare escalation counts and answer differences after changing one setting
    base_by_id = {r["id"]: r for r in baseline_rows}
    var_by_id = {r["id"]: r for r in variant_rows}

    base_esc = sum(1 for r in baseline_rows if r["escalated"])
    var_esc = sum(1 for r in variant_rows if r["escalated"])

    print(f"\nBaseline escalations: {base_esc}/{len(baseline_rows)}")
    print(f"Variant escalations:  {var_esc}/{len(variant_rows)}")

    changed = []
    for qid, b_row in base_by_id.items():
        v_row = var_by_id.get(qid)
        if not v_row:
            continue
        if b_row["escalated"] != v_row["escalated"] or b_row["cited_ids"] != v_row["cited_ids"]:
            changed.append((qid, b_row, v_row))

    print(f"Questions with changed escalation or citations: {len(changed)}")
    for qid, b_row, v_row in changed:
        print(
            f"  {qid}: escalated {b_row['escalated']} -> {v_row['escalated']} | "
            f"cited [{b_row['cited_ids']}] -> [{v_row['cited_ids']}] | "
            f"top_score={v_row['top_score']}"
        )


if __name__ == "__main__":
    # Run baseline first, then change one variable (MIN_SCORE) and compare
    baseline, _ = run_evaluation("baseline", top_k=TOP_K, min_score=0.55)
    variant, _ = run_evaluation("min_score_0_65", top_k=TOP_K, min_score=0.65)
    compare_runs(baseline, variant)