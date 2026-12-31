"""Unicode normalization & English/Tamil language detection."""

import re
import unicodedata

# Tamil Unicode block: U+0B80..U+0BFF
_TAMIL_RE = re.compile(r"[\u0b80-\u0bff]")
_LATIN_RE = re.compile(r"[A-Za-z]")


def normalize_text(text: str) -> str:
    """NFC-normalize Unicode (critical for Tamil vowel/consonant combining marks)."""
    normalized = unicodedata.normalize("NFC", text)
    normalized = normalized.replace("\u200c", "").replace("\u200b", "")
    normalized = re.sub(r"[ \t]+", " ", normalized)
    normalized = re.sub(r"\n{3,}", "\n\n", normalized)
    return normalized.strip()


def detect_language(text: str) -> str:
    """Return 'en', 'ta', or 'unsupported' based on Unicode script ratios."""
    cleaned = normalize_text(text)
    if not cleaned:
        return "unsupported"

    tamil_count = len(_TAMIL_RE.findall(cleaned))
    latin_count = len(_LATIN_RE.findall(cleaned))
    total_alpha = tamil_count + latin_count

    # Reject text dominated by other scripts (e.g., Devanagari, Cyrillic, CJK, Arabic)
    other_letters = sum(
        1 for ch in cleaned if ch.isalpha() and not _TAMIL_RE.match(ch) and not _LATIN_RE.match(ch)
    )
    if other_letters > max(10, total_alpha * 0.5):
        return "unsupported"

    if tamil_count >= 5 and tamil_count >= latin_count * 0.2:
        return "ta"
    if latin_count >= 5:
        return "en"
    return "unsupported"


def split_sentences(text: str, language: str) -> list[str]:
    """Split English or Tamil text into clean candidate sentences."""
    normalized = normalize_text(text)
    raw = re.split(r"(?<=[.!?।])\s+|\n+", normalized)
    return [s.strip() for s in raw if len(s.strip()) >= 12]
