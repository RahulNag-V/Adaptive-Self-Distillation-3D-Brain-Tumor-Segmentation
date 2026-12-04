"""FastAPI router for Automatic Tumor Anatomical Localization."""
from __future__ import annotations

from typing import Optional
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response

from app.anatomical_localization.atlas_manager import AtlasManager
from app.anatomical_localization.localization_service import AnatomicalLocalizationService

router = APIRouter(prefix="/api/localization", tags=["anatomical-localization"])


def _validate_patient_id(patient_id: str) -> str:
    clean = (patient_id or "").strip()
    if not clean or ".." in clean or "/" in clean or "\\" in clean:
        raise HTTPException(status_code=400, detail="Invalid patient or case identifier.")
    return clean


@router.get("/atlas-info")
async def get_atlas_info():
    """Returns metadata and supported anatomical regions for the local brain atlas."""
    return AtlasManager.get_metadata()


@router.get("/{patient_id}")
async def get_anatomical_localization(
    patient_id: str,
    seg_source: str = Query("prediction"),
    confidence_threshold: Optional[float] = Query(None, ge=0.0, le=1.0),
):
    """Runs or returns cached atlas-based anatomical localization for the active case."""
    clean_id = _validate_patient_id(patient_id)
    return AnatomicalLocalizationService.analyze_localization(
        patient_id=clean_id,
        seg_source=seg_source,
        confidence_threshold=confidence_threshold,
    )


@router.get("/{patient_id}/region-mesh/{region_id}")
async def get_anatomical_region_mesh(patient_id: str, region_id: int):
    """Returns patient-aligned 3D surface mesh for an overlapping anatomical region."""
    clean_id = _validate_patient_id(patient_id)
    return AnatomicalLocalizationService.extract_region_mesh(clean_id, region_id)


@router.get("/{patient_id}/slice-overlay")
async def get_anatomical_slice_overlay(
    patient_id: str,
    plane: str = Query("axial"),
    index: int = Query(0, ge=0),
    region_ids: Optional[str] = Query(None),
    highlighted_region_id: Optional[int] = Query(None),
    opacity: float = Query(0.45, ge=0.05, le=1.0),
):
    """Returns a transparent RGBA PNG overlay of registered anatomical regions for 2D MPR."""
    clean_id = _validate_patient_id(patient_id)
    parsed_ids = None
    if region_ids:
        parsed_ids = [int(x) for x in region_ids.split(",") if x.strip().isdigit()]

    png_bytes = AnatomicalLocalizationService.render_slice_overlay(
        patient_id=clean_id,
        plane=plane,
        index=index,
        region_ids=parsed_ids,
        highlighted_region_id=highlighted_region_id,
        opacity=opacity,
    )
    if png_bytes is None:
        raise HTTPException(status_code=404, detail="Anatomical overlay unavailable for this study.")

    return Response(
        content=png_bytes,
        media_type="image/png",
        headers={"Cache-Control": "no-store"},
    )
