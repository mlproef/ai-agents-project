# Decisions
# Week 1: the stack, the first call, and what it costs

Copy this into your `DECISIONS.md` and fill it in. Keep the headings. In
week 13 this becomes a section of your project report that you do not have
to write.

---

## Week 1

**Run conditions.** Everything below was produced on:

- machine: MacBook Air, Apple M3, 16 GB
- model: qwen3:4b-instruct
- served by: Ollama, one request at a time, locally
- date: 2026-09-16

Every number in this file is meaningless without those four lines, so they
are stated once here and referred to rather than repeated.

### 1. Machine and model set

I am running the [ required ] model set.

[The optional vision model qwen3-vl:4b is not installed yet. I will pull it before week 9.]

### 2. The first call

| | |
| finish reason | stop |
| prompt tokens | 24 |
| completion tokens | 45 |
| elapsed | 3.4360672080074437 |

One sentence on the finish reason: what my program would do differently if
it came back as a truncation rather than a normal stop.

[My program would tell them apart by finish_reason: stop means a complete answer, length means it was cut off at max_tokens, so I would not treat that output as finished.]

### 3. Variance

| cell | distinct (recording) | distinct (mine) | median latency |
| closed_short, t=0.0 | 1/12 | 1/6 | 0.13 |
| closed_short, t=1.0 | 1/12 | 1/6 | 0.13 |
| open_short, t=0.0 | 1/12 | 1/6 | 1.41 |
| open_short, t=1.0 | 5/12 | 6/6 | 1.48 |
| open_list, t=0.0 | 1/12 | 1/6 | 1.43 |
| open_list, t=1.0 | 11/12 | 6/6 | 1.66 |
| open_reasoning, t=0.0 | 1/12 | 1/6 | 7.57 |
| open_reasoning, t=1.0 | 12/12 | 6/6 | 7.55 |

Which cell still returns a single answer at temperature 1.0, and why that
one:

[сlosed_short still returns one answer at t=1.0. The question is closed: one word, one fact (the capital of Luxembourg). Sampling has almost nowhere else to go, so the string stays the same. It is not that temperature is ignored; open_list at t=1.0 varies (11/12 recording, 6/6 on my machine) because many wordings are valid.]

Which cells a test asserting exact string equality would pass on, and what
that tells me about testing this system:

[Exact straing equality would pass on closed_short at both temperatures and on open_list at t=0.0(one distinct string). It would fail on open_list at t=1.0(6/6 are distinct). So this system cannot be tested like deterministic function: == because its only works when the answer space is narrow ar temperature is 0.]

**The sentence that carries into week 10.** [I can rely on a repeated output at temperature 0, and on a closed question even at temperature 1.0; I cannot rely on the exact same string for an open-ended prompt at temperature 1.0.]

### 4. The cold start

- cold call: [ 1.02 ] s
- warm call: [ 0.1 ] s
- ratio: [ 10.2 ]

What this implies for a system that uses more than one model, and what I
will do about it:

[Switching models inside one request would pay the cold start again (here about 10× slower). I will use one model per request and not swap SMALL and LARGE mid-call.]

### 5. Cost, estimated

A 200-case golden set, at the token cost of my long case:

| | one run | nightly for the semester |
| small tier | 0.03352  | 3.2849600000000003 |
| large tier | 2.4912 | 244.13760000000002 |

Estimates against the price list dated [ 2026-08-10 ], not
measurements. Running locally, my actual monetary cost was zero.

Which tier I would run nightly, which I would run before a release, and why
not the same one for both:

[ I would run the small tier nightly (about 3 EUR for the semester) to catch regressions cheaply. I would run the large tier before a release, because one extra 2.49 EUR run is worth a stronger check. I would not use the same tier for both: large every night is too expensive, and small-only before a release may miss failures the larger model would catch. ]

### Deferred

[Anything you did not get to, and why. An explicit deferral with a reason is
engineering. Silence is not, and the project rubric can tell the
difference.]
