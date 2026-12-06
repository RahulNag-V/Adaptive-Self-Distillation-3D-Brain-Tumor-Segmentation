"""Fast in-memory structured Medical & Neuroimaging Knowledge Base lookup engine."""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from app.core.config import get_settings

_PREFIX_RE = re.compile(
    r"^(?:what\s+(?:is|are|do\s+you\s+mean\s+by)\s+(?:a|an|the)?\s*|"
    r"define\s+(?:a|an|the)?\s*|"
    r"explain\s+(?:a|an|the)?\s*|"
    r"meaning\s+of\s+(?:a|an|the)?\s*|"
    r"tell\s+me\s+about\s+(?:a|an|the)?\s*|"
    r"please\s+explain\s+)",
    re.I,
)

_TYPO_FIXES: Tuple[Tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bcoronel\b|\bcoronl\b", re.I), "coronal"),
    (re.compile(r"\baxiel\b|\baxil\b", re.I), "axial"),
    (re.compile(r"\bsagital\b|\bsaggital\b", re.I), "sagittal"),
    (re.compile(r"\bhipocampus\b|\bhippocmpus\b", re.I), "hippocampus"),
    (re.compile(r"\bbrainstm\b|\bbrain\s+stem\b", re.I), "brainstem"),
    (re.compile(r"\bcerebelum\b", re.I), "cerebellum"),
    (re.compile(r"\btumr\b|\btumer\b|\btumour\b", re.I), "tumor"),
    (re.compile(r"\bvolum\b", re.I), "volume"),
    (re.compile(r"\bglioblastma\b", re.I), "glioblastoma"),
    (re.compile(r"\bmeningiomas\b", re.I), "meningioma"),
    (re.compile(r"\bgliomas\b", re.I), "glioma"),
    (re.compile(r"\bvoxels\b", re.I), "voxel"),
    (re.compile(r"\bpixels\b", re.I), "pixel"),
    (re.compile(r"ಅಂದರೆ\s*ಏನು|ಎಂದರೇನು|என்றால்\s*என்ன|అంటే\s*ఏమిటి", re.U), " "),
)

_PATIENT_GUARD_RE = re.compile(
    r"\b(?:my\s+(?:tumor|tumour|report|volume|mri|scan|case|result|results|core|edema|enhancing)|"
    r"this\s+(?:patient|report|case)|current\s+patient|patient(?:'s)?\s+(?:name|age|gender|sex|id|mrn|details|report|tumor)|"
    r"volume\s+of\s+(?:the\s+)?(?:tumor|whole\s+tumor|tumor\s+core|enhancing\s+tumor|wt|tc|et)|"
    r"which\s+brain\s+regions\s+are\s+affected|summarize\s+(?:the\s+)?(?:current\s+)?patient(?:'s)?\s+report)\b",
    re.I,
)


