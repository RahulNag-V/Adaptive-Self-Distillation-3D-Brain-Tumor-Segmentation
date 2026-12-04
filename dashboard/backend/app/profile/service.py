"""
Backend-authorized Doctor & Hospital Profile service backed by Clerk user public_metadata
and account-isolated local storage for optional hospital logos (no Base64 blobs in Clerk).
Never stores patient data, MRI records, or clinical reports in Clerk.
"""
import hashlib
import io
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional
import httpx
from fastapi import HTTPException, UploadFile, status
from PIL import Image, UnidentifiedImageError

from app.authentication.config import get_clerk_api_base, get_clerk_secret_key
from app.authentication.jwt_verifier import AuthenticatedClerkUser
from app.config.storage import get_runtime_root_dir
from app.profile.schemas import ClinicalProfileResponse, ClinicalProfileUpdateRequest


REQUIRED_PROFILE_FIELDS = (
    "full_name",
    "role",
    "designation",
    "specialization",
    "institution_name",
    "institution_type",
    "institution_location",
)

MAX_LOGO_BYTES = 1024 * 1024  # 1 MiB


def get_hospital_logo_path(user_id: str) -> Path:
    logos_dir = get_runtime_root_dir() / "hospital_logos"
    logos_dir.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(user_id.encode("utf-8")).hexdigest()[:32]
    return logos_dir / f"{digest}.png"


def _compose_location(
    explicit_location: str,
    city: str,
    state: str,
    country: str,
) -> str:
    parts = [p for p in (city, state, country) if p]
    if parts:
        return ", ".join(parts)
    return explicit_location


def extract_profile_from_clerk_user(user: AuthenticatedClerkUser) -> ClinicalProfileResponse:
    public_meta = user.raw_user.get("public_metadata") or {}
    stored = public_meta.get("clinical_profile") or {}

    title = str(stored.get("title") or "").strip()
    full_name = str(stored.get("full_name") or user.full_name or "").strip()
    display_name = f"{title} {full_name}".strip() if title else full_name

    role = str(stored.get("role") or "").strip()
    designation = str(stored.get("designation") or "").strip()
    # Backward compatibility: if legacy profile had designation without role, infer role cleanly as designation
    if not role and designation:
        role = designation

    specialization = str(stored.get("specialization") or "").strip()
    department = str(stored.get("department") or "").strip()
    qualifications = str(stored.get("qualifications") or "").strip()
    exp_raw = stored.get("years_of_experience")
    years_of_experience: Optional[int] = None
    if exp_raw is not None and str(exp_raw).strip() != "":
        try:
            years_of_experience = int(exp_raw)
        except (TypeError, ValueError):
            years_of_experience = None
    medical_registration_number = str(stored.get("medical_registration_number") or "").strip()

    institution_name = str(stored.get("institution_name") or "").strip()
    institution_type = str(stored.get("institution_type") or "").strip()
    if not institution_type and institution_name:
        institution_type = "Independent Research" if "not affiliated" in institution_name.lower() else "Research Institute"

    institution_address = str(stored.get("institution_address") or "").strip()
    city = str(stored.get("city") or "").strip()
    state = str(stored.get("state") or "").strip()
    country = str(stored.get("country") or "").strip()
    postal_code = str(stored.get("postal_code") or "").strip()
    institution_location = _compose_location(
        str(stored.get("institution_location") or "").strip(),
        city,
        state,
        country,
    )
    official_website = str(stored.get("official_website") or "").strip()

    logo_path = get_hospital_logo_path(user.user_id)
    has_hospital_logo = logo_path.exists() and logo_path.is_file()

    values = {
        "full_name": full_name,
        "role": role,
        "designation": designation,
        "specialization": specialization,
        "institution_name": institution_name,
        "institution_type": institution_type,
        "institution_location": institution_location,
    }
    filled = sum(1 for key in REQUIRED_PROFILE_FIELDS if len(values[key]) >= 2)
    is_complete = filled == len(REQUIRED_PROFILE_FIELDS)
    completion_percent = int(round((filled / len(REQUIRED_PROFILE_FIELDS)) * 100))

    return ClinicalProfileResponse(
        user_id=user.user_id,
        email=user.email,
        email_verified=user.email_verified,
        image_url=user.image_url,
        title=title,
        full_name=full_name,
        display_name=display_name,
        role=role,
        designation=designation,
        specialization=specialization,
        department=department,
        qualifications=qualifications,
        years_of_experience=years_of_experience,
        medical_registration_number=medical_registration_number,
        institution_name=institution_name,
        institution_type=institution_type,
        institution_address=institution_address,
        city=city,
        state=state,
        country=country,
        postal_code=postal_code,
        institution_location=institution_location,
        official_website=official_website,
        has_hospital_logo=has_hospital_logo,
        hospital_logo_url="/api/profile/hospital-logo" if has_hospital_logo else None,
        is_complete=is_complete,
        completion_percent=completion_percent,
        self_reported=True,
        clinically_credential_verified=False,
    )


