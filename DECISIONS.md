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

## Week 2

**Run conditions.** model: qwen3:4b-instruct | temperature: 0.0 | prompt version: week02-zero-shot-v1 |
served locally | date: 2026-09-24 | scored on: my own machine

### 1. The output contract

The conventions I chose, and why:

- due_date, when the message states no date: null
- due_date, when the message states only a relative expression: null
- quote, and what "verbatim" means in my scorer: the quote must occur in the message as a substring, character for character, with no normalisation
- what my scorer does with a record that failed validation: counts it wrong on every field

[ I count a record that failed validation as wrong on every field, so a broken answer stays in the ten and cannot make the score look better by disappearing. ]

### 2. Zero-shot, per field

| field | correct | of |
| category | 10 | 10 |
| urgency | 9 | 10 |
| due_date | 6 | 10 |
| quote | 10 | 10 |
| invalid records | 0 | 10 |

Zero-shot failures:

- REQ-01 due_date got '2026-09-15', expected null
- REQ-02 urgency got 'urgent', expected 'standard'
- REQ-05 due_date got '2026-09-30', expected null
- REQ-08 due_date got 'null' (the string), expected null
- REQ-10 due_date got '2026-09-30', expected null

4277 tokens, 22.5s over 10 documents.

My prediction, written before block 3: examples will help most on [due_date]
because [it is the weakest field in the zero-shot table, 6/10, and the misses are invented dates.]

### 3. Few-shot

Examples chosen, and the job each one does:

| example | why it is in the block | field it should move |
| EX-02 | French lift, urgent, "immediate" is not a date | category, due_date |
| EX-04 | "next week" is not a date, urgency info | due_date, urgency |
| EX-05 | French month name is a real date, 2026-09-30 | due_date |
| EX-01 | English, no date, not urgent because the person is not blocked | due_date, urgency |

| field | zero-shot | few-shot | move |
| category | 10/10 | 9/10 | -1 |
| urgency | 9/10 | 10/10 | +1 |
| due_date | 6/10 | 9/10 | +3 |
| quote | 10/10 | 7/10 | -3 |

Few-shot failures:

- REQ-03 quote is not a verbatim span
- REQ-04 quote is not a verbatim span
- REQ-06 quote is not a verbatim span
- REQ-08 category got 'access', expected 'hardware'
- REQ-10 due_date got '2026-09-30', expected null

8088 tokens, 30.4s over 10 documents. Invalid records: 0 in both runs.

### 4. What got worse

[ Quote fell from 10/10 to 7/10, and category from 10/10 to 9/10. On REQ-03, REQ-04, and REQ-06 the model copied a long span in the style of the examples and corrupted the ending, so the quote is no longer a verbatim substring. REQ-08 was hardware without examples and became access with them: the block has an access example and a facilities example, and no broken device. The invented dates on REQ-01 and REQ-05 disappeared, and the urgency error on REQ-02 was fixed. REQ-10 kept the same wrong date, 2026-09-30. On REQ-08 the date was fixed and the category broke, which is a new error, not the old one under another label. ]

### 5. What the examples cost

- extra input tokens per call: [ 364 ]
- per thousand calls: [ 364000 ]
- estimated euros per thousand calls on the small tier: [ 0.0728 ], against the
  price list dated [ 2026-08-10 ]. Estimate, not a measurement.

### 6. Ship it or not

[I would not ship the few-shot block yet. It moved due_date from 6/10 to 9/10 and urgency from 9/10 to 10/10, which is what the examples were for, but quote fell from 10/10 to 7/10 and category from 10/10 to 9/10. The extra 364 input tokens cost about 0.0728 EUR per thousand calls on the small tier, so cost is not the reason. Ten records are not enough to be confident. I would change my mind if, on a larger set, due_date stayed improved and quote stayed a verbatim span.]

### Sensitivity variant

Variant assigned: [ role ]. What I changed: [ I prepended "You are a senior service desk analyst." and nothing else. ]. What moved: [ nothing. Every field stayed at category 9/10, urgency 10/10, due_date 9/10, quote 7/10, and the per-language error counts stayed 3, 1, and 1. The sentence added about 8 input tokens per call.  ].


### The gold set

Ten cases written to `artifacts/goldset.json`, tagged by language.

One thing my scorer cannot currently detect:

 My scorer cannot tell a quote that supports the urgency decision from any other span that merely occurs in the message, because quote is checked only with in. It also cannot tell that 15/09/2026 and 2026-09-15 are the same day, because due_date is compared as a string. 

### Deferred

I measured only the role variant, because the lab assigns one variant. I did not run reordered, no_delimiter, or english_only.
