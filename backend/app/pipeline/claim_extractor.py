"""Heuristic check-worthy claim extraction for English and Tamil."""

from dataclasses import dataclass
import re
from typing import List

from app.pipeline.language import split_sentences

_NUM_RE = re.compile(r"\d+(?:[.,]\d+)?%?")
_CURRENCY_RE = re.compile(r"(₹|\$|€|£|rs\.?|rupees?|crore|lakh|million|billion|கோடி|லட்சம்|ரூபாய்)", re.IGNORECASE)
_EN_VERBS = re.compile(
    r"\b(announced|confirmed|approved|banned|launched|released|reported|claimed|stated|ordered|passed|arrested|died|killed|subsidy|waiver|free|alert|warning|study|found)\b",
    re.IGNORECASE,
)
_TA_VERBS = re.compile(
    r"(அறிவித்தார்|அறிவிப்பு|தெரிவித்தார்|உத்தரவிட்டார்|தடை|இலவசம்|மானியம்|கைது|முடிவு|அரசு|வெளியிட்டது|உறுதி)"
)
_OPINION_PREFIX = re.compile(
    r"^\s*(i think|in my opinion|we believe|maybe|perhaps|should|editorial|opinion)\b",
    re.IGNORECASE,
)


@dataclass
class ExtractedClaim:
    text: str
    score: float


def score_check_worthiness(sentence: str, language: str) -> float:
    if _OPINION_PREFIX.match(sentence):
        return 0.15

    score = 0.25
    if _NUM_RE.search(sentence):
        score += 0.25
    if _CURRENCY_RE.search(sentence):
        score += 0.20
    if language == "ta":
        if _TA_VERBS.search(sentence):
            score += 0.25
    else:
        if _EN_VERBS.search(sentence):
            score += 0.20
        # Capitalized proper-noun heuristic (skip first word)
        words = sentence.split()
        caps = sum(1 for w in words[1:] if len(w) > 2 and w[0].isupper())
        if caps >= 2:
            score += 0.10

    if 30 <= len(sentence) <= 280:
        score += 0.10
    return round(min(score, 0.99), 3)


def extract_claims(title: str | None, content: str, language: str, max_claims: int = 5) -> List[ExtractedClaim]:
    """Extract and rank the most checkable factual claims."""
    candidates: List[str] = []
    if title and len(title.strip()) >= 10:
        candidates.append(title.strip())
    for sent in split_sentences(content, language):
        if sent not in candidates:
            candidates.append(sent)

    if not candidates:
        return [ExtractedClaim(text=content[:280].strip(), score=0.40)]

    scored = [ExtractedClaim(text=c, score=score_check_worthiness(c, language)) for c in candidates]
    scored.sort(key=lambda x: x.score, reverse=True)
    return scored[:max_claims]
