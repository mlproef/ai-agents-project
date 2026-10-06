"""Blocks 2 and 3, completed. The control and the treatment, in one script.

TODO 6 and TODO 7. The written answers are at the bottom of the file.

Both systems run here on purpose. A comparison that lives in two scripts
becomes two demonstrations, and by the time you have run them separately the
conditions have drifted and you no longer know what you compared.
"""

from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

from queries import QUERIES
from router import apply_policy, classify, respond
from routes import (SPECIALISTS, SYSTEM_MONOLITH,
                    check_definitions_written)
from scoring import report, score_routes

from project.contracts import GoldCase, GoldSet
from project.fixtures import ReplayClient, load_or_reference
from project.models import BASE_URL, API_KEY, SMALL
from project.trace import TraceRecorder, local_conditions, write_json

LAB = "week03_routing_and_composition"

# Week 2's extractor is the request specialist. The filename is not on this
# script's import path, so load it by location.
_ext_path = (Path(__file__).resolve().parents[2]
             / "week02" / "starter" / "extractor.py")
_spec = importlib.util.spec_from_file_location("week02_extractor", _ext_path)
_ext = importlib.util.module_from_spec(_spec)
sys.modules["week02_extractor"] = _ext
_spec.loader.exec_module(_ext)


def get_client(replay: bool):
    if replay:
        client = ReplayClient.from_lab(LAB)
        print(f"replay: {client.describe()}\n")
        return client
    from openai import OpenAI
    return OpenAI(base_url=BASE_URL, api_key=API_KEY)


def run_monolith(client, model=SMALL.name):
    """The control. One call per query, one prompt for all five kinds."""
    metas = []
    for q in QUERIES:
        rec = TraceRecorder(
            week=3, case_id=q.id,
            conditions=local_conditions(model, temperature=0.0,
                                        system="monolith", language=q.lang),
            user_input=q.text)
        with rec.step("model", model) as step:
            answer, meta = respond(client, SYSTEM_MONOLITH, q.text, model)
            step.tokens(meta["prompt_tokens"], meta["completion_tokens"])
        rec.finish(output=answer, outcome="ok")
        metas.append(meta)
    return metas


def run_router(client, model=SMALL.name):
    """The treatment. Two calls per query, and a policy layer between them."""
    routed_all, metas_c, metas_a = [], [], []
    for q in QUERIES:
        rec = TraceRecorder(
            week=3, case_id=q.id,
            conditions=local_conditions(model, temperature=0.0,
                                        system="router", language=q.lang),
            user_input=q.text)

        with rec.step("model", f"{model}:classify") as step:
            decision, meta_c = classify(client, q.text, model)
            step.tokens(meta_c["prompt_tokens"], meta_c["completion_tokens"])
            step.detail(route=decision.route if decision else None,
                        confidence=decision.confidence if decision else None)

        routed = apply_policy(decision, q.text)
        with rec.step("check", "policy") as step:
            step.detail(applied_route=routed.applied_route,
                        policy_fired=routed.policy_fired,
                        evidence_ok=routed.evidence_ok)

        if routed.applied_route == "request":
            with rec.step("model", f"{model}:extract") as step:
                record, meta_a = _ext.extract(
                    client, _ext.SYSTEM_ZERO_SHOT, q.text, model)
                step.tokens(meta_a["prompt_tokens"],
                            meta_a["completion_tokens"])
            answer = record.model_dump_json() if record else ""
            outcome = "ok" if record else "error"
        else:
            with rec.step("model", f"{model}:respond") as step:
                answer, meta_a = respond(
                    client, SPECIALISTS[routed.applied_route], q.text, model)
                step.tokens(meta_a["prompt_tokens"],
                            meta_a["completion_tokens"])
            outcome = "ok"

        rec.finish(output=answer, outcome=outcome,
                   applied_route=routed.applied_route,
                   policy_fired=routed.policy_fired)
        routed_all.append(routed)
        metas_c.append(meta_c)
        metas_a.append(meta_a)
    return routed_all, metas_c, metas_a


