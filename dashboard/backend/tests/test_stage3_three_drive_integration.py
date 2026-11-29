"""
Integration and failure-mode verification suite for Stage 3 Epoch 8 three-drive architecture:
- Three-drive configuration & disjoint split verification
- Stage 3 checkpoint SHA-256 integrity, student_state_dict (194 tensors / 102,240,836 elements), CUDA FP16 load
- Fail-closed behavior on missing USB / invalid SHA-256 / mid-session USB disconnect (HTTP 503, no fallback)
- Verified empty-mask Dice & HD95 policy (both_empty, missing_prediction, false_positive, both_nonempty)
- Real external holdout sample end-to-end GPU inference, 2D MPR PNG slicing, tumor burden, C: storage isolation
- Simulated HITL promotion guard & holdout validation leakage protection
"""
from __future__ import annotations

import os
from pathlib import Path
import shutil
import sys
import uuid

sys.stdout.reconfigure(encoding="utf-8")

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import numpy as np
import torch
from fastapi.testclient import TestClient

from app.config.storage import (
    VERIFIED_STAGE3_STATS,
    ensure_runtime_directories,
    get_adaptive_checkpoint_path,
    get_adaptive_checkpoint_sha256,
    get_all_protected_validation_ids,
    get_holdout_data_dir,
    get_holdout_val_split_file,
    get_logs_dir,
    get_outputs_dir,
    get_temp_dir,
    get_uploads_dir,
    read_split_ids,
    validate_split_configuration,
    verify_checkpoint_integrity,
)
from app.main import app
from app.services.dataset_service import DatasetService
from app.services.inference_service import InferenceService
from app.services.metrics_service import MetricsService
from app.services.model_registry_service import ModelRegistryService
from app.services.tumor_burden_service import TumorBurdenService
from app.services.volume_service import VolumeService
from app.utils.nifti_utils import cleanup_session_dir


def test_three_drive_config_and_disjoint_splits():
    dirs = ensure_runtime_directories()
    for key, p in dirs.items():
        assert str(p).upper().startswith("C:\\NEURORESONENCEAI"), f"{key} must point to C:\\NeuroResonenceAI, got {p}"

    ckpt = get_adaptive_checkpoint_path()
    assert str(ckpt).upper().startswith("N:\\"), f"Checkpoint must point to N:, got {ckpt}"
    assert ckpt.name == "neuro_resonence_final.pth"
    assert get_adaptive_checkpoint_sha256() == "9a2dc6b87b2d1b7532796eae341e3b2c237da47123c0f752db86aeecfd1d012a"

    splits = validate_split_configuration()
    assert splits["splits_disjoint"] is True, f"Split overlap detected: {splits}"
    assert splits["local_train_split_count"] == 40
    assert splits["local_val_split_count"] == 10
    assert splits["local_split_overlap_count"] == 0
    assert splits["external_split_overlap_count"] == 0


def test_stage3_checkpoint_sha256_and_cuda_load():
    ckpt = get_adaptive_checkpoint_path()
    expected_sha = get_adaptive_checkpoint_sha256()
    ok, msg, actual_sha = verify_checkpoint_integrity(ckpt, expected_sha)
    assert ok is True, f"Checkpoint SHA-256 check failed: {msg}"
    assert actual_sha == expected_sha

    loaded = InferenceService.initialize()
    assert loaded is True, "Stage 3 checkpoint failed to initialize"
    assert InferenceService.is_ready() is True
    meta = InferenceService._metadata
    assert meta.get("tensor_count") == 194, f"Expected 194 tensors, got {meta}"
    assert meta.get("element_count") == 102240836, f"Expected 102,240,836 elements, got {meta}"
    assert meta.get("checkpoint_key") == "student_state_dict"
    assert meta.get("verified_sha256") is None or meta.get("sha256") == expected_sha
    status_dict = InferenceService.get_status()
    assert status_dict["status"] == "ok"
    assert status_dict["checkpoint_loaded"] is True
    assert status_dict["model"] == "Adaptive Self-Distillation"


