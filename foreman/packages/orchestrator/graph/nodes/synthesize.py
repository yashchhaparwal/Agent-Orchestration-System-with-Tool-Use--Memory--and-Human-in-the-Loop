"""Supervisor synthesis node: accepted results → one typed Deliverable."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Sequence
from typing import Any

import structlog
from pydantic import BaseModel, ValidationError

from packages.orchestrator.graph.deps import GraphDeps
from packages.orchestrator.graph.state import TaskState, event
from packages.orchestrator.llm.chains import extract_json
from packages.orchestrator.loop.messages import system_message, user_message
from packages.orchestrator.tracing.otel import span
from packages.shared.errors import RetryableError, SchemaValidationError
from packages.shared.types.cost import CostEntry
from packages.shared.types.deliverable import Deliverable
from packages.shared.types.gate import ToolEvent
from packages.shared.types.plan import ExecutionPlan
from packages.shared.types.subtask import SubtaskResult

log = structlog.get_logger(__name__)


MIN_DRAFT_CHARS = 40  # shorter values (an address, a subject) are too common to search and replace


class HumanEdit(BaseModel):
    """A tool call that ran with a person's arguments instead of the agent's."""

    subtask_id: str
    tool: str
    proposed: dict[str, Any]
    approved: dict[str, Any]


def executed_edits(deps: GraphDeps, state: TaskState) -> list[HumanEdit]:
    """Only edits that took effect: a changed call can still be refused by the tool's schema."""
    ran = {
        (e.subtask_id, e.tool)
        for e in (ToolEvent.model_validate(t) for t in state.get("tool_events") or [])
        if e.ok
    }
    edits = [
        HumanEdit(
            subtask_id=row.subtask_id or "",
            tool=str(row.proposed_action.get("tool") or ""),
            proposed=row.proposed_action.get("arguments") or {},
            approved=(row.decision_payload or {}).get("arguments") or {},
        )
        for row in deps.approvals.edited_calls(state["task_id"])
    ]
    return [e for e in edits if (e.subtask_id, e.tool) in ran]


def drop_superseded(output: str, edits: Sequence[HumanEdit]) -> str:
    """Takes the agent's draft out of a result once a person has approved different text."""
    for edit in edits:
        for name, draft in edit.proposed.items():
            if (
                isinstance(draft, str)
                and len(draft.strip()) >= MIN_DRAFT_CHARS
                and draft != edit.approved.get(name)
            ):
                output = output.replace(
                    draft.strip(), f"[draft {name} replaced by the approved version below]"
                )
    return output


def render_edit(edit: HumanEdit) -> str:
    fields = "\n\n".join(f"### {name}\n{value}" for name, value in edit.approved.items())
    return (
        f"## Approved version — {edit.tool} in {edit.subtask_id}\n"
        "A person edited this call before allowing it, and this is what was used. It replaces every "
        "earlier draft and anything the results say about that draft. Reproduce it word for word.\n\n"
        f"{fields}"
    )


def render_synthesis(state: TaskState, edits: Sequence[HumanEdit] = ()) -> str:
    plan = ExecutionPlan.model_validate(state["plan"])
    results = {
        k: SubtaskResult.model_validate(v) for k, v in (state.get("subtask_results") or {}).items()
    }
    blocks = [f"## Request\n{state['request'].strip()}"]
    for sid in plan.order():
        sub, res = plan.by_id()[sid], results.get(sid)
        if res is None:
            continue
        blocks.append(
            f"## Result {sid} — {sub.specialist.value}: {sub.description.strip()}\n"
            f"status: {res.status.value} · confidence: {res.self_confidence:.2f}\n"
            f"sources: {json.dumps(res.sources)}\n\n{drop_superseded(res.output.strip(), edits)}"
            + (f"\n\nnotes: {res.notes.strip()}" if res.notes.strip() else "")
        )
    blocks.extend(render_edit(e) for e in edits)
    blocks.append("Assemble the final deliverable as JSON.")
    return "\n\n".join(blocks)


MIN_BODY_CHARS = 200
SUBSTANTIAL_INPUT_CHARS = 400


def degenerate(deliverable: Deliverable, state: TaskState) -> bool:
    """A placeholder body ("final", "see above") when the accepted results carried real content."""
    inputs = sum(
        len(str((v.get("output") if isinstance(v, dict) else getattr(v, "output", "")) or ""))
        for v in (state.get("subtask_results") or {}).values()
    )
    return inputs >= SUBSTANTIAL_INPUT_CHARS and len(deliverable.body.strip()) < MIN_BODY_CHARS


def make_synthesize_node(deps: GraphDeps):  # type: ignore[no-untyped-def]
    async def synthesize(state: TaskState) -> dict[str, Any]:
        costs: list[CostEntry] = []
        llm = deps.llm_for(deps.supervisor.role).with_cost_sink(costs.append)
        edits = await asyncio.to_thread(executed_edits, deps, state)
        messages = [
            system_message(deps.synthesize_prompt),
            user_message(render_synthesis(state, edits)),
        ]
        with span("node.synthesize", task_id=state["task_id"]) as s:
            try:
                deliverable: Deliverable | None = None
                for attempt in range(2):
                    resp = await llm.chat(
                        messages,
                        response_schema=Deliverable.model_json_schema(),
                        schema_name="Deliverable",
                        max_tokens=6000,
                        timeout_s=deps.config.llm_timeout_s,
                    )
                    candidate = Deliverable.model_validate(extract_json(resp.content))
                    if not degenerate(candidate, state):
                        deliverable = candidate
                        break
                    log.warning(
                        "synthesize.degenerate",
                        task_id=state["task_id"],
                        attempt=attempt + 1,
                        body_chars=len(candidate.body.strip()),
                    )
                    messages = [
                        *messages,
                        {"role": "assistant", "content": resp.content or ""},
                        user_message(
                            "That deliverable has no body. Write the COMPLETE deliverable in the "
                            "`body` field: every result above, in full, in Markdown, citing sources."
                        ),
                    ]
                if deliverable is None:
                    raise SchemaValidationError(
                        "the deliverable body was empty twice — refusing to deliver a placeholder"
                    )
            except (RetryableError, SchemaValidationError, ValidationError) as e:
                s.set_attribute("error", str(e)[:500])
                log.error("synthesize.failed", task_id=state["task_id"], error=str(e)[:300])
                return {
                    "status": "failed",
                    "error": f"synthesis failed: {str(e)[:400]}",
                    "cost_ledger": costs,
                    "events": [event("failed", "synthesis failed", node="synthesize")],
                }
            s.set_attribute("confidence", deliverable.confidence)
            return {
                "final_output": deliverable,
                "cost_ledger": costs,
                "events": [
                    event(
                        "synthesized",
                        f"deliverable: {deliverable.title}",
                        node="synthesize",
                        confidence=deliverable.confidence,
                    )
                ],
            }

    return synthesize
