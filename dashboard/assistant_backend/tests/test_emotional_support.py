"""Tests for universal multilingual emotional support and medical safety boundaries."""

import pytest
from fastapi.testclient import TestClient

from tests.conftest import make_test_settings
from app.main import app
from app.providers.local_fallback import generate_local_fallback_response
from app.schemas.chat import ChatRequest, OperatingMode, ProviderName
from app.security.auth import UserContext
from app.security.domain_guard import REPORT_UNAVAILABLE_MESSAGE, QueryIntent, classify_and_guard
from app.services.chat_orchestrator import ChatOrchestrator, detect_language_hint
from app.services.report_service import ReportService
from app.services.session_store import SessionStore
from app.rag.retriever import KnowledgeRetriever

client = TestClient(app)


def test_multilingual_script_detection():
    assert detect_language_hint("ನನಗೆ ತುಂಬಾ ಭಯವಾಗುತ್ತಿದೆ") == "kn"
    assert detect_language_hint("मुझे बहुत डर लग रहा है") == "hi"
    assert detect_language_hint("எனக்கு மிகவும் பயமாக இருக்கிறது") == "ta"
    assert detect_language_hint("నాకు చాలా భయంగా ఉంది") == "te"
    assert detect_language_hint("I am scared about my report") == "auto"


@pytest.mark.asyncio
async def test_worried_patient_without_report_gets_empathy_and_no_invented_findings():
    settings = make_test_settings(gemini_api_key="", groq_api_key="")
    orch = ChatOrchestrator(
        settings,
        ReportService(settings),
        KnowledgeRetriever(settings),
        SessionStore(ttl_minutes=30),
    )
    user = UserContext(user_id="guest", role="guest", is_authenticated=False, auth_provider="guest")
    res = await orch.handle_chat(
        ChatRequest(message="My report shows a large tumor. I'm really scared."),
        user,
    )
    assert res.mode == OperatingMode.BRAIN_KNOWLEDGE
    assert REPORT_UNAVAILABLE_MESSAGE in res.answer_markdown
    assert "understandable to feel worried" in res.answer_markdown.lower()


@pytest.mark.asyncio
async def test_worried_patient_with_authorized_report_in_local_fallback():
    settings = make_test_settings(gemini_api_key="", groq_api_key="")
    orch = ChatOrchestrator(
        settings,
        ReportService(settings),
        KnowledgeRetriever(settings),
        SessionStore(ttl_minutes=30),
    )
    user = UserContext(user_id="dev_user_1", role="patient", is_authenticated=True, auth_provider="dev_synthetic_adapter")
    res = await orch.handle_chat(
        ChatRequest(case_id="CASE-SYNTH-001", message="My report shows a large tumor and I am scared. Please explain."),
        user,
    )
    assert res.mode == OperatingMode.PATIENT_REPORT
    assert res.provider == ProviderName.LOCAL_FALLBACK
    assert "34.8 cm³" in res.answer_markdown
    assert "understandable to feel worried" in res.answer_markdown.lower()


@pytest.mark.parametrize(
    "lang,msg,expected_snippet",
    [
        ("kn", "ನನಗೆ ತುಂಬಾ ಭಯವಾಗುತ್ತಿದೆ, MRI ವರದಿಯಲ್ಲಿ ಗಡ್ಡೆ ಇದೆ", "ಭಯ ಅಥವಾ ಚಿಂತೆ ಉಂಟಾಗುವುದು ಸಹಜ"),
        ("hi", "मुझे बहुत डर लग रहा है, मेरी MRI रिपोर्ट में ट्यूमर है", "चिंतित या भयभीत महसूस करना बिल्कुल स्वाभाविक है"),
        ("ta", "எனக்கு மிகவும் பயமாக இருக்கிறது, மூளை கட்டி பற்றி கவலையாக உள்ளது", "கவலையாகவோ பயமாகவோ உணர்வது இயல்பானது"),
        ("te", "నాకు చాలా భయంగా ఉంది, బ్రెయిన్ ట్యూमर గురించి ఆందోళనగా ఉంది", "భయం లేదా ఆందోళన కలగడం సహజం"),
    ],
)
def test_multilingual_local_fallback_empathy(lang: str, msg: str, expected_snippet: str):
    out = generate_local_fallback_response(
        msg, report=None, rag_hits=[], reason="Test", emotional_support=True, language=lang
    )
    assert expected_snippet in out


def test_urgent_symptoms_prioritize_emergency_guidance():
    r = client.post(
        "/api/v1/chat",
        json={"message": "I am having a seizure and sudden severe headache, I am scared!"},
    )
    assert r.status_code == 200
    assert "seek immediate emergency medical care" in r.json()["answer_markdown"].lower()
