"""Comprehensive conversational intelligence, broken-English, transliteration, 4-language local fallback, and 8-turn sequence tests."""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.rag.abbreviations import normalize_broken_text
from app.rag.retriever import KnowledgeRetriever
from app.schemas.chat import ChatRequest, OperatingMode, ProviderName, ServiceStatus
from app.security.auth import UserContext
from app.security.domain_guard import QueryIntent, classify_and_guard
from app.services.chat_orchestrator import ChatOrchestrator
from app.services.report_service import ReportService
from app.services.session_store import SessionStore
from tests.conftest import make_test_settings

client = TestClient(app)


@pytest.mark.parametrize(
    "broken_input,expected_intent",
    [
        ("what tumore", QueryIntent.BRAIN_EDUCATION),
        ("what is tumore", QueryIntent.BRAIN_EDUCATION),
        ("brain meaning", QueryIntent.BRAIN_EDUCATION),
        ("tell about brain", QueryIntent.BRAIN_EDUCATION),
        ("explain me WT", QueryIntent.BRAIN_EDUCATION),
        ("NRAI full form", QueryIntent.APP_KNOWLEDGE),
        ("NRIA meaning", QueryIntent.APP_KNOWLEDGE),
        ("how upload MRI", QueryIntent.APP_KNOWLEDGE),
        ("brain alli tumor andre enu", QueryIntent.BRAIN_EDUCATION),
        ("what about TC", QueryIntent.BRAIN_EDUCATION),
        ("brian tumar", QueryIntent.BRAIN_EDUCATION),
        ("uplod mri", QueryIntent.APP_KNOWLEDGE),
    ],
)
def test_broken_english_typos_and_transliteration_understood(broken_input: str, expected_intent: QueryIntent):
    intent, _ = classify_and_guard(broken_input, has_active_report=False)
    assert intent == expected_intent


def test_word_typo_normalization():
    assert "tumor" in normalize_broken_text("what is tumore")
    assert "brain" in normalize_broken_text("brian")
    assert "upload" in normalize_broken_text("how uplod MRI")


@pytest.mark.parametrize(
    "switch_phrase",
    [
        "Give me in Kannada.",
        "Now Kannada.",
        "Kannada please.",
        "ಕನ್ನಡದಲ್ಲಿ ಹೇಳಿ.",
        "Now Tamil.",
        "Tamil la sollunga.",
        "தமிழில் சொல்லுங்கள்.",
        "Telugu please.",
        "Telugu lo cheppu.",
        "తెలుగులో చెప్పండి.",
        "Back to English.",
        "English again.",
        "Why?",
        "How?",
        "What about that?",
        "Tell me more.",
        "Explain simply.",
        "Make it shorter.",
        "Give an example.",
        "Explain the second point.",
        "Translate this.",
        "Continue.",
        "give simple",
        "tell more",
    ],
)
def test_all_conversational_language_switch_and_followup_phrases_accepted(switch_phrase: str):
    history = [
        {"role": "user", "content": "What is a brain tumor?"},
        {"role": "assistant", "content": "A brain tumor is an abnormal growth of cells inside the skull."},
    ]
    intent, _ = classify_and_guard(switch_phrase, has_active_report=False, history=history)
    assert intent == QueryIntent.BRAIN_EDUCATION


@pytest.mark.asyncio
async def test_exact_8_turn_multilingual_conversation_and_report_block():
    """Exact 8-turn sequence in local fallback mode (no cloud keys required)."""
    settings = make_test_settings(gemini_api_key="", groq_api_key="")
    orch = ChatOrchestrator(
        settings,
        ReportService(settings),
        KnowledgeRetriever(settings),
        SessionStore(ttl_minutes=30),
    )
    user = UserContext(user_id="guest", role="guest", is_authenticated=False, auth_provider="guest")
    sid = "conv-8-turn"

    # 1. What is the brain?
    r1 = await orch.handle_chat(ChatRequest(session_id=sid, message="What is the brain?"), user)
    assert r1.language == "en"
    assert r1.service_status == ServiceStatus.LIMITED
    assert "control center" in r1.answer_markdown.lower()
    assert "Local Fallback Mode Active" not in r1.answer_markdown

    # 2. Now Kannada.
    r2 = await orch.handle_chat(ChatRequest(session_id=sid, message="Now Kannada."), user)
    assert r2.language == "kn"
    assert "ಮೆದುಳು" in r2.answer_markdown

    # 3. Now Tamil.
    r3 = await orch.handle_chat(ChatRequest(session_id=sid, message="Now Tamil."), user)
    assert r3.language == "ta"
    assert "மூளை" in r3.answer_markdown

    # 4. Now Telugu.
    r4 = await orch.handle_chat(ChatRequest(session_id=sid, message="Now Telugu."), user)
    assert r4.language == "te"
    assert "మెదడు" in r4.answer_markdown

    # 5. English again.
    r5 = await orch.handle_chat(ChatRequest(session_id=sid, message="English again."), user)
    assert r5.language == "en"
    assert "control center" in r5.answer_markdown.lower()

    # 6. Make it simple.
    r6 = await orch.handle_chat(ChatRequest(session_id=sid, message="Make it simple."), user)
    assert r6.language == "en"
    assert len(r6.answer_markdown) > 20

    # 7. What is WT?
    r7 = await orch.handle_chat(ChatRequest(session_id=sid, message="What is WT?"), user)
    assert "Whole Tumor" in r7.answer_markdown

    # 8. What is my WT volume? -> MUST return report-unavailable message
    r8 = await orch.handle_chat(ChatRequest(session_id=sid, message="What is my WT volume?"), user)
    assert r8.mode == OperatingMode.BRAIN_KNOWLEDGE
    assert "No active patient case is available." in r8.answer_markdown
