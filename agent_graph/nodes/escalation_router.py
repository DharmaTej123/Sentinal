from __future__ import annotations
from agent_graph.guardrails.refund_guardrail import contains_unauthorized_refund_commitment
from agent_graph.state import GraphState

HARD_ESCALATE_CATEGORIES = {"refund", "legal"}
CONFIDENCE_THRESHOLD = 0.6


def escalation_router_node(state: GraphState) -> dict:
    reasons: list[str] = []
    category = state.get("category")
    if category in HARD_ESCALATE_CATEGORIES:
        reasons.append(f"category={category}")
    if not state.get("critic_passed", False):
        reasons.append("critic_did_not_pass_after_max_revisions")
    confidence = state.get("confidence", 0.0)
    if confidence < CONFIDENCE_THRESHOLD:
        reasons.append(f"low_confidence={confidence:.2f}")
    if not state.get("retrieved_chunks"):
        reasons.append("no_relevant_kb_content_found")
    if contains_unauthorized_refund_commitment(state.get("draft_response", "")):
        reasons.append("hard_guardrail:unauthorized_refund_commitment")
    return {"requires_human_review": bool(reasons), "escalation_reason": "; ".join(reasons)}
