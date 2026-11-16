"""Block 3. The gate, and what the state will not tell you. TODO 7.

Run it as TWO separate invocations. That is the whole exercise: if the pause
only survives inside one script, it is a session variable with extra steps.

    python 02_gate.py start
    python 02_gate.py resume approve      # or reject, or edit

The written answer is at the bottom, and the second half of it is the part
that is not on any slide.
"""

from __future__ import annotations

import sys
import time
from datetime import datetime, timezone

from faults import FaultPlan
from graph import build, initial
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter, SpanExportResult
from opentelemetry.trace import ProxyTracerProvider, StatusCode

import tools
from project.trace import repo_root, write_json

DB = repo_root() / "artifacts" / "week08_runs.sqlite"
TRACE_DB = repo_root() / "artifacts" / "week08_trace.sqlite"
CASE = "RB-2026-0042"
# Short on purpose. The proof has to finish in one sitting, and the decision
# is the same at two seconds as it would be at two days: nobody answered,
# so nothing is submitted.
APPROVAL_TIMEOUT_S = 2.0


def show(graph, cfg) -> None:
    snap = graph.get_state(cfg)
    print(f"    next node:     {snap.next}")
    print(f"    side effects:  {snap.values.get('side_effects')}")
    print(f"    events:        {snap.values.get('events')}")


def paused_seconds(payload: dict) -> float:
    paused = datetime.fromisoformat(payload["paused_at"])
    if paused.tzinfo is None:
        paused = paused.replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - paused).total_seconds()


def finish(graph, cfg, out, verdict: str, by: str, timer_fired: bool) -> None:
    print(f"    submitted: {out.get('submitted')}")
    print(f"    decision:  {out.get('decision')}")
    print(f"    fee now:   {out.get('fee')}")
    show(graph, cfg)

    record = {"case_id": CASE, "verdict": verdict, "by": by,
              "submitted": out.get("submitted"),
              "decision": out.get("decision"),
              "arguments": out.get("fee"),
              "evidence": out.get("passages"),
              "events": out.get("events"),
              "timer_fired": timer_fired}
    write_json("artifacts/week08_approval.json", record)
    print("\n  decision record written to artifacts/week08_approval.json")


class _SpanList(SpanExporter):
    """Keeps the spans of one run so the homework trace is a file."""

    def __init__(self) -> None:
        self.rows: list[dict] = []

    def export(self, spans) -> SpanExportResult:
        for span in spans:
            self.rows.append({
                "name": span.name,
                "trace_id": format(span.context.trace_id, "032x"),
                "status": span.status.status_code.name,
                "attributes": dict(span.attributes or {}),
            })
        return SpanExportResult.SUCCESS

    def shutdown(self) -> None:
        return None


