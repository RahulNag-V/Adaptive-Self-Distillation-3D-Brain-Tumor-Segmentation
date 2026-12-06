"""Privacy allowlist filtering, PII redaction, and cloud-provider safety gates."""

import re
from typing import Any, Dict, List, Optional, Tuple
from app.core.config import Settings
from app.schemas.report import PatientReport

# Patterns that must never be transmitted to external cloud providers
PII_PATTERNS = [
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[REDACTED_EMAIL]"),
    (re.compile(r"\b(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b"), "[REDACTED_PHONE]"),
    (re.compile(r"\b(?:CASE|RPT)-[A-Z0-9-]+\b", re.IGNORECASE), "[REDACTED_ID]"),
    (re.compile(r"\b(?:sk-|AIza|gsk_)[A-Za-z0-9_-]{10,}\b"), "[REDACTED_SECRET]"),
]


def sanitize_text_for_cloud(text: str, report: Optional[PatientReport] = None) -> str:
    """Redact identifiers, patient names, and secret-like strings before cloud AI calls."""
    cleaned = text
    if report and report.patient_name:
        # Remove full name and individual name tokens (>2 chars)
        cleaned = re.sub(re.escape(report.patient_name), "[PATIENT]", cleaned, flags=re.IGNORECASE)
        for token in report.patient_name.replace("(Synthetic)", "").split():
            token = token.strip("(),- ")
            if len(token) > 2:
                cleaned = re.sub(rf"\b{re.escape(token)}\b", "[PATIENT]", cleaned, flags=re.IGNORECASE)

    for pattern, replacement in PII_PATTERNS:
        cleaned = pattern.sub(replacement, cleaned)
    return cleaned


def build_cloud_safe_report_context(report: PatientReport) -> Dict[str, Any]:
    """Allowlist-only de-identified report summary safe for cloud LLM explanation."""
    return {
        "provenance": "synthetic_demo" if report.is_synthetic else "deidentified_clinical",
        "modality": report.modality,
        "total_tumor_volume": (
            report.total_tumor_volume.model_dump(exclude={"notes"})
            if report.total_tumor_volume
            else None
        ),
        "tumor_dimensions": (
            report.tumor_dimensions.model_dump() if report.tumor_dimensions else None
        ),
        "subregions": (
            {
                "whole_tumor": report.subregions.whole_tumor.model_dump(exclude={"notes"})
                if report.subregions.whole_tumor
                else None,
                "tumor_core": report.subregions.tumor_core.model_dump(exclude={"notes"})
                if report.subregions.tumor_core
                else None,
                "enhancing_tumor": report.subregions.enhancing_tumor.model_dump(exclude={"notes"})
                if report.subregions.enhancing_tumor
                else None,
            }
            if report.subregions
            else None
        ),
        "anatomical_localization": (
            report.anatomical_localization.model_dump()
            if report.anatomical_localization
            else None
        ),
        "classification": (
            report.classification.model_dump() if report.classification else None
        ),
        "segmentation_metrics": (
            report.segmentation_metrics.model_dump()
            if report.segmentation_metrics
            else None
        ),
        "missing_fields": report.missing_fields,
    }


def can_use_cloud_provider(
    settings: Settings, report: Optional[PatientReport]
) -> Tuple[bool, str]:
    """Determine whether cloud AI providers are permitted for this request."""
    if report is None:
        return True, "General educational query (no patient data)."
    if report.is_synthetic:
        if settings.allow_cloud_ai_for_synthetic_reports:
            return True, "Synthetic demonstration report with de-identified allowlist."
        return False, "Cloud AI disabled for synthetic reports by policy."
    if settings.allow_cloud_ai_for_real_reports:
        return True, "Explicitly authorized de-identified real report."
    return False, "Real patient reports default to local-only processing."


def sanitize_history_for_cloud(
    history: List[Dict[str, str]], report: Optional[PatientReport] = None
) -> List[Dict[str, str]]:
    """Filter conversation history before sending to any external provider."""
    sanitized: List[Dict[str, str]] = []
    for item in history[-6:]:
        sanitized.append(
            {
                "role": item.get("role", "user"),
                "content": sanitize_text_for_cloud(item.get("content", ""), report=report),
            }
        )
    return sanitized


def sanitize_output_markdown(text: str) -> str:
    """Strip unsafe HTML tags/scripts and accidental secret patterns from model output."""
    cleaned = re.sub(r"<\s*script[^>]*>.*?<\s*/\s*script\s*>", "", text, flags=re.IGNORECASE | re.DOTALL)
    cleaned = re.sub(r"<\s*/?\s*(iframe|object|embed|form|input|style)[^>]*>", "", cleaned, flags=re.IGNORECASE)
    for pattern, replacement in PII_PATTERNS[3:]:  # Redact secret-like strings
        cleaned = pattern.sub(replacement, cleaned)
    return cleaned.strip()
