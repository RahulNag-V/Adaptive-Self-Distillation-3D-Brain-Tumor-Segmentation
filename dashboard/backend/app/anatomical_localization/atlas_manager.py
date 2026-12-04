"""
Brain Anatomical Atlas Manager.

Uses the Harvard-Oxford Cortical (Lateralized) and Subcortical Structural Atlases
(2mm MNI152 space, FSL / Nilearn distribution, BSD-3-Clause / FSL academic license)
paired with the MNI152 2mm T1 skull-stripped reference template.
"""
from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import nibabel as nib
import numpy as np
from nilearn import datasets

from app.config.storage import get_runtime_root_dir

logger = logging.getLogger("neuroseg3d.localization.atlas")

ATLAS_VERSION = "Harvard-Oxford 2mm (FSL / Nilearn MNI152)"
ATLAS_SOURCE = "Oxford Centre for Functional MRI of the Brain (FMRIB) via Nilearn"
ATLAS_LICENSE = "FSL / BSD-3-Clause Research & Academic Use"
COORDINATE_SYSTEM = "MNI152 Stereotaxic Space (Canonical RAS, 2.0 mm isotropic)"


@dataclass(frozen=True)
class AnatomicalRegionDef:
    region_id: int
    name: str
    hemisphere: str  # "Left" | "Right" | "Midline" | "Unmapped"
    category: str    # "Cerebral Lobe" | "Insular Cortex" | "Subcortical" | "Brainstem" | "White Matter" | "Ventricular" | "Unmapped"
    color: str


# Distinct, colorblind-friendly clinical hues distinguishable from tumor colors
# (WT=amber #F59E0B, TC=orange #F97316, ET=red #EF4444)
UNIFIED_REGIONS: Dict[int, AnatomicalRegionDef] = {
    1: AnatomicalRegionDef(1, "Left Frontal Lobe", "Left", "Cerebral Lobe", "#2563EB"),
    2: AnatomicalRegionDef(2, "Right Frontal Lobe", "Right", "Cerebral Lobe", "#0284C7"),
    3: AnatomicalRegionDef(3, "Left Parietal Lobe", "Left", "Cerebral Lobe", "#0D9488"),
    4: AnatomicalRegionDef(4, "Right Parietal Lobe", "Right", "Cerebral Lobe", "#14B8A6"),
    5: AnatomicalRegionDef(5, "Left Temporal Lobe", "Left", "Cerebral Lobe", "#7C3AED"),
    6: AnatomicalRegionDef(6, "Right Temporal Lobe", "Right", "Cerebral Lobe", "#9333EA"),
    7: AnatomicalRegionDef(7, "Left Occipital Lobe", "Left", "Cerebral Lobe", "#059669"),
    8: AnatomicalRegionDef(8, "Right Occipital Lobe", "Right", "Cerebral Lobe", "#10B981"),
    9: AnatomicalRegionDef(9, "Left Insular Cortex", "Left", "Insular Cortex", "#4F46E5"),
    10: AnatomicalRegionDef(10, "Right Insular Cortex", "Right", "Insular Cortex", "#6366F1"),
    11: AnatomicalRegionDef(11, "Left Thalamus", "Left", "Subcortical", "#DB2777"),
    12: AnatomicalRegionDef(12, "Right Thalamus", "Right", "Subcortical", "#EC4899"),
    13: AnatomicalRegionDef(13, "Left Basal Ganglia", "Left", "Subcortical", "#0891B2"),
    14: AnatomicalRegionDef(14, "Right Basal Ganglia", "Right", "Subcortical", "#06B6D4"),
    15: AnatomicalRegionDef(15, "Left Hippocampus", "Left", "Subcortical", "#65A30D"),
    16: AnatomicalRegionDef(16, "Right Hippocampus", "Right", "Subcortical", "#84CC16"),
    17: AnatomicalRegionDef(17, "Left Amygdala", "Left", "Subcortical", "#0F766E"),
    18: AnatomicalRegionDef(18, "Right Amygdala", "Right", "Subcortical", "#115E59"),
    19: AnatomicalRegionDef(19, "Brainstem", "Midline", "Brainstem", "#475569"),
    20: AnatomicalRegionDef(20, "Left Cerebral White Matter", "Left", "White Matter", "#3B82F6"),
    21: AnatomicalRegionDef(21, "Right Cerebral White Matter", "Right", "White Matter", "#38BDF8"),
    22: AnatomicalRegionDef(22, "Left Lateral Ventricle", "Left", "Ventricular", "#64748B"),
    23: AnatomicalRegionDef(23, "Right Lateral Ventricle", "Right", "Ventricular", "#94A3B8"),
}

UNMAPPED_REGION = AnatomicalRegionDef(
    0, "Unmapped / Extraparenchymal Region", "Unmapped", "Unmapped", "#6B7280"
)


