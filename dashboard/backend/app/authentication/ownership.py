"""
Persistent session ownership and case-level access control for NeuroSeg 3D.
Stores session owner metadata on disk alongside the session directory so ownership
survives backend restarts and cannot be claimed first-come-first-served.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Optional

from fastapi import HTTPException, status

from app.authentication.config import is_research_dataset_browsing_enabled
from app.authentication.dependencies import is_admin_user
from app.authentication.jwt_verifier import AuthenticatedClerkUser
from app.utils.nifti_utils import (
    get_session_dir,
    resolve_session_file,
    sanitize_filename,
)

SESSION_META_FILENAME = "session_meta.json"
_OWNERSHIP_LOCK = Lock()


def is_brats_benchmark_case(patient_id: str) -> bool:
    """Returns True for shared BraTS research cohort subjects."""
    return str(patient_id or "").startswith("BraTS")


def record_session_owner(
    session_id: str,
    owner_user_id: str,
    source_type: str = "upload",
) -> Path:
    """
    Persists verified owner identity at session creation/upload/preload time.
    Never overwrites an existing owner binding.
    """
    clean_id = sanitize_filename(session_id)
    if not owner_user_id or not str(owner_user_id).strip():
        raise ValueError("Cannot record session ownership without an authenticated user ID.")

    session_dir = get_session_dir(clean_id)
    meta_path = session_dir / SESSION_META_FILENAME

    with _OWNERSHIP_LOCK:
        if meta_path.exists():
            try:
                existing = json.loads(meta_path.read_text(encoding="utf-8"))
                existing_owner = existing.get("owner_user_id")
                if existing_owner and existing_owner != owner_user_id:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Session ownership is already bound to another user.",
                    )
                if existing_owner == owner_user_id:
                    return meta_path
            except HTTPException:
                raise
            except Exception:
                pass

        payload = {
            "session_id": clean_id,
            "owner_user_id": str(owner_user_id).strip(),
            "source_type": source_type,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        tmp_path = session_dir / f".{SESSION_META_FILENAME}.tmp"
        tmp_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        os.replace(tmp_path, meta_path)
        return meta_path


def get_session_owner(session_id: str) -> Optional[str]:
    """Reads persisted owner_user_id from session_meta.json across runtime dirs."""
    clean_id = sanitize_filename(session_id)
    meta_path = resolve_session_file(clean_id, SESSION_META_FILENAME)
    if meta_path is None or not meta_path.exists():
        return None
    try:
        data = json.loads(meta_path.read_text(encoding="utf-8"))
        owner = str(data.get("owner_user_id") or "").strip()
        return owner or None
    except Exception:
        return None


def verify_case_ownership(
    patient_id: str,
    user: AuthenticatedClerkUser,
    *,
    allow_brats_public: bool = True,
    allow_admin: bool = False,
) -> None:
    """
    Verifies that the authenticated user is authorized to access/modify the case.
    - Shared BraTS benchmark cases are accessible when allow_brats_public=True.
    - Private uploaded/preloaded sessions require persisted ownership matching user.user_id.
    - Legacy sessions without ownership metadata are NEVER auto-claimed by first requester.
    """
    clean_id = sanitize_filename(patient_id)
    if allow_brats_public and is_research_dataset_browsing_enabled() and is_brats_benchmark_case(clean_id):
        return

    if allow_admin and is_admin_user(user):
        return

    owner = get_session_owner(clean_id)
    if owner is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: session ownership could not be verified.",
        )
    if owner != user.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: this analysis session belongs to another authenticated user.",
        )