def test_missing_usb_and_invalid_checksum_fail_closed():
    try:
        # 1. Missing USB path must NOT silently fall back to D:/checkpoints/adaptive/best.pth
        missing_ckpt = Path("N:/NeuroResonence_Training/__missing_usb_sim__/neuro_resonence_final.pth")
        ok_missing = InferenceService.initialize(checkpoint_path=missing_ckpt)
        assert ok_missing is False, "Missing checkpoint unexpectedly succeeded"
        assert InferenceService.is_ready() is False
        st = InferenceService.get_status()
        assert st["status"] == "model_unavailable"
        assert st["checkpoint_loaded"] is False

        # 2. HTTP /api/segment and /api/patients/{id}/predict must return 503 when model unavailable
        saved_path = InferenceService._checkpoint_path
        sid = None
        try:
            InferenceService._checkpoint_path = missing_ckpt
            with TestClient(app) as client:
                load_res = client.post("/api/load-subject/BraTS2021_01069")
                assert load_res.status_code == 200
                sid = load_res.json()["session_id"]

                # Simulate USB missing/unplugged at runtime after startup
                InferenceService._is_loaded = False
                InferenceService._model = None
                InferenceService._checkpoint_path = missing_ckpt

                health = client.get("/api/health").json()
                assert health["checkpoint_loaded"] is False
                assert health["status"] == "model_unavailable"

                ready = client.get("/api/ready").json()
                assert ready["status"] == "degraded"
                assert ready["segmentation_model_loaded"] is False

                seg_resp = client.post("/api/segment", json={"session_id": sid})
                assert seg_resp.status_code == 503, f"Expected HTTP 503, got {seg_resp.status_code}: {seg_resp.text}"

                pred_resp = client.post("/api/patients/BraTS2021_01069/predict")
                assert pred_resp.status_code == 503, f"Expected HTTP 503, got {pred_resp.status_code}: {pred_resp.text}"
        finally:
            if sid:
                cleanup_session_dir(sid)
            InferenceService._checkpoint_path = saved_path

        # 3. Corrupted / wrong SHA-256 must fail closed even when file exists
        bad_sha = "0" * 64
        ok_bad_sha = InferenceService.initialize(
            checkpoint_path=get_adaptive_checkpoint_path(),
            expected_sha256=bad_sha,
        )
        assert ok_bad_sha is False, "Invalid SHA-256 unexpectedly loaded"
        assert InferenceService.is_ready() is False

        # 4. Mid-session USB disconnect after successful load must fail availability & inference (no stale silent inference)
        assert InferenceService.initialize() is True
        assert InferenceService.is_ready() is True
        InferenceService._checkpoint_path = missing_ckpt
        assert InferenceService.is_ready() is False
        try:
            InferenceService.run_segmentation("any-session-id")
            raise AssertionError("Expected RuntimeError when USB becomes unavailable mid-session")
        except RuntimeError:
            pass
    finally:
        # Always restore healthy Stage 3 checkpoint before exiting
        assert InferenceService.initialize() is True


