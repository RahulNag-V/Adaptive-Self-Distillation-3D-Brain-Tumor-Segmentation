"""
NIfTI utility and security functions for NeuroSeg 3D.
Enforces strict file validation, path traversal defense, and session isolation.
"""
import json
import logging
import os
import re
import shutil
import time
from contextlib import contextmanager
from pathlib import Path
from threading import Lock
from typing import Tuple, List, Dict, Optional, Any, Set
import nibabel as nib
import numpy as np

from app.config.storage import (
    get_legacy_sessions_dir,
    get_outputs_dir,
    get_temp_dir,
    get_uploads_dir,
)

ALLOWED_EXTENSIONS = (".nii", ".nii.gz", ".dcm", ".zip")
DISALLOWED_EXTENSIONS = (
    ".exe", ".bat", ".cmd", ".sh", ".py", ".bin", ".dll", ".so",
    ".vbs", ".ps1", ".jar", ".msi", ".scr", ".com"
)
MAX_FILE_SIZE = 500 * 1024 * 1024  # 500 MB per file limit

# Base runtime upload directory (defaults to C:\NeuroResonenceAI\uploads via .env)
BASE_RUNTIME_DIR = get_uploads_dir()


def sanitize_filename(filename: str) -> str:
    """
    Sanitize filename against path traversal and dangerous characters.
    """
    clean_name = os.path.basename(filename)
    clean_name = re.sub(r'[\/\\:\*\?"<>\|\x00]', '_', clean_name)
    return clean_name


def validate_file_security(filename: str, file_size: int = 0) -> Tuple[bool, str]:
    """
    Validates file extension and ensures no executable or malicious files are accepted.
    """
    lower_name = filename.lower()

    for bad_ext in DISALLOWED_EXTENSIONS:
        if lower_name.endswith(bad_ext):
            return False, f"Dangerous or executable file extension detected: {bad_ext}"

    has_valid_ext = any(lower_name.endswith(ext) for ext in ALLOWED_EXTENSIONS)
    if not has_valid_ext:
        return False, f"File must be a medical image (.nii, .nii.gz, .dcm) or DICOM archive (.zip). Received: {filename}"

    if file_size > MAX_FILE_SIZE:
        return False, f"File size exceeds allowable limit (500 MB): {file_size / (1024*1024):.1f} MB"

    return True, "Valid"


def get_session_dir(session_id: str) -> Path:
    """
    Returns the writable upload/session input directory on C: runtime storage, ensuring it exists.
    """
    session_clean = sanitize_filename(session_id)
    session_dir = get_uploads_dir() / session_clean
    session_dir.mkdir(parents=True, exist_ok=True)
    return session_dir


def get_output_session_dir(session_id: str) -> Path:
    """
    Returns the writable output/prediction session directory on C: runtime storage, ensuring it exists.
    """
    session_clean = sanitize_filename(session_id)
    out_dir = get_outputs_dir() / session_clean
    out_dir.mkdir(parents=True, exist_ok=True)
    return out_dir


def get_temp_session_dir(session_id: str) -> Path:
    """
    Returns a temporary staging directory on C:/NeuroResonenceAI/temp for transient uploads/DICOM extraction.
    """
    session_clean = sanitize_filename(session_id)
    tmp_dir = get_temp_dir() / session_clean
    tmp_dir.mkdir(parents=True, exist_ok=True)
    return tmp_dir


def resolve_session_input_dir(session_id: str) -> Optional[Path]:
    """
    Resolves an existing session input directory from C: uploads first,
    then legacy D: runtime sessions (read-only backward compatibility).
    """
    session_clean = sanitize_filename(session_id)
    for base in (get_uploads_dir(), get_legacy_sessions_dir()):
        cand = base / session_clean
        if cand.exists() and cand.is_dir():
            return cand
    return None


def resolve_session_output_dir(session_id: str) -> Optional[Path]:
    """
    Resolves an existing session output directory from C: outputs first,
    then C: uploads, then legacy D: runtime sessions (read-only compatibility).
    """
    session_clean = sanitize_filename(session_id)
    for base in (get_outputs_dir(), get_uploads_dir(), get_legacy_sessions_dir()):
        cand = base / session_clean
        if cand.exists() and cand.is_dir():
            return cand
    return None


