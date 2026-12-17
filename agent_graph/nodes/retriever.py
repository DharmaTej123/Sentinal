from __future__ import annotations
from agent_graph.mcp_client import call_mcp_tool
from agent_graph.state import GraphState, RetrievedChunkDict


def retriever_node(state: GraphState) -> dict:
    query = f"{state['subject']}\n\n{state['body']}"
    raw_results = call_mcp_tool("search_kb", {"query": query, "top_k": 4})
    chunks: list[RetrievedChunkDict] = [
        {"chunk_id": r.get("chunk_id", ""), "document_title": r["document_title"], "source_path": r["source_path"],
         "category": r["category"], "content": r["content"], "rrf_score": r["relevance_score"]}
        for r in raw_results
    ]
    return {"retrieved_chunks": chunks}
