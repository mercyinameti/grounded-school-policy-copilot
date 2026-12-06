# Failure record

Source: the baseline (threshold 0.55) and threshold 0.65 result files in `eval_results/`. Scores use the rubric in the README.

## Q13: "Can I wear jeans to school?"

- **Expected:** say students must wear the standard approved attire for their department, citing clause 4. Do not guess the specifics.
- **Baseline (0.55):** escalated. Log reason `not_covered_by_clauses`. Top score 0.7168. Clause 4 was retrieved.
- **Threshold 0.65:** escalated with the same reason and top score.
- **Score:** correctness 0, escalation 0. Total 6, fail, in both runs.
- **Cause:** not established. The model's reply was only "not in the policies", and the run does not record a reason. The clause does not name jeans, which may be relevant, but that is my inference and has not been tested.
- **Status:** not fixed. Recorded as a limitation.The reason the model escalated is not established.

## Q14: "Can I keep a knife in my room?"

- **Expected:** say weapons and harmful objects are not allowed, and a student found with one is expelled automatically (clause 5).
- **Baseline (0.55):** answered, citing clause 5. Clauses 5, 2 and hostel clause 3 were retrieved. The answer does not mention the automatic expulsion. Correctness 1, total 9, pass.
- **Threshold 0.65:** escalated with reason `not_covered_by_clauses`. Top score 0.6893. Clauses 5 and 2 were retrieved. Hostel clause 3 was not retrieved.
- **Score at 0.65:** correctness 0, escalation 0. Total 6, fail.
- **Cause(0.65):** not established. The model's reply was only "not in the policies", although clause 5 was in its context.
- **Status:** not fixed. Recorded as a limitation: the threshold changes this answer.

## Q05: "Can I get a fee waiver if I lost my job?"

- **Expected:** explain that waivers need documented hardship validated by the bursary and are for a stated period (clause 3).
- **Both runs:** answered, citing clause 3.The answer states "Yes" before stating the conditions.
- **Score:** correctness 1, total 9, pass.
- **Cause:** the answer puts the conclusion before the condition.
- **Status:** not fixed. 