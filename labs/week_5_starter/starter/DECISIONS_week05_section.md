# Week 5: a planner, an executor, and a second agent

Copy this into your `DECISIONS.md` and fill it in.

---

## Week 5

**Run conditions.** model: qwen2.5:7b | framework: Pydantic AI 2.57.0 |
runs per architecture: 3 | served locally | date: 2026-10-19 |
table from: my own runs

### 1. The plan schema

What I tried first, and what happened:

I did not try the nested list of `Step` objects. I started with the flat schema. On this run it still raised `UnexpectedModelBehavior: Exceeded maximum output retries (3)` in 2 of 6 planner calls: B run 1 and C run 3. The model returned an empty reply, and the error text was `Please return text or include your response in a tool call`. Baseline runs 1 and 2 failed the same way, before any tool call.

What I shipped, and why it is shaped that way:

`goal: str`, `steps: list[str]`, `suspect_file: str`. Flat, because a nested schema fails on this model. The description of `suspect_file` names the four files, because without it the planner named `bookings.py`, a file that does not exist.

### 2. The validator

| check | what it catches |
| 2 to 6 steps | an empty plan, or one too long to read |
| `suspect_file` is one of the four modules | a file that does not exist |
| some step runs the tests | a plan with no way to know whether it worked |
| no step edits a test | a plan that changes a test to go green |

On a failed check my system refuses, by raising `PlanRefused` before the fixer runs. A plan that names a file that does not exist cannot lead to a correct fix. On this run every plan that came back passed the four checks. The two planner failures were empty replies, so there was no plan to refuse.

### 3. The three-way table

My runs:

| architecture | green | tokens (mean) | seconds (mean) |
| A baseline | 0/3 | 375 | 21.0 |
| B planner | 2/3 | 1823 | 25.9 |
| C planner + reviewer | 0/3 | 1988 | 30.6 |

The course recording, same model, recorded 2026-08-11:

| architecture | green | tokens (mean) | seconds (mean) |
| A baseline | 0/3 | 10470 | 40.1 |
| B planner | 2/3 | 1751 | 15.0 |
| C planner + reviewer | 0/3 | 3441 | 29.0 |

On my runs the means include four runs that returned no tokens: baseline runs 1 and 2, B run 1, and C run 3. Those four raised `UnexpectedModelBehavior`. Of B's two green runs, run 2 is the special case `or booking.start_hour == OFF_PEAK_FROM_HOUR`. Run 3 is the real fix, `>` changed to `>=` in `is_off_peak`.

### 4. Why the baseline fails

The action is too wide: A chooses every step and can replace any line, while B and C propose one line that `apply_fix` checks in code. On this run A made 0, 0, and 2 tool calls and never went green. The only run that reached a tool spent 1126 tokens and stayed red.

### 5. The reviewer

Verdicts across my runs: 0 approve, 2 reject. Run 3 never reached the reviewer.

Would I ship it: no. On the printed means C costs 165 tokens and 4.7 seconds more than B. On the same special-case line, B run 2 spent 2631 tokens and 28.0 seconds and the reviewer in C run 1 spent 2848 tokens and 28.3 seconds, so the reviewer added 217 tokens and 0.3 seconds.

The case where it would earn its cost:

A fix that makes the suite green and is still wrong. In run 1 it rejected `or booking.start_hour == OFF_PEAK_FROM_HOUR`, the same fix that B applied in run 2 and the suite passed. In run 2 it rejected `booking.py` changing the default `start_hour` from 10 to 20. That edit does not fix the comparison, and it was not applied.

### 6. What my verifier cannot catch

`return 0.20 if is_off_peak(booking.start_hour) or booking.start_hour == OFF_PEAK_FROM_HOUR else 0.0` makes the suite green, and `is_off_peak(20)` still returns `False`.

### Deferred

The planner's empty responses are not fixed.

### Task B

Same three architectures, three runs. The task was to make 0.10, 0.20, 0.15 and 0.30 live in one place, the constants in `discounts.py`. There is no test for that, and the 20:00 failure stays red, so a green suite is the wrong score. Model, date, and framework are the same as the table above.

| architecture | green | tokens (mean) | seconds (mean) |
| A baseline | 0/3 | 2737 | 23.8 |
| B planner | 0/3 | 1984 | 31.5 |
| C planner + reviewer | 0/3 | 834 | 28.6 |

Three runs returned no tokens and pull those means down: C run 1 and B run 3 raised `UnexpectedModelBehavior`, and C run 3 raised `PlanRefused`, so the fixer did not run.

B run 1 applied `return 0.20` changed to `return OFF_PEAK_RATE` in `discounts.py`. That removes one duplicate, and the suite stayed red. B run 2 applied `pricing.py` changing `>` to `>=`, the hour comparison the task said to leave alone. C run 2 proposed the same `OFF_PEAK_RATE` line, and the reviewer rejected it: "Replaces hardcoded rate with a constant, altering behavior." `OFF_PEAK_RATE` is 0.20, so the behavior does not change. A made 2, 8, and 2 tool calls and stayed red.

The gap does not widen. On the 20:00 bug, B was 2/3 and A and C were 0/3. On the refactor, all three are 0/3.

The planner does not earn its cost on task B. On task A it produced the real `>=` fix. Here the only on-task edit replaces one literal and leaves the other copies in place, and the other completed plan goes back to the red test.
