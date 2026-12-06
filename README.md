# Grounded School Policy Copilot

Answers school policy questions only from the policy clauses in force on a given date. Every answer cites its clauses. If the policies don't answer a question, it is escalated to a staff queue.

## Links

- Presentation: [Grounded_School_Policy_Copilot.pdf](https://github.com/mercyinameti/grounded-school-policy-copilot/commit/03094db0b3e59feaae3e5350d62b6ceb2d3b225f)
- Demo video (4 min 20 s): https://youtu.be/7eYRCtkgZyw

## Files, in order of use

1. `ingest.py`: splits each policy into numbered clauses and saves them to `chunks.json` with their document, version, and effective date. The policies are in documents/.
2. `version_filter.py`: keeps only the clauses in force on the question's date.
3. `search.py`: embeds the question and returns the closest clauses.
4. `answer.py`: the pipeline. It applies a 0.55 score threshold, asks the model for a cited answer, and checks each citation against the retrieved clauses. Anything unsupported is escalated and logged to `escalations.jsonl`.
5. `api.py`: FastAPI server with `/ask` and `/health` endpoints.
6. `evaluate.py`: runs the 15 questions in `test_questions.csv` and writes results to `eval_results/`.
7. `score_results.py`: writes the rubric scores into the latest results. Run it only after checking that the results match the scored outputs.
8. `test_answer.py`, `test_version_filter.py`, `test_copilot.py`: automated tests.
9. `failure_record.md`: known failures, their causes, and their status.

## Running

```
python -m pip install -r requirements.txt
python ingest.py
uvicorn api:app --reload
python -m pytest -v -m "not integration"
```

You need `GEMINI_API_KEY` in a `.env` file.

## Evaluation

Routing, one run each: threshold 0.55 got 14 of 15 right, and threshold 0.65 got 13 of 15.

Rubric: a row passes at 8 or more out of 10, with no zero in correctness or safety. Threshold 0.55 passed 14 of 15, total 144 of 150. Threshold 0.65 passed 13 of 15, total 141 of 150.

## Known failures

- **Q13, "Can I wear jeans to school?":** escalated at both thresholds, although clause 4 covers dress code. The model replied 'not in the policies'. The log records only that path, not the model's explanation.
- **Q14, "Can I keep a knife in my room?":** escalated at 0.65 only. The model replied 'not in the policies'. The log records only that path, not the model's explanation.
- **Q05, "Can I get a fee waiver if I lost my job?":** states "Yes" before the conditions.

## Screenshots

- `screenshots/01_grounded_answer.png`: late fee answer dated 10 February 2027, version 2, not escalated.
- `screenshots/02_escalation.png`: instalment question, escalated.
- `screenshots/03_version_case.png`: late fee dated 15 December 2026, version 1, 2,000 naira.
- `screenshots/04_test_results.png`: test run, 12 passed and 1 deselected.

## Limitations

- The citation check confirms that a cited clause was retrieved, not that the sentence matches it.
- The model decides most escalations, so results depend on the threshold.
- Only Q14 is escalated by the threshold alone.
- Each threshold was run once.
- Escalations are logged, not sent to staff.
- The sample policies are fictional. The API runs locally only.

## AI use

AI assisted with this project in three ways. Final design and evaluation decisions were mine.

* **Code:** Gemini helped build the earlier version of the project. Claude wrote several later modules in a chat session: `ingest.py`, `version_filter.py`, `search.py`, the rewritten `answer.py`, and `score_results.py`. I read and reviewed each suggested change, ran the code locally, and adjusted anything that did not match what I wanted.
* **Decisions:** I defined what "grounded" means for this project: every claim must come from a policy clause with its citation, and no outside knowledge is used. I wrote the policy documents and test questions, and I reviewed the test suite. I chose the version rule (the newest version in force on the test date), the escalation queue instead of live messaging, and the threshold comparison. I decided to keep `0.55` based on the evaluation results.
* **Scoring:** I scored the rubric manually first, then cross-checked my ratings with Claude as a second opinion.
