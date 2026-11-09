# Week 6: memory, a stateless MCP server, and an A2A channel

Copy this into your `DECISIONS.md` and fill it in.

---

## Week 6

**Run conditions.** MCP SDK version: 2.0.0rc1 | specification revision:
2026-07-28 | model: [ ] | served locally | date: [YYYY-MM-DD]

### 1. The handle

Format I chose: `fact-` plus twelve hex characters from `secrets.token_hex(6)`, for example `fact-0674a86834fe`.

A guessable handle would expose: a sequential `fact-0007` tells a reader how many facts exist and lets them request `fact-0006`.

### 2. Conflict and retention

- A write that contradicts an older fact: keep both, because each fact has its own `written_at`, so what changed stays visible.
- How long a record lives: nothing expires, because `Fact` has no expiry field. For residents' data this is the wrong choice, and this store says so explicitly.

### 3. What k costs

k = 3 by default. Tokens added per call: only the texts `search` returns. This block did not measure a token count.

At four hundred facts in the store, this design still returns at most k texts, so the token cost stays with k.

### 4. Memory off against memory on

Same question, `qwen2.5:7b`, temperature 0: "Which language does A. Muller prefer?" The stored fact was `prefers German`.

| | tokens | turns to finish |
| memory off | 138 | 2 |
| memory on | 65 | 1 |

Memory on put the fact in the one call, which cost 65 tokens and answered `German`. Memory off had no fact, so the first call cost 60 tokens and returned `NEED_FACT`; the resident's reply then took a second call, 78 tokens, and the total was 138. Carrying the fact added 5 tokens to that call and removed the extra turn. On this question that is a win.

### 5. The protocol, at the wire

| server mode | status | Mcp-Session-Id | answered |
| stateless_http=True | 200 | none | yes |
| stateless_http=False | 400 | 6a4341b6f4e947f5b417f67674b20ef5 | no |

The error the session-mode server returned, quoted exactly:

`Bad Request: Missing session ID`

Why the two-server handle demonstration does not prove this on its own:

Both instances read one file, and each call opens its own connection. The same handle would resolve with sessions switched on. Without a handle the server would have to remember the caller between calls, and a second instance behind a load balancer would not have that memory.

### 6. What forget does not reach

Deleting the fact removes it from the file. A copy already placed in the messages of the running conversation stays there. A resident who asks for deletion is forgotten by the store and not by the dialogue that already received the fact.

### Deferred

[Anything you did not get to, and why.]
