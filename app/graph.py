"""Stage: the human approval gate. Replaced in week 8.

Week 8 gates exactly one step, the irreversible one, with a LangGraph
`interrupt` and a checkpoint that a second process resumes. In this
application the irreversible step is submitting a case, and it reaches the
gate through one function:

    request_approval(payload: dict, unattended: bool) -> dict

`payload` has the shape of week 8's interrupt: `action`, `case_id`,
`arguments` (the exact arguments, never a summary a model wrote),
`evidence`, `degraded`, and `missing`. The return value has the shape of
week 8's resume value: `verdict` ("approve", "edit", "reject", or
"timeout"), `by`, and, for an edit, the edited `arguments`.

`unattended` is True in batch mode, which is how week 10 runs the
application. Nobody is there to answer, so your gate must return what week
8 decided an unanswered approval does after its timeout, immediately,
instead of waiting for a human who is not coming.

An unanswered approval is a reject. That is the week 8 decision, and it
protects the resident: nothing is submitted while nobody has looked at the
arguments. Batch mode passes `unattended=True` and returns that reject at
once, because week 10 runs with nobody present and must not wait.

When somebody is present, one node interrupts with the payload and nothing
is written above that call. This process has no second desk to resume it,
so the same timeout reject is written and the run finishes.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from typing import TypedDict

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from project.trace import repo_root

_TIMEOUT = {"verdict": "reject", "by": "timer", "arguments": {}}


class _GateState(TypedDict):
    decision: dict


def _ask(payload: dict) -> dict:
    """Interrupt with the exact payload, then resume the timeout decision."""

    def submit(_state: _GateState) -> dict:
        decision = interrupt({
            "action": payload.get("action"),
            "case_id": payload.get("case_id"),
            "arguments": payload.get("arguments"),
            "evidence": payload.get("evidence"),
            "degraded": payload.get("degraded"),
            "missing": payload.get("missing"),
            "paused_at": datetime.now(timezone.utc).isoformat(),
        })
        return {"decision": decision if isinstance(decision, dict) else {}}

    path = repo_root() / "artifacts" / "app_approvals.sqlite"
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), check_same_thread=False)
    try:
        compiled = StateGraph(_GateState)
        compiled.add_node("submit", submit)
        compiled.add_edge(START, "submit")
        compiled.add_edge("submit", END)
        graph = compiled.compile(checkpointer=SqliteSaver(conn))
        cfg = {"configurable": {"thread_id":
               f"{payload.get('case_id') or 'approval'}-"
               f"{datetime.now(timezone.utc).timestamp()}"}}
        graph.invoke({"decision": {}}, cfg)
        graph.invoke(Command(resume=dict(_TIMEOUT)), cfg)
    finally:
        conn.close()
    return dict(_TIMEOUT)


def request_approval(payload: dict, unattended: bool = False) -> dict:
    if unattended:
        return dict(_TIMEOUT)
    return _ask(payload)
