"""
CPU-based 3D MRI-to-Atlas Registration & Quality Assessment.

Registers the MNI152 T1 brain template into patient-specific canonical RAS MRI space
using SimpleITK multi-resolution 3D Affine Mattes Mutual Information, then resamples
discrete Harvard-Oxford cortical & subcortical labels via nearest-neighbor interpolation.
"""
from __future__ import annotations

import logging
import time
from typing import Any, Dict, Tuple

import nibabel as nib
import numpy as np
import SimpleITK as sitk

from app.anatomical_localization.atlas_manager import AtlasManager

logger = logging.getLogger("neuroseg3d.localization.registration")

RELIABILITY_DICE_MIN = 0.65
HIGH_QUALITY_DICE_MIN = 0.80


def _nib_canonical_to_sitk(nii_img: nib.Nifti1Image, is_label: bool = False) -> sitk.Image:
    """
    Converts a canonical-RAS nibabel NIfTI image to SimpleITK LPS physical space
    preserving exact voxel spacing, origin, and 3x3 direction cosines.
    """
    arr = np.asarray(nii_img.dataobj)
    if arr.ndim > 3:
        arr = arr[..., 0]
    # SimpleITK expects (Z, Y, X) memory layout
    arr_zyx = np.transpose(arr, (2, 1, 0))
    arr_zyx = arr_zyx.astype(np.int32 if is_label else np.float32)

    img = sitk.GetImageFromArray(arr_zyx)
    aff = np.asarray(nii_img.affine, dtype=np.float64)
    zooms = np.linalg.norm(aff[:3, :3], axis=0)
    zooms = np.where(zooms > 1e-6, zooms, 1.0)
    img.SetSpacing(tuple(float(z) for z in zooms))

    # Convert RAS affine -> LPS ITK direction & origin: diag(-1, -1, 1) * aff
    ras_to_lps = np.diag([-1.0, -1.0, 1.0])
    dir_mat = ras_to_lps @ (aff[:3, :3] / zooms[None, :])
    # ITK direction tuple is row-major
    img.SetDirection(tuple(float(x) for x in dir_mat.flatten()))
    origin_lps = ras_to_lps @ aff[:3, 3]
    img.SetOrigin(tuple(float(x) for x in origin_lps))
    return img


def _normalize_intensity_sitk(img: sitk.Image) -> sitk.Image:
    """Robust 1st-99th percentile intensity normalization on non-zero brain voxels."""
    arr = sitk.GetArrayFromImage(img).astype(np.float32)
    arr = np.nan_to_num(arr, nan=0.0, posinf=0.0, neginf=0.0)
    nz = arr[arr > 0]
    if nz.size > 0:
        lo, hi = np.percentile(nz, [1.0, 99.0])
        scale = max(float(hi - lo), 1e-5)
        arr = np.clip((arr - float(lo)) / scale, 0.0, 1.0)
    out = sitk.GetImageFromArray(arr)
    out.CopyInformation(img)
    return out


def validate_patient_nifti(nii_img: nib.Nifti1Image) -> Tuple[nib.Nifti1Image, Tuple[float, float, float]]:
    """Validates spatial metadata, orientation, dimensions, and brain content."""
    if nii_img is None:
        raise ValueError("Missing patient structural MRI volume.")

    canon = nib.as_closest_canonical(nii_img)
    shape = canon.shape[:3]
    if len(shape) != 3 or min(shape) < 32:
        raise ValueError(f"Invalid MRI dimensions {shape}; expected 3D volume >= 32 voxels per axis.")

    aff = np.asarray(canon.affine, dtype=np.float64)
    if aff.shape != (4, 4) or not np.all(np.isfinite(aff)):
        raise ValueError("Invalid or non-finite NIfTI affine matrix.")

    det = float(np.linalg.det(aff[:3, :3]))
    if abs(det) < 1e-8:
        raise ValueError("Singular NIfTI affine matrix; physical voxel volume cannot be determined.")

    zooms = tuple(float(z) for z in canon.header.get_zooms()[:3])
    if any(z <= 0 or not np.isfinite(z) for z in zooms):
        raise ValueError(f"Invalid voxel spacing: {zooms}")

    data = np.asarray(canon.dataobj)
    if data.ndim > 3:
        data = data[..., 0]
    if int(np.count_nonzero(np.isfinite(data) & (data > 0))) < 500:
        raise ValueError("Patient MRI volume has insufficient non-zero brain tissue for registration.")

    return canon, zooms