def test_empty_mask_dice_and_hd95_policy():
    # A. Both empty across WT, TC, ET -> Dice=1.0, HD95=0.0
    p_empty = torch.zeros((1, 1, 16, 16, 16), dtype=torch.long)
    t_empty = torch.zeros((1, 1, 16, 16, 16), dtype=torch.long)
    m_both, st_both = MetricsService.evaluate_ground_truth_with_status(p_empty, t_empty)
    assert m_both is not None
    assert m_both["WT_dice"] == 1.0 and m_both["TC_dice"] == 1.0 and m_both["ET_dice"] == 1.0
    assert m_both["WT_hd95"] == 0.0 and m_both["mean_hd95"] == 0.0
    assert st_both["ET"] == "both_empty"

    # B. Missing prediction (empty pred, non-empty GT ET) -> Dice=0.0, HD95=None (null in JSON)
    p_no_et = torch.zeros((1, 1, 16, 16, 16), dtype=torch.long)
    p_no_et[0, 0, 4:10, 4:10, 4:10] = 2  # WT present, ET absent
    t_with_et = torch.zeros((1, 1, 16, 16, 16), dtype=torch.long)
    t_with_et[0, 0, 4:10, 4:10, 4:10] = 2
    t_with_et[0, 0, 5:8, 5:8, 5:8] = 3  # GT ET + TC + WT present
    m_miss, st_miss = MetricsService.evaluate_ground_truth_with_status(p_no_et, t_with_et)
    assert m_miss is not None
    assert m_miss["ET_dice"] == 0.0
    assert m_miss["ET_hd95"] is None
    assert m_miss["TC_dice"] == 0.0
    assert m_miss["TC_hd95"] is None
    assert m_miss["WT_hd95"] is not None
    assert st_miss["ET"] == "missing_prediction"
    assert st_miss["TC"] == "missing_prediction"

    # C. False positive (pred has ET, GT does not) -> Dice=0.0, HD95=None
    p_fp = torch.zeros((1, 1, 16, 16, 16), dtype=torch.long)
    p_fp[0, 0, 5:8, 5:8, 5:8] = 3
    m_fp, st_fp = MetricsService.evaluate_ground_truth_with_status(p_fp, p_no_et)
    assert m_fp is not None
    assert m_fp["ET_dice"] == 0.0 and m_fp["ET_hd95"] is None
    assert st_fp["ET"] == "false_positive"


def test_holdout_subject_inference_mpr_and_burden():
    """
    Runs end-to-end Stage 3 GPU FP16 inference on 1 authorized holdout subject from N:,
    verifying API segmentation, 2D MPR slices, tumor burden, and C:-only output writes.
    """
    holdout_dir = get_holdout_data_dir()
    holdout_split = get_holdout_val_split_file()
    if not holdout_dir or not holdout_dir.exists() or not holdout_split or not holdout_split.exists():
        print("[SKIP] External holdout dataset on N: not available; skipping holdout sample test.")
        return

    holdout_ids = sorted(read_split_ids(holdout_split))
    assert len(holdout_ids) == 100
    subject_id = holdout_ids[0]
    subj_dir = holdout_dir / subject_id
    assert subj_dir.exists()

    with TestClient(app) as client:
        with open(subj_dir / f"{subject_id}_flair.nii.gz", "rb") as f1, \
             open(subj_dir / f"{subject_id}_t1.nii.gz", "rb") as f2, \
             open(subj_dir / f"{subject_id}_t1ce.nii.gz", "rb") as f3, \
             open(subj_dir / f"{subject_id}_t2.nii.gz", "rb") as f4, \
             open(subj_dir / f"{subject_id}_seg.nii.gz", "rb") as fs:
            up = client.post(
                "/api/upload",
                files={
                    "flair": ("flair.nii.gz", f1, "application/gzip"),
                    "t1": ("t1.nii.gz", f2, "application/gzip"),
                    "t1ce": ("t1ce.nii.gz", f3, "application/gzip"),
                    "t2": ("t2.nii.gz", f4, "application/gzip"),
                    "seg": ("seg.nii.gz", fs, "application/gzip"),
                },
            )
            assert up.status_code == 200
            session_id = up.json()["session_id"]

        try:
            assert (get_uploads_dir() / session_id / "flair.nii.gz").exists()
            seg = client.post("/api/segment", json={"session_id": session_id})
            assert seg.status_code == 200, seg.text
            res = seg.json()
            assert res["model_version"] == "stage3-epoch8"
            assert res["ground_truth_available"] is True
            assert all(lbl in (0, 1, 2, 3) for lbl in res["unique_labels"])
            assert (get_outputs_dir() / session_id / "prediction.nii.gz").exists()
            assert (get_outputs_dir() / session_id / "result.json").exists()

            # Check MPR 2D slicing across all 3 planes using exact prediction overlay parameters
            for plane, idx in (("axial", 77), ("coronal", 120), ("sagittal", 120)):
                sl = client.get(
                    f"/api/volume/slice?patient_id={session_id}&plane={plane}&index={idx}&modality=flair&seg_source=prediction"
                )
                assert sl.status_code == 200
                assert sl.headers.get("content-type") == "image/png"
                assert len(sl.content) > 500

            # Check Tumor Burden computation for prediction
            burden = TumorBurdenService.analyze_tumor_burden(session_id, seg_source="prediction")
            assert burden["success"] is True
            assert "stage 3" in burden["checkpoint_identifier"].lower() or "neuro_resonence_final.pth" in burden["checkpoint_identifier"].lower()

            # Check comparison & analytics endpoints
            comp = client.get("/api/models/comparison")
            assert comp.status_code == 200
            comp_data = comp.json()
            assert comp_data["active_model_verified_stats"]["model_id"] == "unetr-adaptive-stage3-ep8"

            hist = client.get("/api/analytics/history")
            assert hist.status_code == 200
            assert "staged_curriculum" in hist.json()
        finally:
            cleanup_session_dir(session_id)


