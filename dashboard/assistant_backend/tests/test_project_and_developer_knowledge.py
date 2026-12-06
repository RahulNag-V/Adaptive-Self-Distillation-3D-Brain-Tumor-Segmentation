"""Comprehensive tests for Neuro Resonence AI (NRAI) project & developer knowledge."""

import asyncio
from pathlib import Path

from app.core.config import get_settings
from app.providers.base import ProviderResult
from app.rag.project_knowledge import (
    get_confirmed_developer_name,
    get_official_project_identity,
    load_project_kb,
)
from app.rag.retriever import KnowledgeRetriever
from app.security.domain_guard import QueryIntent, classify_and_guard
from app.services.chat_orchestrator import ChatOrchestrator
from app.services.report_service import ReportService
from app.services.session_store import SessionStore
from app.schemas.chat import ChatRequest, ProviderName
from app.security.auth import UserContext
from tests.conftest import make_test_settings


class _EchoProjectProvider:
    def __init__(self, name="gemini"):
        self.name = name
        self.calls = []

    def is_configured(self):
        return True

    async def generate(self, system_prompt, user_message, history, max_tokens=1024):
        self.calls.append(
            {"system_prompt": system_prompt, "user_message": user_message, "history": history, "max_tokens": max_tokens}
        )
        return ProviderResult(text=f"[{self.name}] {user_message[:180]}")


def _make_orchestrator(cloud_enabled=True):
    settings = make_test_settings(
        gemini_api_key="test-key" if cloud_enabled else "",
        groq_api_key="test-key" if cloud_enabled else "",
    )
    retriever = KnowledgeRetriever(settings)
    sessions = SessionStore()
    report_service = ReportService(settings)
    gemini = _EchoProjectProvider("gemini")
    groq = _EchoProjectProvider("groq")
    if not cloud_enabled:
        gemini.is_configured = lambda: False
        groq.is_configured = lambda: False
    orch = ChatOrchestrator(settings, report_service, retriever, sessions, gemini=gemini, groq=groq)
    return orch, gemini, groq


def test_project_knowledge_files_and_rag_indexing():
    kb = load_project_kb()
    expected = {
        "project_identity",
        "developer_profile",
        "project_objectives",
        "problem_statement",
        "project_features",
        "technical_architecture",
        "research_methodology",
        "research_benchmarks",
        "application_faq",
        "project_limitations",
        "future_roadmap",
    }
    assert expected.issubset(set(kb.keys()))
    assert get_confirmed_developer_name() == "Rahul Nag V."
    identity = get_official_project_identity()
    assert identity["application_name"] == "Neuro Resonence AI"
    assert identity["official_abbreviation"] == "NRAI"
    assert identity["research_title"] == "Adaptive Self-Distillation for 3D Brain Tumor Segmentation"

    retriever = KnowledgeRetriever(get_settings())
    hits = retriever.retrieve("Rahul Nag V Bangalore Technological Institute", top_k=3, use_vectors=False, collection="application")
    assert hits and any("Rahul Nag V." in c.text for c, _ in hits)


def test_specific_vs_comprehensive_project_answers_without_report():
    orch, gemini, _ = _make_orchestrator(cloud_enabled=True)
    guest = UserContext(user_id="guest-proj", role="guest", is_authenticated=False, auth_provider="guest")

    # 1. Exact developer attribution -> crisp deterministic answer without full project dump
    r_dev = asyncio.run(orch.handle_chat(ChatRequest(message="Who developed NRAI?"), guest))
    assert r_dev.provider == ProviderName.DETERMINISTIC_LOCAL
    assert "Rahul Nag V." in r_dev.answer_markdown
    assert len(r_dev.answer_markdown) < 160

    # 2. Abbreviation full form -> crisp deterministic answer
    r_abbr = asyncio.run(orch.handle_chat(ChatRequest(message="NRAI full form?"), guest))
    assert r_abbr.provider == ProviderName.DETERMINISTIC_LOCAL
    assert "Neuro Resonence AI" in r_abbr.answer_markdown

    # 3. Comprehensive overview -> retrieves broadly and sends to LLM
    r_all = asyncio.run(orch.handle_chat(ChatRequest(message="Tell me everything about NRAI."), guest))
    assert r_all.provider == ProviderName.GEMINI
    assert "Adaptive Self-Distillation" in gemini.calls[-1]["system_prompt"] or "Rahul Nag V." in gemini.calls[-1]["system_prompt"]


def test_developer_bio_problem_architecture_features_research_limitations_roadmap():
    queries = [
        "Tell me about the developer.",
        "What problem does NRAI solve?",
        "What technology does NRAI use?",
        "What makes NRAI different?",
        "What are the research methodology and evaluation metrics of NRAI?",
        "What are the research performance benchmarks of NRAI?",
        "What are the application features of NRAI?",
        "What are the limitations of NRAI?",
        "What are the future improvements for NRAI?",
    ]
    for q in queries:
        intent, _ = classify_and_guard(q, has_active_report=False, history=[])
        assert intent == QueryIntent.APP_KNOWLEDGE, f"Expected APP_KNOWLEDGE for: {q}"


def test_contextual_project_conversation_sequence():
    orch, gemini, _ = _make_orchestrator(cloud_enabled=True)
    guest = UserContext(user_id="guest-ctx-proj", role="guest", is_authenticated=False, auth_provider="guest")
    sid = "proj-ctx-seq"

    turns = [
        "What is NRAI?",
        "Who developed it?",
        "Tell me about him.",
        "What problem is it solving?",
        "How does it solve that problem?",
        "What models does it use?",
        "Explain the first model.",
        "What makes this project different?",
        "Explain simply.",
        "Now Kannada.",
    ]
    for i, msg in enumerate(turns):
        res = asyncio.run(orch.handle_chat(ChatRequest(message=msg, session_id=sid), guest))
        assert res.answer_markdown.strip()
        if i == 1:
            assert "Rahul Nag V." in res.answer_markdown
        if i == 9:
            assert res.language == "kn"


def test_multilingual_and_broken_english_project_queries():
    orch, _, _ = _make_orchestrator(cloud_enabled=False)
    guest = UserContext(user_id="guest-ml-proj", role="guest", is_authenticated=False, auth_provider="guest")

    cases = [
        ("NRAI yaru madidru?", "en", "Rahul Nag V."),
        ("ಈ ಅಪ್ಲಿಕೇಶನ್‌ನ ಉದ್ದೇಶವೇನು?", "kn", "Neuro Resonence AI"),
        ("NRAI உருவாக்கியவர் யார்?", "ta", "Rahul Nag V."),
        ("NRAI ఏ సమస్యను పరిష్కరిస్తుంది?", "te", "Neuro Resonence AI"),
        ("developer about tell me.", "en", "Rahul Nag V."),
        ("what problem solving?", "en", "Neuro Resonence AI"),
        ("NRIA meaning?", "en", "Neuro Resonence AI"),
    ]
    for msg, expected_lang, expected_substr in cases:
        res = asyncio.run(orch.handle_chat(ChatRequest(message=msg), guest))
        assert expected_substr in res.answer_markdown, f"Failed for {msg}: {res.answer_markdown}"
        if expected_lang != "en":
            assert res.language == expected_lang


def test_patient_report_still_blocked_for_unauthorized_user():
    orch, _, _ = _make_orchestrator(cloud_enabled=True)
    guest = UserContext(user_id="guest-unauth", role="guest", is_authenticated=False, auth_provider="guest")
    res = asyncio.run(orch.handle_chat(ChatRequest(message="What is my tumor volume?"), guest))
    assert "No active patient case is available" in res.answer_markdown
