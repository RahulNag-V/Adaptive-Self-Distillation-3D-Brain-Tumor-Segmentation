"""Public authentication configuration status route (never exposes secrets)."""
from fastapi import APIRouter
from app.authentication.config import is_clerk_configured

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.get("/status")
def get_auth_status():
    return {
        "configured": is_clerk_configured(),
        "provider": "clerk",
        "auth_required_for_ai_tools": False,
        "protected_actions": [
            "clinical_report_pdf_download",
            "clinical_report_print",
        ],
    }
