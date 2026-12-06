"""Backend-authorized Doctor & Hospital Profile API routes."""
from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status

from app.authentication.dependencies import require_authenticated_user
from app.authentication.jwt_verifier import AuthenticatedClerkUser
from app.profile.schemas import ClinicalProfileResponse, ClinicalProfileUpdateRequest
from app.profile.service import (
    delete_hospital_logo_file,
    delete_profile_for_user,
    extract_profile_from_clerk_user,
    get_hospital_logo_path,
    save_hospital_logo_file,
    update_clerk_clinical_profile,
)

router = APIRouter(prefix="/api/profile", tags=["Doctor & Hospital Profile"])


@router.get("/me", response_model=ClinicalProfileResponse)
def get_my_profile(
    response: Response,
    user: AuthenticatedClerkUser = Depends(require_authenticated_user),
):
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, private"
    return extract_profile_from_clerk_user(user)


@router.put("/me", response_model=ClinicalProfileResponse)
def update_my_profile(
    payload: ClinicalProfileUpdateRequest,
    response: Response,
    user: AuthenticatedClerkUser = Depends(require_authenticated_user),
):
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, private"
    return update_clerk_clinical_profile(user, payload)


@router.delete("/me")
def delete_my_profile(
    response: Response,
    user: AuthenticatedClerkUser = Depends(require_authenticated_user),
):
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, private"
    return delete_profile_for_user(user)


@router.post("/hospital-logo")
async def upload_hospital_logo(
    response: Response,
    file: UploadFile = File(...),
    user: AuthenticatedClerkUser = Depends(require_authenticated_user),
):
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, private"
    return await save_hospital_logo_file(user, file)


@router.get("/hospital-logo")
def get_hospital_logo(
    user: AuthenticatedClerkUser = Depends(require_authenticated_user),
):
    logo_path = get_hospital_logo_path(user.user_id)
    if not logo_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No hospital logo uploaded.")
    return Response(
        content=logo_path.read_bytes(),
        media_type="image/png",
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate, private",
            "Pragma": "no-cache",
        },
    )


@router.delete("/hospital-logo")
def remove_hospital_logo(
    response: Response,
    user: AuthenticatedClerkUser = Depends(require_authenticated_user),
):
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, private"
    return delete_hospital_logo_file(user)
