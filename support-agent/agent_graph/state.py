from __future__ import annotations
from typing import TypedDict


class RetrievedChunkDict(TypedDict):
    chunk_id: str
    document_title: str
    source_path: str
    category: str
    content: str
    rrf_score: float


class GraphState(TypedDict, total=False):
    ticket_id: str
    subject: str
    body: str
    category: str
    urgency: str
    sentiment: str
    retrieved_chunks: list[RetrievedChunkDict]
    draft_response: str
    confidence: float
    sources_cited: list[str]
    mentions_refund_or_compensation: bool
    critic_passed: bool
    critic_feedback: str
    revision_count: int
    requires_human_review: bool
    escalation_reason: str
