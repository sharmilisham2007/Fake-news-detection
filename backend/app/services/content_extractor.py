"""Safe HTML article extraction & document parsing (TXT, PDF, DOCX; SEC-04, SEC-10)."""

from dataclasses import dataclass
from datetime import datetime
import io
import re
from typing import Optional
from urllib.parse import urlparse

from bs4 import BeautifulSoup
from fastapi import status

from app.core.config import settings
from app.core.exceptions import AppError

ALLOWED_EXTENSIONS = {".txt", ".pdf", ".docx"}


@dataclass
class ExtractedArticle:
    title: Optional[str]
    content: str
    publisher: Optional[str] = None
    author: Optional[str] = None
    published_at: Optional[datetime] = None


def _clean_text(text: str) -> str:
    text = text.replace("\x00", "")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_from_html(html: str, url: str) -> ExtractedArticle:
    """Strip scripts/styles/boilerplate and treat all fetched HTML as untrusted data."""
    soup = BeautifulSoup(html, "lxml")

    # Remove executable and noisy boilerplate elements
    for tag in soup(["script", "style", "noscript", "iframe", "nav", "footer", "header", "aside", "form"]):
        tag.decompose()

    title: Optional[str] = None
    og_title = soup.find("meta", property="og:title")
    if og_title and og_title.get("content"):
        title = _clean_text(str(og_title["content"]))
    elif soup.title and soup.title.string:
        title = _clean_text(soup.title.string)

    publisher: Optional[str] = None
    og_site = soup.find("meta", property="og:site_name")
    if og_site and og_site.get("content"):
        publisher = _clean_text(str(og_site["content"]))
    else:
        publisher = urlparse(url).hostname

    author: Optional[str] = None
    author_meta = soup.find("meta", attrs={"name": "author"})
    if author_meta and author_meta.get("content"):
        author = _clean_text(str(author_meta["content"]))

    published_at: Optional[datetime] = None
    date_meta = (
        soup.find("meta", property="article:published_time")
        or soup.find("meta", attrs={"name": "publish-date"})
        or soup.find("meta", attrs={"name": "date"})
    )
    if date_meta and date_meta.get("content"):
        raw_date = str(date_meta["content"]).replace("Z", "+00:00")
        try:
            published_at = datetime.fromisoformat(raw_date)
        except ValueError:
            published_at = None

    article_node = soup.find("article") or soup.find("main") or soup.body or soup
    paragraphs = [p.get_text(" ", strip=True) for p in article_node.find_all(["p", "h1", "h2", "h3"])]
    body = _clean_text("\n\n".join(p for p in paragraphs if len(p) > 20))
    if not body:
        body = _clean_text(article_node.get_text("\n", strip=True))

    return ExtractedArticle(
        title=title[:300] if title else None,
        content=body[:20000],
        publisher=publisher[:255] if publisher else None,
        author=author[:255] if author else None,
        published_at=published_at,
    )


def extract_from_upload(filename: str, data: bytes) -> ExtractedArticle:
    """Validate file extension, magic bytes, and size (<= 5 MB), then parse safely."""
    if not filename:
        raise AppError(status.HTTP_422_UNPROCESSABLE_ENTITY, "INVALID_FILE", "File name is missing.")

    lower = filename.lower()
    ext = "." + lower.rsplit(".", 1)[-1] if "." in lower else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise AppError(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "INVALID_FILE_TYPE",
            "Only TXT, PDF, and DOCX files are supported.",
        )

    if len(data) == 0:
        raise AppError(status.HTTP_422_UNPROCESSABLE_ENTITY, "EMPTY_FILE", "The uploaded file is empty.")

    if len(data) > settings.max_upload_bytes:
        raise AppError(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            "PAYLOAD_TOO_LARGE",
            f"File exceeds the maximum allowed size of {settings.MAX_UPLOAD_MB} MB.",
        )

    if ext == ".txt":
        text = _clean_text(data.decode("utf-8", errors="replace"))
    elif ext == ".pdf":
        if not data.startswith(b"%PDF"):
            raise AppError(status.HTTP_422_UNPROCESSABLE_ENTITY, "INVALID_FILE_TYPE", "File does not appear to be a valid PDF.")
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(data))
        pages = [page.extract_text() or "" for page in reader.pages[:50]]
        text = _clean_text("\n\n".join(pages))
    elif ext == ".docx":
        if not data.startswith(b"PK\x03\x04"):
            raise AppError(status.HTTP_422_UNPROCESSABLE_ENTITY, "INVALID_FILE_TYPE", "File does not appear to be a valid DOCX document.")
        from docx import Document

        doc = Document(io.BytesIO(data))
        text = _clean_text("\n\n".join(p.text for p in doc.paragraphs if p.text.strip()))
    else:
        raise AppError(status.HTTP_422_UNPROCESSABLE_ENTITY, "INVALID_FILE_TYPE", "Unsupported file type.")

    if len(text) < 20:
        raise AppError(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "EMPTY_CONTENT",
            "Could not extract enough readable text from this file. Please paste the article text instead.",
        )

    return ExtractedArticle(title=filename[:255], content=text[:20000])
