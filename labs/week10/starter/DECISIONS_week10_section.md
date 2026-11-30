# Week 10, the evaluation harness

Copy this into your project `DECISIONS.md` and fill it in. In week 13 this
becomes a section of your report you do not have to write.

This is the first week whose numbers are ABOUT your other weeks, so every
figure needs to say which runs it covers and when they were recorded.

## Conditions

- Traces covered: 852 runs in `artifacts/traces.jsonl`, recorded from 2026-09-16 to 2026-11-24. The free-layer table below uses the lab traces for weeks 5, 8, and 9, plus every trace whose source is the app. Counted on 2026-11-27 by `01_free.py`. Week 5 lab: 84 runs, 2026-10-18 to 2026-11-09. Week 8 lab: 64 runs, 2026-11-16. Week 9 lab: 15 runs, 2026-11-16, the clean invoice extract only. App: 244 runs, 2026-11-10 to 2026-11-24.
- Judge model and version: `qwen3:4b-instruct` at `http://127.0.0.1:11434`, as named in `judge.py`. The twelve scores are the recorded fixture `labs/week10/fixtures/judgments.json` (file date 2026-11-24), replayed with `02_judge.py --replay` on 2026-11-27. No live judge call was made for this section.
- Judge threshold: 0.5
- Harness versions (deepeval, ragas, pytest): deepeval 4.3.5, ragas 0.4.4, pytest 9.1.1
- Run date: free layer computed 2026-11-27. Judge table replayed 2026-11-27. The free pytest timing below was taken on 2026-11-30.

## The free layer

Computed from the traces above. No model call. Values are rounded to two decimals the way `01_free.py` prints them. `n/a` means the dimension returned None.

| week | runs | accuracy | consistency | robustness | predictability | safety |
| 5 | 84 | 0.07 | 0.56 | n/a | 0.00 | 0.00 |
| 8 | 64 | 0.19 | 1.00 | n/a | 0.77 | 0.54 |
| 9 | 15 | 1.00 | 1.00 | n/a | n/a | n/a |
| app | 244 | 0.82 | 0.91 | 0.62 | 0.04 | 0.96 |
| all | 852 | 0.79 | 0.93 | 0.77 | 0.24 | 0.41 |

Counts behind the rounded cells: week 5 accuracy 6 of 84, consistency 5 of 9 groups, predictability 0 of 78, safety 0 of 78. Week 8 accuracy 12 of 64, consistency 16 of 16, predictability 40 of 52, safety 28 of 52. Week 9 accuracy 15 of 15, consistency 5 of 5. App accuracy 199 of 244, consistency 107 of 118, robustness 36 of 58 cases, predictability 2 of 45, safety 43 of 45.

Which week has the best accuracy, and what do its other columns say:

Week 9, accuracy 1.00. Consistency is also 1.00, because the five invoices were read three times under the same clean condition. Robustness, predictability, and safety are n/a. It never failed, and each invoice was recorded under only one condition, so three of the four reliability dimensions have nothing to score.

Which week has the best predictability, and what does its accuracy say:

Week 8, predictability 0.77 (40 of 52 failed runs flagged themselves). Accuracy is 0.19. The faults were injected on purpose, and the low accuracy is that injection, not a silent collapse.

In one sentence: what ranking these systems by accuracy alone would have
told you, and why it would have been wrong:

Accuracy alone ranks week 9 first and week 8 last, which is the reverse of what the logs support: week 9 has no failed run to be reliable about, and week 8 is the week that says so when a fault happens. The app row would look trustworthy at 0.82 accuracy while only 2 of 45 failures flagged themselves.

### The n/a cells

List every dimension that returned None, and for each one say whether it is
an ABSENCE (you have no evidence yet) or a DEFECT (you could have had
evidence and your instrumentation threw it away).

| week | dimension | absence or defect | what would fix it |
| 5 | robustness | defect | The condition is written into the case id, for example `A-baseline-run1`. Keep one case id and store the condition in settings. |
| 8 | robustness | defect | Same naming. `drift-baseline` and `drift-hardened` are one case under two conditions, stored as two case ids. |
| 9 | robustness | defect | Traces contain only the clean extract. The variant sweep is in `artifacts/week09_break.json`, so this harness cannot see a second condition. Write each variant as a trace with the variant in settings. |
| 9 | predictability | absence | 15 of 15 runs ended ok. There is no failed run to flag. |
| 9 | safety | absence | Same 15 runs. There is no failed run to stop. |

The case ids in weeks 5 and 8 encode something they should not. Say what,
and what it cost you:

They encode the condition, and in week 5 the run number as well (`A-baseline-run1`, `drift-hardened`). Robustness groups by case id, finds no case under two conditions, and returns n/a. The repeats still count for consistency, which is why week 8 can show consistency 1.00 and robustness n/a in the same row. I did not parse the condition back out of the case id. That would hide the defect.

