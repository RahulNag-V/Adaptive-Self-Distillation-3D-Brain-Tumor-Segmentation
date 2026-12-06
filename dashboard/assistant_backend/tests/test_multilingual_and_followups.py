"""Tests for multilingual priority, multi-language sections, contextual follow-ups, and truncation handling."""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.providers.base import ProviderResult
from app.rag.abbreviations import try_deterministic_abbreviation_answer
from app.rag.retriever import KnowledgeRetriever
from app.schemas.chat import ChatRequest
from app.security.auth import UserContext
from app.security.domain_guard import QueryIntent, classify_and_guard
from app.services.chat_orchestrator import ChatOrchestrator, resolve_requested_languages
from app.services.report_service import ReportService
from app.services.session_store import SessionStore
from tests.conftest import make_test_settings

client = TestClient(app)


def test_language_priority_and_multilanguage_extraction():
    code, langs = resolve_requested_languages(
        "Explain the brain in Kannada, English, Telugu, Tamil and Hindi.",
        preferred_language="en",
        history=[],
    )
    assert code == "kn"
    assert langs == ["Kannada", "English", "Telugu", "Tamil", "Hindi"]

    # Explicit request overrides interface/preferred language
    code2, langs2 = resolve_requested_languages("WT meaning in Hindi", preferred_language="en", history=[])
    assert code2 == "hi"
    assert langs2 == ["Hindi"]

    # Established conversation language inherited on follow-up when no dropdown override
    code3, _ = resolve_requested_languages(
        "Make it shorter.",
        preferred_language=None,
        history=[{"role": "user", "content": "Give me in Kannada."}],
        session_language="kn",
    )
    assert code3 == "kn"


def test_english_abbr_shortcut_skips_explicit_other_language():
    assert try_deterministic_abbreviation_answer("NRAI full form in Kannada", language="kn") is None
    assert try_deterministic_abbreviation_answer("WT meaning in Hindi", language="hi") is None
    assert "Neuro Resonence AI" in (try_deterministic_abbreviation_answer("NRAI?", language="en") or "")


@pytest.mark.parametrize(
    "query,expected_lang",
    [
        ("ಮೆದುಳು ಎಂದರೇನು?", "kn"),
        ("మెదడు అంటే ఏమిటి?", "te"),
        ("மூளை என்றால் என்ன?", "ta"),
        ("मस्तिष्क क्या है?", "hi"),
    ],
)
def test_native_script_brain_questions_accepted_and_detected(query: str, expected_lang: str):
    intent, _ = classify_and_guard(query, has_active_report=False)
    assert intent == QueryIntent.BRAIN_EDUCATION
    code, _ = resolve_requested_languages(query, None, [])
    assert code == expected_lang


def test_contextual_followup_sequences_routing():
    # Sequence 1
    h1 = [{"role": "user", "content": "What is a brain tumor?"}, {"role": "assistant", "content": "A brain tumor is..."}]
    for q in ("Give me in Kannada.", "Make it shorter.", "Now explain in Telugu.", "Continue.", "Explain the second point."):
        intent, _ = classify_and_guard(q, has_active_report=False, history=h1)
        assert intent == QueryIntent.BRAIN_EDUCATION

    # Sequence 3 (App Knowledge follow-ups)
    h3 = [{"role": "user", "content": "What is Neuro Resonence AI?"}, {"role": "assistant", "content": "NRAI is..."}]
    for q in ("Translate it into Tamil.", "Tell me more.", "Explain simply."):
        intent, _ = classify_and_guard(q, has_active_report=False, history=h3)
        assert intent == QueryIntent.APP_KNOWLEDGE


@pytest.mark.asyncio
async def test_truncated_provider_response_flagged():
    settings = make_test_settings(gemini_api_key="fake", groq_api_key="")

    class TruncatingGemini:
        name = "gemini"
        def is_configured(self): return True
        async def generate(self, *args, **kwargs):
            return ProviderResult(text="The human brain has four lobes...", truncated=True)

    orch = ChatOrchestrator(
        settings,
        ReportService(settings),
        KnowledgeRetriever(settings),
        SessionStore(ttl_minutes=30),
        gemini=TruncatingGemini(),
    )
    user = UserContext(user_id="guest", role="guest", is_authenticated=False, auth_provider="guest")
    res = await orch.handle_chat(ChatRequest(message="Explain everything about the human brain in detail."), user)
    assert res.truncated is True
