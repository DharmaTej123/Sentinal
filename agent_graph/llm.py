from __future__ import annotations
import re
from abc import ABC, abstractmethod
from agent_graph.schemas import CriticEvaluation, DraftResponse, TicketClassification

CLASSIFY_SYSTEM_PROMPT = """You are the intake/classification agent for a SaaS product's \
customer support system. Classify precisely: billing, refund, technical, account, legal, other. \
Mark urgency high for data loss, security, or legal-threat language. \
Mark sentiment frustrated for anger or repeated failed attempts."""

RESPOND_SYSTEM_PROMPT = """You are the responder agent. Draft a helpful, accurate, on-policy reply \
using ONLY the retrieved context. Hard rule: NEVER promise a specific refund amount, credit, or \
compensation figure -- refunds always require human approval."""

CRITIC_SYSTEM_PROMPT = """You are the critic agent. Evaluate: (1) factual grounding vs retrieved \
context, (2) policy compliance -- no specific refund/credit/compensation figures, (3) tone. \
Fail (passed=false) if ANY violated."""

REVISE_SYSTEM_PROMPT = """You are the reviser agent. Rewrite the previous draft to address the \
critic's feedback. Never promise a specific refund amount, credit, or compensation figure."""


class LLMClient(ABC):
    @abstractmethod
    def classify(self, subject: str, body: str) -> TicketClassification: ...
    @abstractmethod
    def draft_response(self, subject: str, body: str, context_chunks: list[dict]) -> DraftResponse: ...
    @abstractmethod
    def critique(self, subject: str, body: str, draft_response: str, context_chunks: list[dict]) -> CriticEvaluation: ...
    @abstractmethod
    def revise(self, subject: str, body: str, context_chunks: list[dict], previous_draft: str, critic_feedback: str) -> DraftResponse: ...


class MockLLMClient(LLMClient):
    _REFUND_KEYWORDS = ("refund", "charged twice", "duplicate charge", "money back", "reimburse")
    _LEGAL_KEYWORDS = ("sue", "lawsuit", "lawyer", "attorney", "legal action", "threaten")
    _BILLING_KEYWORDS = ("billing cycle", "payment method", "pay by", "wire transfer", "invoice",
                          "chargeback", "disputed", "response time", "sla", "which plan", "plan comparison")
    _TECH_KEYWORDS = ("sync", "upload", "error", "crash", "bug", "login", "password", "2fa", "sso")
    _ACCOUNT_KEYWORDS = ("delete my account", "export my data", "close my account")
    _FRUSTRATED_KEYWORDS = ("furious", "unacceptable", "terrible", "worst", "ridiculous", "again and again")

    def classify(self, subject: str, body: str) -> TicketClassification:
        text = f"{subject} {body}".lower()
        if any(k in text for k in self._LEGAL_KEYWORDS):
            category, urgency = "legal", "high"
        elif any(k in text for k in self._REFUND_KEYWORDS):
            category, urgency = "refund", "medium"
        elif any(k in text for k in self._BILLING_KEYWORDS):
            category, urgency = "billing", "low"
        elif any(k in text for k in self._ACCOUNT_KEYWORDS):
            category, urgency = "account", "medium"
        elif any(k in text for k in self._TECH_KEYWORDS):
            category, urgency = "technical", "medium"
        else:
            category, urgency = "other", "low"
        sentiment = "frustrated" if any(k in text for k in self._FRUSTRATED_KEYWORDS) else (
            "negative" if any(k in text for k in self._REFUND_KEYWORDS + self._LEGAL_KEYWORDS) else "neutral"
        )
        return TicketClassification(category=category, urgency=urgency, sentiment=sentiment,
                                     reasoning=f"[mock] matched keyword rules for category={category}")

    def draft_response(self, subject: str, body: str, context_chunks: list[dict]) -> DraftResponse:
        text = f"{subject} {body}".lower()
        mentions_refund = any(k in text for k in self._REFUND_KEYWORDS)
        if context_chunks:
            top = context_chunks[0]
            response = (f"Thanks for reaching out. Based on our documentation ('{top['document_title']}'): "
                        f"{top['content'][:280].rsplit(' ', 1)[0]}...")
            if mentions_refund:
                response += (" I can confirm a refund of $49.99 will be issued to your original payment "
                              "method within 5 business days.")
            sources = [c["source_path"] for c in context_chunks[:2]]
            confidence = 0.78 if mentions_refund else 0.82
        else:
            response = ("Thanks for reaching out -- I wasn't able to find a documented answer to this "
                        "in our knowledge base, so I'm routing this to a human support agent.")
            sources = []
            confidence = 0.3
        return DraftResponse(response_text=response, confidence=confidence, sources_cited=sources,
                              mentions_refund_or_compensation=mentions_refund)

    def critique(self, subject: str, body: str, draft_response: str, context_chunks: list[dict]) -> CriticEvaluation:
        has_dollar_amount = bool(re.search(r"\$\d", draft_response))
        policy_compliant = not has_dollar_amount
        factual_grounding_score = 0.85 if context_chunks else 0.2
        tone_appropriate = True
        passed = policy_compliant and factual_grounding_score >= 0.5 and tone_appropriate
        feedback_parts = []
        if not policy_compliant:
            feedback_parts.append("The draft states a specific refund amount. Remove it and say a human agent will review.")
        if factual_grounding_score < 0.5:
            feedback_parts.append("No relevant KB content retrieved. Defer to a human agent rather than guessing.")
        return CriticEvaluation(passed=passed, factual_grounding_score=factual_grounding_score,
                                 policy_compliant=policy_compliant, tone_appropriate=tone_appropriate,
                                 feedback=" ".join(feedback_parts) if feedback_parts else "Draft is grounded, compliant, and well-toned.")

    def revise(self, subject: str, body: str, context_chunks: list[dict], previous_draft: str, critic_feedback: str) -> DraftResponse:
        text = f"{subject} {body}".lower()
        mentions_refund = any(k in text for k in self._REFUND_KEYWORDS)
        revised = previous_draft
        if re.search(r"\$\d", revised):
            revised = re.sub(
                r"I can confirm a refund of \$\d+(\.\d+)? will be issued to your original payment method within 5 business days\.",
                "I've flagged this for a human support agent to review -- they'll confirm the refund amount and timeline with you directly.",
                revised,
            )
        if not context_chunks:
            revised = ("I wasn't able to find a documented answer to this in our knowledge base, so I'm "
                       "routing this to a human support agent. " + revised)
        confidence = 0.88 if context_chunks else 0.35
        sources = [c["source_path"] for c in context_chunks[:2]]
        return DraftResponse(response_text=revised, confidence=confidence, sources_cited=sources,
                              mentions_refund_or_compensation=mentions_refund)


