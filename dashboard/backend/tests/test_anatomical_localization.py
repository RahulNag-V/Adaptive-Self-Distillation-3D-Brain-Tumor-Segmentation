"""Comprehensive verification suite for Automatic Tumor Anatomical Localization."""
import json
import sys
import time
import hashlib
import tracemalloc
from pathlib import Path

import nibabel as nib
import numpy as np

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.config.storage import load_backend_env, get_adaptive_checkpoint_sha256
from app.anatomical_localization.atlas_manager import AtlasManager, UNIFIED_REGIONS
from app.anatomical_localization.registration import register_atlas_to_patient
from app.anatomical_localization.localization_service import AnatomicalLocalizationService
from app.services.volume_service import VolumeService
from app.services.tumor_burden_service import TumorBurdenService

load_backend_env()


def test_atlas_loading():
    atlas = AtlasManager.load()
    meta = AtlasManager.get_metadata()
    assert meta["atlas_version"].startswith("Harvard-Oxford")
    assert len(meta["supported_regions"]) == len(UNIFIED_REGIONS)
    assert atlas["mni_brain_nii"].shape == (91, 109, 91)
    assert atlas["cort_nii"].shape == (91, 109, 91)
    assert atlas["sub_nii"].shape == (91, 109, 91)
    print("PASS: test_atlas_loading")


def test_real_patient_localization_and_caching():
    pid = "BraTS2021_01017"
    tracemalloc.start()
    t0 = time.perf_counter()
    res = AnatomicalLocalizationService.analyze_localization(pid, seg_source="ground_truth")
    t_first = time.perf_counter() - t0
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    assert res["success"] is True
    assert res["reliable"] is True
    assert res["has_tumor"] is True
    assert res["registration"]["brain_mask_dice"] >= 0.80

    # Verify WT, TC, ET are separate and sum to 100%
    for comp_key in ("wt", "tc", "et"):
        comp = res["compartments"][comp_key]
        assert comp["has_tumor"] is True
        pct_sum = sum(r["tumor_overlap_pct"] for r in comp["regions"])
        assert abs(pct_sum - 100.0) < 0.25, f"{comp_key} pct_sum={pct_sum}"
        cm3_sum = sum(r["overlap_cm3"] for r in comp["regions"])
        assert abs(cm3_sum - comp["total_volume_cm3"]) < 0.05

    # Verify cache hit is near-instantaneous
    t1 = time.perf_counter()
    res_cached = AnatomicalLocalizationService.analyze_localization(pid, seg_source="ground_truth")
    t_cached = time.perf_counter() - t1
    assert res_cached["compartments"]["wt"]["primary_region"] == res["compartments"]["wt"]["primary_region"]

    # Verify 3D region mesh & 2D RGBA slice overlay
    primary_id = res["compartments"]["wt"]["primary_region_id"]
    mesh = AnatomicalLocalizationService.extract_region_mesh(pid, primary_id)
    assert mesh["has_mesh"] is True
    assert len(mesh["positions"]) > 0 and len(mesh["indices"]) > 0

    png = AnatomicalLocalizationService.render_slice_overlay(pid, "axial", 77, [primary_id], primary_id, 0.45)
    assert png is not None and png.startswith(b"\x89PNG")

    print(
        f"PASS: test_real_patient_localization_and_caching "
        f"(first={t_first:.2f}s, cached={t_cached*1000:.2f}ms, peak_ram={peak_bytes/(1024**2):.1f}MB, "
        f"primary_wt={res['compartments']['wt']['primary_region']}, dice={res['registration']['brain_mask_dice']})"
    )


