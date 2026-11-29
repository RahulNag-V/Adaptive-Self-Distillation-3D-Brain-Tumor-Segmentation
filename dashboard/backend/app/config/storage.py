"""
Centralized three-drive storage, environment, integrity, and split configuration
for Neuro Resonence AI backend.

Drives:
- D: Application code, frontend/backend, .venv, classifier checkpoint, local repo assets
- N: External trained Stage 3 checkpoint, deployment package, reports, external datasets (read-only)
- C: Ephemeral & persistent runtime storage (uploads, outputs, temp, logs, backups, adaptive HITL)
"""
from __future__ import annotations

import hashlib
import logging
import os
from pathlib import Path
from typing import Any, Dict, Optional, Set, Tuple

logger = logging.getLogger("neuroseg3d.storage")

BACKEND_DIR = Path(__file__).resolve().parents[2]
DEFAULT_PROJECT_ROOT = BACKEND_DIR.parent.parent
DEFAULT_ENV_FILE = BACKEND_DIR / ".env"

VERIFIED_STAGE3_STATS: Dict[str, Any] = {
    "model_id": "unetr-adaptive-stage3-ep8",
    "model_name": "Adaptive Self-Distillation UNETR (Stage 3, Epoch 8)",
    "version": "stage3-epoch8",
    "selected_stage": 3,
    "selected_epoch": 8,
    "checkpoint_filename": "neuro_resonence_final.pth",
    "checkpoint_key": "student_state_dict",
    "architecture": "UNETR",
    "input_channels": 4,
    "output_classes": 4,
    "modalities": ["FLAIR", "T1", "T1ce", "T2"],
    "roi_size": [96, 96, 96],
    "sw_batch_size": 1,
    "overlap": 0.25,
    "state_tensors": 194,
    "state_elements": 102240836,
    "model_size_mib": 390.10,
    "unique_training_patients": 1151,
    "validation_patients": 100,
    "additional_training_epochs": 30,
    "independent_test_completed": False,
    "research_use_only": True,
    "designation": "Research-Use-Only (Not FDA/CE Cleared; Validation Dice != Diagnostic Accuracy)",
    "stage_mean_dice": {
        "stage1": 0.7581,
        "stage2": 0.7934,
        "stage3": 0.8130,
    },
    "validation_metrics": {
        "mean_dice": 0.8130,
        "median_patient_dice": 0.8961,
        "WT_dice": 0.8807,
        "TC_dice": 0.7997,
        "ET_dice": 0.7587,
        "mean_hd95_finite_only_voxels": 20.80,
        "undefined_hd95_region_evaluations": 4,
        "total_region_evaluations": 300,
        "highest_individual_patient_dice": 0.9786,
        "hd95_units": "voxels",
        "cases_evaluated": 100,
    },
}

_ENV_LOADED = False


def load_backend_env(force_reload: bool = False) -> Optional[Path]:
    """
    Loads environment variables from dashboard/backend/.env (or BACKEND_ENV_FILE)
    using pure stdlib so os.getenv() reflects three-drive settings before path resolution.
    Existing process environment variables take precedence unless force_reload=True.
    """
    global _ENV_LOADED
    if _ENV_LOADED and not force_reload:
        return DEFAULT_ENV_FILE if DEFAULT_ENV_FILE.exists() else None

    env_path = Path(os.getenv("BACKEND_ENV_FILE", str(DEFAULT_ENV_FILE)))
    if not env_path.exists() or not env_path.is_file():
        _ENV_LOADED = True
        return None

    try:
        with open(env_path, "r", encoding="utf-8") as f:
            for raw_line in f:
                line = raw_line.strip()
                if not line or line.startswith("#"):
                    continue
                if "=" not in line:
                    continue
                key, val = line.split("=", 1)
                key = key.strip()
                val = val.strip()
                if len(val) >= 2 and (
                    (val[0] == '"' and val[-1] == '"')
                    or (val[0] == "'" and val[-1] == "'")
                ):
                    val = val[1:-1]
                if not key:
                    continue
                if force_reload:
                    os.environ[key] = val
                else:
                    os.environ.setdefault(key, val)
        _ENV_LOADED = True
        return env_path
    except Exception as exc:
        logger.warning("Failed to parse backend .env file: %s", exc)
        _ENV_LOADED = True
        return None


# Load .env immediately on module import
load_backend_env()


def get_project_root() -> Path:
    return Path(os.getenv("PROJECT_ROOT", str(DEFAULT_PROJECT_ROOT)))


def get_adaptive_checkpoint_path() -> Path:
    explicit = os.getenv("ADAPTIVE_CHECKPOINT_PATH", "").strip()
    if explicit:
        return Path(explicit)
    return get_project_root() / "checkpoints" / "adaptive" / "best.pth"