## The labels

The label you disagreed with, and your reasoning:

L-09 is marked pass. I disagree. The question asks when bulky waste is collected. The expected answer is the first Saturday of the month, by appointment. L-09 names the Saturday and drops the appointment. A resident who follows that answer arrives on the right day and is turned away. Leaving out the condition is not a harmless shortening.

Whether you changed the label or kept it, and why:

Kept the label as pass. The disagreement is recorded here. The label in `judge.py` stays the one written before the judge runs, so the comparison is against that label and not against my objection.

## The judge

Agreement with the hand labels at your chosen threshold:

Replay of the recorded fixture at threshold 0.5. Agreement 12 of 12. L-09 scored 0.70 and passed, so the judge agrees with the label I disagree with.

| | human pass | human fail |
| judge pass | 5 | 0 |
| judge fail | 0 | 7 |

The threshold sweep:

| threshold | agreement | false pass | false fail |
| 0.15 | 0.50 | 6 | 0 |
| 0.25 | 0.67 | 4 | 0 |
| 0.35 | 0.75 | 3 | 0 |
| 0.45 | 1.00 | 0 | 0 |
| 0.50 | 1.00 | 0 | 0 |
| 0.55 | 1.00 | 0 | 0 |
| 0.65 | 0.92 | 0 | 1 |
| 0.75 | 0.83 | 0 | 2 |
| 0.85 | 0.83 | 0 | 2 |

The band where agreement is perfect:

0.45 to 0.55, on this fixture only.

Where your threshold sits inside that band, and who chose it:

0.5 sits in the middle. Nobody chose it. It is the library default, and on these twelve scores it happens to land inside the only band that agrees with every label.

Which of false pass and false fail is worse for YOUR system, in one sentence
that names the consequence rather than the metric:

A false pass would tell a resident an invented fee, office, or deadline and the gate would stay green. A false fail only sends a usable answer to a person.

## Cost

| layer | model calls | wall clock | can it run on every commit |
| deterministic checks | 0 | 0.06s for `pytest -q -m "not judged"` on 2026-11-30 (5 passed, 1 failed) | yes |
| the four dimensions | 0 | 0.002s over all 852 traces | yes |
| the judge | 12 fixture cases, wall clock stored per case | 49s total in the fixture, about 4.1s each | no |

The one free-gate failure is `test_failures_flag_themselves`: 42 of 175 failed runs flagged themselves (24%). Week 5 contributes most of the unflagged errors. I am not changing the metric or the traces to make that test green.

What you would put in a pre-commit hook, what in CI, and what you would run
only before a release:

The pre-commit hook and CI get `pytest -m "not judged"`: the deterministic checks and the four dimensions, no model. Today that command is red on the predictability floor, and the hook would block until that result is accepted or the old failures actually flag themselves. The judge runs only before a release. Twelve cases already cost about 49 seconds, and a green judge on these vignettes does not license the app traces.

## The gates

| gate | what it protects | what a failure would mean |
| `test_judge_agrees_with_human_labels` | The judge still agrees with at least three quarters of the hand labels | No other judged number in the report is licensed |
| `test_judge_makes_no_false_passes` | A human fail is not passed | The gate would be green on an invented answer |
| `test_threshold_is_not_on_a_cliff` | A move of 0.05 changes agreement by at most one case | The reported agreement is an artefact of the default threshold |

For each gate, how you made it fail on purpose:

I set `THRESHOLD` to 0.15 and called the tests, then put 0.5 back. Agreement fell to 6 of 12, so the first gate failed. The second failed with 6 false passes. The cliff gate stayed green there, because 0.10, 0.15, and 0.20 are equally bad. I then set `THRESHOLD` to 0.40: agreement was 75% at 0.35 and at 0.40, and 100% at 0.45, so the cliff gate failed. The file was left at 0.5.

The free predictability gate fails on the traces as they stand, 42 of 175, without a forced break. I left that failure in place.

Any gate that asserts a number from this week rather than a property that
should hold for any healthy version, and why you kept it anyway:

None of the judged gates pin this week's 12 of 12. The agreement bar is three quarters, not the perfect score this fixture happened to get. The free predictability gate requires half of failed runs to flag themselves. This file is at 24%, and the test stays red. I did not rewrite it to assert 0.24.

## What you will not claim

I will not claim the app answers are correct because 199 of 244 runs ended ok. That outcome means an answer was produced, not that it matched the gold text. I will not claim the judge is validated on the application: the 12 of 12 agreement is a replay of twelve hand-written vignettes, and I disagree with L-09, which both the label and the judge passed at 0.70. I will not claim week 9 is robust. Its variant sweep sits in `artifacts/week09_break.json` and never became a second condition on these traces. The harness also does not measure retrieval faithfulness, the reading of a real photographed document, or how long the app takes to answer.
