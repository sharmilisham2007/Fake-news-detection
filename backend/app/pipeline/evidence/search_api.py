"""Search / News API adapter (supports GNews or Tavily; graceful degradation)."""

from datetime import datetime
from typing import List, Optional, Tuple
from urllib.parse import urlparse

import httpx

from app.core.config import settings
from app.pipeline.evidence.base import EvidenceCandidate, EvidenceProvider


class SearchAPIProvider(EvidenceProvider):
    name = "search_api"

    async def search(self, claim: str, language: str) -> Tuple[List[EvidenceCandidate], Optional[str]]:
        provider = settings.SEARCH_API_PROVIDER.lower().strip()
        api_key = settings.SEARCH_API_KEY.strip()
        if not api_key or provider in ("", "none"):
            return [], "Search / News API key not configured"

        try:
            if provider == "gnews":
                return await self._search_gnews(claim, language, api_key)
            if provider == "tavily":
                return await self._search_tavily(claim, api_key)
            return [], f"Unsupported SEARCH_API_PROVIDER: {provider}"
        except Exception as exc:
            return [], f"Search API unavailable: {type(exc).__name__}"

    async def _search_gnews(self, claim: str, language: str, api_key: str) -> Tuple[List[EvidenceCandidate], Optional[str]]:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.get(
                "https://gnews.io/api/v4/search",
                params={"q": claim[:150], "lang": language, "max": 5, "token": api_key},
            )
            if resp.status_code != 200:
                return [], f"GNews API returned HTTP {resp.status_code}"
            data = resp.json()

        results: List[EvidenceCandidate] = []
        for art in data.get("articles", []):
            pub_date = None
            raw_date = art.get("publishedAt")
            if raw_date:
                try:
                    pub_date = datetime.fromisoformat(raw_date.replace("Z", "+00:00"))
                except ValueError:
                    pub_date = None
            url = art.get("url") or ""
            source_name = (art.get("source") or {}).get("name") or urlparse(url).hostname or "News Source"
            if url:
                results.append(
                    EvidenceCandidate(
                        provider=self.name,
                        source_name=source_name,
                        source_category="news",
                        url=url,
                        title=art.get("title") or "Article",
                        excerpt=(art.get("description") or art.get("content") or "")[:400],
                        published_at=pub_date,
                        reliability_weight=0.72,
                        is_mock=False,
                    )
                )
        return results, None

    async def _search_tavily(self, claim: str, api_key: str) -> Tuple[List[EvidenceCandidate], Optional[str]]:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                "https://api.tavily.com/search",
                json={"api_key": api_key, "query": claim[:200], "max_results": 5, "search_depth": "basic"},
            )
            if resp.status_code != 200:
                return [], f"Tavily API returned HTTP {resp.status_code}"
            data = resp.json()

        results: List[EvidenceCandidate] = []
        for item in data.get("results", []):
            url = item.get("url") or ""
            if url:
                results.append(
                    EvidenceCandidate(
                        provider=self.name,
                        source_name=urlparse(url).hostname or "Web Source",
                        source_category="news",
                        url=url,
                        title=item.get("title") or "Result",
                        excerpt=(item.get("content") or "")[:400],
                        reliability_weight=0.68,
                        is_mock=False,
                    )
                )
        return results, None
