"""Pydantic schemas and strict validation for Doctor & Hospital Profile (self-reported)."""
import re
from typing import Literal, Optional
from pydantic import BaseModel, Field, field_validator, model_validator


_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")
_HTML_TAG_RE = re.compile(r"<[^>]+>")

ALLOWED_TITLES = ("", "Dr.", "Prof.", "Mr.", "Ms.")

ALLOWED_ROLES = (
    "Doctor",
    "Radiologist",
    "Neurologist",
    "Neurosurgeon",
    "Medical Researcher",
    "Healthcare Professional",
    "Professor",
    "Student",
    "Independent Researcher",
    "Other User",
    "Other",
)

CLINICAL_PRACTITIONER_ROLES = {
    "Doctor",
    "Radiologist",
    "Neurologist",
    "Neurosurgeon",
    "Healthcare Professional",
}

ALLOWED_INSTITUTION_TYPES = (
    "Government Hospital",
    "Private Hospital",
    "Medical College",
    "Research Institute",
    "University",
    "Diagnostic Centre",
    "Independent Research",
    "Other",
)


def sanitize_profile_text(
    value: Optional[str],
    field_label: str,
    min_len: int = 2,
    max_len: int = 120,
    required: bool = True,
) -> str:
    if value is None:
        if required:
            raise ValueError(f"{field_label} is required.")
        return ""
    cleaned = _CONTROL_CHARS_RE.sub("", str(value))
    cleaned = _HTML_TAG_RE.sub("", cleaned).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    if not cleaned:
        if required:
            raise ValueError(f"{field_label} is required.")
        return ""
    if len(cleaned) < min_len:
        raise ValueError(f"{field_label} must be at least {min_len} characters.")
    if len(cleaned) > max_len:
        raise ValueError(f"{field_label} must not exceed {max_len} characters.")
    return cleaned


