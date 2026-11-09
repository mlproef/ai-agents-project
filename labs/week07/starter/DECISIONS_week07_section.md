# Week 7: a RAG pipeline you can score

Copy this into your `DECISIONS.md` and fill it in.

---

## Week 7

**Run conditions.** embedding model: nomic-embed-text:latest | dimensionality: 768 | chunk size: 600 | overlap: 80 | k: 5 | store: Chroma | date: 2026-11-09 | table from: my own index

### 1. The chunker

size 600, overlap 80. The step is 520, so a fact on a boundary stays in both neighboring chunks, and each chunk starts with its section heading. The sweep below did not give the dense retriever a new hit, so this is the size the memory store uses.

### 2. The index

95 chunks, 768 dimensions, 2.1 seconds for one full indexing run.

### 3. The table

recall@5 is the dense retriever. That is the column `01_retrieve.py` prints.

| qid | dense rank | keyword rank | recall@5 | tags |
| Q01 | 1 | 3 | 1.00 | distractor, superseded |
| Q02 | 1 | 14 | 1.00 | rare-token |
| Q03 | 1 | 1 | 1.00 | easy |
| Q04 | 1 | 1 | 1.00 | vocabulary |
| Q05 | 22 | 17 | 0.00 | multi-document |
| Q06 | 1 | 5 | 1.00 | negation |
| Q07 | 1 | 3 | 1.00 | easy |
| Q08 | 1 | 1 | 1.00 | numeric |
| Q09 | 1 | 2 | 1.00 | distractor |
| Q10 | 1 | 1 | 1.00 | easy |
| Q11 | 1 | 12 | 1.00 | easy |
| Q12 | unanswerable | — | — | unanswerable |

Dense puts the gold chunk in the top 5 on 10/11 answerable questions. Dense beats keyword on 6, keyword beats dense on 1.

### 4. Good pipeline, or easy task?

Rank one on ten of eleven is evidence that the task is easy. Most questions name the topic in the same words as the section heading, and the one question that needs two documents fails.

### 5. The question that fails on both

Question: Q05. Dense rank 22, keyword rank 17.

Why it fails:

The question asks what a new resident who owns a car has to do. The gold sections are RB-ARRIVEE::Deadline and RB-VIGNETTE::How to apply. No single section contains both, and neither retriever put either section in the top 5, so recall@5 is 0.00.

Would any chunk size fix it? No, because the two facts are in different documents. A larger chunk stays inside one section, and a smaller chunk still has to be retrieved as two separate hits.

### 6. The gold-set correction

The note said: the string RB-1140b is rare, exact, and semantically empty, so dense retrieval is the wrong tool and keyword search is the right one.

My measurement said: dense rank 1, keyword rank 14, dense recall@5 1.00. Keyword recall@5 is 0.00 because rank 14 is outside the top 5.

The corrected note:

The query carries the string RB-1140b. The original note said this rare exact token is where dense retrieval loses and keyword search wins. Measured on nomic-embed-text, chunk size 600, overlap 80: dense rank 1, keyword rank 14. The claim was wrong. A superseded page still carries the near-identical string RB-1140a.

Finding it cost one measurement. Leaving it would have built the stretch exercise on a false premise.

### Homework

Chunk sweep, same questions, overlap scaled with the size (40, 80, 120). Dense rank moved only on Q05: 30 at 300, 22 at 600, 20 at 1200. It stayed outside the top 5, so recall stayed 0.00. Keyword rank moved on Q01, Q02, Q03, Q05, Q06, Q07, Q09, and Q11. Q04, Q08, and Q10 did not move on either retriever.

`MemoryStore.search` now calls this dense index at size 600 and overlap 80. The signature is unchanged. For subject `A. Muller` and the question "How do I register a new address?" it returned 3 passages.

What the measurement still cannot tell me: a rank says the gold section appeared, not that the passage answers the question. Q08 can put the permit rule first and still leave the twelve-square-metre comparison unmade.

### Deferred

[Anything you did not get to, and why.]
