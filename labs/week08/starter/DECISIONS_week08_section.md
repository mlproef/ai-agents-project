# Week 8: retries, recovery, and a human approval gate

Copy this into your `DECISIONS.md` and fill it in.

---

## Week 8

**Run conditions.** fault seed: 42 | attempts: 1 baseline, 3 hardened | base delay: 0.0 baseline, 0.02 hardened | max elapsed: 3.0 | LangGraph 1.2.22, checkpoint 4.3.2, checkpoint-sqlite 3.1.3 | date: 2026-11-16 | table from: my own runs

### 1. Which errors are retryable

Retryable: `ToolTimeout`, `RateLimited`, `ServerError`.

Deliberately NOT retryable: `ContractDrift`, because the call already succeeded. The body was valid and the field `fee_eur` had been renamed to `amount_eur`.

Retrying a call that succeeded is worse than useless. It returns the same renamed field again, spends another attempt, and the step can then report a timeout that never happened. On the hardened matrix the fees step under drift is `degraded x1`, not `x3`.

### 2. The fault matrix

| | correct | WRONG | degraded | failed |
| baseline | 1 | 0 | 2 | 5 |
| hardened | 2 | 0 | 5 | 1 |

What hardening actually bought:

Failed fell from 5 to 1. The one that stayed failed is `empty`. WRONG stayed 0. Correct rose by one, and that one is `flaky`: the first call raised `ServerError` and the second returned the real fee, 60 EUR. Timeout, rate limit, and server error did not become correct. Search fell through to `keyword_fallback` (`fallback x4`) and fees stopped as `degraded x3`. Drift and malformed stayed degraded, and fees on those two rows is one attempt, because validation raised `ContractDrift` and `is_retryable` refused it.

What this harness cannot simulate is one shared outage. A rule is `tool:kind@rate` with no wildcard, so a dead service that stops search and fees together has to be written as two separate rules.

### 3. The empty result

An empty result is not an error. My pipeline treats it as a successful call that did not answer, because the tool returned `[]` and nothing was raised. `gather` does not keep that as a passage. It sets `degraded` and `missing` to `handbook passage`, and `draft` writes `Missing: handbook passage.` Treating `[]` as a found passage is how a pipeline answers from nothing.

### 4. The gate

Gated step: `submit`. The others are not gated because `gather` and `price` only read, and `draft` only writes a sentence into the state. A bad read can be refused at the gate. A submit cannot be undone.

An unanswered approval after the timeout is a reject. The deadline in the lab is 2 seconds, so the proof finishes in one sitting. On 2026-11-16, case `RB-2026-0042`, two processes: at 0.39 seconds `timeout` left the run paused and submitted nothing. At 2.96 seconds the timer resumed it as reject, `by` was `timer`, `submitted` stayed false, the fee stayed 60 EUR a year, and the only side effect was `WROTE_ABOVE_INTERRUPT`. There was no `SUBMITTED` line. The event was `gate:reject:timer`. That protects the resident, because a case is not filed while nobody has looked at the arguments.

The same reject is in the trace. One run, seed 42, fault `search:timeout@1.0`, OpenTelemetry spans in `artifacts/week08_trace.json`, one trace id. Search produced three `retry` spans, each a `ToolTimeout`. Then `fallback` was `keyword_fallback`. Then `gate` was `reject` by `timer`, and `submitted` stayed false.

The approval payload carries the action `submit_case`, the case id, the exact arguments (`topic` and `fee`), the evidence passages, `degraded`, and `missing`. It deliberately does not carry the draft sentence.

On 2026-11-16, two processes, case `RB-2026-0042`: `approve` submitted the fee 60 EUR a year; `reject` left `submitted` false and wrote no `SUBMITTED` line; `edit` submitted `fee_eur` 55.0, not 60.0.

### 5. The duplicate the state does not show

I put a print, and the marker `WROTE_ABOVE_INTERRUPT`, above the interrupt. It executed 2 times, once in `start` and once in `resume approve`. The recorded state showed it 1 time.

At the pause, `side_effects` was `[]`. After approve it was `['WROTE_ABOVE_INTERRUPT', 'SUBMITTED RB-2026-0042']`. The first pass never returned, so its write was not stored. The print had already happened.

What that means for anything my gated node does before it asks:

A write, a message, or a payment above the interrupt happens twice, and the checkpoint shows it once. Above the interrupt the node may only read.

### Deferred

`retry.py`, `faults.py`, and the gate are not wired into `app/` yet.
