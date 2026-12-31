"""Honest evidence-first verdict engine with calibration & independence rules (SRS §7.4–7.5)."""

from dataclasses import dataclass
from datetime import datetime, timezone
import math
from typing import Dict, List, Optional, Tuple

from app.core.config import settings


@dataclass
class EvaluatedEvidence:
    source_name: str
    source_category: str
    url: str
    stance: str            # supports | contradicts | unrelated
    similarity: float
    reliability_weight: float
    independence_group: str
    provider: str
    is_mock: bool


@dataclass
class VerdictDecision:
    verdict: str           # likely_credible | potentially_misleading | likely_false | unverified
    confidence: float      # 0..100 calibrated model confidence
    tags: List[str]
    claim_statuses: List[str]


def temperature_scale(probability: float, temperature: float = 1.25) -> float:
    """Apply temperature scaling to calibrate raw probability closer to true accuracy."""
    p = max(1e-5, min(1 - 1e-5, probability))
    logit = math.log(p / (1 - p))
    scaled = 1.0 / (1.0 + math.exp(-logit / temperature))
    return scaled


def decide_verdict(
    claim_evidences: List[List[EvaluatedEvidence]],
    classifier_signal: float,
    is_satire_source: bool = False,
    published_at: Optional[datetime] = None,
) -> VerdictDecision:
    """Compute verdict strictly from retrieved evidence (classifier NEVER decides alone)."""
    tags: List[str] = []
    if is_satire_source:
        tags.append("satire")

    is_old_article = False
    if published_at is not None:
        ref = published_at if published_at.tzinfo else published_at.replace(tzinfo=timezone.utc)
        if (datetime.now(timezone.utc) - ref).days > 180:
            is_old_article = True
            tags.append("misleading_context")

    # Deduplicate by independence_group across all claims
    unique_support: Dict[str, EvaluatedEvidence] = {}
    unique_contradict: Dict[str, EvaluatedEvidence] = {}
    factcheck_contradictions = 0
    claim_statuses: List[str] = []

    for evs in claim_evidences:
        c_sup = {e.independence_group for e in evs if e.stance == "supports" and e.similarity >= 0.2}
        c_con = {e.independence_group for e in evs if e.stance == "contradicts" and e.similarity >= 0.2}
        for e in evs:
            if e.stance == "supports" and e.similarity >= 0.2:
                unique_support[e.independence_group] = e
            elif e.stance == "contradicts" and e.similarity >= 0.2:
                unique_contradict[e.independence_group] = e
                if e.source_category == "fact_checker" or e.provider == "google_factcheck":
                    factcheck_contradictions += 1

        if c_sup and c_con:
            claim_statuses.append("mixed")
        elif c_con:
            claim_statuses.append("contradicted")
        elif c_sup:
            claim_statuses.append("supported")
        else:
            claim_statuses.append("unverified")

    n_sup = len(unique_support)
    n_con = len(unique_contradict)

    # Hard rule: No relevant evidence -> ALWAYS unverified (classifier cannot override)
    if n_sup == 0 and n_con == 0:
        # Bounded classifier confidence kept strictly below threshold
        raw_conf = 0.28 + (0.12 * min(max(classifier_signal, 0.0), 1.0))
        return VerdictDecision(
            verdict="unverified",
            confidence=round(temperature_scale(raw_conf) * 100, 1),
            tags=tags,
            claim_statuses=claim_statuses,
        )

    sup_strength = sum(e.reliability_weight * e.similarity for e in unique_support.values())
    con_strength = sum(e.reliability_weight * e.similarity for e in unique_contradict.values())
    total_strength = sup_strength + con_strength
    agreement = abs(sup_strength - con_strength) / max(total_strength, 1e-6)

    # Combine evidence agreement (0.85 max weight) + bounded classifier signal (0.15 max weight)
    raw_conf = 0.45 + 0.40 * agreement + 0.15 * min(max(classifier_signal, 0.0), 1.0)
    if is_old_article and "misleading_context" in tags:
        raw_conf = min(raw_conf, 0.82)
    calibrated_conf = round(temperature_scale(min(raw_conf, 0.96)) * 100, 1)

    if calibrated_conf < settings.CONFIDENCE_UNVERIFIED_THRESHOLD:
        return VerdictDecision(
            verdict="unverified",
            confidence=calibrated_conf,
            tags=tags,
            claim_statuses=claim_statuses,
        )

    # Apply SRS §7.4 rules
    if factcheck_contradictions >= 1 and n_sup == 0:
        verdict = "likely_false"
    elif n_con >= 2 and n_sup == 0:
        verdict = "likely_false"
    elif n_sup >= 1 and n_con >= 1:
        verdict = "potentially_misleading"
        if "misleading_context" not in tags:
            tags.append("misleading_context")
    elif n_con >= 1 and n_sup == 0:
        verdict = "potentially_misleading"
    elif n_sup >= 2 and n_con == 0 and not is_old_article:
        verdict = "likely_credible"
    elif n_sup >= 1 and is_old_article:
        verdict = "potentially_misleading"
    else:
        # Single supporting source without contradiction is not enough for Likely Credible
        verdict = "unverified"
        calibrated_conf = min(calibrated_conf, 49.0)

    return VerdictDecision(
        verdict=verdict,
        confidence=calibrated_conf,
        tags=tags,
        claim_statuses=claim_statuses,
    )