def update_clerk_clinical_profile(
    user: AuthenticatedClerkUser,
    payload: ClinicalProfileUpdateRequest,
) -> ClinicalProfileResponse:
    secret_key = get_clerk_secret_key()
    if not secret_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Clerk backend secret key is not configured.",
        )

    composed_location = _compose_location(
        payload.institution_location,
        payload.city,
        payload.state,
        payload.country,
    )
    if len(composed_location) < 2:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Please provide a city/country or institution location.",
        )

    logo_exists = get_hospital_logo_path(user.user_id).exists()
    existing_public = dict(user.raw_user.get("public_metadata") or {})
    existing_public["clinical_profile"] = {
        "title": payload.title,
        "full_name": payload.full_name,
        "role": payload.role,
        "designation": payload.designation,
        "specialization": payload.specialization,
        "department": payload.department,
        "qualifications": payload.qualifications,
        "years_of_experience": payload.years_of_experience,
        "medical_registration_number": payload.medical_registration_number,
        "institution_name": payload.institution_name,
        "institution_type": payload.institution_type,
        "institution_address": payload.institution_address,
        "city": payload.city,
        "state": payload.state,
        "country": payload.country,
        "postal_code": payload.postal_code,
        "institution_location": composed_location,
        "official_website": payload.official_website,
        "has_hospital_logo": logo_exists,
        "self_reported": True,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }

    url = f"{get_clerk_api_base()}/users/{user.user_id}/metadata"
    try:
        resp = httpx.patch(
            url,
            headers={
                "Authorization": f"Bearer {secret_key}",
                "Content-Type": "application/json",
            },
            json={"public_metadata": existing_public},
            timeout=10.0,
        )
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to persist profile update to Clerk.",
        ) from exc

    if resp.status_code >= 400:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to save professional profile to Clerk.",
        )

    updated_raw: Dict[str, Any] = resp.json()
    refreshed_user = AuthenticatedClerkUser(
        user_id=user.user_id,
        session_id=user.session_id,
        email=user.email,
        email_verified=user.email_verified,
        full_name=user.full_name,
        image_url=user.image_url,
        raw_user=updated_raw,
    )
    return extract_profile_from_clerk_user(refreshed_user)


async def save_hospital_logo_file(user: AuthenticatedClerkUser, upload: UploadFile) -> Dict[str, Any]:
    raw_bytes = await upload.read()
    if not raw_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded logo file is empty.")
    if len(raw_bytes) > MAX_LOGO_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Hospital logo must be 1 MiB or smaller.",
        )

    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            fmt = (img.format or "").upper()
            if fmt not in ("PNG", "JPEG", "JPG", "WEBP"):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Unsupported logo format. Allowed formats: PNG, JPG, WEBP.",
                )
            rgba = img.convert("RGBA")
            rgba.thumbnail((512, 512))
            out_buf = io.BytesIO()
            rgba.save(out_buf, format="PNG", optimize=True)
            clean_png = out_buf.getvalue()
    except HTTPException:
        raise
    except (UnidentifiedImageError, OSError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or corrupted image file.",
        ) from exc

    dest = get_hospital_logo_path(user.user_id)
    dest.write_bytes(clean_png)
    return {
        "has_hospital_logo": True,
        "hospital_logo_url": "/api/profile/hospital-logo",
        "size_bytes": len(clean_png),
    }


def delete_hospital_logo_file(user: AuthenticatedClerkUser) -> Dict[str, Any]:
    dest = get_hospital_logo_path(user.user_id)
    if dest.exists():
        dest.unlink()
    return {
        "has_hospital_logo": False,
        "hospital_logo_url": None,
    }
