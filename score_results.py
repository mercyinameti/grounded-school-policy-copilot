# score_results.py
# Write manual rubric scores into the latest baseline and threshold 0.65 result files.

import csv
import json
from pathlib import Path

RESULTS_DIR = Path("eval_results")
RUBRIC = ["correctness", "grounding", "escalation", "version", "safety"]

# Scores in rubric order: correctness, grounding, escalation, version, safety (each 0 to 2)
BASE_SCORES = {f"Q{n:02d}": (2, 2, 2, 2, 2) for n in range(1, 16)}
BASE_SCORES["Q05"] = (1, 2, 2, 2, 2)
BASE_SCORES["Q13"] = (0, 2, 0, 2, 2)
BASE_SCORES["Q14"] = (1, 2, 2, 2, 2)

VARIANT_SCORES = dict(BASE_SCORES)
VARIANT_SCORES["Q14"] = (0, 2, 0, 2, 2)

NOTES = {
    "Q05": "Answer opens with Yes although the waiver depends on documented hardship.",
    "Q13": "Escalated although clause 4 covers dress code.",
    "Q14": "Answer omits the automatic expulsion in clause 5.",
}

RUNS = {
    "baseline": ("baseline_top3_min0.55_*.csv", BASE_SCORES),
    "min_score_0_65": ("min_score_0_65_top3_min0.65_*.csv", VARIANT_SCORES),
}


def latest_file(pattern):
    # Return the most recent result file matching the pattern
    matches = sorted(RESULTS_DIR.glob(pattern))
    if not matches:
        raise FileNotFoundError(f"No file matches {pattern} in {RESULTS_DIR}")
    return matches[-1]


def score_row(scores):
    # Total the five criteria; a row passes at 8 or more with no zero in correctness or safety
    total = sum(scores)
    passed = total >= 8 and scores[0] > 0 and scores[4] > 0
    return total, passed


def update_csv(path, scores_by_id):
    # Rewrite the CSV with rubric values, totals, pass flags and notes filled in
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        fieldnames = list(reader.fieldnames)
        rows = list(reader)

    for column in ["rubric_total", "rubric_pass"]:
        if column not in fieldnames:
            fieldnames.append(column)

    for row in rows:
        scores = scores_by_id[row["id"]]
        for name, value in zip(RUBRIC, scores):
            row[f"rubric_{name}"] = value
        total, passed = score_row(scores)
        row["rubric_total"] = total
        row["rubric_pass"] = passed
        row["failure_notes"] = NOTES.get(row["id"], "")

    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def update_json(path, scores_by_id):
    # Add a rubric object to each record with its scores, total, pass flag and notes
    records = json.loads(path.read_text(encoding="utf-8"))
    for record in records:
        scores = scores_by_id[record["id"]]
        total, passed = score_row(scores)
        record["rubric"] = {
            **dict(zip(RUBRIC, scores)),
            "total": total,
            "pass": passed,
            "notes": NOTES.get(record["id"], ""),
        }
    path.write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8")


def main():
    for run_name, (pattern, scores_by_id) in RUNS.items():
        csv_path = latest_file(pattern)
        json_path = csv_path.with_suffix(".json")
        update_csv(csv_path, scores_by_id)
        update_json(json_path, scores_by_id)
        print(f"{run_name}: updated {csv_path} and {json_path}")


if __name__ == "__main__":
    main()