"""Block 4, completed. TODO 8. One variant per group.

    python 02_stretch.py --variant model --replay
    python 02_stretch.py --variant voting --replay

The written answers are at the bottom.
"""

from __future__ import annotations

import argparse
import collections
import time

from queries import QUERIES
from router import apply_policy, classify
from scoring import report, score_routes

from project.models import LARGE, SMALL
from project.trace import write_json

import importlib.util
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "compare_mod", Path(__file__).with_name("01_compare.py"))
_cmp = importlib.util.module_from_spec(_spec)
sys.modules["compare_mod"] = _cmp
_spec.loader.exec_module(_cmp)


# --------------------------------------------------------------------------
# TODO 8. One variant. Your instructor assigns you one.
# --------------------------------------------------------------------------

def variant_model(client) -> None:
    """Variant A. Same prompt, same queries, same policy. Only the model.

    Run the classifier over the twenty four queries on SMALL and on LARGE,
    score both, and report per route as counts.

    Report four things per model, not one:
      * route accuracy, and route accuracy excluding the ambiguous four
      * how often the evidence span came back verbatim
      * the minimum and maximum confidence, and how many distinct values
      * the resident memory, which is in project/models.py

    Predict which model wins before you run it, and write the prediction
    down. Then read the confidence range carefully. One of the two models
    tells you something about your threshold from TODO 3a that you cannot
    unsee.
    """
    saved = {}
    for spec in (SMALL, LARGE):
        print(f"\n{spec.name}  resident {spec.resident_gb} GB", flush=True)
        routed = []
        for q in QUERIES:
            decision, _meta = classify(client, q.text, spec.name, 0.0)
            routed.append(apply_policy(decision, q.text))
            print(f"  {q.id} {routed[-1].applied_route}", flush=True)
        board = score_routes(routed, QUERIES)
        print(report(board, spec.name))
        print(f"  resident memory: {spec.resident_gb} GB")
        saved[spec.name] = {
            "resident_gb": spec.resident_gb,
            "hits": board.hits,
            "total": board.total,
            "unambiguous": [board.unambiguous_hits, board.unambiguous_total],
            "per_route": board.per_route,
            "evidence_ok": board.evidence_ok,
            "confidence_min": min(board.confidences) if board.confidences else None,
            "confidence_max": max(board.confidences) if board.confidences else None,
            "confidence_distinct": len(set(board.confidences)),
            "confusion": {f"{g}->{p}": n
                          for (g, p), n in board.confusion.items()},
        }
    write_json("artifacts/week03_stretch_model.json", saved)


def variant_voting(client, k: int = 3) -> None:
    """Variant B. Classify k times at temperature 0.7, majority wins.

    Run sequentially rather than in threads. Your endpoint answers one
    request at a time, so a thread pool buys you nothing here, and finding
    that out is worth more than the speedup you expected.

    Score the majority result, but the number to report is not the accuracy.
    It is the set of queries where the k votes disagreed. Print it, and put
    it next to the list of ambiguous query ids.

    Then ask what that set is worth. Voting costs k times as much for a step
    that was already the cheap one, so as a way to decide it is a poor buy.
    As a way to detect something, it may be a very good one.
    """
    ambiguous = [q.id for q in QUERIES if q.ambiguous]
    routed = []
    splits = []
    for q in QUERIES:
        decisions = []
        votes = []
        for _ in range(k):
            decision, _meta = classify(client, q.text, SMALL.name, 0.7)
            decisions.append(decision)
            votes.append(decision.route if decision is not None else None)
        counts = collections.Counter(votes)
        winner, n = counts.most_common(1)[0]
        if len(set(votes)) > 1:
            splits.append({"id": q.id, "votes": [v if v else "invalid"
                                                 for v in votes]})
            print(f"  {q.id} split {votes}", flush=True)
        else:
            print(f"  {q.id} {votes[0]}", flush=True)
        if winner is not None and n > k / 2:
            chosen = next(d for d in decisions
                          if d is not None and d.route == winner)
            routed.append(apply_policy(chosen, q.text))
        else:
            routed.append(apply_policy(None, q.text))
    board = score_routes(routed, QUERIES)
    print(report(board, f"voting k={k} temperature 0.7"))
    print("disagreed:", [s["id"] for s in splits] or "none")
    print("ambiguous:", ambiguous)
    write_json("artifacts/week03_stretch_voting.json", {
        "model": SMALL.name,
        "k": k,
        "temperature": 0.7,
        "hits": board.hits,
        "total": board.total,
        "unambiguous": [board.unambiguous_hits, board.unambiguous_total],
        "disagreed": splits,
        "ambiguous": ambiguous,
    })


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", choices=("model", "voting"), required=True)
    ap.add_argument("--replay", action="store_true")
    args = ap.parse_args()

    client = _cmp.get_client(args.replay)
    if args.variant == "model":
        variant_model(client)
    else:
        variant_voting(client)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
