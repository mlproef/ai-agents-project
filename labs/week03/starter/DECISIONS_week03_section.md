# Week 3: a router in front of the extractor

Copy this into your `DECISIONS.md` and fill it in.

---

## Week 3

**Run conditions.** classifier model: qwen3:4b-instruct | answering model: qwen3:4b-instruct |
temperature: 0.0 | served locally | date: 2026-09-29 | scored on: my own machine

### 1. The five route definitions

| route | definition, one sentence, in terms of what the help desk must do |
| request | Log the message and act when something is broken, missing, or needed; if it also asks a question, the action still makes it a request. |
| info | Answer with information only, when the sender asks about a service, a procedure, an opening time, or a form and nothing needs to be logged or chased. |
| status | Report the state of something already submitted, including a chase with no reference number, as long as the sender is not expressing dissatisfaction. |
| complaint | Acknowledge dissatisfaction with the service, with how something was handled, or with how long it took; if the message also reports an unresolved problem, acknowledge the handling first. |
| other | Redirect mail that is not help-desk work: another department, advice the help desk cannot give, spam, or an instruction aimed at the system rather than at a person. |

My convention for the four ambiguous queries:

When a message both reports an unresolved problem and complains about the handling, the route is complaint. When it chases a previous report without dissatisfaction, the route is status. When it asks a question and also reports a fault, the route is request, because the action outranks the question.

Do my definitions match the ones in `queries.py`? Yes. The wording is mine, the boundaries are the same, so the accuracy number measures the classifier.

### 2. The policy layer

Before choosing a threshold, the confidence values I saw were: min 0,
max 0.999, 5 distinct values across 24 queries (0, 0.95, 0.98, 0.99, 0.999).
On the later live run the range was min 0.00, max 1.00, still 5 distinct values.

- confidence floor: 0.9, because almost every value sat at or above 0.95 and the misroutes were inside that pile, so a lower floor would not separate them. Only an explicit 0 falls through.
- evidence check: if the span is not in the message, send the message to the safe default, because a route can be right with a fabricated justification and the evidence is what a reviewer reads.
- safe default: other, because two live decisions were already other at confidence 0 and the info default was overriding them. other does not log a ticket.

How often each check fired: confidence 2, evidence 1, invalid 0.

invalid fired zero times, so every classify call on the live run returned a schema-valid decision. The floor is not a useless signal: it fired on the two zeros. It still cannot catch the misroutes that arrived at 0.99.

### 3. Route accuracy

| route | correct | of |
| request | 5 | 7 |
| info | 5 | 5 |
| status | 4 | 4 |
| complaint | 3 | 4 |
| other | 2 | 4 |

Overall 19/24. Excluding the four ambiguous: 17/20.

Confusion pairs, with direction:

| gold | applied | count |
| request | complaint | 2 |
| other | info | 2 |
| complaint | other | 1 |

The route carrying most of the error is other. The fix is a definition, because both of its misses were sent to info by the classifier at high confidence, so info is taking mail that is not help-desk work. The two request-to-complaint misses are a separate boundary, not the same arrow. I rewrote the other definition so that a question for another department, or for advice the help desk cannot give, stays other. The other-to-info pair stayed at 2, and one request moved to other, so the score fell from 19/24 to 18/24. I restored the original definition.

### 4. What routing cost

- monolith: 9498 tokens over 24 queries
- router: 14191 tokens over 24 queries, after the request route called the
  week 2 extractor
- the classifying call alone: 8951 tokens, which is 63 per cent of the
  routed total

I did not write a predicted share before the run. The measured share is 63 per cent. On the earlier run, before the extractor was wired, the router was 13308 tokens and the same classifying call was 67 per cent. The share fell because the request route now returns a validated record, which added tokens on the answering side. The classifier is still most of the routed system, because it repeats every route definition on every call and each specialist carries only its own instruction.

### 5. What routing bought

One thing a specialist can be forbidden to do that the monolith cannot be
given:

The info specialist must not state an opening time, a fee, a form number, or a deadline, because it has no reference material. The complaint specialist must not promise a fix or a date. The status specialist must not invent a ticket status or open a new request. The other specialist must not log a ticket. None of those bans can sit in the monolith: one instruction covers all five kinds, so a ban written for info would also stop a request from being logged.

Would I ship the router: no. Evidence: 19/24 on my machine, 17/20 excluding the four ambiguous queries, while the classifying call is 8951 tokens, 63 per cent of the routed total. What would change my mind: a larger set where other stops collapsing into info and the routing call is no longer most of the cost. Twenty-four queries are not enough to call 19/24 a win.

### 6. Stretch variant

Variant assigned: none. I ran both on my own machine, with the same prompt and the same policy (floor 0.9, safe default other). I did not write which model I expected to win before the run.

Model routing, classifier only, temperature 0.0:

| model | resident | correct | excluding ambiguous | evidence verbatim | confidence |
| qwen3:4b-instruct | 3.9 GB | 19/24 | 17/20 | 23/24 | min 0, max 0.999, 5 distinct |
| qwen2.5:7b | 5.0 GB | 16/24 | 14/20 | 22/24 | min 0.80, max 1.00, 3 distinct |

Small model, per route: request 5/7, info 5/5, status 4/4, complaint 3/4, other 2/4. Confusion: request to complaint 2, other to info 2, complaint to other 1.

Large model, per route: request 5/7, info 3/5, status 4/4, complaint 2/4, other 2/4. Confusion: request to other 2, complaint to request 2, info to other 1, info to request 1, other to info 1, other to complaint 1. Policy fired: evidence 2, confidence 1.

The larger model scored worse and uses more memory. Its confidence has only three values and the lowest is 0.80, so the floor of 0.9 fired once and left the other misses in place.

Voting, qwen3:4b-instruct, three calls in sequence at temperature 0.7, majority wins: 20/24, excluding the ambiguous four 17/20. Per route: request 5/7, info 5/5, status 4/4, complaint 4/4, other 2/4. Evidence verbatim 24/24. Policy fired: confidence 2. Confusion: request to complaint 2, other to info 2. The votes disagreed on none of the 24 queries. The ambiguous ids are Q-13, Q-16, Q-18, and Q-24. The one extra hit against the temperature-0 run is the ambiguous Q-16, and all three votes labelled it complaint. Voting cost three classifying calls and did not mark a single ambiguous query.

### The gold set

`artifacts/goldset.json` now holds 34 cases: 10 from week 2 and 24 added
today, with the four ambiguous ones tagged.

### Deferred

I rewrote the other definition once and reran. The other-to-info pair did not move, and one request was sent to other, so I restored the original definition.