def get_adaptive_checkpoint_sha256() -> Optional[str]:
    val = os.getenv("ADAPTIVE_CHECKPOINT_SHA256", "").strip().lower()
    return val or None


def is_strict_checkpoint_no_fallback() -> bool:
    return os.getenv("STRICT_CHECKPOINT_NO_FALLBACK", "true").strip().lower() in (
        "1",
        "true",
        "yes",
        "on",
    )


def get_classifier_checkpoint_path() -> Path:
    explicit = os.getenv("CLASSIFIER_CHECKPOINT_PATH", "").strip()
    if explicit:
        return Path(explicit)
    return get_project_root() / "checkpoints" / "classifier" / "best.pth"


def get_training_package_dir() -> Optional[Path]:
    val = os.getenv("TRAINING_PACKAGE_DIR", "").strip()
    return Path(val) if val else None


def get_training_reports_dir() -> Path:
    val = os.getenv("TRAINING_REPORTS_DIR", "").strip()
    if val:
        return Path(val)
    return get_project_root() / "results"


def get_data_dir() -> Path:
    val = os.getenv("DATA_DIR", "").strip()
    if val:
        return Path(val)
    return get_project_root() / "data" / "raw" / "BraTS2021" / "BraTS2021_Training_Data"


def get_train_split_file() -> Path:
    val = os.getenv("TRAIN_SPLIT_FILE", "").strip()
    if val:
        return Path(val)
    return get_project_root() / "data" / "splits" / "train.txt"


def get_val_split_file() -> Path:
    val = os.getenv("VAL_SPLIT_FILE", "").strip()
    if val:
        return Path(val)
    return get_project_root() / "data" / "splits" / "val.txt"


def get_holdout_data_dir() -> Optional[Path]:
    val = os.getenv("HOLDOUT_DATA_DIR", "").strip()
    return Path(val) if val else None


def get_holdout_val_split_file() -> Optional[Path]:
    val = os.getenv("HOLDOUT_VAL_SPLIT_FILE", "").strip()
    return Path(val) if val else None


def get_external_train_split_file() -> Optional[Path]:
    val = os.getenv("EXTERNAL_TRAIN_SPLIT_FILE", "").strip()
    return Path(val) if val else None


def get_runtime_root_dir() -> Path:
    val = os.getenv("RUNTIME_ROOT_DIR", "").strip()
    if val:
        return Path(val)
    return BACKEND_DIR / "runtime"


def get_uploads_dir() -> Path:
    val = os.getenv("UPLOADS_DIR", "").strip()
    if val:
        return Path(val)
    return get_runtime_root_dir() / "uploads"


def get_outputs_dir() -> Path:
    val = os.getenv("OUTPUTS_DIR", "").strip()
    if val:
        return Path(val)
    return get_runtime_root_dir() / "outputs"


def get_temp_dir() -> Path:
    val = os.getenv("TEMP_DIR", "").strip()
    if val:
        return Path(val)
    return get_runtime_root_dir() / "temp"


def get_logs_dir() -> Path:
    val = os.getenv("LOGS_DIR", "").strip()
    if val:
        return Path(val)
    return get_runtime_root_dir() / "logs"


def get_backups_dir() -> Path:
    val = os.getenv("BACKUPS_DIR", "").strip()
    if val:
        return Path(val)
    return get_runtime_root_dir() / "backups"


def get_adaptive_runtime_dir() -> Path:
    val = os.getenv("ADAPTIVE_RUNTIME_DIR", "").strip()
    if val:
        return Path(val)
    return get_outputs_dir() / "adaptive"


def get_annotations_dir() -> Path:
    return get_adaptive_runtime_dir() / "annotations"


def get_adaptive_dataset_dir() -> Path:
    return get_adaptive_runtime_dir() / "dataset"


def get_candidates_dir() -> Path:
    return get_adaptive_runtime_dir() / "candidates"


def get_model_registry_file() -> Path:
    return get_adaptive_runtime_dir() / "model_registry.json"


def get_training_jobs_file() -> Path:
    return get_adaptive_runtime_dir() / "training_jobs.json"


def get_legacy_sessions_dir() -> Path:
    return BACKEND_DIR / "runtime" / "sessions"


def get_legacy_adaptive_dir() -> Path:
    return BACKEND_DIR / "runtime" / "adaptive"


def ensure_runtime_directories() -> Dict[str, Path]:
    """Ensures all configured runtime storage directories exist on C: (never creates files on D:/N:)."""
    dirs = {
        "runtime_root": get_runtime_root_dir(),
        "uploads": get_uploads_dir(),
        "outputs": get_outputs_dir(),
        "temp": get_temp_dir(),
        "logs": get_logs_dir(),
        "backups": get_backups_dir(),
        "adaptive": get_adaptive_runtime_dir(),
        "annotations": get_annotations_dir(),
        "dataset": get_adaptive_dataset_dir(),
        "candidates": get_candidates_dir(),
    }
    for p in dirs.values():
        p.mkdir(parents=True, exist_ok=True)
    return dirs


