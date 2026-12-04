"""
Tumor Anatomical Localization Service.

Computes physical overlap between AI/ground-truth tumor compartments (WT, TC, ET)
and registered Harvard-Oxford anatomical regions in patient-specific MRI space,
with caching, concurrency guards, 3D surface extraction, and 2D RGBA overlays.
"""
from __future__ import annotations

import io
import logging
from collections import OrderedDict
from pathlib import Path
from threading import Lock
from typing import Any, Dict, List, Optional, Tuple

import nibabel as nib
import numpy as np
import skimage.measure
from PIL import Image
from scipy.ndimage import gaussian_filter, label

from app.anatomical_localization.atlas_manager import (
    ATLAS_VERSION,
    UNIFIED_REGIONS,
    UNMAPPED_REGION,
    AtlasManager,
)
from app.anatomical_localization.registration import register_atlas_to_patient
from app.config.storage import (
    get_annotations_dir,
    get_legacy_adaptive_dir,
    get_legacy_sessions_dir,
    get_outputs_dir,
    get_project_root,
    get_uploads_dir,
)
from app.services.volume_service import VolumeService

logger = logging.getLogger("neuroseg3d.localization.service")


def _hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
    h = hex_color.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


class AnatomicalLocalizationService:
    # Bounded LRU cache for registered atlas volumes:
    # { (patient_id, mri_mtime, atlas_version): registration_result_dict }
    _reg_cache: "OrderedDict[Tuple[str, Optional[float], str], Dict[str, Any]]" = OrderedDict()
    _reg_cache_max = 8
    _global_lock = Lock()
    _patient_locks: Dict[str, Lock] = {}

    # Bounded LRU cache for computed localization JSON:
    # { (patient_id, seg_source, conf_key, mri_mtime, mask_mtime, atlas_version): payload }
    _result_cache: "OrderedDict[Tuple[Any, ...], Dict[str, Any]]" = OrderedDict()
    _result_cache_max = 24

    @classmethod
    def _get_patient_lock(cls, patient_id: str) -> Lock:
        with cls._global_lock:
            if patient_id not in cls._patient_locks:
                cls._patient_locks[patient_id] = Lock()
            return cls._patient_locks[patient_id]

    @classmethod
    def clear_cache(cls, patient_id: Optional[str] = None) -> None:
        with cls._global_lock:
            if patient_id is None:
                cls._reg_cache.clear()
                cls._result_cache.clear()
                return
            pid = str(patient_id).strip()
            for k in [k for k in cls._reg_cache if k[0] == pid]:
                del cls._reg_cache[k]
            for k in [k for k in cls._result_cache if k[0] == pid]:
                del cls._result_cache[k]

    @classmethod
    def _find_structural_mri_path(cls, patient_id: str) -> Optional[Path]:
        subj_dir = VolumeService._find_subject_dir(patient_id)
        if not subj_dir:
            return None
        uploads_dir = get_uploads_dir()
        legacy_sessions_dir = get_legacy_sessions_dir()

        # Prefer T1 for MNI152 T1 template registration; fallback to T1ce, FLAIR, T2
        for mod in ("t1", "t1ce", "flair", "t2"):
            cands = [
                subj_dir / f"{patient_id}_{mod}.nii.gz",
                subj_dir / f"{mod}.nii.gz",
                uploads_dir / patient_id / f"{patient_id}_{mod}.nii.gz",
                uploads_dir / patient_id / f"{mod}.nii.gz",
                legacy_sessions_dir / patient_id / f"{mod}.nii.gz",
            ]
            hit = next((p for p in cands if p.exists()), None)
            if hit:
                return hit
        return None

    @classmethod
    def _find_mask_mtime(cls, patient_id: str, seg_source: str) -> Optional[float]:
        subj_dir = VolumeService._find_subject_dir(patient_id)
        if not subj_dir:
            return None
        s = seg_source.lower()
        outputs_dir = get_outputs_dir()
        uploads_dir = get_uploads_dir()
        legacy_sessions_dir = get_legacy_sessions_dir()
        root_sessions_dir = get_project_root() / "neuroseg3d_sessions"
        annotations_dir = get_annotations_dir()
        legacy_annotations_dir = get_legacy_adaptive_dir() / "annotations"

        cands: List[Path] = []
        if s in ("ground_truth", "gt"):
            cands = [subj_dir / f"{patient_id}_seg.nii.gz", subj_dir / "seg.nii.gz"]
        elif s in ("prediction", "pred"):
            cands = [
                outputs_dir / patient_id / "probabilities.nii.gz",
                outputs_dir / patient_id / "prediction.nii.gz",
                uploads_dir / patient_id / "prediction.nii.gz",
                legacy_sessions_dir / patient_id / "prediction.nii.gz",
                root_sessions_dir / patient_id / "prediction.nii.gz",
                subj_dir / "prediction.nii.gz",
                subj_dir / f"{patient_id}_pred.nii.gz",
            ]
        elif s in ("corrected", "annotation"):
            cands = [
                annotations_dir / patient_id / "corrected_seg.nii.gz",
                legacy_annotations_dir / patient_id / "corrected_seg.nii.gz",
            ]
        hit = next((p for p in cands if p.exists()), None)
        return hit.stat().st_mtime if hit else None

    @classmethod
    def _get_or_run_registration(cls, patient_id: str) -> Tuple[Optional[Dict[str, Any]], Optional[float], Optional[str]]:
        mri_path = cls._find_structural_mri_path(patient_id)
        if not mri_path:
            return None, None, "No structural MRI study found for this case."

        mri_mtime = mri_path.stat().st_mtime
        reg_key = (patient_id, mri_mtime, ATLAS_VERSION)

        with cls._global_lock:
            if reg_key in cls._reg_cache:
                cls._reg_cache.move_to_end(reg_key)
                return cls._reg_cache[reg_key], mri_mtime, None

        p_lock = cls._get_patient_lock(patient_id)
        with p_lock:
            # Double-check after acquiring lock (prevents duplicate concurrent registration)
            with cls._global_lock:
                if reg_key in cls._reg_cache:
                    cls._reg_cache.move_to_end(reg_key)
                    return cls._reg_cache[reg_key], mri_mtime, None

            try:
                pat_nii = nib.load(str(mri_path))
                reg_res = register_atlas_to_patient(pat_nii)
            except FileNotFoundError as exc:
                logger.error("Atlas missing during localization for %s: %s", patient_id, exc)
                return None, mri_mtime, "Anatomical atlas resources are unavailable on this workstation."
            except Exception as exc:
                logger.error("Registration error for %s: %s", patient_id, exc)
                return None, mri_mtime, "Anatomical localization could not be reliably determined for this MRI study."

            with cls._global_lock:
                if len(cls._reg_cache) >= cls._reg_cache_max:
                    cls._reg_cache.popitem(last=False)
                cls._reg_cache[reg_key] = reg_res

            return reg_res, mri_mtime, None

    @classmethod
    def _compute_compartment_overlap(
        cls,
        tumor_mask: np.ndarray,
        unified_labels: np.ndarray,
        structure_voxel_counts: Dict[int, int],
        voxel_vol_mm3: float,
    ) -> Dict[str, Any]:
        total_voxels = int(np.count_nonzero(tumor_mask))
        total_mm3 = total_voxels * voxel_vol_mm3
        total_cm3 = total_mm3 / 1000.0

        if total_voxels == 0:
            return {
                "has_tumor": False,
                "total_voxels": 0,
                "total_volume_mm3": 0.0,
                "total_volume_cm3": 0.0,
                "primary_region": None,
                "secondary_region": None,
                "hemisphere_involvement": "None",
                "left_volume_cm3": 0.0,
                "right_volume_cm3": 0.0,
                "midline_volume_cm3": 0.0,
                "unmapped_volume_cm3": 0.0,
                "unmapped_pct": 0.0,
                "regions": [],
            }

        vals, counts = np.unique(unified_labels[tumor_mask], return_counts=True)
        regions_list: List[Dict[str, Any]] = []
        left_vox = 0
        right_vox = 0
        midline_vox = 0
        unmapped_vox = 0

        for val_raw, cnt_raw in zip(vals, counts):
            rid = int(val_raw)
            cnt = int(cnt_raw)
            if cnt <= 0:
                continue

            rdef = UNIFIED_REGIONS.get(rid, UNMAPPED_REGION)
            if rid == 0:
                unmapped_vox += cnt
            elif rdef.hemisphere == "Left":
                left_vox += cnt
            elif rdef.hemisphere == "Right":
                right_vox += cnt
            else:
                midline_vox += cnt

            ov_mm3 = cnt * voxel_vol_mm3
            ov_cm3 = ov_mm3 / 1000.0
            tumor_pct = (100.0 * cnt) / total_voxels
            struct_total = structure_voxel_counts.get(rid, 0)
            struct_pct = round((100.0 * cnt) / struct_total, 2) if (rid != 0 and struct_total > 0) else None

            regions_list.append(
                {
                    "region_id": rid,
                    "region_name": rdef.name,
                    "hemisphere": rdef.hemisphere,
                    "category": rdef.category,
                    "color": rdef.color,
                    "overlap_voxels": cnt,
                    "overlap_mm3": round(ov_mm3, 2),
                    "overlap_cm3": round(ov_cm3, 3),
                    "tumor_overlap_pct": round(tumor_pct, 2),
                    "structure_overlap_pct": struct_pct,
                }
            )

        regions_list.sort(key=lambda x: x["overlap_voxels"], reverse=True)

        # Determine hemisphere involvement from actual measured overlap
        mapped_regions = [r for r in regions_list if r["region_id"] != 0]
        if left_vox > 0 and right_vox > 0:
            # Report bilateral if minor hemisphere is >= 5% of mapped tumor or >= 0.5 cm³
            minor = min(left_vox, right_vox)
            major = max(left_vox, right_vox)
            if (minor / max(major, 1)) >= 0.05 or (minor * voxel_vol_mm3 / 1000.0) >= 0.5:
                hemi = "Bilateral (Left & Right)"
            else:
                hemi = "Left Cerebral Hemisphere" if left_vox >= right_vox else "Right Cerebral Hemisphere"
        elif left_vox > 0:
            hemi = "Left Cerebral Hemisphere"
        elif right_vox > 0:
            hemi = "Right Cerebral Hemisphere"
        elif midline_vox > 0:
            hemi = "Midline / Brainstem"
        else:
            hemi = "Indeterminate (Unmapped)"

        primary = mapped_regions[0] if mapped_regions else (regions_list[0] if regions_list else None)
        secondary = mapped_regions[1] if len(mapped_regions) > 1 else None

        return {
            "has_tumor": True,
            "total_voxels": total_voxels,
            "total_volume_mm3": round(total_mm3, 2),
            "total_volume_cm3": round(total_cm3, 3),
            "primary_region": primary["region_name"] if primary else None,
            "primary_region_id": primary["region_id"] if primary else None,
            "secondary_region": secondary["region_name"] if secondary else None,
            "hemisphere_involvement": hemi,
            "left_volume_cm3": round(left_vox * voxel_vol_mm3 / 1000.0, 3),
            "right_volume_cm3": round(right_vox * voxel_vol_mm3 / 1000.0, 3),
            "midline_volume_cm3": round(midline_vox * voxel_vol_mm3 / 1000.0, 3),
            "unmapped_volume_cm3": round(unmapped_vox * voxel_vol_mm3 / 1000.0, 3),
            "unmapped_pct": round((100.0 * unmapped_vox) / total_voxels, 2),
            "regions": regions_list,
        }

    @classmethod
    def analyze_localization(
        cls,
        patient_id: str,
        seg_source: str = "prediction",
        confidence_threshold: Optional[float] = None,
    ) -> Dict[str, Any]:
        clean_id = (patient_id or "").strip()
        if not clean_id:
            return {
                "success": False,
                "reliable": False,
                "patient_id": "",
                "error": "No MRI case selected.",
            }

        conf_key = round(float(confidence_threshold), 3) if confidence_threshold is not None else None
        mask_mtime = cls._find_mask_mtime(clean_id, seg_source)

        # Load segmentation volume (read-only)
        s = seg_source.lower()
        seg_kind = "seg" if s in ("ground_truth", "gt") else ("corrected" if s in ("corrected", "annotation") else "pred")
        seg_vol = VolumeService.get_volume_array(
            clean_id,
            seg_kind,
            confidence_threshold=confidence_threshold if seg_kind == "pred" else None,
        )
        if seg_vol is None:
            return {
                "success": False,
                "reliable": False,
                "patient_id": clean_id,
                "seg_source": seg_source,
                "error": "No segmentation result available for this MRI case.",
            }

        reg_res, mri_mtime, reg_err = cls._get_or_run_registration(clean_id)
        if reg_err or not reg_res:
            return {
                "success": False,
                "reliable": False,
                "patient_id": clean_id,
                "seg_source": seg_source,
                "error": reg_err or "Anatomical localization could not be reliably determined for this MRI study.",
            }

        if not reg_res.get("reliable"):
            return {
                "success": False,
                "reliable": False,
                "patient_id": clean_id,
                "seg_source": seg_source,
                "atlas": AtlasManager.get_metadata(),
                "registration": {
                    "quality_status": reg_res.get("quality_status"),
                    "brain_mask_dice": reg_res.get("brain_mask_dice"),
                    "mutual_information_metric": reg_res.get("mutual_information_metric"),
                    "registration_time_sec": reg_res.get("registration_time_sec"),
                },
                "error": reg_res.get("error") or "Anatomical localization could not be reliably determined for this MRI study.",
            }

        cache_key = (clean_id, s, conf_key, mri_mtime, mask_mtime, ATLAS_VERSION)
        with cls._global_lock:
            if cache_key in cls._result_cache:
                cls._result_cache.move_to_end(cache_key)
                return cls._result_cache[cache_key]

        unified_labels = reg_res["unified_labels_ras"]
        if unified_labels.shape != seg_vol.shape:
            return {
                "success": False,
                "reliable": False,
                "patient_id": clean_id,
                "seg_source": seg_source,
                "error": (
                    f"Shape mismatch between registered atlas {unified_labels.shape} "
                    f"and segmentation mask {seg_vol.shape}."
                ),
            }

        spacing = reg_res["voxel_spacing_mm"]
        voxel_vol_mm3 = float(spacing[0]) * float(spacing[1]) * float(spacing[2])

        # Precompute total voxel count per anatomical structure for optional structure-overlap %
        s_vals, s_cnts = np.unique(unified_labels, return_counts=True)
        struct_counts = {int(v): int(c) for v, c in zip(s_vals, s_cnts) if int(v) > 0}

        # Existing WT, TC, ET definitions (never summed together)
        wt_mask = (seg_vol == 1) | (seg_vol == 2) | (seg_vol == 3) | (seg_vol == 4)
        tc_mask = (seg_vol == 1) | (seg_vol == 3) | (seg_vol == 4)
        et_mask = (seg_vol == 3) | (seg_vol == 4)

        if int(np.count_nonzero(wt_mask)) == 0:
            payload = {
                "success": True,
                "reliable": True,
                "has_tumor": False,
                "patient_id": clean_id,
                "seg_source": seg_source,
                "confidence_threshold": confidence_threshold,
                "atlas": AtlasManager.get_metadata(),
                "registration": {
                    "quality_status": reg_res["quality_status"],
                    "brain_mask_dice": reg_res["brain_mask_dice"],
                    "mutual_information_metric": reg_res["mutual_information_metric"],
                    "registration_time_sec": reg_res["registration_time_sec"],
                    "voxel_spacing_mm": spacing,
                },
                "compartments": {
                    "wt": cls._compute_compartment_overlap(wt_mask, unified_labels, struct_counts, voxel_vol_mm3),
                    "tc": cls._compute_compartment_overlap(tc_mask, unified_labels, struct_counts, voxel_vol_mm3),
                    "et": cls._compute_compartment_overlap(et_mask, unified_labels, struct_counts, voxel_vol_mm3),
                },
                "message": "Segmentation mask is empty; no tumor overlap to localize.",
                "disclaimer": (
                    "Anatomical localization is estimated using atlas-based image registration and AI-generated "
                    "segmentation. Results are intended for research and educational purposes and require qualified "
                    "professional review."
                ),
            }
        else:
            payload = {
                "success": True,
                "reliable": True,
                "has_tumor": True,
                "patient_id": clean_id,
                "seg_source": seg_source,
                "confidence_threshold": confidence_threshold,
                "atlas": AtlasManager.get_metadata(),
                "registration": {
                    "quality_status": reg_res["quality_status"],
                    "brain_mask_dice": reg_res["brain_mask_dice"],
                    "mutual_information_metric": reg_res["mutual_information_metric"],
                    "registration_time_sec": reg_res["registration_time_sec"],
                    "voxel_spacing_mm": spacing,
                },
                "compartments": {
                    "wt": cls._compute_compartment_overlap(wt_mask, unified_labels, struct_counts, voxel_vol_mm3),
                    "tc": cls._compute_compartment_overlap(tc_mask, unified_labels, struct_counts, voxel_vol_mm3),
                    "et": cls._compute_compartment_overlap(et_mask, unified_labels, struct_counts, voxel_vol_mm3),
                },
                "disclaimer": (
                    "Anatomical localization is estimated using atlas-based image registration and AI-generated "
                    "segmentation. Results are intended for research and educational purposes and require qualified "
                    "professional review."
                ),
            }

        with cls._global_lock:
            if len(cls._result_cache) >= cls._result_cache_max:
                cls._result_cache.popitem(last=False)
            cls._result_cache[cache_key] = payload

        return payload

    @classmethod
    def extract_region_mesh(cls, patient_id: str, region_id: int) -> Dict[str, Any]:
        """
        Extracts a 3D surface mesh for a registered anatomical region in the exact
        same normalized Three.js world coordinate space as VolumeService.extract_tumor_mesh.
        """
        clean_id = (patient_id or "").strip()
        if region_id not in UNIFIED_REGIONS:
            return {"has_mesh": False, "error": "Unsupported anatomical region ID."}

        reg_res, _, reg_err = cls._get_or_run_registration(clean_id)
        if reg_err or not reg_res or not reg_res.get("reliable"):
            return {"has_mesh": False, "error": reg_err or "Registration unavailable."}

        unified = reg_res["unified_labels_ras"]
        mask = unified == int(region_id)
        voxels = int(np.count_nonzero(mask))
        if voxels < 20:
            return {"has_mesh": False, "error": "Insufficient anatomical region volume for 3D mesh."}

        # Clean tiny detached fragments
        lbl, n_feats = label(mask)
        if n_feats > 1:
            clean_mask = np.zeros_like(mask, dtype=bool)
            for idx in range(1, n_feats + 1):
                if np.count_nonzero(lbl == idx) >= 25:
                    clean_mask |= lbl == idx
            if clean_mask.any():
                mask = clean_mask

        step = 2
        sub_mask = mask[::step, ::step, ::step].astype(np.float32)
        if np.count_nonzero(sub_mask > 0) < 4:
            return {"has_mesh": False, "error": "Region too small for surface extraction."}

        smooth_field = gaussian_filter(sub_mask, sigma=0.65)
        verts, faces, normals, _ = skimage.measure.marching_cubes(
            smooth_field, level=0.45, spacing=(step, step, step)
        )

        sx, sy, sz = unified.shape
        center = np.array([sx / 2.0, sy / 2.0, sz / 2.0], dtype=np.float32)
        scale = 80.0

        three_x = (verts[:, 0] - center[0]) / scale
        three_y = (verts[:, 2] - center[2]) / scale
        three_z = (verts[:, 1] - center[1]) / scale
        three_verts = np.column_stack([three_x, three_y, three_z]).astype(np.float32)

        norm_x = normals[:, 0]
        norm_y = normals[:, 2]
        norm_z = normals[:, 1]
        three_normals = np.column_stack([norm_x, norm_y, norm_z]).astype(np.float32)

        rdef = UNIFIED_REGIONS[region_id]
        return {
            "has_mesh": True,
            "patient_id": clean_id,
            "region_id": region_id,
            "region_name": rdef.name,
            "hemisphere": rdef.hemisphere,
            "color": rdef.color,
            "positions": np.round(three_verts.flatten(), 4).tolist(),
            "normals": np.round(three_normals.flatten(), 4).tolist(),
            "indices": faces.flatten().tolist(),
        }

    @classmethod
    def render_slice_overlay(
        cls,
        patient_id: str,
        plane: str,
        index: int,
        region_ids: Optional[List[int]] = None,
        highlighted_region_id: Optional[int] = None,
        opacity: float = 0.45,
    ) -> Optional[bytes]:
        """Renders a transparent RGBA PNG overlay of registered anatomical regions for 2D MPR."""
        clean_id = (patient_id or "").strip()
        reg_res, _, reg_err = cls._get_or_run_registration(clean_id)
        if reg_err or not reg_res or not reg_res.get("reliable"):
            return None

        unified = reg_res["unified_labels_ras"]
        sx, sy, sz = unified.shape
        p = plane.lower()
        if p == "axial":
            idx = max(0, min(sz - 1, index))
            sl = np.flipud(np.rot90(unified[:, :, idx]))
        elif p == "coronal":
            idx = max(0, min(sy - 1, index))
            sl = np.rot90(unified[:, idx, :])
        elif p == "sagittal":
            idx = max(0, min(sx - 1, index))
            sl = np.rot90(unified[idx, :, :])
        else:
            return None

        h, w = sl.shape
        rgba = np.zeros((h, w, 4), dtype=np.uint8)
        base_alpha = int(max(0.05, min(1.0, opacity)) * 255)
        allowed = set(region_ids) if region_ids else set(UNIFIED_REGIONS.keys())

        for rid in np.unique(sl):
            rid_int = int(rid)
            if rid_int <= 0 or rid_int not in allowed:
                continue
            rdef = UNIFIED_REGIONS.get(rid_int)
            if not rdef:
                continue
            r, g, b = _hex_to_rgb(rdef.color)
            mask_2d = sl == rid_int
            alpha = base_alpha
            if highlighted_region_id is not None:
                alpha = min(230, int(base_alpha * 1.45)) if rid_int == highlighted_region_id else max(28, int(base_alpha * 0.35))
            rgba[mask_2d, 0] = r
            rgba[mask_2d, 1] = g
            rgba[mask_2d, 2] = b
            rgba[mask_2d, 3] = alpha

        img = Image.fromarray(rgba, mode="RGBA")
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()
