"""Unit tests for language detection, stance, honest verdicts, and explanations (TC-11..14)."""

from datetime import datetime, timedelta, timezone

from app.pipeline.claim_extractor import extract_claims
from app.pipeline.evidence.base import EvidenceCandidate
from app.pipeline.explainer import generate_explanation
from app.pipeline.language import detect_language
from app.pipeline.stance import evaluate_stance
from app.pipeline.verdict_engine import EvaluatedEvidence, decide_verdict


def test_language_detection_en_ta_unsupported():
    assert detect_language("Central Bank announces 50% subsidy on electricity bills") == "en"
    assert detect_language("தமிழகத்தில் அனைத்து வீடுகளுக்கும் மின்சார மானியம் அறிவிப்பு") == "ta"
    assert detect_language("Новости о политике и экономике в регионе") == "unsupported"


def test_claim_extraction_ranks_factual_statements():
    claims = extract_claims(
        "Cabinet approves Rs 500 crore solar subsidy",
        "In my opinion this is nice. The ministry confirmed a 20% rebate for 12000 households.",
        "en",
    )
    assert len(claims) >= 2
    assert claims[0].score >= claims[-1].score


def test_no_evidence_always_unverified_even_with_extreme_classifier():
    # Hard rule: classifier alone NEVER decides true or false
    decision = decide_verdict([[]], classifier_signal=0.99)
    assert decision.verdict == "unverified"
    assert decision.confidence < 50.0


def test_factcheck_contradiction_returns_likely_false():
    ev = EvaluatedEvidence(
        source_name="PIB Fact Check",
        source_category="fact_checker",
        url="https://factcheck.pib.gov.in/1",
        stance="contradicts",
        similarity=0.82,
        reliability_weight=0.95,
        independence_group="grp1",
        provider="google_factcheck",
        is_mock=False,
    )
    decision = decide_verdict([[ev]], classifier_signal=0.5)
    assert decision.verdict == "likely_false"


def test_copied_sources_count_as_one_for_independence():
    e1 = EvaluatedEvidence("News A", "news", "https://a.example/1", "supports", 0.75, 0.8, "SAME_COPY", "search_api", False)
    e2 = EvaluatedEvidence("News B", "news", "https://b.example/1", "supports", 0.75, 0.8, "SAME_COPY", "search_api", False)
    decision = decide_verdict([[e1, e2]], classifier_signal=0.8)
    # Only 1 unique independence group -> cannot be Likely Credible
    assert decision.verdict == "unverified"


def test_two_independent_sources_return_likely_credible():
    e1 = EvaluatedEvidence("The Hindu", "news", "https://thehindu.com/1", "supports", 0.8, 0.88, "grpA", "search_api", False)
    e2 = EvaluatedEvidence("PIB", "official", "https://pib.gov.in/1", "supports", 0.82, 0.95, "grpB", "search_api", False)
    decision = decide_verdict([[e1, e2]], classifier_signal=0.6)
    assert decision.verdict == "likely_credible"


def test_satire_and_old_article_tags():
    old_date = datetime.now(timezone.utc) - timedelta(days=365)
    e1 = EvaluatedEvidence("The Hindu", "news", "https://thehindu.com/old", "supports", 0.8, 0.88, "grpA", "search_api", False)
    decision = decide_verdict([[e1]], classifier_signal=0.5, is_satire_source=True, published_at=old_date)
    assert "satire" in decision.tags
    assert "misleading_context" in decision.tags


def test_stance_respects_factcheck_rating():
    cand = EvidenceCandidate(
        provider="google_factcheck",
        source_name="Alt News",
        source_category="fact_checker",
        url="https://altnews.in/test",
        title="Viral 50% electricity subsidy claim",
        excerpt="Claim reviewed: 50% electricity subsidy. Rating: False",
        rating_hint="False",
    )
    stance, sim = evaluate_stance("Central Bank announces 50% electricity subsidy", cand)
    assert stance == "contradicts"
    assert sim >= 0.55


def test_tamil_explanation_mentions_insufficient_evidence():
    text, missing = generate_explanation("ta", "unverified", [], ["unverified"], [], [])
    assert "உறுதிப்படுத்தப்படாதது" in text
    assert len(missing) == 1
