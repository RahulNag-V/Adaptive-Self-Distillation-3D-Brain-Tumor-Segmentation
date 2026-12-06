"""Request/response schemas for protected clinical report export."""
from typing import Literal, Optional
from pydantic import BaseModel, Field, field_validator

from app.clinical_report_export.sanitizer import sanitize_display_text


ALLOWED_GENDERS = ("Female", "Male", "Other", "Not disclosed")


class PatientReportDetails(BaseModel):
    patient_name: str = Field(..., description="Patient full name (temporary in-memory only)")
    patient_age: int = Field(..., ge=0, le=130, description="Patient age in years (0-130)")
    patient_gender: Literal["Female", "Male", "Other", "Not disclosed"] = Field(
        ..., description="Patient gender selection"
    )

    @field_validator("patient_name")
    @classmethod
    def validate_patient_name(cls, v: str) -> str:
        cleaned = sanitize_display_text(v, max_len=120)
        if not cleaned:
            raise ValueError("Patient full name is required.")
        return cleaned


class ProtectedReportExportRequest(BaseModel):
    patient_id: str = Field(..., min_length=1, max_length=128)
    seg_source: Literal["ground_truth", "prediction", "corrected"] = "prediction"
    modality: Literal["flair", "t1", "t1ce", "t2"] = "flair"
    patient_details: Optional[PatientReportDetails] = None

    @field_validator("patient_id")
    @classmethod
    def validate_patient_id(cls, v: str) -> str:
        cleaned = sanitize_display_text(v, max_len=128)
        if not cleaned or ".." in cleaned or "/" in cleaned or "\\" in cleaned:
            raise ValueError("Invalid case or subject identifier.")
        return cleaned
