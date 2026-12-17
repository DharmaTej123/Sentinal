from __future__ import annotations
import time
from sqlalchemy.orm import Session

from agent_graph.checkpointer import get_checkpointer
from agent_graph.graph import compile_graph
from agent_graph.mcp_client import call_mcp_tool
from agent_graph.state import GraphState
from db.models import AgentRun, Ticket, TicketStatus


def run_ticket_through_graph(ticket_id: str, db: Session) -> Ticket:
    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise ValueError(f"Ticket {ticket_id} not found")

    initial_state: GraphState = {"ticket_id": str(ticket.id), "subject": ticket.subject, "body": ticket.body}
    ticket.status = TicketStatus.processing
    ticket.graph_thread_id = str(ticket.id)
    db.commit()

    with get_checkpointer() as checkpointer:
        graph = compile_graph(checkpointer=checkpointer)
        config = {"configurable": {"thread_id": str(ticket.id)}}
        final_state: GraphState = dict(initial_state)
        last_yield_at = time.monotonic()

        for step in graph.stream(initial_state, config=config, stream_mode="updates"):
            now = time.monotonic()
            elapsed_ms = int((now - last_yield_at) * 1000)
            last_yield_at = now
            for node_name, node_output in step.items():
                final_state.update(node_output)
                iteration = final_state.get("revision_count", 0)
                db.add(AgentRun(
                    ticket_id=ticket.id, node_name=node_name, iteration=iteration,
                    input_data={k: v for k, v in final_state.items() if k in ("subject", "body", "category")},
                    output_data=_json_safe(node_output), confidence=node_output.get("confidence"), latency_ms=elapsed_ms,
                ))
        db.commit()

    ticket.category = final_state.get("category")
    ticket.urgency = final_state.get("urgency")
    ticket.sentiment = final_state.get("sentiment")
    db.commit()

    requires_review = final_state.get("requires_human_review", False)
    draft_text = final_state.get("draft_response", "")

    call_mcp_tool("post_ticket_message", {"ticket_id": str(ticket.id), "sender_type": "ai_agent", "content": draft_text})

    if requires_review:
        call_mcp_tool("create_escalation", {
            "ticket_id": str(ticket.id), "reason": final_state.get("escalation_reason", "unspecified"),
            "draft_response": draft_text, "draft_confidence": final_state.get("confidence"),
        })
    else:
        call_mcp_tool("update_ticket_status", {"ticket_id": str(ticket.id), "status": "resolved"})

    db.refresh(ticket)
    return ticket


def _json_safe(node_output: dict) -> dict:
    import json
    return json.loads(json.dumps(node_output, default=str))
