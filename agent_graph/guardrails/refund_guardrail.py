from __future__ import annotations
import re

_DOLLAR_PATTERN = re.compile(r"\$\s?\d")
_REFUND_CONTEXT_WORDS = ("refund", "credit", "compensat", "reimburse")
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")


def contains_unauthorized_refund_commitment(text: str) -> bool:
    for sentence in _SENTENCE_SPLIT.split(text):
        lower = sentence.lower()
        if _DOLLAR_PATTERN.search(sentence) and any(w in lower for w in _REFUND_CONTEXT_WORDS):
            return True
    return False
