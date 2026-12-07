"""Patient case information CRUD endpoints bound to authenticated Clerk user IDs."""
from datetime import date, datetime
import uuid
from typing import Literal, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator

from app.authentication.dependencies import require_authenticated_user
from app.authentication.jwt_verifier import AuthenticatedClerkUser
from app.clinical_report_export.sanitizer import sanitize_display_text
from app.database.db import (
    delete_patient_case_row,
    get_patient_case_row,
    upsert_patient_case_row,
)

router = APIRouter(prefix="/api/cases", tags=["patient-cases"])


def _sanitize_case_id(raw_id: Optional[str]) -> str:
    if not raw_id:
        return f"case_{uuid.uuid4().hex[:12]}"
    cleaned = sanitize_display_text(raw_id, max_len=128)
    if not cleaned or ".." in cleaned or "/" in cleaned or "\\" in cleaned:
        raise ValueError("Invalid case identifier.")
    return cleaned


class PatientCaseInfoRequest(BaseModel):
    case_id: Optional[str] = Field(default=None, max_len=128)
    patient_name: str = Field(..., min_length=1, max_length=120)
    patient_ref_id: str = Field(default="", max_length=64)
    patient_dob: Optional[str] = Field(default=None, max_length=32)
    patient_age: Optional[int] = Field(default=None, ge=0, le=130)
    patient_gender: Literal["Female", "Male", "Other", "Not disclosed"]
    exam_date: str = Field(default="", max_length=32)
    clinical_indication: str = Field(default="", max_length=300)
    referring_physician: str = Field(default="", max_length=120)
    clinical_notes: str = Field(default="", max_length=1000)
    consent_acknowledged: bool = Field(default=True)

    @field_validator("patient_name")
    @classmethod
    def validate_patient_name(cls, v: str) -> str:
        cleaned = sanitize_display_text(v, max_len=120)
        if not cleaned:
            raise ValueError("Patient full name is required.")
        return cleaned

    @field_validator("patient_dob", "patient_ref_id", "exam_date", "clinical_indication", "referring_physician", "clinical_notes")
    @classmethod
    def sanitize_optional_fields(cls, v: Optional[str]) -> str:
        return sanitize_display_text(v or "", max_len=1000)

    @field_validator("consent_acknowledged")
    @classmethod
    def validate_consent(cls, v: bool) -> bool:
        if not v:
            raise ValueError("Clinical authorization / consent acknowledgement is required.")
        return True


def parse_calendar_date(raw: str, label: str = "date") -> date:
    cleaned = (raw or "").strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(cleaned, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Invalid {label}. Expected DD/MM/YYYY.")


def compute_completed_age(dob: date, reference_date: date) -> int:
    return reference_date.year - dob.year - (
        (reference_date.month, reference_date.day) < (dob.month, dob.day)
    )


def _resolve_dob_and_age(payload: PatientCaseInfoRequest) -> Tuple[str, int]:
    """Validate DOB & reference date and compute age independently on the backend."""
    raw_dob = (payload.patient_dob or "").strip()
    if not raw_dob:
        if payload.patient_age is not None:
            return "", payload.patient_age
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Patient Date of Birth (DD/MM/YYYY) is required.",
        )

    try:
        dob_date = parse_calendar_date(raw_dob, label="Date of Birth")
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    today = date.today()
    if dob_date > today:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Date of Birth cannot be in the future.",
        )

    raw_exam = (payload.exam_date or "").strip()
    if raw_exam:
        try:
            ref_date = parse_calendar_date(raw_exam, label="Examination Date")
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
        if dob_date > ref_date:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Date of Birth cannot be after the Examination Date.",
            )
    else:
        ref_date = today

    calculated_age = compute_completed_age(dob_date, ref_date)
    if calculated_age < 0 or calculated_age > 130:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Calculated patient age must be between 0 and 130 years.",
        )
    return dob_date.strftime("%d/%m/%Y"), calculated_age