def resolve_session_file(session_id: str, filename: str) -> Optional[Path]:
    """
    Resolves a specific session file (prediction, probabilities, result.json, or input modality)
    across C: outputs, C: uploads, and read-only legacy D: sessions.
    """
    session_clean = sanitize_filename(session_id)
    file_clean = sanitize_filename(filename)
    for base in (get_outputs_dir(), get_uploads_dir(), get_legacy_sessions_dir()):
        cand = base / session_clean / file_clean
        if cand.exists() and cand.is_file():
            return cand
    return None


def cleanup_session_dir(session_id: str) -> None:
    """
    Safely removes C: runtime upload, output, and temp folders for a session.
    Legacy D: backup/pre-integration sessions are never deleted.
    """
    session_clean = sanitize_filename(session_id)
    for base in (get_uploads_dir(), get_outputs_dir(), get_temp_dir()):
        session_dir = base / session_clean
        if session_dir.exists() and session_dir.is_dir():
            try:
                shutil.rmtree(session_dir)
            except Exception:
                pass


def inspect_nifti_file(file_path: Path) -> Dict[str, Any]:
    """
    Loads and inspects a single NIfTI file: verifies readable, shape, zooms, affine, and NaN/Inf absence.
    """
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    try:
        nii = nib.load(str(file_path))
    except Exception as e:
        raise ValueError(f"Unable to read NIfTI file {file_path.name}: {str(e)}")

    shape = list(nii.shape)
    header = nii.header
    zooms = [float(z) for z in header.get_zooms()[:3]]
    affine = nii.affine

    if affine is None or not isinstance(affine, np.ndarray) or affine.shape != (4, 4):
        raise ValueError(f"Invalid affine matrix in {file_path.name}")

    # Inspect a subsample or fast check for NaN/Inf
    data_arr = nii.get_fdata(dtype=np.float32)
    if np.isnan(data_arr).any():
        raise ValueError(f"Corrupt scan: NaN values detected in {file_path.name}")
    if np.isinf(data_arr).any():
        raise ValueError(f"Corrupt scan: Infinite values detected in {file_path.name}")

    return {
        "shape": shape,
        "zooms": zooms,
        "affine": affine,
        "dtype": str(header.get_data_dtype()),
        "header": header
    }


def verify_modality_compatibility(modality_files: Dict[str, Path]) -> Tuple[bool, List[str], Dict[str, Any]]:
    """
    Verifies that the 4 required modalities:
    - FLAIR, T1, T1ce, T2 exist
    - have identical spatial shapes
    - have valid affines
    - have compatible headers
    """
    required = ["FLAIR", "T1", "T1ce", "T2"]
    missing = [m for m in required if m not in modality_files or not modality_files[m].exists()]
    notes: List[str] = []

    if missing:
        notes.append(f"Missing required sequence(s): {', '.join(missing)}")

    inspections: Dict[str, Any] = {}
    reference_shape = None
    reference_zooms = None

    for mod in required:
        if mod in missing:
            continue
        path = modality_files[mod]
        try:
            info = inspect_nifti_file(path)
            inspections[mod] = info
            if reference_shape is None:
                reference_shape = info["shape"]
                reference_zooms = info["zooms"]
            else:
                if info["shape"] != reference_shape:
                    notes.append(f"Dimension mismatch: {mod} shape {info['shape']} != {reference_shape}")
        except Exception as e:
            notes.append(f"Error inspecting {mod}: {str(e)}")

    is_valid = len(missing) == 0 and len(notes) == 0 and len(inspections) == 4
    meta = {
        "reference_shape": reference_shape,
        "reference_zooms": reference_zooms,
        "inspections": inspections,
        "present_modalities": list(inspections.keys()),
        "missing_modalities": missing,
    }
    return is_valid, notes, meta


_RETENTION_LOGGER = logging.getLogger("neuroseg3d.retention")
_ACTIVE_SESSIONS_LOCK = Lock()
_ACTIVE_SESSIONS: Set[str] = set()
DEFAULT_SESSION_RETENTION_HOURS = 24.0


