"""Semantic similarity + stance detection (supports / contradicts / unrelated)."""

import hashlib
import math
import re
from typing import Tuple

from app.pipeline.evidence.base import EvidenceCandidate

_TOKEN_RE = re.compile(r"[\w\u0b80-\u0bff]+", re.UNICODE)

# Fact-check textual rating cues (English & Tamil)
_FALSE_RATING_RE = re.compile(
    r"\b(false|fake|hoax|fabricated|incorrect|debunked|misleading|unproven|pants on fire|altered|fake news)\b|(பொய்|தவறான|வதந்தி|ஆதாரமற்ற)",
    re.IGNORECASE,
)
_TRUE_RATING_RE = re.compile(
    r"\b(true|accurate|verified|correct|confirmed|authentic)\b|(உண்மை|சரியானது|உறுதி)",
    re.IGNORECASE,
)
_CONTRADICT_TEXT_RE = re.compile(
    r"\b(false|fake|hoax|denied|refuted|debunked|no such|not true|incorrect|fabricated|clarified that no)\b|(பொய்|மறுப்பு|மறுத்துள்ளது|வதந்தி|தவறானது|அத்தகைய அறிவிப்பு இல்லை)",
    re.IGNORECASE,
)
_SUPPORT_TEXT_RE = re.compile(
    r"\b(confirmed|announced|officially|approved|verified|launched|stated that)\b|(உறுதி|அறிவித்துள்ளது|உண்மை|வெளியிட்டுள்ளது|ஒப்புதல்)",
    re.IGNORECASE,
)


def _tokens(text: str) -> list[str]:
    return [t.lower() for t in _TOKEN_RE.findall(text) if len(t) > 2]


def cosine_similarity(a: str, b: str) -> float:
    """Fast lexical TF cosine similarity (baseline; swap for MiniLM-L12 in transformer mode)."""
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0
    freq_a: dict[str, int] = {}
    freq_b: dict[str, int] = {}
    for w in ta:
        freq_a[w] = freq_a.get(w, 0) + 1
    for w in tb:
        freq_b[w] = freq_b.get(w, 0) + 1
    common = set(freq_a) & set(freq_b)
    dot = sum(freq_a[w] * freq_b[w] for w in common)
    mag_a = math.sqrt(sum(v * v for v in freq_a.values()))
    mag_b = math.sqrt(sum(v * v for v in freq_b.values()))
    if mag_a == 0 or mag_b == 0:
        return 0.0
    return round(min(dot / (mag_a * mag_b), 1.0), 3)


def independence_hash(candidate: EvidenceCandidate) -> str:
    """Group syndicated/copied passages sharing the same normalized headline/excerpt."""
    sig = f"{candidate.title.lower().strip()[:80]}|{candidate.excerpt.lower().strip()[:120]}"
    return hashlib.sha256(sig.encode("utf-8")).hexdigest()


def evaluate_stance(claim: str, candidate: EvidenceCandidate) -> Tuple[str, float]:
    """Return (stance, similarity) where stance ∈ {'supports', 'contradicts', 'unrelated'}."""
    combined = f"{candidate.title} {candidate.excerpt}"
    sim = cosine_similarity(claim, combined)

    # Strong fact-check API rating takes precedence when relevant
    if candidate.rating_hint:
        if _FALSE_RATING_RE.search(candidate.rating_hint) and sim >= 0.12:
            return "contradicts", max(sim, 0.55)
        if _TRUE_RATING_RE.search(candidate.rating_hint) and sim >= 0.12:
            return "supports", max(sim, 0.55)

    if sim < 0.15:
        return "unrelated", sim

    has_contra = bool(_CONTRADICT_TEXT_RE.search(candidate.excerpt))
    has_supp = bool(_SUPPORT_TEXT_RE.search(candidate.excerpt))

    if has_contra and not has_supp:
        return "contradicts", sim
    if has_supp and not has_contra:
        return "supports", sim
    if has_contra and has_supp:
        return "contradicts", sim
    return "unrelated", sim
