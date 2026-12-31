"""PDF report generator with Tamil script support (WeasyPrint + Noto Sans Tamil; FR-REP-01)."""

import html
from typing import Optional

from fastapi import status

from app.core.config import MANDATORY_DISCLAIMER
from app.core.exceptions import AppError
from app.db.models import Analysis
from app.schemas.analysis import VERDICT_LABELS


def build_report_html(analysis: Analysis) -> str:
    """Build strictly HTML-escaped report markup with Noto Sans Tamil fallback."""
    sub = analysis.submission
    verdict_label = VERDICT_LABELS.get(analysis.verdict or "unverified", "Unverified / Insufficient Evidence")
    conf = f"{float(analysis.confidence):.0f}%" if analysis.confidence is not None else "N/A"
    title = html.escape(sub.title or "Submitted Content")
    publisher = html.escape(sub.publisher or "Unknown")
    explanation = html.escape(analysis.explanation or "No explanation available.")
    disclaimer = html.escape(MANDATORY_DISCLAIMER)
    analyzed_at = (analysis.completed_at or analysis.created_at).strftime("%Y-%m-%d %H:%M UTC")

    claims_html = []
    for c in analysis.claims:
        ev_items = []
        for e in c.evidence_items:
            ev_items.append(
                f"""
                <div class="evidence {html.escape(e.stance)}">
                    <div class="ev-head">
                        <strong>{html.escape(e.source_name)}</strong> ({html.escape(e.source_category)}) — {html.escape(e.stance)}
                        {' [Simulated]' if e.is_mock else ''}
                    </div>
                    <p>{html.escape(e.excerpt)}</p>
                    <div class="ev-url">{html.escape(e.url)}</div>
                </div>
                """
            )
        ev_block = "".join(ev_items) or '<p class="muted">No relevant evidence retrieved for this claim.</p>'
        claims_html.append(
            f"""
            <div class="claim">
                <div class="claim-head">
                    <strong>{html.escape(c.claim_text)}</strong>
                    <span class="pill">{html.escape(c.status)}</span>
                </div>
                {ev_block}
            </div>
            """
        )

    return f"""<!DOCTYPE html>
<html lang="{html.escape(sub.language)}">
<head>
<meta charset="utf-8" />
<title>Verification Report — {html.escape(str(analysis.id))}</title>
<style>
  @page {{ size: A4; margin: 18mm; }}
  body {{ font-family: "Noto Sans Tamil", "Inter", "DejaVu Sans", sans-serif; color: #14213D; font-size: 11pt; line-height: 1.5; }}
  .header {{ border-bottom: 2px solid #14213D; padding-bottom: 10px; margin-bottom: 16px; }}
  .brand {{ font-size: 10pt; color: #475569; text-transform: uppercase; letter-spacing: 0.5px; }}
  h1 {{ font-size: 16pt; margin: 6px 0; }}
  .meta {{ font-size: 9pt; color: #475569; }}
  .verdict-box {{ background: #F5F7FA; border: 1px solid #CBD5E1; border-radius: 6px; padding: 12px; margin: 14px 0; }}
  .disclaimer {{ background: #EEF2F6; border-left: 4px solid #14213D; padding: 10px 12px; font-size: 9pt; margin-bottom: 16px; }}
  .claim {{ border: 1px solid #E2E8F0; border-radius: 6px; padding: 10px; margin-bottom: 10px; page-break-inside: avoid; }}
  .claim-head {{ display: flex; justify-content: space-between; gap: 8px; margin-bottom: 6px; }}
  .pill {{ background: #E2E8F0; color: #14213D; font-size: 8.5pt; padding: 2px 8px; border-radius: 99px; }}
  .evidence {{ border-left: 3px solid #64748B; background: #F8FAFC; padding: 6px 10px; margin-top: 6px; font-size: 9.5pt; }}
  .evidence.supports {{ border-left-color: #2EAD67; background: #E6F7EE; }}
  .evidence.contradicts {{ border-left-color: #C62835; background: #FDECEC; }}
  .ev-url {{ font-size: 8pt; color: #475569; word-break: break-all; }}
  .muted {{ color: #64748B; font-size: 9pt; }}
</style>
</head>
<body>
  <div class="header">
    <div class="brand">AI-Powered Fake News Detection System · Evidence-Based Report</div>
    <h1>&ldquo;{title}&rdquo;</h1>
    <div class="meta">Report ID: {html.escape(str(analysis.id))} · Publisher: {publisher} · Language: {html.escape(sub.language)} · Analyzed: {analyzed_at}</div>
  </div>
  <div class="disclaimer"><strong>Disclaimer:</strong> {disclaimer}</div>
  <div class="verdict-box">
    <div><strong>Verdict:</strong> {html.escape(verdict_label)} &nbsp;|&nbsp; <strong>Model confidence:</strong> {conf}</div>
    <p class="muted" style="margin:4px 0 0 0;">Model confidence reflects evidence agreement and calibration — not the probability that the news is true.</p>
  </div>
  <h2>Plain-Language Explanation</h2>
  <p>{explanation}</p>
  <h2>Extracted Claims ({len(analysis.claims)})</h2>
  {"".join(claims_html) or '<p class="muted">No checkable claims recorded.</p>'}
</body>
</html>"""


def render_pdf_bytes(analysis: Analysis) -> bytes:
    """Render analysis report to PDF bytes via WeasyPrint (proper Tamil shaping)."""
    html_doc = build_report_html(analysis)
    try:
        from weasyprint import HTML  # type: ignore
    except Exception:
        raise AppError(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "PDF_ENGINE_UNAVAILABLE",
            "WeasyPrint is not installed in this environment. Install `weasyprint` and Noto Sans Tamil fonts to enable PDF export.",
        )
    return HTML(string=html_doc).write_pdf()