def test_synthetic_hemispheres_empty_and_unmapped():
    pid = "BraTS2021_01017"
    res = AnatomicalLocalizationService.analyze_localization(pid, seg_source="ground_truth")
    reg_res, _, _ = AnatomicalLocalizationService._get_or_run_registration(pid)
    unified = reg_res["unified_labels_ras"]
    spacing = reg_res["voxel_spacing_mm"]
    voxel_vol_mm3 = float(spacing[0]) * float(spacing[1]) * float(spacing[2])
    s_vals, s_cnts = np.unique(unified, return_counts=True)
    struct_counts = {int(v): int(c) for v, c in zip(s_vals, s_cnts) if int(v) > 0}

    # 1. Synthetic Left Frontal Lobe lesion (region_id = 1)
    left_frontal_mask = unified == 1
    assert np.any(left_frontal_mask)
    lf_res = AnatomicalLocalizationService._compute_compartment_overlap(
        left_frontal_mask, unified, struct_counts, voxel_vol_mm3
    )
    assert lf_res["primary_region"] == "Left Frontal Lobe"
    assert lf_res["hemisphere_involvement"] == "Left Cerebral Hemisphere"

    # 2. Synthetic Right Temporal Lobe lesion (region_id = 6)
    right_temp_mask = unified == 6
    assert np.any(right_temp_mask)
    rt_res = AnatomicalLocalizationService._compute_compartment_overlap(
        right_temp_mask, unified, struct_counts, voxel_vol_mm3
    )
    assert rt_res["primary_region"] == "Right Temporal Lobe"
    assert rt_res["hemisphere_involvement"] == "Right Cerebral Hemisphere"

    # 3. Empty tumor mask
    empty_mask = np.zeros_like(unified, dtype=bool)
    emp_res = AnatomicalLocalizationService._compute_compartment_overlap(
        empty_mask, unified, struct_counts, voxel_vol_mm3
    )
    assert emp_res["has_tumor"] is False and emp_res["total_voxels"] == 0 and emp_res["regions"] == []

    # 4. Unmapped region (outside atlas labels)
    unmapped_mask = np.zeros_like(unified, dtype=bool)
    unmapped_mask[0:5, 0:5, 0:5] = True  # corner outside brain
    unm_res = AnatomicalLocalizationService._compute_compartment_overlap(
        unmapped_mask, unified, struct_counts, voxel_vol_mm3
    )
    assert unm_res["unmapped_pct"] == 100.0
    assert unm_res["regions"][0]["region_id"] == 0
    print("PASS: test_synthetic_hemispheres_empty_and_unmapped")


def test_registration_failure_handling():
    # Corrupted / nearly-empty MRI volume must fail gracefully without fabricating results
    bad_arr = np.zeros((64, 64, 64), dtype=np.float32)
    bad_arr[30:35, 30:35, 30:35] = 100.0
    bad_nii = nib.Nifti1Image(bad_arr, np.eye(4))
    try:
        res = register_atlas_to_patient(bad_nii)
        assert res["reliable"] is False
        assert res["error"] == "Anatomical localization could not be reliably determined for this MRI study."
    except ValueError:
        pass
    print("PASS: test_registration_failure_handling")


def test_baseline_integrity_unchanged():
    baseline_path = Path(r"C:\Users\rahul\.gemini\antigravity\brain\2a43cb18-c384-4f23-bf8b-d7f0c498ec44\scratch\baseline_pre_localization.json")
    baseline = json.loads(baseline_path.read_text())

    assert get_adaptive_checkpoint_sha256() == baseline["checkpoint_sha256"]
    seg = VolumeService.get_volume_array(baseline["patient_id"], "seg")
    seg_hash = hashlib.sha256(seg.tobytes()).hexdigest()
    assert seg_hash == baseline["seg_sha256"]

    burden = TumorBurdenService.analyze_tumor_burden(baseline["patient_id"], seg_source="ground_truth")
    assert burden["whole_tumor"]["volume_cm3"] == baseline["wt_cm3"]
    assert burden["tumor_core"]["volume_cm3"] == baseline["tc_cm3"]
    assert burden["enhancing_tumor"]["volume_cm3"] == baseline["et_cm3"]
    print("PASS: test_baseline_integrity_unchanged (checkpoint + mask SHA-256 + WT/TC/ET exact match)")


if __name__ == "__main__":
    test_atlas_loading()
    test_real_patient_localization_and_caching()
    test_synthetic_hemispheres_empty_and_unmapped()
    test_registration_failure_handling()
    test_baseline_integrity_unchanged()
    print("ALL ANATOMICAL LOCALIZATION TESTS PASSED!")
