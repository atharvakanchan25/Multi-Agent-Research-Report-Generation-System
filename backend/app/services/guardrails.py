import re
import logging
from dataclasses import dataclass

from app.config import get_settings

logger = logging.getLogger(__name__)

# PII patterns — scrub before storing or sending to LLM
_PII_PATTERNS: list[tuple[re.Pattern, str]] = [
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b"), "<email>"),
    (re.compile(r"\b\d{3}[-.\s]?\d{3}[-.\s]?\d{4}\b"), "<phone>"),
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "<ssn>"),
    (re.compile(r"\b(?:\d[ -]*?){13,16}\b"), "<card_number>"),
]

# Blocked content keywords (basic moderation — extend as needed)
_BLOCKED_TERMS = frozenset([
    "how to make a bomb", "synthesize drugs", "child exploitation",
    "hack into", "bypass security", "malware",
])


@dataclass
class ValidationResult:
    valid: bool
    sanitized_input: str
    error: str = ""


def validate_and_sanitize(topic: str) -> ValidationResult:
    """
    Validates and sanitizes a research topic before it enters the graph.
    Checks: length, content moderation, PII scrubbing.
    """
    cfg = get_settings().guardrails

    topic = topic.strip()

    if not topic:
        return ValidationResult(valid=False, sanitized_input="", error="Topic cannot be empty.")

    if len(topic) > cfg.max_input_length:
        return ValidationResult(
            valid=False,
            sanitized_input="",
            error=f"Topic exceeds maximum length of {cfg.max_input_length} characters.",
        )

    if cfg.enable_content_moderation:
        lower = topic.lower()
        for term in _BLOCKED_TERMS:
            if term in lower:
                logger.warning("Blocked content detected in topic: %r", term)
                return ValidationResult(
                    valid=False,
                    sanitized_input="",
                    error="Topic contains disallowed content.",
                )

    sanitized = topic
    if cfg.enable_pii_scrub:
        sanitized = scrub_pii(topic)
        if sanitized != topic:
            logger.info("PII scrubbed from research topic")

    return ValidationResult(valid=True, sanitized_input=sanitized)


def scrub_pii(text: str) -> str:
    """Replace PII patterns with placeholders."""
    for pattern, replacement in _PII_PATTERNS:
        text = pattern.sub(replacement, text)
    return text


def check_iteration_limit(iterations: int, agent: str = "") -> bool:
    """Returns True if the agent has exceeded its iteration cap."""
    limit = get_settings().agents.max_iterations
    if iterations >= limit:
        logger.warning("Agent %r hit iteration limit (%d)", agent, limit)
        return True
    return False
