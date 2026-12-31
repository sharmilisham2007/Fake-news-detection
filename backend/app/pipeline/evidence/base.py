"""Base interfaces for replaceable evidence providers (NFR-SCL-02)."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional, Tuple


@dataclass
class EvidenceCandidate:
    provider: str           # google_factcheck | search_api | trusted_source | mock_demo
    source_name: str
    source_category: str    # official | news | fact_checker | academic | satire
    url: str
    title: str
    excerpt: str
    published_at: Optional[datetime] = None
    reliability_weight: float = 0.75
    rating_hint: Optional[str] = None  # e.g., from Fact Check API textualRating
    is_mock: bool = False


class EvidenceProvider(ABC):
    name: str

    @abstractmethod
    async def search(self, claim: str, language: str) -> Tuple[List[EvidenceCandidate], Optional[str]]:
        """Return (candidates, unavailable_reason_or_none)."""
