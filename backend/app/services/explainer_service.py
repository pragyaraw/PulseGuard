"""
Two-tier explanation generator.

Tier 1 (always available, required by spec): a deterministic template that
turns an incident's already-computed evidence into plain English. No
network call, no API key, cannot invent anything because it only has
access to fields already stored on the Incident row.

Tier 2 (optional): if an LLM provider is configured, ask it to phrase the
SAME evidence more naturally. The prompt explicitly forbids the model from
adding facts or making its own fraud judgment — its only job is prose, the
detection decision was already made by the statistical pipeline. If the
call fails for any reason (no key, network error, bad response), we fall
back to tier 1 rather than surfacing an error to the merchant.
"""

from __future__ import annotations

import logging

from app.config import get_settings
from app.models.orm import Incident

logger = logging.getLogger(__name__)


def deterministic_explanation(incident: Incident) -> str:
    direction = "dropped" if incident.current_median < incident.baseline_median else "rose"
    return (
        f"Volume reached {incident.observed_count} transactions versus an expected "
        f"{incident.expected_count:.0f} for this time window ({incident.count_ratio:.1f}x). "
        f"Median order value {direction} from \u20b9{incident.baseline_median:,.0f} to "
        f"\u20b9{incident.current_median:,.0f} (KS statistic {incident.ks_statistic:.2f}), "
        f"a real shift in order value distribution. "
        f"Both detection gates passed: volume anomaly and value distribution shift. "
        f"That produced a {incident.severity} fraud spike alert with a risk score of "
        f"{incident.risk_score} out of 100."
    )


_EVIDENCE_PROMPT_TEMPLATE = """You are writing a one-paragraph explanation for a merchant fraud dashboard.
You are given ALREADY-COMPUTED evidence for a flagged incident. Rephrase it clearly and concisely
for a non-technical merchant. Do NOT add any fact not present below. Do NOT change or re-evaluate
the fraud determination, it was already decided by a statistical model; your only job is prose.

Evidence:
- Observed transactions in window: {observed_count}
- Expected transactions for this time slot: {expected_count:.0f}
- Volume ratio: {count_ratio:.1f}x
- Baseline median order value: \u20b9{baseline_median:,.0f}
- Current window median order value: \u20b9{current_median:,.0f}
- KS statistic (value distribution shift magnitude): {ks_statistic:.2f}
- Severity: {severity}
- Risk score: {risk_score}/100

Write 2-3 short, plain sentences, no preamble, no markdown. Write like a person, not
like marketing copy: no em dashes, no phrases like "AI powered" or "cutting edge",
no hyphens unless truly needed."""


def _evidence_prompt(incident: Incident) -> str:
    return _EVIDENCE_PROMPT_TEMPLATE.format(
        observed_count=incident.observed_count,
        expected_count=incident.expected_count,
        count_ratio=incident.count_ratio,
        baseline_median=incident.baseline_median,
        current_median=incident.current_median,
        ks_statistic=incident.ks_statistic,
        severity=incident.severity,
        risk_score=incident.risk_score,
    )


def _try_anthropic(incident: Incident) -> str | None:
    settings = get_settings()
    if not settings.anthropic_api_key:
        return None
    try:
        import anthropic

        client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
        resp = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=200,
            messages=[{"role": "user", "content": _evidence_prompt(incident)}],
        )
        text = "".join(block.text for block in resp.content if getattr(block, "type", None) == "text").strip()
        return text or None
    except Exception:
        logger.exception("Anthropic explainer call failed, falling back to deterministic")
        return None


def _try_openai(incident: Incident) -> str | None:
    settings = get_settings()
    if not settings.openai_api_key:
        return None
    try:
        import httpx

        resp = httpx.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {settings.openai_api_key}"},
            json={
                "model": "gpt-4o-mini",
                "max_tokens": 200,
                "messages": [{"role": "user", "content": _evidence_prompt(incident)}],
            },
            timeout=15,
        )
        resp.raise_for_status()
        text = resp.json()["choices"][0]["message"]["content"].strip()
        return text or None
    except Exception:
        logger.exception("OpenAI explainer call failed, falling back to deterministic")
        return None


def _try_gemini(incident: Incident) -> str | None:
    settings = get_settings()
    if not settings.gemini_api_key:
        return None
    try:
        import httpx

        resp = httpx.post(
            "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent"
            f"?key={settings.gemini_api_key}",
            json={"contents": [{"parts": [{"text": _evidence_prompt(incident)}]}]},
            timeout=15,
        )
        resp.raise_for_status()
        text = resp.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
        return text or None
    except Exception:
        logger.exception("Gemini explainer call failed, falling back to deterministic")
        return None


_PROVIDERS = {"anthropic": _try_anthropic, "openai": _try_openai, "gemini": _try_gemini}


def generate_explanation(incident: Incident) -> tuple[str, str]:
    """Returns (explanation_text, source) where source is 'llm' or 'deterministic'."""
    settings = get_settings()
    provider_fn = _PROVIDERS.get(settings.llm_provider)
    if provider_fn:
        text = provider_fn(incident)
        if text:
            return text, "llm"
    return deterministic_explanation(incident), "deterministic"
