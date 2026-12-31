"""Constrained template explanation generator (EN & TA) — zero invented facts (SRS §7.6)."""

from typing import List

from app.pipeline.verdict_engine import EvaluatedEvidence


def generate_explanation(
    language: str,
    verdict: str,
    tags: List[str],
    claim_statuses: List[str],
    all_evidence: List[EvaluatedEvidence],
    sources_unavailable: List[str],
) -> tuple[str, List[str]]:
    """Return (plain_language_explanation, missing_evidence_items)."""
    supported = [e for e in all_evidence if e.stance == "supports"]
    contradicted = [e for e in all_evidence if e.stance == "contradicts"]
    sup_names = ", ".join(sorted({e.source_name for e in supported})) or "none"
    con_names = ", ".join(sorted({e.source_name for e in contradicted})) or "none"

    missing: List[str] = []
    unverified_count = sum(1 for s in claim_statuses if s == "unverified")
    if unverified_count > 0:
        if language == "ta":
            missing.append(f"{unverified_count} கூற்று(கள்)க்கு போதுமான நம்பகமான ஆதாரங்கள் கிடைக்கவில்லை.")
        else:
            missing.append(f"{unverified_count} extracted claim(s) had insufficient or unrelated retrieved evidence.")
    for src in sources_unavailable:
        missing.append(src)

    has_mock = any(e.is_mock for e in all_evidence)
    if language == "ta":
        if verdict == "likely_credible":
            text = f"முக்கிய கூற்றுகளுக்கு {sup_names} போன்ற சுயாதீன ஆதாரங்கள் ஆதரவளிக்கின்றன. முரண்படும் நம்பகமான ஆதாரங்கள் எதுவும் கிடைக்கவில்லை."
        elif verdict == "likely_false":
            text = f"முக்கிய கூற்றுகளை {con_names} போன்ற ஆதாரங்கள் அல்லது உண்மைச் சரிபார்ப்புகள் மறுக்கின்றன."
        elif verdict == "potentially_misleading":
            text = f"கலவையான அல்லது சூழல் குறைபாடுடைய ஆதாரங்கள் காணப்படுகின்றன (ஆதரவு: {sup_names}; மறுப்பு: {con_names})."
        else:
            text = "பிரித்தெடுக்கப்பட்ட கூற்றுகளை உறுதிப்படுத்த அல்லது மறுக்க போதுமான நம்பகமான ஆதாரங்கள் கிடைக்கவில்லை. எனவே இது 'உறுதிப்படுத்தப்படாதது' என வகைப்படுத்தப்பட்டுள்ளது."
        if "satire" in tags:
            text += " இந்த ஆதாரம் நகைச்சுவை/கேலி (Satire) பிரிவில் உள்ளது."
        if has_mock:
            text += " [கவனம்: சோதனை (mock) தரவு பயன்படுத்தப்பட்டுள்ளது; நேரடி API விசைகள் உள்ளமைக்கப்படவில்லை.]"
    else:
        if verdict == "likely_credible":
            text = f"The main extracted claims are supported by independent retrieved sources ({sup_names}), with no credible contradictions found."
        elif verdict == "likely_false":
            text = f"The main extracted claims are contradicted by retrieved fact-checks or reliable sources ({con_names})."
        elif verdict == "potentially_misleading":
            text = f"Retrieved evidence is mixed, partial, or missing context (supporting: {sup_names}; contradicting: {con_names})."
        else:
            text = "Insufficient reliable evidence was retrieved to confirm or refute the extracted claims. In line with our honesty policy, this classifier never decides truth without evidence."
        if "satire" in tags:
            text += " The originating source is categorized as satire."
        if "misleading_context" in tags:
            text += " Note: older or mixed-context reporting may be recirculating."
        if has_mock:
            text += " [Note: Clearly labeled simulated evidence was used because live external API keys are not configured.]"

    return text, missing
