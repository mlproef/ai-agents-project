"""The pipeline as a graph, with one gated step. TODO 3 to 5.

Four nodes. Three of them execute automatically and one stops and asks a
human, and which one is a decision about consequence rather than about
confidence.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated, TypedDict

from faults import ContractDrift, FaultPlan
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from opentelemetry import trace
from opentelemetry.trace import StatusCode
from retry import StepPolicy, call_with_policy

import tools


def append(a: list, b: list) -> list:
    return a + b


class CaseState(TypedDict):
    case_id: str
    topic: str
    passages: list[str]
    fee: dict
    draft: str
    submitted: bool
    decision: str
    degraded: bool
    missing: Annotated[list[str], append]
    events: Annotated[list[str], append]
    side_effects: Annotated[list[str], append]


SEARCH_POLICY = StepPolicy(attempts=3, base_delay=0.05, jitter=True,
                           max_elapsed=3.0, on_exhausted="degrade")
FEES_POLICY = StepPolicy(attempts=3, base_delay=0.05, jitter=True,
                         max_elapsed=3.0, on_exhausted="degrade")


def validate_fee(value) -> None:
    """TODO 4. Where contract drift is caught.

    Drift is the fault no retry fixes, because the call succeeded. The only
    thing that catches it is a check on the SHAPE of what came back, run on
    the success path. If you have no validation, a renamed field flows all
    the way to the answer and the run reports success.
    """
    if not isinstance(value, dict) or not isinstance(value.get("fee_eur"), (int, float)):
        raise ContractDrift("fee contract requires a numeric fee_eur")


# --------------------------------------------------------------------------
# TODO 3. The nodes, each with its own policy.
# --------------------------------------------------------------------------

def gather(state: CaseState, plan: FaultPlan) -> dict:
    """TODO 3a. Search, with retries and a fallback.

    Three cases, and the middle one is the interesting one:

      the call failed after everything    -> degraded, say search is down
      the call SUCCEEDED and returned []  -> decide, and be able to defend it
      the call succeeded with passages    -> note if the fallback was used

    An empty result is not an error and it is not a success either. It is
    the tool saying it does not cover this. Treating it as a success is how
    a pipeline answers a question from nothing.

    Record what is absent in `missing` so `draft` can say it out loud, and
    append to `events` so the checkpoint has something to count.
    """
    result = call_with_policy(
        tools.search, plan, state["topic"],
        policy=SEARCH_POLICY, fallback=tools.keyword_fallback)
    passages = result.value if isinstance(result.value, list) else []
    if not result.ok:
        return {"passages": [], "degraded": True, "missing": ["search"],
                "events": [f"search:down:x{result.tries}"]}
    if not passages:
        return {"passages": [], "degraded": True,
                "missing": ["handbook passage"],
                "events": [f"search:empty:x{result.tries}"]}
    return {"passages": passages,
            "events": [f"search:{result.outcome}:x{result.tries}"]}


def price(state: CaseState, plan: FaultPlan) -> dict:
    """TODO 3b. The fee lookup, passing `validate_fee` to the policy.

    This is the step contract drift hits. Without a validator the renamed
    field flows into the answer and the run reports success.
    """
    result = call_with_policy(
        tools.fees, plan, state["topic"],
        policy=FEES_POLICY, validate=validate_fee)
    if result.ok and isinstance(result.value, dict):
        return {"fee": result.value,
                "events": [f"fees:{result.outcome}:x{result.tries}"]}
    return {"degraded": True, "missing": ["fee"],
            "events": [f"fees:{result.outcome}:x{result.tries}"]}


def draft(state: CaseState) -> dict:
    """TODO 5. The goal predicate, and what a partial answer says.

    A degraded answer must name what is missing IN THE TEXT THE USER READS.
    An answer that quietly omits the fee is indistinguishable from one where
    there was no fee, and the reader has no way to know which they got.

    A degrade path that returns an empty string is technically graceful and
    completely useless.
    """
    missing = list(state.get("missing") or [])
    passages = [p for p in (state.get("passages") or []) if p]
    fee = state.get("fee") or {}
    amount = fee.get("fee_eur") if isinstance(fee, dict) else None
    lines: list[str] = []
    if passages:
        lines.append(" ".join(passages))
    if isinstance(amount, (int, float)):
        period = fee.get("period")
        lines.append(f"Fee: {amount:g} EUR per {period}." if period
                     else f"Fee: {amount:g} EUR.")
    if missing:
        lines.append("Missing: " + ", ".join(missing) + ".")
    return {"draft": " ".join(lines) or "The answer is incomplete.",
            "degraded": bool(missing)}


def submit(state: CaseState) -> dict:
    """The gated step. Exactly one, chosen by consequence.

    Everything above the interrupt runs AGAIN on resume, because the node
    re-executes from its first line. Put nothing here that writes.

    And the part the state will not show you: the first execution never
    returns, so its return value is discarded while whatever it did to the
    outside world is not. A write above this line happens twice and appears
    once. `02_gate.py` demonstrates it.
    """
    print("      [side effect ABOVE the interrupt executed]")
    wrote = ["WROTE_ABOVE_INTERRUPT"]
    decision = interrupt({
        "action": "submit_case",
        "case_id": state["case_id"],
        # The exact arguments, not a summary the model wrote. The model
        # whose judgment you are checking would also be writing the account
        # of it.
        "arguments": {"topic": state["topic"], "fee": state.get("fee", {})},
        "evidence": state.get("passages", []),
        "degraded": state.get("degraded", False),
        "missing": sorted(set(state.get("missing", []))),
        # Written at the pause. Resume re-executes this node, so a clock
        # read after interrupt() would be the answer time, not the ask.
        "paused_at": datetime.now(timezone.utc).isoformat(),
    })

    verdict = decision.get("verdict")
    by = decision.get("by", "?")
    recorded = verdict if verdict in ("approve", "edit") else "reject"
    with trace.get_tracer("week08").start_as_current_span("gate") as span:
        span.set_attribute("verdict", recorded)
        span.set_attribute("by", by)
        span.set_status(StatusCode.OK)
    if verdict == "approve":
        return {"submitted": True, "decision": "approve",
                "side_effects": wrote + [f"SUBMITTED {state['case_id']}"],
                "events": [f"gate:approve:{decision.get('by', '?')}"]}
    if verdict == "edit":
        edited = decision.get("arguments", {})
        return {"submitted": True, "decision": "edit",
                "fee": edited.get("fee", state.get("fee", {})),
                "side_effects": wrote + [f"SUBMITTED {state['case_id']} (edited)"],
                "events": [f"gate:edit:{decision.get('by', '?')}"]}
    return {"submitted": False, "decision": verdict or "reject",
            "side_effects": wrote,
            "events": [f"gate:{verdict or 'reject'}:"
                       f"{decision.get('by', '?')}"]}


def build(plan: FaultPlan, saver):
    graph = StateGraph(CaseState)
    graph.add_node("gather", lambda s: gather(s, plan))
    graph.add_node("price", lambda s: price(s, plan))
    graph.add_node("draft", draft)
    graph.add_node("submit", submit)
    graph.add_edge(START, "gather")
    graph.add_edge("gather", "price")
    graph.add_edge("price", "draft")
    graph.add_edge("draft", "submit")
    graph.add_edge("submit", END)
    return graph.compile(checkpointer=saver)


def initial(case_id: str, topic: str) -> CaseState:
    return {"case_id": case_id, "topic": topic, "passages": [], "fee": {},
            "draft": "", "submitted": False, "decision": "",
            "degraded": False, "missing": [], "events": [],
            "side_effects": []}
