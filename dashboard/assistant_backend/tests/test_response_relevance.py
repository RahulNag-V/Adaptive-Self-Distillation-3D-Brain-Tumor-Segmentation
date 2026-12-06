"""Regression tests for response relevance, conciseness, and conditional rich blocks."""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
HEADERS = {"X-Dev-User-Id": "dev_user_1"}


def test_definition_question_with_active_report_has_no_patient_blocks_or_measurements():
    r = client.post(
        "/api/v1/chat",
        headers=HEADERS,
        json={"case_id": "CASE-SYNTH-001", "message": "What is WT?"},
    )
    assert r.status_code == 200
    d = r.json()
    assert d["blocks"] == []
    assert d["disclaimer"] is None
    assert "34.8" not in d["answer_markdown"]
    assert "Aarav" not in d["answer_markdown"]


def test_comparison_question_with_active_report_has_no_patient_blocks():
    r = client.post(
        "/api/v1/chat",
        headers=HEADERS,
        json={"case_id": "CASE-SYNTH-001", "message": "What is the difference between WT, TC and ET?"},
    )
    assert r.status_code == 200
    d = r.json()
    assert d["blocks"] == []
    assert d["disclaimer"] is None
    assert "34.8" not in d["answer_markdown"]


def test_single_measurement_question_returns_only_requested_value_without_full_table():
    r = client.post(
        "/api/v1/chat",
        headers=HEADERS,
        json={"case_id": "CASE-SYNTH-001", "message": "What is my WT volume?"},
    )
    assert r.status_code == 200
    d = r.json()
    assert d["provider"] == "deterministic_local"
    assert d["blocks"] == []
    assert "34.8 cm³" in d["answer_markdown"]
    assert "18.4" not in d["answer_markdown"]
    assert "11.2" not in d["answer_markdown"]


def test_location_question_returns_only_location_without_full_table():
    r = client.post(
        "/api/v1/chat",
        headers=HEADERS,
        json={"case_id": "CASE-SYNTH-001", "message": "Where is my tumor located?"},
    )
    assert r.status_code == 200
    d = r.json()
    assert d["provider"] == "deterministic_local"
    assert d["blocks"] == []
    assert "Right Temporal Lobe" in d["answer_markdown"]


def test_complete_report_request_attaches_structured_blocks():
    r = client.post(
        "/api/v1/chat",
        headers=HEADERS,
        json={"case_id": "CASE-SYNTH-001", "message": "Explain my complete MRI report."},
    )
    assert r.status_code == 200
    d = r.json()
    block_types = {b["type"] for b in d["blocks"]}
    assert "report_summary_card" in block_types
    assert "measurement_table" in block_types
    assert d["disclaimer"] is not None


def test_emotional_question_with_active_report_omits_measurement_tables():
    r = client.post(
        "/api/v1/chat",
        headers=HEADERS,
        json={"case_id": "CASE-SYNTH-001", "message": "My report shows a large tumor. I'm really scared."},
    )
    assert r.status_code == 200
    d = r.json()
    assert d["blocks"] == []
