"""Google Fact Check Tools API adapter (graceful degradation when key missing)."""

from datetime import datetime
from typing import List, Optional, Tuple

import httpx

from app.core.config import settings
from app.pipeline.evidence.base import EvidenceCandidate, EvidenceProvider

_ENDPOINT = "https://factchecktools.googleapis.com/v1alpha1/claims:search"


class GoogleFactCheckProvider(EvidenceProvider):
    name = "google_factcheck"

    async def search(self, claim: str, language: str) -> Tuple[List[EvidenceCandidate], Optional[str]]:
        if not settings.GOOGLE_FACTCHECK_API_KEY:
            return [], "Google Fact Check Tools API key not configured"

        params = {
            "query": claim[:200],
            "languageCode": language,
            "pageSize": 5,
            "key": settings.GOOGLE_FACTCHECK_API_KEY,
        }
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.get(_ENDPOINT, params=params)
                if resp.status_code != 200:
                    return [], f"Google Fact Check Tools API returned HTTP {resp.status_code}"
                data = resp.json()
        except Exception as exc:
            return [], f"Google Fact Check Tools API unavailable: {type(exc).__name__}"

        items: List[EvidenceCandidate] = []
        for entry in data.get("claims", []):
            claim_text = entry.get("text", "")
            for review in entry.get("claimReview", []):
                pub = review.get("publisher") or {}
                pub_date = None
                raw_date = review.get("reviewDate")
                if raw_date:
                    try:
                        pub_date = datetime.fromisoformat(raw_date.replace("Z", "+00:00"))
                    except ValueError:
                        pub_date = None
                rating = review.get("textualRating", "")
                items.append(
                    EvidenceCandidate(
                        provider=self.name,
                        source_name=pub.get("name") or pub.get("site") or "Fact-Checker",
                        source_category="fact_checker",
                        url=review.get("url") or "",
                        title=review.get("title") or claim_text or "Fact Check",
                        excerpt=f"Claim reviewed: {claim_text}. Rating: {rating}".strip(),
                        published_at=pub_date,
                        reliability_weight=0.92,
                        rating_hint=rating,
                        is_mock=False,
                    )
                )
        return [i for i in items if i.url], None
