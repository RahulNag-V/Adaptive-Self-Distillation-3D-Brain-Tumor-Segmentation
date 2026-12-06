"""Structured deterministic retrieval for Neuro Resonence AI (NRAI) project and developer facts."""

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Optional

from app.core.config import get_settings


@lru_cache(maxsize=1)
def load_project_kb() -> Dict[str, Dict[str, Any]]:
    """Load all structured project JSON files keyed by filename stem."""
    settings = get_settings()
    project_dir: Path = settings.knowledge_base_dir / "project"
    data: Dict[str, Dict[str, Any]] = {}
    if not project_dir.exists():
        return data
    for path in sorted(project_dir.glob("*.json")):
        try:
            data[path.stem] = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
    return data


def get_confirmed_developer_name() -> Optional[str]:
    kb = load_project_kb()
    dev = kb.get("developer_profile", {})
    if not dev.get("attribution_confirmed"):
        return None
    return dev.get("structured_facts", {}).get("developer_name")


def get_official_project_identity() -> Dict[str, Any]:
    kb = load_project_kb()
    return kb.get("project_identity", {}).get("structured_facts", {})


def is_comprehensive_project_query(message: str) -> bool:
    """Detect broad questions requesting a complete overview of Neuro Resonence AI."""
    lower = message.lower().strip()
    return bool(
        re.search(
            r"\b(?:everything\s+about|all\s+about|complete\s+(?:project|overview|details)|full\s+(?:project|overview)|tell\s+me\s+everything)\b",
            lower,
        )
    )


def try_deterministic_project_answer(
    message: str,
    language: str = "auto",
    has_history: bool = False,
) -> Optional[str]:
    """Return a concise deterministic answer for exact English project/developer fact queries."""
    if language not in ("auto", "en"):
        return None

    lower = message.lower().strip(" ?!.")
    if is_comprehensive_project_query(lower):
        return None

    # Exact developer attribution queries (not biography/profile requests)
    is_bio_request = any(
        k in lower
        for k in ("tell me about", "biography", "bio", "profile", "education", "college", "institution", "interests", "about him", "about developer", "about the developer")
    )
    if not is_bio_request and re.search(
        r"\b(?:who\s+(?:developed|created|built|made|authored)\s+(?:it|this|nrai|nria|neuro\s+reson[ae]nce(?:\s+ai)?|neuro\s+ai|this\s+(?:app|application|project|software|platform))|(?:nrai|nria|neuro\s+reson[ae]nce(?:\s+ai)?)\s+developer\s+name|developer\s+of\s+(?:nrai|nria|neuro\s+reson[ae]nce(?:\s+ai)?))\b",
        lower,
    ):
        dev_name = get_confirmed_developer_name()
        if dev_name:
            return f"**Neuro Resonence AI (NRAI)** was developed by **{dev_name}**."

    # Exact research title query
    if re.search(r"\b(?:research\s+title|title\s+of\s+the\s+research)\b", lower):
        identity = get_official_project_identity()
        title = identity.get("research_title")
        if title:
            return f"The research title for **Neuro Resonence AI (NRAI)** is **\"{title}\"**."

    return None
