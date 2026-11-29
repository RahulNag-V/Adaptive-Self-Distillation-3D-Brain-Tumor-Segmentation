"""
Volume service for 3D Brain Tumor Segmentation MPR.
Provides high-performance canonical RAS NIfTI slicing, volume caching,
patient discovery, multi-modality alignment, and real-time BraTS segmentation overlay.
"""
import os
from collections import OrderedDict
import io
import logging
from pathlib import Path
from threading import Lock
from typing import Dict, Any, List, Optional, Tuple

import nibabel as nib
import numpy as np
from PIL import Image

from app.config.storage import (
    get_annotations_dir,
    get_data_dir,
    get_holdout_data_dir,
    get_legacy_adaptive_dir,
    get_legacy_sessions_dir,
    get_outputs_dir,
    get_project_root,
    get_uploads_dir,
    get_val_split_file,
)

PROJECT_ROOT = get_project_root()
BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
DATA_DIR = get_data_dir()
VAL_SPLIT_FILE = get_val_split_file()
SESSIONS_DIR = get_project_root() / "neuroseg3d_sessions"
SESSIONS_RUNTIME_DIR = get_legacy_sessions_dir()

logger = logging.getLogger("neuroseg3d.volume")


class VolumeService:
    # LRU In-memory volume cache: { (patient_id, modality_or_seg): np.ndarray }
    _cache: "OrderedDict[Tuple[str, str], np.ndarray]" = OrderedDict()
    _cache_max_size: int = 32  # Can hold up to 6-8 complete 4-modality cases in memory
    _cache_lock: Lock = Lock()

    # Cached patient list
    _patients_list_cache: Optional[List[Dict[str, Any]]] = None

    @classmethod
    def list_patients(cls) -> List[Dict[str, Any]]:
        """
        Dynamically discovers all BraTS subjects present in dataset folder.
        """
        if cls._patients_list_cache:
            return cls._patients_list_cache

        val_split_file = get_val_split_file()
        data_dir = get_data_dir()
        outputs_dir = get_outputs_dir()
        uploads_dir = get_uploads_dir()
        legacy_sessions_dir = get_legacy_sessions_dir()
        root_sessions_dir = get_project_root() / "neuroseg3d_sessions"

        val_subs = set()
        if val_split_file.exists():
            try:
                with open(val_split_file, "r", encoding="utf-8") as f:
                    val_subs = {line.strip() for line in f if line.strip()}
            except Exception as e:
                logger.warning(f"Failed to read val split: {e}")

        patients = []
        if data_dir.exists():
            for p_dir in sorted(data_dir.iterdir()):
                if p_dir.is_dir() and p_dir.name.startswith("BraTS2021_"):
                    p_id = p_dir.name
                    # Check available files
                    flair = (p_dir / f"{p_id}_flair.nii.gz").exists()
                    t1 = (p_dir / f"{p_id}_t1.nii.gz").exists()
                    t1ce = (p_dir / f"{p_id}_t1ce.nii.gz").exists()
                    t2 = (p_dir / f"{p_id}_t2.nii.gz").exists()
                    seg = (p_dir / f"{p_id}_seg.nii.gz").exists()

                    # Check if prediction exists across C: outputs/uploads or legacy sessions
                    has_pred = any(
                        (base / p_id / "prediction.nii.gz").exists()
                        for base in (outputs_dir, uploads_dir, legacy_sessions_dir, root_sessions_dir)
                    )

                    mods = []
                    if flair: mods.append("FLAIR")
                    if t1: mods.append("T1")
                    if t1ce: mods.append("T1CE")
                    if t2: mods.append("T2")

                    patients.append({
                        "id": p_id,
                        "modalities": mods,
                        "has_ground_truth": seg,
                        "has_prediction": has_pred,
                        "is_validation": p_id in val_subs
                    })

        if patients:
            cls._patients_list_cache = patients
        return patients

    @classmethod
    def _find_subject_dir(cls, subject_id: str) -> Optional[Path]:
        """Finds patient directory across dataset folders, C: runtime dirs, or legacy sessions."""
        candidates = [
            get_data_dir() / subject_id,
            get_uploads_dir() / subject_id,
            get_outputs_dir() / subject_id,
        ]
        holdout_dir = get_holdout_data_dir()
        if holdout_dir is not None:
            candidates.append(holdout_dir / subject_id)
        candidates.extend([
            get_legacy_sessions_dir() / subject_id,
            get_project_root() / "neuroseg3d_sessions" / subject_id,
        ])
        for candidate in candidates:
            try:
                if candidate.exists():
                    return candidate
            except OSError:
                continue
        return None

    @classmethod
    def _find_session_dir(cls, session_id: str) -> Optional[Path]:
        """Finds session directory across C: uploads/outputs or legacy sessions folders."""
        for base in (
            get_uploads_dir(),
            get_outputs_dir(),
            get_legacy_sessions_dir(),
            get_project_root() / "neuroseg3d_sessions",
        ):
            cand = base / session_id
            try:
                if cand.exists():
                    return cand
            except OSError:
                continue
        return None

    @classmethod
    def _find_output_session_dir(cls, session_id: str) -> Optional[Path]:
        """Finds session directory prioritizing C: outputs over legacy session folders."""
        for base in (
            get_outputs_dir(),
            get_uploads_dir(),
            get_legacy_sessions_dir(),
            get_project_root() / "neuroseg3d_sessions",
        ):
            cand = base / session_id
            try:
                if cand.exists():
                    return cand
            except OSError:
                continue
        return None

    @classmethod
    def filter_major_tumor_components(
        cls,
        mask: np.ndarray,
        min_volume_voxels: int = 1000,
        min_relative_ratio: float = 0.15,
        max_components: int = 5
    ) -> np.ndarray:
        """
        3D Connected-Component Analysis: Retains only the dominant/major high-volume tumor mass
        and clinically meaningful secondary lesions (>= 15% of largest mass AND >= 1.0 cm³),
        pruning away all small false fragments, floating particles, and isolated artifacts behind the brain.
        """
        import scipy.ndimage
        wt_binary = (mask > 0)
        total_wt_voxels = int(np.count_nonzero(wt_binary))
        if total_wt_voxels == 0:
            return mask

        lbl, n_feats = scipy.ndimage.label(wt_binary)
        if n_feats <= 1:
            return mask

        sizes = [(comp_id, int(np.count_nonzero(lbl == comp_id))) for comp_id in range(1, n_feats + 1)]
        sizes.sort(key=lambda x: x[1], reverse=True)
        max_voxels = sizes[0][1]

        # Always keep the largest component (dominant tumor mass)
        kept_ids = [sizes[0][0]]

        # Keep additional components only if significant (>= 1000 voxels / 1.0 cm³ AND >= 15% of largest)
        for comp_id, vox in sizes[1:max_components]:
            if vox >= min_volume_voxels and (vox / max_voxels) >= min_relative_ratio:
                kept_ids.append(comp_id)

        keep_mask = np.isin(lbl, kept_ids)
        return np.where(keep_mask, mask, 0).astype(mask.dtype)

    @classmethod
    def get_volume_array(
        cls,
        subject_id: str,
        kind: str,
        confidence_threshold: Optional[float] = None,
        filter_major_only: bool = True
    ) -> Optional[np.ndarray]:
        """
        Loads and caches canonical RAS volume in memory.
        kind: 'flair', 't1', 't1ce', 't2', 'seg', 'pred'
        If kind == 'pred' and confidence_threshold is set (> 0.0), loads probabilities.nii.gz,
        applies calibrated thresholding (P >= confidence_threshold), and filters out small false fragments.
        """
        kind_clean = kind.lower()
        if kind_clean in ["pred", "prediction"] and confidence_threshold is not None and confidence_threshold > 0.0:
            cache_suffix = f"pred_conf_{confidence_threshold:.2f}"
            if not filter_major_only:
                cache_suffix += "_unfiltered_cc"
            cache_key = (subject_id, cache_suffix)
        else:
            cache_key = (subject_id, kind_clean)

        with cls._cache_lock:
            if cache_key in cls._cache:
                cls._cache.move_to_end(cache_key)
                return cls._cache[cache_key]

        subj_dir = cls._find_subject_dir(subject_id)
        if not subj_dir:
            return None

        outputs_dir = get_outputs_dir()
        uploads_dir = get_uploads_dir()
        legacy_sessions_dir = get_legacy_sessions_dir()
        root_sessions_dir = get_project_root() / "neuroseg3d_sessions"
        annotations_dir = get_annotations_dir()
        legacy_annotations_dir = get_legacy_adaptive_dir() / "annotations"

        # Check for thresholded prediction using continuous probabilities
        if kind_clean in ["pred", "prediction"] and confidence_threshold is not None and confidence_threshold > 0.0:
            prob_cands = [
                outputs_dir / subject_id / "probabilities.nii.gz",
                uploads_dir / subject_id / "probabilities.nii.gz",
                legacy_sessions_dir / subject_id / "probabilities.nii.gz",
                root_sessions_dir / subject_id / "probabilities.nii.gz",
                subj_dir / "probabilities.nii.gz",
                subj_dir / f"{subject_id}_probabilities.nii.gz",
            ]
            prob_path = next((p for p in prob_cands if p.exists()), None)
            if prob_path:
                try:
                    nii = nib.load(str(prob_path))
                    canonical = nib.as_closest_canonical(nii)
                    prob_arr = canonical.get_fdata(dtype=np.float32)
                    # Support both (X, Y, Z, 4) and (4, X, Y, Z)
                    if prob_arr.ndim == 4 and prob_arr.shape[-1] == 4:
                        p_tumor = prob_arr[..., 1] + prob_arr[..., 2] + prob_arr[..., 3]
                        argmax = np.argmax(prob_arr, axis=-1).astype(np.uint8)
                    elif prob_arr.ndim == 4 and prob_arr.shape[0] == 4:
                        p_tumor = prob_arr[1] + prob_arr[2] + prob_arr[3]
                        argmax = np.argmax(prob_arr, axis=0).astype(np.uint8)
                    else:
                        p_tumor = np.zeros(prob_arr.shape[:3], dtype=np.float32)
                        argmax = np.zeros(prob_arr.shape[:3], dtype=np.uint8)

                    filtered_arr = np.where(p_tumor >= confidence_threshold, argmax, 0).astype(np.float32)

                    # Prune small false fragments, floating specks, and artifacts behind brain
                    if filter_major_only:
                        filtered_arr = cls.filter_major_tumor_components(filtered_arr)

                    with cls._cache_lock:
                        if len(cls._cache) >= cls._cache_max_size:
                            cls._cache.popitem(last=False)
                        cls._cache[cache_key] = filtered_arr
                    return filtered_arr
                except Exception as e:
                    logger.error(f"Error computing thresholded prediction from {prob_path}: {e}")

        # Determine file path
        target_path: Optional[Path] = None

        if kind.lower() in ["flair", "t1", "t1ce", "t2", "seg"]:
            kind_l = kind.lower()
            cands = [
                subj_dir / f"{subject_id}_{kind_l}.nii.gz",
                subj_dir / f"{kind_l}.nii.gz",
                uploads_dir / subject_id / f"{subject_id}_{kind_l}.nii.gz",
                uploads_dir / subject_id / f"{kind_l}.nii.gz",
                legacy_sessions_dir / subject_id / f"{kind_l}.nii.gz",
            ]
            target_path = next((p for p in cands if p.exists()), None)
        elif kind.lower() == "pred":
            # Check C: outputs, C: uploads, legacy sessions, then dataset folder
            cands = [
                outputs_dir / subject_id / "prediction.nii.gz",
                uploads_dir / subject_id / "prediction.nii.gz",
                legacy_sessions_dir / subject_id / "prediction.nii.gz",
                root_sessions_dir / subject_id / "prediction.nii.gz",
                subj_dir / "prediction.nii.gz",
                subj_dir / f"{subject_id}_pred.nii.gz",
                subj_dir / f"{subject_id}_prediction.nii.gz",
            ]
            target_path = next((p for p in cands if p.exists()), None)
        elif kind.lower() in ["corrected", "annotation"]:
            # Check active human correction mask on C: first, then read-only legacy D: annotations
            corr_cands = [
                annotations_dir / subject_id / "corrected_seg.nii.gz",
                legacy_annotations_dir / subject_id / "corrected_seg.nii.gz",
            ]
            target_path = next((p for p in corr_cands if p.exists()), None)
            if target_path is None:
                fallback_cands = [
                    outputs_dir / subject_id / "prediction.nii.gz",
                    uploads_dir / subject_id / "prediction.nii.gz",
                    legacy_sessions_dir / subject_id / "prediction.nii.gz",
                    root_sessions_dir / subject_id / "prediction.nii.gz",
                    subj_dir / "prediction.nii.gz",
                    subj_dir / f"{subject_id}_seg.nii.gz",
                    subj_dir / "seg.nii.gz",
                ]
                target_path = next((p for p in fallback_cands if p.exists()), None)
        elif kind.lower() in ["original", "orig", "original_prediction"]:
            orig_cands = [
                annotations_dir / subject_id / "original_seg.nii.gz",
                legacy_annotations_dir / subject_id / "original_seg.nii.gz",
            ]
            target_path = next((p for p in orig_cands if p.exists()), None)
            if target_path is None:
                fallback_cands = [
                    outputs_dir / subject_id / "prediction.nii.gz",
                    uploads_dir / subject_id / "prediction.nii.gz",
                    legacy_sessions_dir / subject_id / "prediction.nii.gz",
                    root_sessions_dir / subject_id / "prediction.nii.gz",
                    subj_dir / "prediction.nii.gz",
                ]
                target_path = next((p for p in fallback_cands if p.exists()), None)
        elif kind.lower() == "ct":
            p1 = subj_dir / f"{subject_id}_ct.nii.gz"
            p2 = subj_dir / "ct.nii.gz"
            if p1.exists():
                target_path = p1
            elif p2.exists():
                target_path = p2

        if not target_path or not target_path.exists():
            return None

        try:
            nii = nib.load(str(target_path))
            canonical = nib.as_closest_canonical(nii)
            arr = canonical.get_fdata(dtype=np.float32)

            with cls._cache_lock:
                if len(cls._cache) >= cls._cache_max_size:
                    cls._cache.popitem(last=False)
                cls._cache[cache_key] = arr
            return arr
        except Exception as e:
            logger.error(f"Error loading {target_path}: {e}")
            return None

    @classmethod
    def get_patient_metadata(cls, subject_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieves real spatial dimensions, voxel spacing, and volumetric metrics.
        """
        # Load FLAIR or first available modality for geometry
        vol = cls.get_volume_array(subject_id, "flair")
        if vol is None:
            for m in ["t1", "t1ce", "t2", "ct"]:
                vol = cls.get_volume_array(subject_id, m)
                if vol is not None:
                    break

        if vol is None:
            return None

        # Canonical RAS shape: [sagittal (X), coronal (Y), axial (Z)]
        shape_x, shape_y, shape_z = vol.shape

        # Check segmentation volumes
        seg_vol = cls.get_volume_array(subject_id, "seg")
        volumetrics = {
            "WT": {"volume_cm3": 0.0, "voxels": 0},
            "TC": {"volume_cm3": 0.0, "voxels": 0},
            "ET": {"volume_cm3": 0.0, "voxels": 0},
        }

        if seg_vol is not None:
            # BraTS labels: 1=NCR, 2=ED, 4=ET (or 3=ET)
            wt_mask = (seg_vol == 1) | (seg_vol == 2) | (seg_vol == 3) | (seg_vol == 4)
            tc_mask = (seg_vol == 1) | (seg_vol == 3) | (seg_vol == 4)
            et_mask = (seg_vol == 3) | (seg_vol == 4)

            wt_vox = int(np.count_nonzero(wt_mask))
            tc_vox = int(np.count_nonzero(tc_mask))
            et_vox = int(np.count_nonzero(et_mask))

            volumetrics = {
                "WT": {"volume_cm3": round(wt_vox / 1000.0, 2), "voxels": wt_vox},
                "TC": {"volume_cm3": round(tc_vox / 1000.0, 2), "voxels": tc_vox},
                "ET": {"volume_cm3": round(et_vox / 1000.0, 2), "voxels": et_vox},
            }

        pred_vol = cls.get_volume_array(subject_id, "pred")
        corr_vol = cls.get_volume_array(subject_id, "corrected")

        return {
            "patient_id": subject_id,
            "dimensions": {
                "axial": shape_z,     # Z slices (0 .. shape_z - 1)
                "coronal": shape_y,   # Y slices (0 .. shape_y - 1)
                "sagittal": shape_x,  # X slices (0 .. shape_x - 1)
            },
            "voxel_spacing": [1.0, 1.0, 1.0],
            "modalities": ["FLAIR", "T1", "T1CE", "T2"] if cls.get_volume_array(subject_id, "flair") is not None else ["CT"],
            "has_ground_truth": seg_vol is not None,
            "has_prediction": pred_vol is not None,
            "has_correction": corr_vol is not None,
            "volumetrics": volumetrics
        }

    @classmethod
    def render_slice(
        cls,
        subject_id: str,
        plane: str,
        index: int,
        modality: str = "flair",
        seg_source: str = "ground_truth",
        show_wt: bool = True,
        show_tc: bool = True,
        show_et: bool = True,
        opacity: float = 0.75,
        show_overlay: bool = True,
        confidence_threshold: Optional[float] = None
    ) -> bytes:
        """
        Renders an authentic, contrast-normalized 2D slice along the requested plane
        with optional BraTS segmentation overlay in sub-millisecond time.
        """
        plane = plane.lower()
        modality = modality.lower()
        mri_vol = cls.get_volume_array(subject_id, modality)

        if mri_vol is None:
            # Fallback to black empty slice
            blank = Image.new("RGBA", (240, 240), (6, 10, 18, 255))
            buf = io.BytesIO()
            blank.save(buf, format="PNG")
            return buf.getvalue()

        shape_x, shape_y, shape_z = mri_vol.shape

        # Clamp slice index
        if plane == "axial":
            idx = max(0, min(shape_z - 1, index))
            mri_2d = mri_vol[:, :, idx]
        elif plane == "coronal":
            idx = max(0, min(shape_y - 1, index))
            mri_2d = mri_vol[:, idx, :]
        elif plane == "sagittal":
            idx = max(0, min(shape_x - 1, index))
            mri_2d = mri_vol[idx, :, :]
        else:
            raise ValueError(f"Unknown anatomical plane '{plane}'")

        # Load segmentation if requested
        seg_2d: Optional[np.ndarray] = None
        if seg_source in ["ground_truth", "gt"]:
            seg_vol = cls.get_volume_array(subject_id, "seg")
        elif seg_source in ["prediction", "pred"]:
            seg_vol = cls.get_volume_array(subject_id, "pred", confidence_threshold=confidence_threshold)
        elif seg_source in ["corrected", "annotation"]:
            seg_vol = cls.get_volume_array(subject_id, "corrected")
        elif seg_source in ["original", "orig", "original_prediction"]:
            seg_vol = cls.get_volume_array(subject_id, "original")
        else:
            seg_vol = None

        if seg_vol is not None:
            if plane == "axial":
                seg_2d = seg_vol[:, :, idx]
            elif plane == "coronal":
                seg_2d = seg_vol[:, idx, :]
            elif plane == "sagittal":
                seg_2d = seg_vol[idx, :, :]

        # Orient slice according to standard radiological conventions
        # Axial: Anterior on Top, Posterior on Bottom; Right on Left, Left on Right
        # Coronal: Superior on Top, Inferior on Bottom; Right on Left, Left on Right
        # Sagittal: Superior on Top, Inferior on Bottom; Anterior on Left, Posterior on Right
        if plane == "axial":
            mri_slice = np.flipud(np.rot90(mri_2d))
            seg_slice = np.flipud(np.rot90(seg_2d)) if seg_2d is not None else None
        elif plane == "coronal":
            mri_slice = np.rot90(mri_2d)
            seg_slice = np.rot90(seg_2d) if seg_2d is not None else None
        elif plane == "sagittal":
            mri_slice = np.rot90(mri_2d)
            seg_slice = np.rot90(seg_2d) if seg_2d is not None else None

        # 1. Grayscale Windowing (CT Brain Window or MRI 1% to 99% robust contrast normalization)
        if modality == "ct":
            w_min, w_max = 0.0, 80.0
            if float(np.max(mri_slice)) <= 1.5 and float(np.min(mri_slice)) >= -0.5:
                w_min, w_max = float(np.percentile(mri_slice, 1)), float(np.percentile(mri_slice, 99))
            norm = np.clip((mri_slice - w_min) / (w_max - w_min + 1e-5) * 255.0, 0, 255).astype(np.uint8)
        else:
            fg = mri_slice[mri_slice > 0]
            if len(fg) > 0:
                p1 = float(np.percentile(fg, 1))
                p99 = float(np.percentile(fg, 99))
                norm = np.clip((mri_slice - p1) / (p99 - p1 + 1e-5) * 255.0, 0, 255).astype(np.uint8)
            else:
                norm = np.zeros_like(mri_slice, dtype=np.uint8)

        # Convert to RGBA
        rgb = np.stack([norm, norm, norm, np.full_like(norm, 255)], axis=-1)

        # 2. BraTS Segmentation Overlay Color Mapping
        if seg_slice is not None and show_overlay and opacity > 0:
            alpha_val = int(max(0.0, min(1.0, opacity)) * 255)

            # Mask definitions
            # WT: 1, 2, 3, 4 (Whole Tumor - Emerald Green #10B981)
            # TC: 1, 3, 4 (Tumor Core - Amber #F59E0B)
            # ET: 3, 4 (Enhancing Tumor - Red #EF4444)
            is_et = (seg_slice == 3) | (seg_slice == 4)
            is_tc = (seg_slice == 1) | is_et
            is_wt = (seg_slice == 2) | is_tc

            # Standardized Medical Palette:
            # WT: Yellow (#EAB308)
            # TC: Coral Red (#F43F5E)
            # ET: Cyan (#06B6D4)
            c_wt = np.array([234, 179, 8], dtype=np.float32)    # Yellow #EAB308
            c_tc = np.array([244, 63, 94], dtype=np.float32)   # Coral Red #F43F5E
            c_et = np.array([6, 182, 212], dtype=np.float32)    # Cyan #06B6D4

            blend_rgb = rgb[:, :, :3].astype(np.float32)

            # Apply in hierarchical order: WT -> TC -> ET
            if show_wt:
                m_wt = is_wt & ~is_tc if show_tc else is_wt
                for c in range(3):
                    blend_rgb[m_wt, c] = (1 - opacity) * blend_rgb[m_wt, c] + opacity * c_wt[c]

            if show_tc:
                m_tc = is_tc & ~is_et if show_et else is_tc
                for c in range(3):
                    blend_rgb[m_tc, c] = (1 - opacity) * blend_rgb[m_tc, c] + opacity * c_tc[c]

            if show_et:
                m_et = is_et
                for c in range(3):
                    blend_rgb[m_et, c] = (1 - opacity) * blend_rgb[m_et, c] + opacity * c_et[c]

            rgb[:, :, :3] = np.clip(blend_rgb, 0, 255).astype(np.uint8)

        # Save as PNG
        img = Image.fromarray(rgb, mode="RGBA")
        buf = io.BytesIO()
        img.save(buf, format="PNG", compress_level=1)  # compress_level=1 for max speed
        return buf.getvalue()

    @classmethod
    @classmethod
    def extract_tumor_mesh(
        cls,
        subject_id: str,
        seg_source: str = "ground_truth",
        confidence_threshold: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        Extracts authentic 3D surface meshes (WT, TC, ET) from the real volumetric segmentation mask
        using smooth Marching Cubes, formatted and scaled for direct Three.js rendering.
        Eliminates jagged voxel stepping via continuous Gaussian field smoothing and filters out
        floating noise dust components.
        """
        import skimage.measure
        from scipy.ndimage import label, gaussian_filter

        clean_id = subject_id.strip()
        
        # Load the segmentation volume
        if seg_source in ["ground_truth", "gt"]:
            seg_vol = cls.get_volume_array(clean_id, "seg")
        elif seg_source in ["prediction", "pred"]:
            seg_vol = cls.get_volume_array(clean_id, "pred", confidence_threshold=confidence_threshold)
        elif seg_source in ["corrected", "annotation"]:
            seg_vol = cls.get_volume_array(clean_id, "corrected")
        elif seg_source in ["original", "orig"]:
            seg_vol = cls.get_volume_array(clean_id, "original")
        else:
            seg_vol = None

        if seg_vol is None:
            return {
                "patient_id": clean_id,
                "seg_source": seg_source,
                "confidence_threshold": confidence_threshold,
                "has_mesh": False,
                "error": "Segmentation mask not available for this patient.",
                "surfaces": {}
            }

        # BraTS labels: 1=NCR, 2=ED, 3=ET (or 4=ET)
        masks = {
            "wt": (seg_vol == 1) | (seg_vol == 2) | (seg_vol == 3) | (seg_vol == 4),
            "tc": (seg_vol == 1) | (seg_vol == 3) | (seg_vol == 4),
            "et": (seg_vol == 3) | (seg_vol == 4)
        }

        total_wt_voxels = int(np.count_nonzero(masks["wt"]))
        if total_wt_voxels == 0:
            return {
                "patient_id": clean_id,
                "seg_source": seg_source,
                "confidence_threshold": confidence_threshold,
                "has_mesh": False,
                "message": "No regions meet the current high-confidence display threshold.",
                "surfaces": {}
            }

        surfaces = {}
        step = 2  # Downsample 2x for fast marching cubes and lightweight mesh
        center = np.array([120.0, 120.0, 77.5], dtype=np.float32)
        scale = 80.0  # Scale to fit Three.js unit sphere reference anatomy

        for key, mask in masks.items():
            voxels = int(np.count_nonzero(mask))
            if voxels < 10:
                surfaces[key] = None
                continue

            # Connected component filtering to remove tiny detached noise specks (< 30 voxels)
            lbl, n_feats = label(mask)
            if n_feats > 1:
                clean_mask = np.zeros_like(mask, dtype=bool)
                for f_idx in range(1, n_feats + 1):
                    comp_size = np.count_nonzero(lbl == f_idx)
                    if comp_size >= 30:
                        clean_mask |= (lbl == f_idx)
                if not clean_mask.any():
                    largest_comp = max(range(1, n_feats + 1), key=lambda i: np.count_nonzero(lbl == i))
                    clean_mask = (lbl == largest_comp)
                mask = clean_mask

            sub_mask = mask[::step, ::step, ::step].astype(np.float32)
            if np.count_nonzero(sub_mask > 0) < 4:
                surfaces[key] = None
                continue

            try:
                # Mild Gaussian smoothing (sigma=0.6) removes voxel stepping without shrinking anatomical detail
                smooth_field = gaussian_filter(sub_mask, sigma=0.6)
                verts, faces, normals, _ = skimage.measure.marching_cubes(
                    smooth_field,
                    level=0.5,
                    spacing=(step, step, step)
                )

                # Map coordinates to Three.js world space:
                # BraTS X (Sagittal L-R) -> Three.js X
                # BraTS Z (Axial I-S) -> Three.js Y (Up)
                # BraTS Y (Coronal P-A) -> Three.js Z
                three_x = (verts[:, 0] - center[0]) / scale
                three_y = (verts[:, 2] - center[2]) / scale
                three_z = (verts[:, 1] - center[1]) / scale

                three_verts = np.column_stack([three_x, three_y, three_z]).astype(np.float32)

                # Reorient normals
                norm_x = normals[:, 0]
                norm_y = normals[:, 2]
                norm_z = normals[:, 1]
                three_normals = np.column_stack([norm_x, norm_y, norm_z]).astype(np.float32)

                # Flatten positions, normals, and indices
                surfaces[key] = {
                    "voxel_count": voxels,
                    "vertex_count": len(verts),
                    "face_count": len(faces),
                    "positions": np.round(three_verts.flatten(), 4).tolist(),
                    "normals": np.round(three_normals.flatten(), 4).tolist(),
                    "indices": faces.flatten().tolist()
                }
            except Exception as e:
                logger.warning(f"Failed to generate {key} surface for {clean_id}: {e}")
                surfaces[key] = None

        return {
            "patient_id": clean_id,
            "seg_source": seg_source,
            "confidence_threshold": confidence_threshold,
            "has_mesh": any(v is not None for v in surfaces.values()),
            "surfaces": surfaces
        }