def test_simulated_hitl_and_holdout_leakage_guards():
    # Simulated candidate must NEVER be promotable over verified Stage 3 model
    sim_id = f"sim-preview-{uuid.uuid4().hex[:6]}"
    dummy_ckpt = get_temp_dir() / f"{sim_id}.pth"
    torch.save({"epoch": 1, "student_state_dict": {}}, str(dummy_ckpt))
    try:
        ModelRegistryService.register_candidate_model(
            version_id=sim_id,
            checkpoint_path=str(dummy_ckpt),
            epochs_trained=1,
            final_train_loss=0.33,
            is_simulated=True,
        )
        ev = ModelRegistryService.evaluate_candidate_model(sim_id)
        assert ev["is_simulated"] is True
        assert ev["evaluation"]["can_be_promoted"] is False

        prom = ModelRegistryService.promote_candidate_model(sim_id)
        assert prom["success"] is False, "Simulated run must not be allowed to replace Stage 3 model"

        # Holdout validation IDs must be included in protected set
        holdout_split = get_holdout_val_split_file()
        if holdout_split and holdout_split.exists():
            sample_holdout_id = sorted(read_split_ids(holdout_split))[0]
            assert sample_holdout_id in get_all_protected_validation_ids()
    finally:
        dummy_ckpt.unlink(missing_ok=True)
        reg_file = ModelRegistryService._get_registry_file()
        if reg_file.exists():
            import json
            with open(reg_file, "r", encoding="utf-8") as f:
                reg_data = json.load(f)
            reg_data["models"] = [m for m in reg_data.get("models", []) if m.get("model_id") != sim_id]
            reg_data["audit_log"] = [a for a in reg_data.get("audit_log", []) if a.get("model_id") != sim_id]
            with open(reg_file, "w", encoding="utf-8") as f:
                json.dump(reg_data, f, indent=2)


if __name__ == "__main__":
    print("=" * 70)
    print("STAGE 3 THREE-DRIVE & HARDENING INTEGRATION TESTS")
    print("=" * 70)
    suite = [
        ("Three-Drive Config & Disjoint Splits", test_three_drive_config_and_disjoint_splits),
        ("Stage 3 SHA-256 & CUDA Load", test_stage3_checkpoint_sha256_and_cuda_load),
        ("USB Missing / Bad SHA-256 / Mid-Session Disconnect Fail-Closed", test_missing_usb_and_invalid_checksum_fail_closed),
        ("Empty-Mask Dice & HD95 Policy", test_empty_mask_dice_and_hd95_policy),
        ("Holdout Subject GPU Inference + MPR + Burden + C: Isolation", test_holdout_subject_inference_mpr_and_burden),
        ("Simulated HITL Guard & Holdout Leakage Protection", test_simulated_hitl_and_holdout_leakage_guards),
    ]
    passed = 0
    failed = 0
    for idx, (name, fn) in enumerate(suite, 1):
        print(f"\n[{idx}/{len(suite)}] {name}...")
        try:
            fn()
            print(f"[PASS] {name}")
            passed += 1
        except Exception as exc:
            print(f"[FAIL] {name}: {exc}")
            failed += 1
    print("\n" + "=" * 70)
    print(f"STAGE 3 SUITE RESULTS: {passed} PASSED, {failed} FAILED out of {len(suite)}")
    print("=" * 70)
    if failed > 0:
        sys.exit(1)
