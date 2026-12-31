"""Strict SSRF-protected URL validator and fetcher (SEC-02, SEC-03)."""

import ipaddress
import socket
from typing import Tuple
from urllib.parse import urljoin, urlparse

import httpx
from fastapi import status

from app.core.config import settings
from app.core.exceptions import AppError

ALLOWED_SCHEMES = {"http", "https"}
BLOCKED_HOSTNAMES = {"localhost", "metadata.google.internal", "metadata.goog"}


def _is_forbidden_ip(ip_str: str) -> bool:
    try:
        ip = ipaddress.ip_address(ip_str)
    except ValueError:
        return True
    # Explicitly block private, loopback, link-local (incl. 169.254.169.254),
    # multicast, reserved, unspecified, and cloud metadata ranges.
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def validate_public_url(raw_url: str) -> str:
    """Validate URL scheme, hostname, and resolved IP addresses against SSRF rules."""
    parsed = urlparse(raw_url.strip())
    if parsed.scheme.lower() not in ALLOWED_SCHEMES:
        raise AppError(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="SSRF_BLOCKED",
            message="Only public HTTP and HTTPS URLs are allowed.",
        )
    if not parsed.hostname:
        raise AppError(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="VALIDATION_ERROR",
            message="URL must include a valid hostname.",
        )
    if parsed.username or parsed.password:
        raise AppError(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="SSRF_BLOCKED",
            message="URLs with embedded credentials are not allowed.",
        )

    hostname = parsed.hostname.lower()
    if hostname in BLOCKED_HOSTNAMES or hostname.endswith(".local") or hostname.endswith(".internal"):
        raise AppError(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="SSRF_BLOCKED",
            message="This address is restricted and cannot be fetched. Please paste the article text instead.",
        )

    # Reject literal forbidden IPs immediately without DNS
    try:
        literal_ip = ipaddress.ip_address(hostname)
        if _is_forbidden_ip(str(literal_ip)):
            raise AppError(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                code="SSRF_BLOCKED",
                message="Private, loopback, or restricted IP addresses are blocked. Please paste the article text instead.",
            )
    except ValueError:
        pass

    # Resolve all DNS records and block if any resolves to a forbidden IP
    port = parsed.port or (443 if parsed.scheme.lower() == "https" else 80)
    try:
        addrinfo = socket.getaddrinfo(hostname, port, proto=socket.IPPROTO_TCP)
    except socket.gaierror:
        raise AppError(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="URL_UNREACHABLE",
            message="Could not resolve the URL hostname. Please check the URL or paste the article text instead.",
        )

    if not addrinfo:
        raise AppError(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="URL_UNREACHABLE",
            message="No IP address found for the hostname. Please paste the article text instead.",
        )

    for info in addrinfo:
        ip_str = info[4][0]
        if _is_forbidden_ip(ip_str):
            raise AppError(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                code="SSRF_BLOCKED",
                message="This URL resolves to a private or restricted network address and was blocked.",
            )

    return raw_url.strip()


async def fetch_url_safely(raw_url: str) -> Tuple[str, str, str]:
    """Fetch a public URL while validating EVERY redirect hop, size, and timeout.

    Returns: (final_url, content_type, html_text)
    """
    current_url = validate_public_url(raw_url)
    max_bytes = settings.URL_FETCH_MAX_BYTES
    max_redirects = settings.URL_FETCH_MAX_REDIRECTS
    timeout = httpx.Timeout(connect=5.0, read=float(settings.URL_FETCH_TIMEOUT_SECONDS), write=5.0, pool=5.0)
    headers = {
        "User-Agent": "FactLensVerificationBot/1.0 (+evidence-verification; contact=admin)",
        "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9,*/*;q=0.1",
    }

    async with httpx.AsyncClient(follow_redirects=False, timeout=timeout, headers=headers) as client:
        for _ in range(max_redirects + 1):
            async with client.stream("GET", current_url) as resp:
                if resp.status_code in (301, 302, 303, 307, 308):
                    location = resp.headers.get("location")
                    if not location:
                        raise AppError(
                            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                            code="URL_UNREACHABLE",
                            message="Redirect response missing Location header. Please paste the article text.",
                        )
                    next_url = urljoin(current_url, location)
                    current_url = validate_public_url(next_url)
                    continue

                if resp.status_code >= 400:
                    raise AppError(
                        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        code="URL_UNREACHABLE",
                        message=f"The target page returned HTTP {resp.status_code}. Please paste the article text instead.",
                    )

                content_type = resp.headers.get("content-type", "").lower()
                content_length = resp.headers.get("content-length")
                if content_length and content_length.isdigit() and int(content_length) > max_bytes:
                    raise AppError(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        code="PAYLOAD_TOO_LARGE",
                        message="The linked page exceeds the 5 MB limit. Please paste the article text instead.",
                    )

                chunks = []
                total = 0
                async for chunk in resp.aiter_bytes(chunk_size=16384):
                    total += len(chunk)
                    if total > max_bytes:
                        raise AppError(
                            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                            code="PAYLOAD_TOO_LARGE",
                            message="The linked page exceeds the 5 MB limit. Please paste the article text instead.",
                        )
                    chunks.append(chunk)

                raw_bytes = b"".join(chunks)
                encoding = resp.encoding or "utf-8"
                text = raw_bytes.decode(encoding, errors="replace")
                return current_url, content_type, text

    raise AppError(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        code="URL_UNREACHABLE",
        message="Too many redirects while fetching the URL. Please paste the article text instead.",
    )