def register_atlas_to_patient(patient_nii: nib.Nifti1Image) -> Dict[str, Any]:
    """
    Registers the local Harvard-Oxford + MNI152 atlas into the patient's canonical RAS space.
    Returns combined discrete label volume in canonical RAS (X, Y, Z) and quality metrics.
    """
    t0 = time.perf_counter()
    canon_pat, zooms = validate_patient_nifti(patient_nii)
    atlas = AtlasManager.load()

    fixed_img = _nib_canonical_to_sitk(canon_pat, is_label=False)
    moving_img = _nib_canonical_to_sitk(atlas["mni_brain_nii"], is_label=False)

    fixed_norm = _normalize_intensity_sitk(fixed_img)
    moving_norm = _normalize_intensity_sitk(moving_img)

    initial_tx = sitk.CenteredTransformInitializer(
        fixed_norm,
        moving_norm,
        sitk.AffineTransform(3),
        sitk.CenteredTransformInitializerFilter.MOMENTS,
    )

    reg = sitk.ImageRegistrationMethod()
    reg.SetMetricAsMattesMutualInformation(numberOfHistogramBins=32)
    reg.SetMetricSamplingStrategy(reg.RANDOM)
    reg.SetMetricSamplingPercentage(0.15, 42)
    reg.SetInterpolator(sitk.sitkLinear)
    reg.SetOptimizerAsGradientDescent(
        learningRate=1.0,
        numberOfIterations=120,
        convergenceMinimumValue=1e-6,
        convergenceWindowSize=10,
    )
    reg.SetOptimizerScalesFromPhysicalShift()
    reg.SetShrinkFactorsPerLevel(shrinkFactors=[4, 2, 1])
    reg.SetSmoothingSigmasPerLevel(smoothingSigmas=[2, 1, 0])
    reg.SmoothingSigmasAreSpecifiedInPhysicalUnitsOn()
    reg.SetInitialTransform(initial_tx, inPlace=False)

    final_tx = reg.Execute(fixed_norm, moving_norm)
    mi_metric = float(reg.GetMetricValue())

    # Evaluate Brain Mask Dice overlap in patient space
    mni_mask_sitk = _nib_canonical_to_sitk(atlas["mni_mask_nii"], is_label=True)
    reg_mask_sitk = sitk.Resample(
        mni_mask_sitk, fixed_img, final_tx, sitk.sitkNearestNeighbor, 0, sitk.sitkUInt8
    )
    reg_mask_zyx = sitk.GetArrayFromImage(reg_mask_sitk) > 0
    pat_mask_zyx = sitk.GetArrayFromImage(fixed_img) > 0

    inter = int(np.logical_and(reg_mask_zyx, pat_mask_zyx).sum())
    denom = int(reg_mask_zyx.sum() + pat_mask_zyx.sum())
    brain_mask_dice = (2.0 * inter / denom) if denom > 0 else 0.0

    if brain_mask_dice >= HIGH_QUALITY_DICE_MIN:
        quality_status = "High"
        reliable = True
    elif brain_mask_dice >= RELIABILITY_DICE_MIN:
        quality_status = "Moderate"
        reliable = True
    else:
        quality_status = "Insufficient"
        reliable = False

    elapsed_sec = time.perf_counter() - t0

    if not reliable:
        return {
            "reliable": False,
            "quality_status": quality_status,
            "brain_mask_dice": round(brain_mask_dice, 4),
            "mutual_information_metric": round(mi_metric, 4),
            "registration_time_sec": round(elapsed_sec, 3),
            "voxel_spacing_mm": [round(z, 4) for z in zooms],
            "patient_shape": list(canon_pat.shape[:3]),
            "unified_labels_ras": None,
            "error": "Anatomical localization could not be reliably determined for this MRI study.",
        }

    # Resample discrete Cortical & Subcortical atlases into patient space (Nearest Neighbor)
    cort_sitk = _nib_canonical_to_sitk(atlas["cort_nii"], is_label=True)
    sub_sitk = _nib_canonical_to_sitk(atlas["sub_nii"], is_label=True)

    reg_cort_zyx = sitk.GetArrayFromImage(
        sitk.Resample(cort_sitk, fixed_img, final_tx, sitk.sitkNearestNeighbor, 0, sitk.sitkInt32)
    )
    reg_sub_zyx = sitk.GetArrayFromImage(
        sitk.Resample(sub_sitk, fixed_img, final_tx, sitk.sitkNearestNeighbor, 0, sitk.sitkInt32)
    )

    # Transpose back from (Z, Y, X) -> canonical RAS (X, Y, Z)
    reg_cort_ras = np.transpose(reg_cort_zyx, (2, 1, 0))
    reg_sub_ras = np.transpose(reg_sub_zyx, (2, 1, 0))

    cort_lut = atlas["cort_lut"]
    sub_lut = atlas["sub_lut"]
    sub_prio = atlas["sub_priority"]

    reg_cort_clipped = np.clip(reg_cort_ras, 0, len(cort_lut) - 1)
    reg_sub_clipped = np.clip(reg_sub_ras, 0, len(sub_lut) - 1)

    mapped_cort = cort_lut[reg_cort_clipped]
    mapped_sub = sub_lut[reg_sub_clipped]
    mapped_sub_prio = sub_prio[reg_sub_clipped]

    # Combine deterministically:
    # 1. Start with cortical lobes/insula
    # 2. Fill white matter (priority 1) where cortical is 0
    # 3. Override with specific deep subcortical nuclei / brainstem / ventricles (priority 2)
    unified = mapped_cort.copy()
    wm_mask = (mapped_sub_prio == 1) & (unified == 0)
    unified[wm_mask] = mapped_sub[wm_mask]
    deep_mask = mapped_sub_prio == 2
    unified[deep_mask] = mapped_sub[deep_mask]

    return {
        "reliable": True,
        "quality_status": quality_status,
        "brain_mask_dice": round(brain_mask_dice, 4),
        "mutual_information_metric": round(mi_metric, 4),
        "registration_time_sec": round(elapsed_sec, 3),
        "voxel_spacing_mm": [round(z, 4) for z in zooms],
        "patient_shape": list(canon_pat.shape[:3]),
        "unified_labels_ras": unified.astype(np.uint8),
        "error": None,
    }