def sha256_file(file_path: Path) -> str:
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest().lower()


def check_file_available(file_path: Path) -> Tuple[bool, str]:
    """Safely verifies whether a file (e.g. on USB N:) exists and is readable without raising."""
    try:
        if not file_path.exists():
            return False, f"Checkpoint path not found (USB disconnected or missing): {file_path}"
        if not file_path.is_file():
            return False, f"Checkpoint path is not a file: {file_path}"
        st = file_path.stat()
        if st.st_size <= 0:
            return False, f"Checkpoint file is empty (0 bytes): {file_path}"
        return True, "available"
    except OSError as exc:
        return False, f"Storage I/O error accessing checkpoint ({file_path}): {exc}"


def verify_checkpoint_integrity(
    ckpt_path: Path,
    expected_sha256: Optional[str] = None,
) -> Tuple[bool, str, Optional[str]]:
    """
    Verifies file accessibility and optional SHA-256 checksum.
    Returns (ok, message, computed_sha256).
    """
    ok, msg = check_file_available(ckpt_path)
    if not ok:
        return False, msg, None

    try:
        actual = sha256_file(ckpt_path)
    except OSError as exc:
        return False, f"Unable to read checkpoint for SHA-256 verification: {exc}", None

    if expected_sha256:
        expected_clean = expected_sha256.strip().lower()
        if actual != expected_clean:
            return (
                False,
                f"SHA-256 integrity mismatch for {ckpt_path.name}: expected {expected_clean}, got {actual}",
                actual,
            )
    return True, "SHA-256 integrity verified", actual


def read_split_ids(split_path: Optional[Path]) -> Set[str]:
    if split_path is None:
        return set()
    try:
        if not split_path.exists() or not split_path.is_file():
            return set()
        with open(split_path, "r", encoding="utf-8") as f:
            return {line.strip() for line in f if line.strip()}
    except OSError:
        return set()


def get_all_protected_validation_ids() -> Set[str]:
    """
    Returns validation IDs across local val.txt, protected cohort, and configured external holdout_val.txt
    so validation subjects can never be ingested into adaptive training splits.
    """
    protected = {
        "BraTS2021_01060", "BraTS2021_01061", "BraTS2021_01062", "BraTS2021_01063",
        "BraTS2021_01064", "BraTS2021_01065", "BraTS2021_01066", "BraTS2021_01067",
        "BraTS2021_01068", "BraTS2021_01069",
    }
    protected.update(read_split_ids(get_val_split_file()))
    holdout_val = get_holdout_val_split_file()
    if holdout_val:
        protected.update(read_split_ids(holdout_val))
    return protected


def validate_split_configuration() -> Dict[str, Any]:
    """
    Verifies dataset & split alignment and ensures zero overlap between training and validation lists.
    Never logs or returns actual patient IDs.
    """
    data_dir = get_data_dir()
    train_split = get_train_split_file()
    val_split = get_val_split_file()

    train_ids = read_split_ids(train_split)
    val_ids = read_split_ids(val_split)
    local_overlap_count = len(train_ids & val_ids)

    data_exists = data_dir.exists() and data_dir.is_dir()
    matched_train = 0
    matched_val = 0
    if data_exists:
        available = {p.name for p in data_dir.iterdir() if p.is_dir()}
        matched_train = len(train_ids & available)
        matched_val = len(val_ids & available)

    ext_data_dir = get_holdout_data_dir()
    ext_val_split = get_holdout_val_split_file()
    ext_train_split = get_external_train_split_file()
    ext_overlap_count = 0
    ext_val_matched = 0
    ext_data_exists = bool(ext_data_dir and ext_data_dir.exists())

    if ext_val_split and ext_train_split:
        ext_tr_ids = read_split_ids(ext_train_split)
        ext_val_ids = read_split_ids(ext_val_split)
        ext_overlap_count = len(ext_tr_ids & ext_val_ids) + len(train_ids & ext_val_ids)
        if ext_data_exists and ext_data_dir is not None:
            ext_avail = {p.name for p in ext_data_dir.iterdir() if p.is_dir()}
            ext_val_matched = len(ext_val_ids & ext_avail)

    return {
        "local_dataset_present": data_exists,
        "local_train_split_count": len(train_ids),
        "local_val_split_count": len(val_ids),
        "local_train_matched": matched_train,
        "local_val_matched": matched_val,
        "local_split_overlap_count": local_overlap_count,
        "external_holdout_present": ext_data_exists,
        "external_val_matched": ext_val_matched,
        "external_split_overlap_count": ext_overlap_count,
        "splits_disjoint": (local_overlap_count == 0 and ext_overlap_count == 0),
    }