def _classify_cortical_label(label: str) -> int:
    """Maps a Harvard-Oxford lateralized cortical label string to UNIFIED_REGIONS ID."""
    low = label.lower()
    if low == "background":
        return 0

    is_left = low.startswith("left ")
    is_right = low.startswith("right ")
    if not (is_left or is_right):
        return 0

    if "insular" in low:
        return 9 if is_left else 10

    # Frontal structures (including precentral gyrus & anterior cingulate / paracingulate / subcallosal)
    if any(k in low for k in (
        "frontal", "precentral", "paracingulate", "cingulate gyrus, anterior",
        "subcallosal", "juxtapositional"
    )):
        return 1 if is_left else 2

    # Parietal structures (including postcentral, precuneus, supramarginal, angular, posterior cingulate)
    if any(k in low for k in (
        "parietal", "postcentral", "supramarginal", "angular", "precuneous",
        "precuneus", "cingulate gyrus, posterior", "central opercular", "parietal operculum"
    )):
        return 3 if is_left else 4

    # Temporal structures (including parahippocampal, fusiform temporal, planum, heschl)
    if any(k in low for k in (
        "temporal", "heschl", "planum", "parahippocampal"
    )):
        return 5 if is_left else 6

    # Occipital structures (including calcarine/intracalcarine/supracalcarine, cuneal, lingual, fusiform occipital)
    if any(k in low for k in (
        "occipital", "calcarine", "cuneal", "lingual", "fusiform"
    )):
        return 7 if is_left else 8

    return 0


def _classify_subcortical_label(label: str) -> Tuple[int, int]:
    """
    Maps a Harvard-Oxford subcortical label string to (unified_region_id, priority).
    Priority: 2 = specific deep structure (overrides cortical), 1 = generic white matter/ventricle
    (used when cortical ribbon does not label the voxel).
    """
    low = label.lower()
    if low == "background" or "cerebral cortex" in low:
        return (0, 0)
    if "brain-stem" in low or "brainstem" in low:
        return (19, 2)

    is_left = low.startswith("left ")
    is_right = low.startswith("right ")
    if not (is_left or is_right):
        return (0, 0)

    if "thalamus" in low:
        return (11 if is_left else 12, 2)
    if any(k in low for k in ("caudate", "putamen", "pallidum", "accumbens")):
        return (13 if is_left else 14, 2)
    if "hippocampus" in low:
        return (15 if is_left else 16, 2)
    if "amygdala" in low:
        return (17 if is_left else 18, 2)
    if "lateral ventricle" in low:
        return (22 if is_left else 23, 2)
    if "cerebral white matter" in low:
        return (20 if is_left else 21, 1)
    return (0, 0)


class AtlasManager:
    """Loads and caches local Harvard-Oxford & MNI152 reference volumes."""

    _cached: Optional[Dict[str, Any]] = None

    @classmethod
    def get_atlas_dir(cls) -> Path:
        env_dir = os.getenv("NEURO_ATLAS_DIR", "").strip()
        if env_dir:
            return Path(env_dir)
        return get_runtime_root_dir() / "atlas"

    @classmethod
    def load(cls) -> Dict[str, Any]:
        if cls._cached is not None:
            return cls._cached

        atlas_dir = cls.get_atlas_dir()
        ho_dir = atlas_dir / "harvard_oxford"
        mni_brain_path = ho_dir / "MNI152_T1_2mm_brain.nii.gz"
        mni_mask_path = ho_dir / "MNI152_T1_2mm_brain_mask.nii.gz"

        if not mni_brain_path.exists() or not mni_mask_path.exists():
            raise FileNotFoundError(
                f"MNI152 reference template files missing in {ho_dir}. "
                "Ensure MNI152_T1_2mm_brain.nii.gz and MNI152_T1_2mm_brain_mask.nii.gz are present."
            )

        mni_brain_nii = nib.as_closest_canonical(nib.load(str(mni_brain_path)))
        mni_mask_nii = nib.as_closest_canonical(nib.load(str(mni_mask_path)))

        cort = datasets.fetch_atlas_harvard_oxford(
            "cortl-maxprob-thr25-2mm", data_dir=str(atlas_dir)
        )
        sub = datasets.fetch_atlas_harvard_oxford(
            "sub-maxprob-thr25-2mm", data_dir=str(atlas_dir)
        )

        cort_nii = nib.as_closest_canonical(cort.maps)
        sub_nii = nib.as_closest_canonical(sub.maps)

        cort_lut = np.zeros(len(cort.labels), dtype=np.uint8)
        for idx, lbl in enumerate(cort.labels):
            cort_lut[idx] = _classify_cortical_label(lbl)

        sub_lut = np.zeros(len(sub.labels), dtype=np.uint8)
        sub_priority = np.zeros(len(sub.labels), dtype=np.uint8)
        for idx, lbl in enumerate(sub.labels):
            rid, prio = _classify_subcortical_label(lbl)
            sub_lut[idx] = rid
            sub_priority[idx] = prio

        cls._cached = {
            "atlas_dir": atlas_dir,
            "mni_brain_nii": mni_brain_nii,
            "mni_mask_nii": mni_mask_nii,
            "cort_nii": cort_nii,
            "sub_nii": sub_nii,
            "cort_labels": list(cort.labels),
            "sub_labels": list(sub.labels),
            "cort_lut": cort_lut,
            "sub_lut": sub_lut,
            "sub_priority": sub_priority,
        }
        logger.info("Loaded Harvard-Oxford + MNI152 2mm atlas from %s", atlas_dir)
        return cls._cached

    @classmethod
    def get_metadata(cls) -> Dict[str, Any]:
        return {
            "atlas_name": "Harvard-Oxford Cortical & Subcortical Structural Atlas",
            "atlas_version": ATLAS_VERSION,
            "atlas_source": ATLAS_SOURCE,
            "license": ATLAS_LICENSE,
            "coordinate_system": COORDINATE_SYSTEM,
            "resolution_mm": 2.0,
            "supported_regions": [
                {
                    "region_id": r.region_id,
                    "name": r.name,
                    "hemisphere": r.hemisphere,
                    "category": r.category,
                    "color": r.color,
                }
                for r in UNIFIED_REGIONS.values()
            ],
        }
