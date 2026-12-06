"""Comprehensive question-understanding, 9-category question bank, 8-turn conversation, and latency tests."""

import time
import pytest

from app.rag.retriever import KnowledgeRetriever
from app.schemas.chat import ChatRequest, OperatingMode
from app.security.auth import UserContext
from app.services.chat_orchestrator import ChatOrchestrator
from app.services.report_intelligence import classify_smart_intent
from app.services.report_service import ReportService
from app.services.session_store import SessionStore
from tests.conftest import make_test_settings


def _make_orch():
    settings = make_test_settings(gemini_api_key="", groq_api_key="")
    rsvc = ReportService(settings)
    retriever = KnowledgeRetriever(settings)
    sessions = SessionStore(ttl_minutes=30)
    return ChatOrchestrator(settings, rsvc, retriever, sessions)


@pytest.mark.parametrize(
    "question",
    [
        "Volume of the Tumor Core",
        "What is the volume of the Tumor Core?",
        "Volume of TC?",
        "TC volume.",
        "How big is the tumor core?",
        "Tell me my TC measurement.",
        "Tumor core size in cm³.",
        "How much is the core volume?",
        "What about TC?",
        "Tumr core vol?",
        "TC ಎಷ್ಟು?",
    ],
)
@pytest.mark.asyncio
async def test_tumor_core_paraphrases_return_exact_tc_volume(question):
    orch = _make_orch()
    user = UserContext(user_id="dev_user_1", role="patient", is_authenticated=True, auth_provider="dev_synthetic_adapter")
    report = orch.report_service.get_authorized_report("CASE-SYNTH-001", user)
    tc_val = str(report.subregions.tumor_core.value)

    t0 = time.perf_counter()
    res = await orch.handle_chat(ChatRequest(session_id="tc-para", case_id="CASE-SYNTH-001", message=question), user)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    assert res.mode == OperatingMode.PATIENT_REPORT
    assert tc_val in res.answer_markdown
    assert "surrounding swelling" not in res.answer_markdown.lower()  # Not WT/TC/ET definition
    assert elapsed_ms < 1000.0


@pytest.mark.parametrize(
    "question",
    [
        "At what current stage of the tumor?",
        "What is the current stage of the tumor?",
        "What is the tumor grade?",
        "Is the tumor benign or malignant?",
        "Is this glioblastoma?",
        "Can MRI alone determine the tumor grade?",
        "Does the classification confirm a diagnosis?",
    ],
)
@pytest.mark.asyncio
async def test_stage_grade_questions_never_invent_stage_or_define_tumor(question):
    orch = _make_orch()
    user = UserContext(user_id="dev_user_1", role="patient", is_authenticated=True, auth_provider="dev_synthetic_adapter")

    res = await orch.handle_chat(ChatRequest(session_id="stage-test", case_id="CASE-SYNTH-001", message=question), user)
    low = res.answer_markdown.lower()
    assert "does not establish" in low
    assert "stage" in low or "grade" in low
    assert "abnormal growth of cells inside the skull" not in low


@pytest.mark.asyncio
async def test_representative_categories_and_8_turn_browser_conversation():
    orch = _make_orch()
    user = UserContext(user_id="dev_user_1", role="patient", is_authenticated=True, auth_provider="dev_synthetic_adapter")
    report = orch.report_service.get_authorized_report("CASE-SYNTH-001", user)
    wt_val = str(report.subregions.whole_tumor.value)
    tc_val = str(report.subregions.tumor_core.value)
    et_val = str(report.subregions.enhancing_tumor.value)
    sid = "conv-part9-8turn"

    # 1. Explain my MRI report.
    r1 = await orch.handle_chat(ChatRequest(session_id=sid, case_id="CASE-SYNTH-001", message="Explain my MRI report."), user)
    assert r1.mode == OperatingMode.PATIENT_REPORT and wt_val in r1.answer_markdown and r1.language == "en"

    # 2. Volume of the Tumor Core.
    r2 = await orch.handle_chat(ChatRequest(session_id=sid, case_id="CASE-SYNTH-001", message="Volume of the Tumor Core."), user)
    assert r2.mode == OperatingMode.PATIENT_REPORT and tc_val in r2.answer_markdown

    # 3. What about ET?
    r3 = await orch.handle_chat(ChatRequest(session_id=sid, case_id="CASE-SYNTH-001", message="What about ET?"), user)
    assert r3.mode == OperatingMode.PATIENT_REPORT and et_val in r3.answer_markdown

    # 4. Which brain regions are affected?
    r4 = await orch.handle_chat(ChatRequest(session_id=sid, case_id="CASE-SYNTH-001", message="Which brain regions are affected?"), user)
    assert r4.mode == OperatingMode.PATIENT_REPORT and report.anatomical_localization.primary_location in r4.answer_markdown

    # 5. What are their functions?
    r5 = await orch.handle_chat(ChatRequest(session_id=sid, case_id="CASE-SYNTH-001", message="What are their functions?"), user)
    assert "spatial proximity" in r5.answer_markdown.lower()

    # 6. At what current stage is the tumor?
    r6 = await orch.handle_chat(ChatRequest(session_id=sid, case_id="CASE-SYNTH-001", message="At what current stage is the tumor?"), user)
    assert "does not establish" in r6.answer_markdown.lower()

    # 7. Explain these results in Kannada. (temporary only)
    r7 = await orch.handle_chat(ChatRequest(session_id=sid, case_id="CASE-SYNTH-001", message="Explain these results in Kannada."), user)
    assert r7.language == "kn" and r7.language_persisted is False

    # 8. What is the total tumor volume? (returns to English)
    r8 = await orch.handle_chat(ChatRequest(session_id=sid, case_id="CASE-SYNTH-001", message="What is the total tumor volume?"), user)
    assert r8.language == "en" and wt_val in r8.answer_markdown


@pytest.mark.parametrize(
    "query,expected_intent",
    [
        ("What are the tumor dimensions?", "dimensions"),
        ("What is the axial extent?", "dimensions"),
        ("Compare WT, TC and ET measurements.", "vol_compare"),
        ("Which tumor compartment has the highest volume?", "vol_compare"),
        ("What does the yellow region represent?", "mri_sequences_views"),
        ("What does the blue region represent?", "mri_sequences_views"),
        ("Is this model clinically validated?", "model_benchmarks"),
        ("Is the tumor growing?", "medical_limitation_concern"),
        ("What should I do next?", "medical_limitation_concern"),
        ("What is the voxel spacing?", "tech_metadata"),
        ("Which atlas was used for localization?", "tech_metadata"),
    ],
)
def test_smart_intent_routing_categories(query, expected_intent):
    assert classify_smart_intent(query, has_active_report=True) == expected_intent