class ClinicalProfileUpdateRequest(BaseModel):
    # Section 1: Personal Information
    title: Literal["", "Dr.", "Prof.", "Mr.", "Ms."] = Field(
        default="", description="Optional professional title (never auto-assigned)"
    )
    full_name: str = Field(..., description="Account holder full name")

    # Section 2: Professional Information
    role: str = Field(default="Medical Researcher", description="Professional role")
    designation: str = Field(..., description="Professional designation")
    specialization: str = Field(..., description="Medical specialization or field of study")
    department: str = Field(default="", description="Optional department")
    qualifications: str = Field(default="", description="Optional academic/medical qualifications")
    years_of_experience: Optional[int] = Field(default=None, ge=0, le=80)
    medical_registration_number: str = Field(default="", description="Optional self-reported registration number")

    # Section 3: Hospital & Institution Information
    institution_name: str = Field(..., description="Hospital, institution, or Independent Research")
    institution_type: str = Field(default="Research Institute", description="Institution type")
    institution_address: str = Field(default="", description="Optional street address")
    city: str = Field(default="", description="Optional city")
    state: str = Field(default="", description="Optional state / province")
    country: str = Field(default="", description="Optional country")
    postal_code: str = Field(default="", description="Optional postal code")
    institution_location: str = Field(default="", description="Formatted location summary")
    official_website: str = Field(default="", description="Optional official website URL")

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, v: str) -> str:
        return sanitize_profile_text(v, "Full name", min_len=2, max_len=100, required=True)

    @field_validator("role")
    @classmethod
    def validate_role(cls, v: str) -> str:
        cleaned = sanitize_profile_text(v, "Professional role", min_len=2, max_len=80, required=True)
        if cleaned not in ALLOWED_ROLES:
            raise ValueError("Invalid professional role selection.")
        return cleaned

    @field_validator("designation")
    @classmethod
    def validate_designation(cls, v: str) -> str:
        return sanitize_profile_text(v, "Designation", min_len=2, max_len=100, required=False)

    @field_validator("specialization")
    @classmethod
    def validate_specialization(cls, v: str) -> str:
        return sanitize_profile_text(v, "Specialization / Field of study", min_len=2, max_len=120, required=False)

    @model_validator(mode="after")
    def validate_role_conditional_fields(self) -> "ClinicalProfileUpdateRequest":
        if self.role in CLINICAL_PRACTITIONER_ROLES:
            if not self.designation or len(self.designation.strip()) < 2:
                raise ValueError("Professional designation is required for clinical roles.")
            if not self.specialization or len(self.specialization.strip()) < 2:
                raise ValueError("Medical specialization is required for clinical roles.")
        return self

    @field_validator("department")
    @classmethod
    def validate_department(cls, v: str) -> str:
        return sanitize_profile_text(v, "Department", min_len=2, max_len=120, required=False)

    @field_validator("qualifications")
    @classmethod
    def validate_qualifications(cls, v: str) -> str:
        return sanitize_profile_text(v, "Qualifications", min_len=2, max_len=150, required=False)

    @field_validator("medical_registration_number")
    @classmethod
    def validate_reg_num(cls, v: str) -> str:
        return sanitize_profile_text(v, "Medical registration number", min_len=2, max_len=80, required=False)

    @field_validator("institution_name")
    @classmethod
    def validate_institution_name(cls, v: str) -> str:
        return sanitize_profile_text(v, "Hospital / Institution name", min_len=2, max_len=150, required=True)

    @field_validator("institution_type")
    @classmethod
    def validate_institution_type(cls, v: str) -> str:
        cleaned = sanitize_profile_text(v, "Institution type", min_len=2, max_len=80, required=True)
        if cleaned not in ALLOWED_INSTITUTION_TYPES:
            raise ValueError("Invalid institution type selection.")
        return cleaned

    @field_validator("institution_address")
    @classmethod
    def validate_address(cls, v: str) -> str:
        return sanitize_profile_text(v, "Institution address", min_len=2, max_len=200, required=False)

    @field_validator("city")
    @classmethod
    def validate_city(cls, v: str) -> str:
        return sanitize_profile_text(v, "City", min_len=2, max_len=80, required=False)

    @field_validator("state")
    @classmethod
    def validate_state(cls, v: str) -> str:
        return sanitize_profile_text(v, "State", min_len=2, max_len=80, required=False)

    @field_validator("country")
    @classmethod
    def validate_country(cls, v: str) -> str:
        return sanitize_profile_text(v, "Country", min_len=2, max_len=80, required=False)

    @field_validator("postal_code")
    @classmethod
    def validate_postal_code(cls, v: str) -> str:
        return sanitize_profile_text(v, "Postal code", min_len=2, max_len=24, required=False)

    @field_validator("institution_location")
    @classmethod
    def validate_location(cls, v: str) -> str:
        return sanitize_profile_text(v, "Institution location", min_len=2, max_len=150, required=False)

    @field_validator("official_website")
    @classmethod
    def validate_website(cls, v: str) -> str:
        cleaned = sanitize_profile_text(v, "Official website", min_len=4, max_len=200, required=False)
        if cleaned and not (cleaned.startswith("http://") or cleaned.startswith("https://")):
            raise ValueError("Official website must start with http:// or https://")
        return cleaned


class ClinicalProfileResponse(BaseModel):
    user_id: str
    email: Optional[str] = None
    email_verified: bool = False
    image_url: Optional[str] = None

    title: str = ""
    full_name: str = ""
    display_name: str = ""

    role: str = ""
    designation: str = ""
    specialization: str = ""
    department: str = ""
    qualifications: str = ""
    years_of_experience: Optional[int] = None
    medical_registration_number: str = ""

    institution_name: str = ""
    institution_type: str = ""
    institution_address: str = ""
    city: str = ""
    state: str = ""
    country: str = ""
    postal_code: str = ""
    institution_location: str = ""
    official_website: str = ""
    has_hospital_logo: bool = False
    hospital_logo_url: Optional[str] = None

    is_complete: bool = False
    completion_percent: int = 0
    self_reported: bool = True
    clinically_credential_verified: bool = False
