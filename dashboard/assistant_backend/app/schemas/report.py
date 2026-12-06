"""Structured schemas for MRI analysis reports with explicit units and provenance."""

from typing import Dict, List, Optional
from pydantic import BaseModel, Field


class MeasurementValue(BaseModel):
    """A quantitative measurement with explicit unit and provenance."""

    value: Optional[float] = None
    unit: str = "cm³"
    status: str = Field(default="available", description="available | missing | uncertain")
    notes: Optional[str] = None


class TumorDimensions(BaseModel):
    """3D bounding dimensions of the segmented region."""

    length_mm: Optional[float] = None
    width_mm: Optional[float] = None
    height_mm: Optional[float] = None
    unit: str = "mm"
    status: str = "available"


class SubregionMeasurements(BaseModel):
    """BraTS-style tumor subregion measurements."""

    whole_tumor: Optional[MeasurementValue] = None
    tumor_core: Optional[MeasurementValue] = None
    enhancing_tumor: Optional[MeasurementValue] = None


class ClassificationResult(BaseModel):
    """Model-generated classification output with confidence and limitations."""

    predicted_label: Optional[str] = None
    confidence_score: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    model_name: str = "EfficientNet-B0 (Provisional)"
    limitations: str = (
        "AI classification is an automated research/screening aid and does not "
        "constitute a confirmed histopathological or clinical diagnosis."
    )
    status: str = "available"


class AnatomicalLocalization(BaseModel):
    """Anatomical location and affected brain structures."""

    primary_location: Optional[str] = None
    hemisphere: Optional[str] = None
    affected_regions: List[str] = Field(default_factory=list)
    localization_confidence: Optional[str] = None
    status: str = "available"


class SegmentationMetrics(BaseModel):
    """Quality or uncertainty metrics if provided by the segmentation pipeline."""

    dice_estimate: Optional[float] = None
    uncertainty_score: Optional[float] = None
    uncertainty_notes: Optional[str] = None
    model_name: str = "UNETR (Provisional)"


class PatientReport(BaseModel):
    """Canonical patient MRI analysis report schema (v1.0)."""

    schema_version: str = "1.0.0"
    report_id: str
    case_id: str
    authorized_user_ids: List[str] = Field(default_factory=list)
    analysis_status: str = Field(
        default="completed",
        description="completed | pending | processing | failed | deleted",
    )
    report_valid: bool = True
    is_synthetic: bool = Field(
        default=True,
        description="True for synthetic demonstration fixtures; False for real clinical/research reports.",
    )
    provenance_label: str = "SYNTHETIC_DEMONSTRATION_REPORT"

    # Patient metadata (kept strictly inside trusted local backend)
    patient_name: Optional[str] = None
    patient_age: Optional[int] = None
    patient_sex: Optional[str] = None
    patient_ref_id: Optional[str] = None
    analysis_date: Optional[str] = None
    clinical_indication: Optional[str] = None
    referring_physician: Optional[str] = None
    clinical_notes: Optional[str] = None
    modality: str = "Multimodal MRI (T1, T1ce, T2, FLAIR)"

    # Measurements & Findings
    total_tumor_volume: Optional[MeasurementValue] = None
    tumor_dimensions: Optional[TumorDimensions] = None
    subregions: Optional[SubregionMeasurements] = None
    anatomical_localization: Optional[AnatomicalLocalization] = None
    classification: Optional[ClassificationResult] = None
    segmentation_metrics: Optional[SegmentationMetrics] = None

    existing_summary: Optional[str] = None
    missing_fields: List[str] = Field(default_factory=list)
    metadata: Dict[str, str] = Field(default_factory=dict)