def _normalize_query(text: str) -> str:
    s = text.strip()
    for pat, repl in _TYPO_FIXES:
        s = pat.sub(repl, s)
    s = re.sub(r"[?!.,;:]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip().lower()
    return s


@lru_cache(maxsize=1)
def load_medical_kb() -> List[Dict[str, Any]]:
    """Load all structured medical JSON entries once into memory."""
    settings = get_settings()
    med_dir: Path = settings.knowledge_base_dir / "medical"
    entries: List[Dict[str, Any]] = []
    if not med_dir.exists():
        return entries
    for path in sorted(med_dir.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, list):
                for item in data:
                    if isinstance(item, dict) and item.get("topic_id"):
                        entries.append(item)
        except Exception:
            continue
    return entries


def get_medical_kb_stats() -> Dict[str, Any]:
    entries = load_medical_kb()
    categories = sorted({str(e.get("category", "")) for e in entries if e.get("category")})
    sources = set()
    for e in entries:
        for s in e.get("verified_sources") or []:
            if isinstance(s, dict) and s.get("name"):
                sources.add(s["name"])
    return {
        "total_entries": len(entries),
        "categories": categories,
        "verified_sources": sorted(sources),
    }


def _plane_comparison_answer(norm_q: str, lang: str) -> Optional[str]:
    if "difference between" not in norm_q and "compare" not in norm_q and " vs " not in norm_q:
        return None
    plane_defs = {
        "axial": {
            "en": "**Axial** divides the brain into superior (top) and inferior (bottom) portions",
            "kn": "**ಆಕ್ಸಿಯಲ್ (Axial)** ಮೆದುಳನ್ನು ಮೇಲ್ಭಾಗ ಮತ್ತು ಕೆಳಭಾಗವಾಗಿ ವಿಭಜಿಸುತ್ತದೆ",
            "ta": "**ஆக்சியல் (Axial)** மூளையை மேல் மற்றும் கீழ் பகுதிகளாகப் பிரிக்கிறது",
            "te": "**యాక్సియల్ (Axial)** మెదడును పై మరియు క్రింది భాగాలుగా విభజిస్తుంది",
        },
        "coronal": {
            "en": "**Coronal** divides the brain into anterior (front) and posterior (back) portions",
            "kn": "**ಕರೋನಲ್ (Coronal)** ಮೆದುಳನ್ನು ಮುಂಭಾಗ ಮತ್ತು ಹಿಂಭಾಗವಾಗಿ ವಿಭಜಿಸುತ್ತದೆ",
            "ta": "**கொரோனல் (Coronal)** மூளையை முன்புறம் மற்றும் பின்புறமாகப் பிரிக்கிறது",
            "te": "**కొరోనల్ (Coronal)** మెదడును ముందు మరియు వెనుక భాగాలుగా విభజిస్తుంది",
        },
        "sagittal": {
            "en": "**Sagittal** divides the brain into left and right portions",
            "kn": "**ಸಜಿಟ್ಟಲ್ (Sagittal)** ಮೆದುಳನ್ನು ಎಡ ಮತ್ತು ಬಲ ಭಾಗಗಳಾಗಿ ವಿಭಜಿಸುತ್ತದೆ",
            "ta": "**சஜிட்டல் (Sagittal)** மூளையை இடது மற்றும் வலது பகுதிகளாகப் பிரிக்கிறது",
            "te": "**సాజిటల్ (Sagittal)** మెదడును ఎడమ మరియు కుడి భాగాలుగా విభజిస్తుంది",
        },
    }
    found = [p for p in ("axial", "coronal", "sagittal") if re.search(rf"\b{p}\b", norm_q)]
    if len(found) == 2:
        p1, p2 = found[0], found[1]
        l = lang if lang in ("en", "kn", "ta", "te") else "en"
        return f"{plane_defs[p1][l]}, whereas {plane_defs[p2][l]}."
    return None


def _match_entry(norm_q: str) -> Optional[Dict[str, Any]]:
    stripped = _PREFIX_RE.sub("", norm_q).strip()
    stripped = re.sub(r"\b(?:view|plane|means|meaning|mri|imaging|scan)\b", "", stripped).strip()
    candidates = [norm_q, _PREFIX_RE.sub("", norm_q).strip(), stripped]
    candidates = [c for c in candidates if c]

    best_entry: Optional[Dict[str, Any]] = None
    best_score = 0

    for entry in load_medical_kb():
        score = 0
        topic_name = _normalize_query(entry.get("topic_name", ""))
        topic_base = re.sub(r"\s*\([^)]*\)", "", topic_name).strip()
        topic_stripped = re.sub(r"\b(?:plane|view|imaging|format|formats|score|coefficient)\b", "", topic_base).strip()
        abbrs = [_normalize_query(a) for a in (entry.get("abbreviations") or [])]
        alts = [_normalize_query(a) for a in (entry.get("alternative_names") or [])]
        qvars = [_normalize_query(q) for q in (entry.get("question_variations") or [])]

        for c in candidates:
            if c in abbrs:
                score = max(score, 100)
            if c in alts or c == topic_name or (topic_base and c == topic_base) or (topic_stripped and c == topic_stripped):
                score = max(score, 95)
            if c in qvars:
                score = max(score, 90)
            for alt in alts:
                if alt and len(alt) >= 4 and re.search(rf"\b{re.escape(alt)}\b", c):
                    score = max(score, 75 + min(15, len(alt.split()) * 3))
            for qv in qvars:
                if qv and qv in c:
                    score = max(score, 80)

        if score > best_score:
            best_score = score
            best_entry = entry

    return best_entry if best_score >= 75 else None


@lru_cache(maxsize=512)
def lookup_medical_kb(
    query: str,
    language: str = "en",
    audience_level: str = "auto",
) -> Optional[Tuple[str, Dict[str, Any]]]:
    """
    Fast deterministic lookup against the structured medical knowledge base.
    Returns (formatted_answer_markdown, entry_metadata) or None if no strong direct match.
    """
    if _PATIENT_GUARD_RE.search(query):
        return None

    norm_q = _normalize_query(query)
    if not norm_q:
        return None

    # Multi-compartment definition queries (e.g., "What do WT, TC, and ET mean?") should use full RAG/combined summary
    if len([a for a in ("wt", "tc", "et") if re.search(rf"\b{a}\b", norm_q)]) >= 2:
        return None

    lang = language if language in ("en", "kn", "ta", "te") else "en"

    plane_cmp = _plane_comparison_answer(norm_q, lang)
    if plane_cmp:
        return plane_cmp, {"topic_id": "plane_comparison", "verified_sources": []}

    entry = _match_entry(norm_q)
    if not entry:
        return None

    is_short = len(norm_q.split()) <= 5 or bool(
        re.match(r"^(?:what\s+(?:is|are)|define|meaning\s+of)\b", norm_q)
    )

    translations = entry.get("translations") or {}
    if lang != "en" and translations.get(lang):
        answer = translations[lang]
    elif audience_level == "technical":
        tech = entry.get("technical_explanation") or entry.get("standard_explanation") or entry.get("concise_answer", "")
        lim = entry.get("medical_limitations", "")
        answer = f"{tech}\n\n*Limitation:* {lim}" if lim else tech
    elif audience_level == "simple" or is_short:
        answer = entry.get("concise_answer") or translations.get("en", "")
    else:
        std = entry.get("standard_explanation") or entry.get("concise_answer", "")
        lim = entry.get("medical_limitations", "")
        answer = f"{std}\n\n*Note:* {lim}" if (lim and entry.get("category") in ("brain_tumors", "tumor_classification", "general_medical_education")) else std

    return answer, {
        "topic_id": entry.get("topic_id"),
        "topic_name": entry.get("topic_name"),
        "verified_sources": entry.get("verified_sources") or [],
    }
