"""
Protected server-authorized clinical report export routes (PDF Download & Print authorization).
- Enforces valid Clerk JWT session
- Enforces completed professional profile (fetched from Clerk by verified user_id)
- Enforces session/case isolation for uploaded live sessions
- Validates temporary patient details without storing, logging, or caching them
"""
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.authentication.dependencies import require_authenticated_user
from app.authentication.jwt_verifier import AuthenticatedClerkUser
from app.authentication.ownership import verify_case_ownership
from app.profile.service import extract_profile_from_clerk_user
from app.services.tumor_burden_service import TumorBurdenService
from app.clinical_report_export.pdf_service import generate_clinical_report_pdf_bytes
from app.clinical_report_export.schemas import PatientReportDetails, ProtectedReportExportRequest
from app.database.db import get_patient_case_row

router = APIRouter(prefix="/api/reports/export", tags=["Protected Clinical Report Export"])


def _authorize_and_load_burden(req: ProtectedReportExportRequest, user: AuthenticatedClerkUser):
    profile = extract_profile_from_clerk_user(user)
    if not profile.is_complete:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Professional profile must be completed before exporting clinical reports.",
        )

    verify_case_ownership(req.patient_id, user, allow_brats_public=True, allow_admin=False)
    resolved_details = req.patient_details
    if resolved_details is None:
        case_row = get_patient_case_row(req.patient_id)
        if not case_row:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Patient information must be saved for this case before exporting clinical reports.",
            )
        if case_row["owner_user_id"] != user.user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not authorized to access patient information for this case.",
            )
        resolved_details = PatientReportDetails(
            patient_name=case_row["patient_name"],
            patient_age=case_row["patient_age"],
            patient_gender=case_row["patient_gender"],
        )

    burden_data = TumorBurdenService.analyze_tumor_burden(
        req.patient_id,
        seg_source=req.seg_source,
    )
    if not burden_data.get("success", False):
        err = burden_data.get("error", "Unable to load case volumetric data.")
        code = status.HTTP_404_NOT_FOUND if ("unavailable" in err or "not found" in err) else status.HTTP_400_BAD_REQUEST
        raise HTTPException(status_code=code, detail=err)

    return profile, burden_data, resolved_details


@router.post("/authorize-print")
def authorize_clinical_report_print(
    req: ProtectedReportExportRequest,
    response: Response,
    user: AuthenticatedClerkUser = Depends(require_authenticated_user),
):
    profile, burden_data, patient_details = _authorize_and_load_burden(req, user)
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, private"
    response.headers["Pragma"] = "no-cache"

    return {
        "authorized": True,
        "generated_at": generated_at,
        "patient_details": {
            "patient_name": patient_details.patient_name,
            "patient_age": patient_details.patient_age,
            "patient_gender": patient_details.patient_gender,
        },
        "prepared_by": {
            "title": profile.title,
            "full_name": profile.display_name or profile.full_name,
            "role": profile.role,
            "designation": profile.designation,
            "specialization": profile.specialization,
            "department": profile.department,
            "qualifications": profile.qualifications,
            "medical_registration_number": profile.medical_registration_number,
            "institution_name": profile.institution_name,
            "institution_location": profile.institution_location,
            "has_hospital_logo": profile.has_hospital_logo,
            "self_reported": True,
        },
        "case_id": req.patient_id,
        "seg_source": req.seg_source,
        "has_burden_data": bool(burden_data.get("success")),
    }


@router.post("/pdf")
def export_clinical_report_pdf(
    req: ProtectedReportExportRequest,
    user: AuthenticatedClerkUser = Depends(require_authenticated_user),
):
    profile, burden_data, patient_details = _authorize_and_load_burden(req, user)
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    localization_data = None
    try:
        from app.anatomical_localization.localization_service import AnatomicalLocalizationService

        loc = AnatomicalLocalizationService.analyze_localization(
            req.patient_id,
            seg_source=req.seg_source,
        )
        if loc.get("success") and loc.get("reliable") and loc.get("has_tumor"):
            localization_data = loc
    except Exception:
        localization_data = None

    pdf_bytes = generate_clinical_report_pdf_bytes(
        patient_id=req.patient_id,
        seg_source=req.seg_source,
        burden_data=burden_data,
        profile=profile,
        patient_details=patient_details,
        generated_at_iso=generated_at,
        modality=req.modality,
        localization_data=localization_data,
    )

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": 'attachment; filename="neuro-resonence-clinical-report.pdf"',
            "Cache-Control": "no-store, no-cache, must-revalidate, private",
            "Pragma": "no-cache",
        },
    )