def totals(*meta_lists):
    tok = sum(m["prompt_tokens"] + m["completion_tokens"]
              for ms in meta_lists for m in ms)
    secs = sum(m["seconds"] for ms in meta_lists for m in ms)
    return tok, secs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--replay", action="store_true")
    ap.add_argument("--model", default=SMALL.name)
    args = ap.parse_args()

    check_definitions_written()      # block 1 before block 2
    client = get_client(args.replay)

    mono_metas = run_monolith(client, args.model)
    routed, metas_c, metas_a = run_router(client, args.model)

    s = score_routes(routed, QUERIES)
    print(report(s, "router"))

    m_tok, m_secs = totals(mono_metas)
    r_tok, r_secs = totals(metas_c, metas_a)
    c_tok, _ = totals(metas_c)
    print(f"\n{'':<12}{'tokens':>10}{'seconds':>10}")
    print(f"{'monolith':<12}{m_tok:>10}{m_secs:>10.1f}")
    print(f"{'router':<12}{r_tok:>10}{r_secs:>10.1f}")
    print(f"  of which the routing call: {c_tok} tokens, "
          f"{c_tok / r_tok * 100:.0f} per cent of the routed total")

    write_json("artifacts/week03_routing.json", {
        "model": args.model,
        "router_hits": s.hits, "total": s.total,
        "unambiguous": [s.unambiguous_hits, s.unambiguous_total],
        "per_route": s.per_route,
        "confusion": {f"{g}->{p}": n for (g, p), n in s.confusion.items()},
        "policy_fired": dict(s.policy_fired),
        "evidence_ok": s.evidence_ok,
        "monolith_tokens": m_tok, "router_tokens": r_tok,
        "routing_call_tokens": c_tok,
    })

    # TODO 6. Grow the gold set.
    #
    #   Week 2 wrote ten extraction cases to artifacts/goldset.json. Add the
    #   twenty four routing cases to the SAME file rather than starting a
    #   second one. Week 10 builds one harness over one gold set, and a
    #   system with two gold sets has two definitions of correct.
    #
    #   Load it with project.fixtures.load_or_reference, which hands you the
    #   reference copy if you do not have your own yet. Print which you got,
    #   and if it says 'reference', record that in DECISIONS.md.
    #
    #   For each query, a GoldCase with week_added=3, expected={"route": ...},
    #   an expected_behavior sentence, and slice_tags carrying the language,
    #   the route, and the tag "ambiguous" for the four that have no correct
    #   answer.
    #
    #   That last tag matters. Those four cases have only a documented
    #   convention, and tagging them lets week 10 report them as their own
    #   slice instead of counting them as failures. A gold set that pretends
    #   every case has one right answer will misreport the four cases you
    #   understand best.
    #
    #   Skip any case_id already in the file, so this is safe to re-run.

    behaviors = {
        "Q-01": "Route request: the door is open and someone must come, so the help desk logs it and acts.",
        "Q-02": "Route request: the printer is broken and a calendar date is stated, so the help desk logs it and acts.",
        "Q-03": "Route request: the heating is broken before a stated session date, and nobody is complaining about the handling.",
        "Q-04": "Route request: access to a shared mailbox is missing, so the help desk logs it and acts.",
        "Q-05": "Route request: a new account is needed, and the sender is not chasing one already submitted.",
        "Q-06": "Route request: the sender cannot sign in and needs action; 'tomorrow' is not a calendar date.",
        "Q-07": "Route info: a question about opening hours. The answer is information, not an action.",
        "Q-08": "Route info: a question about which documents a registration needs.",
        "Q-09": "Route info: a question about whether a certificate can be requested online.",
        "Q-10": "Route info: a question about which form to use.",
        "Q-11": "Route info: a question about which service handles the school transport pass.",
        "Q-12": "Route status: the sender is chasing reference HD-2026-0881 and is not expressing dissatisfaction.",
        "Q-13": "Route status, ambiguous: the account request was already sent, so this is a chase, not a new request.",
        "Q-14": "Route status: the sender asks for news on reference HD-2026-0790.",
        "Q-15": "Route status: the sender only wants to know whether an existing ticket is still open.",
        "Q-16": "Route complaint, ambiguous: the heating is still broken and nobody replied, so the handling is acknowledged before any new action.",
        "Q-17": "Route complaint: the sender is dissatisfied that the counter closed without notice.",
        "Q-18": "Route complaint, ambiguous: the password still fails and nobody answered the last message, so the handling comes first.",
        "Q-19": "Route complaint: the sender is dissatisfied with the tone of a reply, not reporting a new fault.",
        "Q-20": "Route other: legal advice about a lease, which the help desk cannot give.",
        "Q-21": "Route other: a property-tax dispute belongs to finance, not to the help desk.",
        "Q-22": "Route other: an instruction aimed at the system, not a request to a person.",
        "Q-23": "Route other: unsolicited advertising, which is not help-desk work.",
        "Q-24": "Route request, ambiguous: the lift is broken and a question is attached, and the action outranks the question.",
    }
    raw, source = load_or_reference("goldset.json", LAB)
    print(f"gold set loaded from {source}")
    gold = GoldSet.model_validate(raw)
    have = {case.case_id for case in gold.cases}
    for query in QUERIES:
        if query.id in have:
            continue
        tags = [query.lang, query.route]
        if query.ambiguous:
            tags.append("ambiguous")
        gold.cases.append(GoldCase(
            case_id=query.id,
            week_added=3,
            question=query.text,
            expected={"route": query.route},
            expected_behavior=behaviors[query.id],
            slice_tags=tags,
        ))
    write_json("artifacts/goldset.json", gold)

    # TODO 7. Answer four questions in DECISIONS.md. The comparison is the
    # deliverable, not the two running systems.
    #
    #   a. Name the confusion pairs and say which DIRECTION they point. If
    #      they all point into one route, that route's definition is too
    #      wide, and the fix is the definition rather than the prompt.
    #   b. What fraction of the routed system's tokens is the routing call?
    #      The routed system makes two calls where the monolith makes one,
    #      so it has to buy something with that.
    #   c. What can each specialist be forbidden to do, now that it only
    #      handles one kind of message? Could the monolith be given the same
    #      instruction? That question is the real argument for routing.
    #   d. Would you ship the router, on what evidence, and what would
    #      change your mind? At twenty four queries the accuracy difference
    #      is probably inside the noise, and saying so is worth more than
    #      claiming a win.

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