def trace_run() -> int:
    """One run: search retries, the fallback answers, the timer rejects."""
    exporter = _SpanList()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    current = trace.get_tracer_provider()
    if isinstance(current, ProxyTracerProvider):
        trace.set_tracer_provider(provider)
    else:
        current.add_span_processor(SimpleSpanProcessor(exporter))
    tracer = trace.get_tracer("week08")

    calls = {"search": 0}
    real_search, real_fallback = tools.search, tools.keyword_fallback

    def traced_search(plan, topic):
        calls["search"] += 1
        with tracer.start_as_current_span("retry") as span:
            span.set_attribute("tool", "search")
            span.set_attribute("attempt", calls["search"])
            try:
                return real_search(plan, topic)
            except Exception as exc:
                span.set_attribute("error", type(exc).__name__)
                span.set_status(StatusCode.ERROR)
                raise

    def traced_fallback(plan, topic):
        with tracer.start_as_current_span("fallback") as span:
            span.set_attribute("tool", "keyword_fallback")
            span.set_status(StatusCode.OK)
            return real_fallback(plan, topic)

    tools.search = traced_search
    tools.keyword_fallback = traced_fallback

    plan = FaultPlan.parse("search:timeout@1.0", seed=42)
    TRACE_DB.unlink(missing_ok=True)
    cfg = {"configurable": {"thread_id": CASE + "-trace"}}
    try:
        with SqliteSaver.from_conn_string(str(TRACE_DB)) as saver:
            graph = build(plan, saver)
            with tracer.start_as_current_span("run"):
                graph.invoke(initial(CASE, "parking vignette"), cfg)
                snap = graph.get_state(cfg)
                age = paused_seconds(snap.interrupts[0].value)
                if age < APPROVAL_TIMEOUT_S:
                    time.sleep(APPROVAL_TIMEOUT_S - age)
                out = graph.invoke(
                    Command(resume={"verdict": "reject", "by": "timer"}), cfg)
    finally:
        tools.search = real_search
        tools.keyword_fallback = real_fallback

    names = [row["name"] for row in exporter.rows]
    print("  one trace, spans in order:")
    for row in exporter.rows:
        if row["name"] == "run":
            continue
        attrs = " ".join(f"{k}={v}" for k, v in row["attributes"].items())
        print(f"    {row['name']:<10} {row['status']:<6} {attrs}")
    print(f"\n    submitted: {out.get('submitted')}")
    print(f"    decision:  {out.get('decision')}")
    needed = {"retry", "fallback", "gate"}
    missing = needed - set(names)
    if missing or len({row['trace_id'] for row in exporter.rows}) != 1:
        print(f"  trace is missing {sorted(missing) or 'a single trace id'}")
        return 1
    write_json("artifacts/week08_trace.json", {"spans": exporter.rows})
    print("\n  trace written to artifacts/week08_trace.json")
    return 0


def main() -> int:
    mode = sys.argv[1] if len(sys.argv) > 1 else "start"
    if mode == "trace":
        return trace_run()
    verdict = sys.argv[2] if len(sys.argv) > 2 else "approve"
    cfg = {"configurable": {"thread_id": CASE}}
    plan = FaultPlan.parse("")          # no faults, the gate is the subject

    DB.parent.mkdir(parents=True, exist_ok=True)
    if mode == "start":
        DB.unlink(missing_ok=True)

    with SqliteSaver.from_conn_string(str(DB)) as saver:
        graph = build(plan, saver)

        if mode == "start":
            out = graph.invoke(initial(CASE, "parking vignette"), cfg)
            payload = out["__interrupt__"][0].value
            print("  the run has PAUSED at the gate\n")
            print(f"    action:    {payload['action']}")
            print(f"    arguments: {payload['arguments']}")
            print(f"    evidence:  {payload['evidence']}")
            print(f"    degraded:  {payload['degraded']}")
            show(graph, cfg)
            print("\n  This process can now exit, or be killed. Then run:")
            print("    python 02_gate.py resume approve")
            print(f"  With no answer, after {APPROVAL_TIMEOUT_S:.0f}s:")
            print("    python 02_gate.py timeout")
            return 0

        before = graph.get_state(cfg)
        if not before.next:
            raise SystemExit("Nothing is paused. Run `start` first.")

        by = "a.muller"
        timer_fired = False
        if mode == "timeout":
            age = paused_seconds(before.interrupts[0].value)
            if age < APPROVAL_TIMEOUT_S:
                print(f"  timer has not fired ({age:.2f}s of "
                      f"{APPROVAL_TIMEOUT_S:.0f}s)")
                print("  the run is still paused and nothing was submitted")
                show(graph, cfg)
                return 0
            print(f"  timer fired after {age:.2f}s with no answer")
            print("  treating that as reject\n")
            verdict = "reject"
            by = "timer"
            timer_fired = True
        else:
            print("  resuming a run this process did not create")
            print(f"    it was paused before: {before.next}\n")

        resume = {"verdict": verdict, "by": by}
        if verdict == "edit":
            # The approver's most common response is neither approve nor
            # reject: it is approve with one field changed. A gate with no
            # edit path throws away correct work and trains the approver to
            # approve rather than to correct.
            resume["arguments"] = {"fee": {"fee_eur": 55.0, "period": "year"}}

        out = graph.invoke(Command(resume=resume), cfg)
        finish(graph, cfg, out, verdict, by, timer_fired)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
