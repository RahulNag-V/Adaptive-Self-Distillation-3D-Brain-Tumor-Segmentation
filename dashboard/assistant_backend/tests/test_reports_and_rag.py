"""Functional, accuracy, RAG, and simulated provider fallback tests."""

import pytest
from fastapi.testclient import TestClient

from tests.conftest import make_test_settings
from app.main import app
from app.providers.base import ProviderError
from app.rag.retriever import KnowledgeRetriever
from app.schemas.chat import ChatRequest, OperatingMode, ProviderName
from app.security.auth import UserContext
from app.services.chat_orchestrator import ChatOrchestrator
from app.services.report_service import ReportService
from app.services.session_store import SessionStore

client = TestClient(app)


def test_guest_brain_knowledge_mode():
    resp = client.post(
        "/api/v1/chat",
        json={"message": "What do WT, TC, and ET mean in brain tumor segmentation?"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["mode"] == "brain_knowledge"
    assert len(data["citations"]) >= 1
    assert any("Whole Tumor" in c["title"] or "WT" in data["answer_markdown"] for c in data["citations"])


def test_deterministic_patient_report_lookup():
    headers = {"X-Dev-User-Id": "dev_user_1"}
    r_name = client.post(
        "/api/v1/chat",
        headers=headers,
        json={"case_id": "CASE-SYNTH-001", "message": "What is the patient name?"},
    )
    assert r_name.status_code == 200
    d_name = r_name.json()
    assert d_name["mode"] == "patient_report"
    assert d_name["provider"] == "deterministic_local"
    assert "Aarav Sharma (Synthetic)" in d_name["answer_markdown"]

    r_vol = client.post(
        "/api/v1/chat",
        headers=headers,
        json={"case_id": "CASE-SYNTH-001", "message": "What is the exact tumor volume?"},
    )
    assert r_vol.status_code == 200
    d_vol = r_vol.json()
    assert "34.8 cm³" in d_vol["answer_markdown"]
    assert "18.4 cm³" in d_vol["answer_markdown"]
    assert "11.2 cm³" in d_vol["answer_markdown"]


def test_missing_report_fields_handled_honestly():
    headers = {"X-Dev-User-Id": "dev_user_1"}
    r = client.post(
        "/api/v1/chat",
        headers=headers,
        json={"case_id": "CASE-SYNTH-002", "message": "How old is the patient?"},
    )
    assert r.status_code == 200
    data = r.json()
    assert "not recorded" in data["answer_markdown"].lower()
    assert any("patient_age" in f for f in data["uncertainty_flags"])


def test_rag_lexical_and_citation_validation():
    settings = make_test_settings()
    retriever = KnowledgeRetriever(settings)
    hits = retriever.retrieve("FLAIR MRI sequence edema", use_vectors=False)
    assert len(hits) >= 1
    citations = retriever.to_citations(hits)
    assert all(c.url.startswith("https://") for c in citations)


@pytest.mark.asyncio
async def test_simulated_gemini_failure_falls_back_to_groq_then_local():
    settings = make_test_settings(gemini_api_key="fake", groq_api_key="fake")
    report_service = ReportService(settings)
    retriever = KnowledgeRetriever(settings)
    sessions = SessionStore(ttl_minutes=30)

    class FailingGemini:
        name = "gemini"
        def is_configured(self): return True
        async def generate(self, *args, **kwargs):
            raise ProviderError("gemini", "Simulated 429 rate limit")

    class WorkingGroq:
        name = "groq"
        def is_configured(self): return True
        async def generate(self, *args, **kwargs):
            return "The temporal lobe is involved in memory and auditory processing."

    orch = ChatOrchestrator(
        settings, report_service, retriever, sessions,
        gemini=FailingGemini(), groq=WorkingGroq()
    )
    user = UserContext(user_id="guest", role="guest", is_authenticated=False, auth_provider="guest")
    res = await orch.handle_chat(ChatRequest(message="What does the temporal lobe do?"), user)
    assert res.provider == ProviderName.GROQ
    assert res.fallback_active is True
    assert "temporal lobe" in res.answer_markdown.lower()

    # Now fail both Gemini and Groq -> must fall back to local_fallback
    class FailingGroq:
        name = "groq"
        def is_configured(self): return True
        async def generate(self, *args, **kwargs):
            raise ProviderError("groq", "Simulated network timeout")

    orch2 = ChatOrchestrator(
        settings, report_service, retriever, sessions,
        gemini=FailingGemini(), groq=FailingGroq()
    )
    res2 = await orch2.handle_chat(ChatRequest(message="What does the temporal lobe do?"), user)
    assert res2.provider == ProviderName.LOCAL_FALLBACK
    assert res2.fallback_active is True
    assert res2.service_status.value == "limited"
    assert "occipital lobe" in res2.answer_markdown.lower() or "brain" in res2.answer_markdown.lower()
