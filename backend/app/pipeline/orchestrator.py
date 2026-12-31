"""5-stage analysis orchestrator updating DB progress for live UI polling."""

from datetime import datetime, timezone
import logging
import time
from typing import List
import uuid

from sqlalchemy import select

from app.db.models import Analysis, Claim, Evidence, Submission
from app.db.session import AsyncSessionLocal
from app.pipeline.claim_extractor import extract_claims
from app.pipeline.deduplicator import find_recent_duplicate
from app.pipeline.evidence.base import EvidenceCandidate
from app.pipeline.evidence.google_factcheck import GoogleFactCheckProvider
from app.pipeline.evidence.search_api import SearchAPIProvider
from app.pipeline.evidence.trusted_sources import lookup_source_by_url
from app.pipeline.explainer import generate_explanation
from app.pipeline.language import detect_language, normalize_text
from app.pipeline.stance import evaluate_stance, independence_hash
from app.pipeline.verdict_engine import EvaluatedEvidence, decide_verdict

logger = logging.getLogger(__name__)


def _stage_entry(number: int, key: str, status: str, duration_ms: int, summary: str) -> dict:
    return {
        "number": number,
        "key": key,
        "status": status,
        "duration_ms": duration_ms,
        "summary": summary,
    }


async def run_analysis_pipeline(analysis_id: uuid.UUID, force_reanalyze: bool = False) -> None:
    """Execute the full evidence-first analysis pipeline in the background."""
    overall_start = time.perf_counter()
    async with AsyncSessionLocal() as db:
        analysis = (await db.execute(select(Analysis).where(Analysis.id == analysis_id))).scalar_one_or_none()
        if analysis is None or analysis.status == "cancelled":
            return

        submission = (await db.execute(select(Submission).where(Submission.id == analysis.submission_id))).scalar_one()
        analysis.status = "processing"
        analysis.started_at = datetime.now(timezone.utc)
        stages: List[dict] = []
        sources_unavailable: List[str] = []

        try:
            # --- Stage 1: Extract, normalize, language detect & dedup ---
            t0 = time.perf_counter()
            clean_content = normalize_text(submission.content)
            lang = detect_language(f"{submission.title or ''} {clean_content}")
            if lang == "unsupported":
                analysis.status = "failed"
                analysis.error_message = "Unsupported language. Only English (en) and Tamil (ta) are supported."
                analysis.completed_at = datetime.now(timezone.utc)
                await db.commit()
                return

            submission.content = clean_content
            submission.language = lang

            if not force_reanalyze:
                dup = await find_recent_duplicate(db, submission.content_hash, clean_content, exclude_analysis_id=analysis.id)
                if dup is not None:
                    analysis.duplicate_of_id = dup.id

            matched_source = await lookup_source_by_url(db, submission.url)
            is_satire_source = bool(matched_source and matched_source.category == "satire")
            if matched_source and not submission.publisher:
                submission.publisher = matched_source.name

            stages.append(_stage_entry(1, "extract", "done", int((time.perf_counter() - t0) * 1000), f"Normalized text and confirmed {'Tamil (ta)' if lang == 'ta' else 'English (en)'}"))
            analysis.current_stage = 1
            analysis.stage_details = list(stages)
            await db.commit()

            # --- Stage 2: Extract checkable claims ---
            t0 = time.perf_counter()
            extracted_claims = extract_claims(submission.title, clean_content, lang, max_claims=5)
            stages.append(_stage_entry(2, "claims", "done", int((time.perf_counter() - t0) * 1000), f"Extracted {len(extracted_claims)} check-worthy factual claim(s)"))
            analysis.current_stage = 2
            analysis.stage_details = list(stages)
            await db.commit()

            # --- Stage 3: Retrieve evidence (graceful degradation) ---
            t0 = time.perf_counter()
            providers = [GoogleFactCheckProvider(), SearchAPIProvider()]
            raw_candidates_by_claim: List[List[EvidenceCandidate]] = []
            unavailable_set: set[str] = set()

            for claim in extracted_claims:
                claim_cands: List[EvidenceCandidate] = []
                for provider in providers:
                    found, err = await provider.search(claim.text, lang)
                    if err:
                        unavailable_set.add(err)
                    claim_cands.extend(found)
                raw_candidates_by_claim.append(claim_cands)

            sources_unavailable = sorted(unavailable_set)
            total_cands = sum(len(c) for c in raw_candidates_by_claim)
            stages.append(_stage_entry(3, "retrieve", "done", int((time.perf_counter() - t0) * 1000), f"Retrieved {total_cands} candidate passage(s)"))
            analysis.current_stage = 3
            analysis.stage_details = list(stages)
            await db.commit()

            # --- Stage 4: Semantic matching, stance detection & persistence ---
            t0 = time.perf_counter()
            evaluated_by_claim: List[List[EvaluatedEvidence]] = []
            all_evaluated: List[EvaluatedEvidence] = []
            db_claims: List[Claim] = []

            for idx, (ext_claim, cands) in enumerate(zip(extracted_claims, raw_candidates_by_claim), start=1):
                c_row = Claim(
                    analysis_id=analysis.id,
                    claim_text=ext_claim.text,
                    claim_order=idx,
                    check_worthiness=ext_claim.score,
                    status="unverified",
                )
                db.add(c_row)
                await db.flush()
                db_claims.append(c_row)

                ev_list: List[EvaluatedEvidence] = []
                for cand in cands:
                    stance, sim = evaluate_stance(ext_claim.text, cand)
                    ind_hash = independence_hash(cand)
                    src_row = await lookup_source_by_url(db, cand.url)
                    weight = float(src_row.reliability_weight) if src_row else cand.reliability_weight
                    ev_row = Evidence(
                        claim_id=c_row.id,
                        source_id=src_row.id if src_row else None,
                        provider=cand.provider,
                        source_name=src_row.name if src_row else cand.source_name,
                        source_category=src_row.category if src_row else cand.source_category,
                        url=cand.url,
                        title=cand.title[:500],
                        excerpt=cand.excerpt[:1000],
                        stance=stance,
                        similarity=sim,
                        independence_group=ind_hash,
                        is_mock=cand.is_mock,
                        published_at=cand.published_at,
                    )
                    db.add(ev_row)
                    ev_obj = EvaluatedEvidence(
                        source_name=ev_row.source_name,
                        source_category=ev_row.source_category,
                        url=ev_row.url,
                        stance=stance,
                        similarity=sim,
                        reliability_weight=weight,
                        independence_group=ind_hash,
                        provider=cand.provider,
                        is_mock=cand.is_mock,
                    )
                    ev_list.append(ev_obj)
                    all_evaluated.append(ev_obj)
                evaluated_by_claim.append(ev_list)

            # Bounded baseline signal (neutral 0.5 until trained baseline artifact is loaded)
            classifier_signal = 0.50
            decision = decide_verdict(
                evaluated_by_claim,
                classifier_signal=classifier_signal,
                is_satire_source=is_satire_source,
                published_at=submission.published_at,
            )
            for c_row, c_status in zip(db_claims, decision.claim_statuses):
                c_row.status = c_status

            stages.append(_stage_entry(4, "compare", "done", int((time.perf_counter() - t0) * 1000), f"Evaluated stance across {len(all_evaluated)} evidence item(s)"))
            analysis.current_stage = 4
            analysis.stage_details = list(stages)
            await db.commit()

            # --- Stage 5: Grounded explanation ---
            t0 = time.perf_counter()
            explanation, missing = generate_explanation(
                lang, decision.verdict, decision.tags, decision.claim_statuses, all_evaluated, sources_unavailable
            )
            stages.append(_stage_entry(5, "explain", "done", int((time.perf_counter() - t0) * 1000), "Generated grounded explanation with citations"))

            analysis.verdict = decision.verdict
            analysis.confidence = decision.confidence
            analysis.classifier_signal = classifier_signal
            analysis.tags = decision.tags
            analysis.explanation = explanation
            analysis.missing_evidence = missing
            analysis.sources_unavailable = sources_unavailable
            analysis.current_stage = 5
            analysis.stage_details = list(stages)
            analysis.status = "partial" if sources_unavailable else "completed"
            analysis.latency_ms = int((time.perf_counter() - overall_start) * 1000)
            analysis.completed_at = datetime.now(timezone.utc)
            await db.commit()

        except Exception as exc:
            logger.exception("Analysis pipeline failed for %s: %s", analysis_id, exc)
            analysis.status = "failed"
            analysis.error_message = "An error occurred during analysis. Please retry."
            analysis.completed_at = datetime.now(timezone.utc)
            await db.commit()