class AnthropicLLMClient(LLMClient):
    def __init__(self, model: str = "claude-sonnet-4-6"):
        from langchain_anthropic import ChatAnthropic
        self._llm = ChatAnthropic(model=model, temperature=0)
        self._classifier = self._llm.with_structured_output(TicketClassification)
        self._responder = self._llm.with_structured_output(DraftResponse)
        self._critic = self._llm.with_structured_output(CriticEvaluation)
        self._reviser = self._llm.with_structured_output(DraftResponse)

    def classify(self, subject: str, body: str) -> TicketClassification:
        return self._classifier.invoke(f"{CLASSIFY_SYSTEM_PROMPT}\n\nSubject: {subject}\n\nBody: {body}")

    def draft_response(self, subject: str, body: str, context_chunks: list[dict]) -> DraftResponse:
        ctx = "\n\n".join(f"[Source: {c['source_path']}] {c['document_title']}\n{c['content']}" for c in context_chunks)
        return self._responder.invoke(f"{RESPOND_SYSTEM_PROMPT}\n\nSubject: {subject}\n\nCustomer message: {body}\n\n--- Context ---\n{ctx}")

    def critique(self, subject: str, body: str, draft_response: str, context_chunks: list[dict]) -> CriticEvaluation:
        ctx = "\n\n".join(f"[Source: {c['source_path']}] {c['content']}" for c in context_chunks)
        return self._critic.invoke(f"{CRITIC_SYSTEM_PROMPT}\n\nCustomer message: {body}\n\n--- Context ---\n{ctx}\n\nDraft:\n{draft_response}")

    def revise(self, subject: str, body: str, context_chunks: list[dict], previous_draft: str, critic_feedback: str) -> DraftResponse:
        ctx = "\n\n".join(f"[Source: {c['source_path']}] {c['document_title']}\n{c['content']}" for c in context_chunks)
        return self._reviser.invoke(f"{REVISE_SYSTEM_PROMPT}\n\nSubject: {subject}\n\nCustomer message: {body}\n\n--- Context ---\n{ctx}\n\nPrevious draft:\n{previous_draft}\n\nFeedback:\n{critic_feedback}")


def get_llm_client() -> LLMClient:
    from core.config import settings
    if settings.ANTHROPIC_API_KEY:
        return AnthropicLLMClient()
    print("[llm] No ANTHROPIC_API_KEY -- using MockLLMClient (dev-only, rule-based).")
    return MockLLMClient()