def _serialize_case_row(row: dict) -> dict:
    return {
        "case_id": row["case_id"],
        "owner_user_id": row["owner_user_id"],
        "patient_name": row["patient_name"],
        "patient_ref_id": row["patient_ref_id"],
        "patient_dob": row.get("patient_dob", ""),
        "patient_age": row["patient_age"],
        "patient_gender": row["patient_gender"],
        "exam_date": row["exam_date"],
        "clinical_indication": row["clinical_indication"],
        "referring_physician": row["referring_physician"],
        "clinical_notes": row["clinical_notes"],
        "consent_acknowledged": bool(row["consent_acknowledged"]),
        "analysis_status": row["analysis_status"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


@router.post("/patient-info")
async def create_or_save_patient_case_info(
    payload: PatientCaseInfoRequest,
    user: AuthenticatedClerkUser = Depends(require_authenticated_user),
):
    """Create or save patient information for an MRI case before scan upload."""
    try:
        case_id = _sanitize_case_id(payload.case_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    resolved_dob, calculated_age = _resolve_dob_and_age(payload)

    try:
        row = upsert_patient_case_row(
            {
                "case_id": case_id,
                "owner_user_id": user.user_id,
                "patient_name": payload.patient_name,
                "patient_ref_id": payload.patient_ref_id,
                "patient_dob": resolved_dob,
                "patient_age": calculated_age,
                "patient_gender": payload.patient_gender,
                "exam_date": payload.exam_date,
                "clinical_indication": payload.clinical_indication,
                "referring_physician": payload.referring_physician,
                "clinical_notes": payload.clinical_notes,
                "consent_acknowledged": payload.consent_acknowledged,
                "analysis_status": "patient_info_saved",
            }
        )
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))

    return {"status": "saved", "patient_case": _serialize_case_row(row)}


@router.get("/{case_id}/patient-info")
async def get_patient_case_info(
    case_id: str,
    user: AuthenticatedClerkUser = Depends(require_authenticated_user),
):
    """Retrieve patient information for an authorized case owned by the current user."""
    try:
        clean_id = _sanitize_case_id(case_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    row = get_patient_case_row(clean_id)
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient case record not found.")
    if row["owner_user_id"] != user.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to access this patient case.",
        )
    return {"patient_case": _serialize_case_row(row)}


@router.put("/{case_id}/patient-info")
async def update_patient_case_info(
    case_id: str,
    payload: PatientCaseInfoRequest,
    user: AuthenticatedClerkUser = Depends(require_authenticated_user),
):
    """Update patient information for an existing authorized case."""
    try:
        clean_id = _sanitize_case_id(case_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    existing = get_patient_case_row(clean_id)
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient case record not found.")
    if existing["owner_user_id"] != user.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to modify this patient case.",
        )

    resolved_dob, calculated_age = _resolve_dob_and_age(payload)

    row = upsert_patient_case_row(
        {
            "case_id": clean_id,
            "owner_user_id": user.user_id,
            "patient_name": payload.patient_name,
            "patient_ref_id": payload.patient_ref_id,
            "patient_dob": resolved_dob,
            "patient_age": calculated_age,
            "patient_gender": payload.patient_gender,
            "exam_date": payload.exam_date,
            "clinical_indication": payload.clinical_indication,
            "referring_physician": payload.referring_physician,
            "clinical_notes": payload.clinical_notes,
            "consent_acknowledged": payload.consent_acknowledged,
            "analysis_status": existing.get("analysis_status") or "patient_info_saved",
        }
    )
    return {"status": "updated", "patient_case": _serialize_case_row(row)}


@router.delete("/{case_id}/patient-info")
async def delete_patient_case_info(
    case_id: str,
    user: AuthenticatedClerkUser = Depends(require_authenticated_user),
):
    """Delete patient information for an authorized case."""
    try:
        clean_id = _sanitize_case_id(case_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    existing = get_patient_case_row(clean_id)
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient case record not found.")
    if existing["owner_user_id"] != user.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to delete this patient case.",
        )

    deleted = delete_patient_case_row(clean_id, user.user_id)
    return {"deleted": deleted, "case_id": clean_id}
