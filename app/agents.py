"""Stage: the planner and the reviewer. Replaced in week 5.

Week 5 builds a planner, a free plan validator, and a reviewer on Pydantic
AI, against a toy repository. The pattern transfers to this application and
the repository does not, so this is one of the two stages you write rather
than copy. Keep the shapes week 5 taught you, minus `suspect_file`, which
named a file in the toy repository:

    Plan(goal: str, steps: list[str])      flat, because nested fails
    validate_plan(plan) -> tuple[bool, list[str]]
    Verdict(decision: "approve" | "reject", reason: str)

and provide the two functions `pipeline.py` calls, plus the name of the
model your agents use, so the trace records it:

    make_plan(question: str) -> Plan
    review(question: str, answer: str, evidence: list[str]) -> Verdict | None
    MODEL_NAME: str                         for example LARGE.name

Your `validate_plan` checks steps against the tools the agent actually has
(`tools.REGISTRY`) instead of week 5's KNOWN_FILES. Your reviewer sees the
answer and the evidence and not the agent's reasoning, for the reason week 5
gave: a reviewer that inherits the reasoning inherits the mistake.

`review` returning None means "not reviewed". The stub returns None rather
than an approval, because a stub that approves everything would be a stub
claiming to have checked something.

If week 5 measured that the plain loop wins, keep all three pass-throughs
and delete all three `@stub` lines below, and say so in DECISIONS.md. A
pass-through you chose is a design. One you skipped is a stub.
"""

from __future__ import annotations

import asyncio
from typing import Literal

from pydantic import BaseModel, Field
from pydantic_ai import Agent, NativeOutput

from project.models import LARGE, pydantic_ai_model

from .tools import REGISTRY

MODEL_NAME = LARGE.name
MODEL = pydantic_ai_model(LARGE)
MIN_STEPS, MAX_STEPS = 2, 6


class Plan(BaseModel):
    goal: str
    steps: list[str] = Field(
        description="Two to six short steps, in order, one sentence each. "
                    "One step names search_services or compute.")


class Verdict(BaseModel):
    decision: Literal["approve", "reject"]
    reason: str = Field(max_length=200)


planner = Agent(
    MODEL, output_type=NativeOutput(Plan), retries=3,
    system_prompt=(
        "You plan how to answer a resident of a commune help desk. You have "
        "NO tools and you must not attempt to act: you are producing a plan "
        "that a person will read before anything runs.\n"
        "Keep it to between two and six steps. The agent that will carry "
        "the plan out can call search_services and compute. Name one of "
        "those tools in a step."))


def make_plan(question: str) -> Plan:
    """The week 5 planner, flat, with the help desk's tools instead of files."""
    result = asyncio.run(planner.run(question))
    return result.output


def validate_plan(plan: Plan) -> tuple[bool, list[str]]:
    """Free checks. Steps must be few, and one must name a real tool."""
    problems: list[str] = []
    if not MIN_STEPS <= len(plan.steps) <= MAX_STEPS:
        problems.append(f"{len(plan.steps)} steps, expected {MIN_STEPS} to "
                        f"{MAX_STEPS}")
    names = set(REGISTRY)
    if not any(name in step for step in plan.steps for name in names):
        problems.append("no step names a tool the agent has: "
                        + ", ".join(sorted(names)))
    return not problems, problems


def review(question: str, answer: str,
           evidence: list[str]) -> Verdict | None:
    """Not shipped. Week 5 measured that the reviewer added cost and no greens."""
    del question, answer, evidence
    return None