def get_session_retention_hours() -> float:
    raw = os.getenv("SESSION_RETENTION_HOURS", str(DEFAULT_SESSION_RETENTION_HOURS)).strip()
    try:
        val = float(raw)
        return val if val > 0 else DEFAULT_SESSION_RETENTION_HOURS
    except ValueError:
        return DEFAULT_SESSION_RETENTION_HOURS


@contextmanager
def active_session_guard(session_id: str):
    """Marks a session ID as actively in use to prevent concurrent TTL cleanup."""
    clean_id = sanitize_filename(session_id)
    with _ACTIVE_SESSIONS_LOCK:
        _ACTIVE_SESSIONS.add(clean_id)
    try:
        yield
    finally:
        with _ACTIVE_SESSIONS_LOCK:
            _ACTIVE_SESSIONS.discard(clean_id)


def _is_session_active(session_id: str) -> bool:
    clean_id = sanitize_filename(session_id)
    with _ACTIVE_SESSIONS_LOCK:
        return clean_id in _ACTIVE_SESSIONS


def _dir_latest_mtime(path: Path) -> float:
    latest = path.stat().st_mtime
    try:
        for child in path.rglob("*"):
            if child.is_symlink():
                continue
            try:
                latest = max(latest, child.stat().st_mtime)
            except OSError:
                continue
    except OSError:
        pass
    return latest


def cleanup_expired_runtime_sessions(
    ttl_hours: Optional[float] = None,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """
    Applies the configurable TTL retention policy strictly to authorized C: temporary runtime directories
    (uploads, outputs, temp). Never follows symlinks, never touches legacy D: sessions, datasets,
    checkpoints, reports, or user-saved annotations.
    Historical sessions without session_meta.json are inventoried only and never auto-deleted.
    """
    effective_ttl = ttl_hours if (ttl_hours is not None and ttl_hours > 0) else get_session_retention_hours()
    cutoff_ts = time.time() - (effective_ttl * 3600.0)

    authorized_roots = {
        "uploads": get_uploads_dir().resolve(),
        "outputs": get_outputs_dir().resolve(),
        "temp": get_temp_dir().resolve(),
    }

    report: Dict[str, Any] = {
        "ttl_hours": effective_ttl,
        "dry_run": dry_run,
        "deleted": [],
        "would_delete": [],
        "skipped_active": [],
        "historical_unowned": [],
        "errors": [],
    }

    for area_name, root_dir in authorized_roots.items():
        if not root_dir.exists() or not root_dir.is_dir() or root_dir.is_symlink():
            continue
        try:
            entries = list(root_dir.iterdir())
        except OSError as exc:
            report["errors"].append(f"{area_name}: unable to list directory ({type(exc).__name__})")
            continue

        for entry in entries:
            try:
                if entry.is_symlink() or not entry.is_dir():
                    continue
                resolved = entry.resolve()
                if root_dir not in resolved.parents:
                    continue

                sid = entry.name
                if _is_session_active(sid):
                    report["skipped_active"].append(f"{area_name}/{sid}")
                    continue

                # Check across uploads/outputs for session_meta.json to distinguish ephemeral owned sessions
                has_meta = (
                    (authorized_roots["uploads"] / sid / "session_meta.json").exists()
                    or (authorized_roots["outputs"] / sid / "session_meta.json").exists()
                )
                is_temp_area = area_name == "temp"

                latest_mtime = _dir_latest_mtime(resolved)
                if latest_mtime >= cutoff_ts:
                    continue

                if not has_meta and not is_temp_area:
                    report["historical_unowned"].append(f"{area_name}/{sid}")
                    continue

                if dry_run:
                    report["would_delete"].append(f"{area_name}/{sid}")
                else:
                    shutil.rmtree(resolved)
                    report["deleted"].append(f"{area_name}/{sid}")
            except Exception as exc:
                report["errors"].append(f"{area_name}/{entry.name}: {type(exc).__name__}")

    if not dry_run and report["deleted"]:
        _RETENTION_LOGGER.info(
            "Runtime retention cleanup removed %d expired temporary session directories (ttl=%.1fh).",
            len(report["deleted"]),
            effective_ttl,
        )
    return report
