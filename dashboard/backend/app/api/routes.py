"""
API route definitions for NeuroSeg 3D backend.
Connects real Adaptive Self-Distillation inference and session file management.
"""
from pathlib import Path
from typing import Dict, List, Optional, Any
import json
import uuid
from fastapi import APIRouter, Depends, File, Form, UploadFile, HTTPException, status
from fastapi.responses import FileResponse

from app.authentication.config import is_research_dataset_browsing_enabled
from app.authentication.dependencies import (
    get_optional_authenticated_user,
    require_authenticated_user,
)
from app.authentication.jwt_verifier import AuthenticatedClerkUser
from app.authentication.ownership import (
    is_brats_benchmark_case,
    record_session_owner,
    verify_case_ownership,
)
from app.database.db import get_patient_case_row, update_patient_case_status

from app.config.storage import (
    VERIFIED_STAGE3_STATS,
    get_adaptive_checkpoint_path,
    get_data_dir,
    get_project_root,
    get_training_reports_dir,
)
from app.schemas.segmentation import (
    HealthResponse,
    ValidationRequest,
    ValidationResponse,
    ModalityFileInfo,
    UploadResponse,
    SegmentationRequest,
    SegmentationResponse
)
from app.services.upload_service import UploadService
from app.services.validation_service import ValidationService, REQUIRED_MODALITIES
from app.services.inference_service import InferenceService
from app.utils.nifti_utils import (
    get_session_dir,
    resolve_session_file,
    cleanup_session_dir,
    sanitize_filename,
)

router = APIRouter(prefix="/api")


@router.get("/health", response_model=HealthResponse)
async def get_health():
    """
    Health check returning status, active device, and checkpoint readiness.
    """
    status_dict = InferenceService.get_status()
    return HealthResponse(
        status=status_dict["status"],
        model=status_dict["model"],
        checkpoint_loaded=status_dict["checkpoint_loaded"],
        device=status_dict["device"],
        version=VERIFIED_STAGE3_STATS["version"]
    )


@router.get("/ready")
async def get_ready():
    """
    Readiness probe reporting actual model loading, GPU/CPU device status, and genuine runtime telemetry.
    """
    from datetime import datetime, timezone
    import torch
    try:
        import monai
        monai_ver = getattr(monai, "__version__", None)
    except Exception:
        monai_ver = None

    seg_ready = InferenceService.is_ready()
    status_dict = InferenceService.get_status()
    classifier_loaded = False
    try:
        from app.services.classification_service import ClassificationService
        _, dev = ClassificationService.get_model()
        classifier_loaded = True
    except Exception:
        classifier_loaded = False

    cuda_available = torch.cuda.is_available()
    gpu_name = torch.cuda.get_device_name(0) if cuda_available else None
    vram_total_mib = (
        round(torch.cuda.get_device_properties(0).total_memory / (1024 * 1024), 1)
        if cuda_available
        else None
    )
    vram_allocated_mib = (
        round(torch.cuda.memory_allocated(0) / (1024 * 1024), 1)
        if cuda_available
        else None
    )
    ram_total_gb = None
    ram_used_pct = None
    try:
        import psutil
        vm = psutil.virtual_memory()
        ram_total_gb = round(vm.total / (1024 ** 3), 2)
        ram_used_pct = round(vm.percent, 1)
    except Exception:
        pass

    is_all_ready = seg_ready and classifier_loaded
    return {
        "status": "ready" if is_all_ready else "degraded",
        "segmentation_model_loaded": seg_ready,
        "classifier_model_loaded": classifier_loaded,
        "checkpoint_loaded": seg_ready,
        "checkpoint_available": status_dict.get("checkpoint_available", seg_ready),
        "device": status_dict.get("device", "cpu"),
        "error": status_dict.get("error"),
        "telemetry": {
            "measured_at": datetime.now(timezone.utc).isoformat(),
            "pytorch_version": torch.__version__,
            "monai_version": monai_ver,
            "cuda_available": cuda_available,
            "gpu_name": gpu_name,
            "vram_total_mib": vram_total_mib,
            "vram_allocated_mib": vram_allocated_mib,
            "ram_total_gb": ram_total_gb,
            "ram_used_pct": ram_used_pct,
        },
    }


@router.post("/upload", response_model=UploadResponse)
async def upload_modalities(
    flair: UploadFile = File(None),
    t1: UploadFile = File(None),
    t1ce: UploadFile = File(None),
    t1c: UploadFile = File(None),
    t2: UploadFile = File(None),
    seg: UploadFile = File(None),
    ct: UploadFile = File(None),
    patient_case_id: Optional[str] = Form(default=None),
    user: AuthenticatedClerkUser = Depends(require_authenticated_user),
):
    """
    Accepts MRI modalities (FLAIR, T1, T1ce, T2) or CT scan + optional ground truth seg.
    Supports NIfTI (.nii, .nii.gz) and DICOM series (.dcm or .zip).
    Saves them to an isolated session directory with standardized names.
    """
    if t1ce and t1ce.filename and t1c and t1c.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Duplicate T1ce/T1c modality uploaded. Provide only one T1ce/T1c scan.",
        )

    clean_case_id = (patient_case_id or "").strip()
    if clean_case_id:
        if ".." in clean_case_id or "/" in clean_case_id or "\\" in clean_case_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid patient case ID.")
        case_row = get_patient_case_row(clean_case_id)
        if not case_row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient case record not found. Save patient information before uploading MRI scans.")
        if case_row["owner_user_id"] != user.user_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You are not authorized to upload scans for this patient case.")
        session_id = clean_case_id
    else:
        session_id = str(uuid.uuid4())
    received: Dict[str, UploadFile] = {}
    if flair and flair.filename: received["flair"] = flair
    if t1 and t1.filename: received["t1"] = t1
    if t1ce and t1ce.filename:
        received["t1ce"] = t1ce
    elif t1c and t1c.filename:
        received["t1ce"] = t1c
    if t2 and t2.filename: received["t2"] = t2
    if seg and seg.filename: received["seg"] = seg
    if ct and ct.filename: received["ct"] = ct

    if not received:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No medical scan files (MRI or CT) provided in the upload request."
        )

    try:
        saved = await UploadService.save_session_modalities(session_id, received)
        record_session_owner(session_id, user.user_id, source_type="upload")
        if clean_case_id:
            update_patient_case_status(session_id, "uploaded")
        return UploadResponse(
            session_id=session_id,
            message=f"Received {len(saved)} sequences into session.",
            received_modalities=list(saved.keys()),
            has_ground_truth="seg" in saved,
            status="uploaded"
        )
    except HTTPException:
        cleanup_session_dir(session_id)
        raise
    except ValueError as e:
        cleanup_session_dir(session_id)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception:
        cleanup_session_dir(session_id)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Upload failed due to an internal processing error.")


@router.post("/load-subject/{subject_id}", response_model=UploadResponse)
async def load_validation_subject(
    subject_id: str = "BraTS2021_01069",
    user: AuthenticatedClerkUser = Depends(require_authenticated_user),
):
    """
    Copies a raw validation subject from repository data into a fresh ephemeral session
    (disabled in production unless ENABLE_RESEARCH_DATASET_BROWSING=true).
    """
    if not is_research_dataset_browsing_enabled():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Preloaded research datasets are disabled in production. Please upload your own MRI scan.",
        )
    clean_sub = sanitize_filename(subject_id)
    subject_dir = get_data_dir() / clean_sub

    if not subject_dir.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Validation subject {clean_sub} not found in repository data."
        )

    session_id = str(uuid.uuid4())
    session_dir = get_session_dir(session_id)

    import shutil
    mapping = {
        f"{clean_sub}_flair.nii.gz": "flair.nii.gz",
        f"{clean_sub}_t1.nii.gz": "t1.nii.gz",
        f"{clean_sub}_t1ce.nii.gz": "t1ce.nii.gz",
        f"{clean_sub}_t2.nii.gz": "t2.nii.gz",
        f"{clean_sub}_seg.nii.gz": "seg.nii.gz",
    }

    copied = []
    for src_name, dst_name in mapping.items():
        src_file = subject_dir / src_name
        if src_file.exists():
            shutil.copyfile(src_file, session_dir / dst_name)
            copied.append(dst_name.split(".")[0].upper())

    record_session_owner(session_id, user.user_id, source_type="preload_brats")

    return UploadResponse(
        session_id=session_id,
        message=f"Preloaded validation subject {clean_sub} into active session.",
        received_modalities=copied,
        has_ground_truth="seg.nii.gz" in [f.name for f in session_dir.glob("*.nii.gz")],
        status="uploaded"
    )


@router.post("/validate", response_model=ValidationResponse)
async def validate_session(
    request: ValidationRequest,
    user: AuthenticatedClerkUser = Depends(require_authenticated_user),
):
    """
    Validates uploaded session files for NIfTI conformity, dimensional parity, and completeness.
    """
    session_id = request.session_id
    verify_case_ownership(session_id, user, allow_brats_public=True, allow_admin=True)
    is_valid, notes, meta, has_ground_truth = ValidationService.validate_session(session_id)

    inspections = meta.get("inspections", {})
    file_details: List[ModalityFileInfo] = []

    for mod, info in inspections.items():
        file_details.append(
            ModalityFileInfo(
                modality=mod,
                filename=f"{mod.lower()}.nii.gz",
                size_bytes=0,
                valid=True,
                dimensions=info["shape"],
                spacing=[round(s, 2) for s in info["zooms"]],
                error=None
            )
        )

    modalities_found = list(inspections.keys())
    is_ct = meta.get("modality_type") == "CT"
    missing = [] if is_ct else [m for m in REQUIRED_MODALITIES if m not in modalities_found]

    return ValidationResponse(
        is_valid=is_valid,
        session_id=session_id,
        modalities_found=modalities_found,
        missing_modalities=missing,
        has_ground_truth=has_ground_truth,
        details=file_details,
        notes=notes,
        modality_type=meta.get("modality_type", "MRI"),
        modality_name=meta.get("modality_name", "Brain MRI (Multimodal)"),
        is_ai_prediction_supported=meta.get("is_ai_prediction_supported", True),
        compatible_model=meta.get("compatible_model"),
        unsupported_reason=meta.get("unsupported_reason"),
        dicom_metadata=meta.get("dicom_metadata")
    )


@router.post("/segment", response_model=SegmentationResponse)
async def run_segmentation(
    request: SegmentationRequest,
    user: AuthenticatedClerkUser = Depends(require_authenticated_user),
):
    """
    Executes real Adaptive Self-Distillation sliding-window inference on the validated session.
    Guards strictly against executing MRI weights on incompatible CT data.
    """
    session_id = request.session_id
    verify_case_ownership(session_id, user, allow_brats_public=True, allow_admin=True)
    is_valid, notes, meta, _ = ValidationService.validate_session(session_id)
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Session validation failed: {'; '.join(notes)}"
        )

    if not meta.get("is_ai_prediction_supported", True):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=meta.get(
                "unsupported_reason",
                "Compatible AI model unavailable for this modality. Inference withheld to prevent hazard."
            )
        )

    try:
        result = InferenceService.run_segmentation(session_id)
        if get_patient_case_row(session_id):
            update_patient_case_status(session_id, "completed")
        return SegmentationResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Inference failure: {str(e)}")


@router.get("/results/{session_id}", response_model=SegmentationResponse)
async def get_results(
    session_id: str,
    user: AuthenticatedClerkUser = Depends(require_authenticated_user),
):
    """
    Retrieves the persisted result.json for a completed session.
    """
    clean_id = sanitize_filename(session_id)
    verify_case_ownership(clean_id, user, allow_brats_public=True, allow_admin=True)
    result_path = resolve_session_file(clean_id, "result.json")

    if result_path is None or not result_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No results found for session {session_id}. Run segmentation first."
        )

    with open(result_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return SegmentationResponse(**data)


@router.get("/sessions/{session_id}/file/{filename}")
async def get_session_file(
    session_id: str,
    filename: str,
    user: AuthenticatedClerkUser = Depends(require_authenticated_user),
):
    """
    Streams NIfTI file (e.g. prediction.nii.gz, flair.nii.gz) for visualization or download.
    """
    clean_id = sanitize_filename(session_id)
    verify_case_ownership(clean_id, user, allow_brats_public=True, allow_admin=True)
    clean_fn = sanitize_filename(filename)
    target_file = resolve_session_file(clean_id, clean_fn)

    if target_file is None or not target_file.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"File {filename} not found in session {session_id}."
        )

    return FileResponse(
        path=str(target_file),
        filename=clean_fn,
        media_type="application/gzip" if clean_fn.endswith(".gz") else "application/octet-stream"
    )


@router.delete("/sessions/{session_id}")
async def cleanup_session(
    session_id: str,
    user: AuthenticatedClerkUser = Depends(require_authenticated_user),
):
    """
    Deletes temporary session directory and all its files.
    """
    clean_id = sanitize_filename(session_id)
    verify_case_ownership(clean_id, user, allow_brats_public=False, allow_admin=True)
    cleanup_session_dir(clean_id)
    return {"status": "deleted", "session_id": clean_id}


@router.post("/classify")
async def classify_mri_image(file: UploadFile = File(...)):
    """
    Classifies a 2D brain MRI scan (JPG/PNG) into 4 categories:
    glioma, meningioma, notumor, pituitary.
    """
    filename = (file.filename or "").lower()
    if not filename.endswith((".jpg", ".jpeg", ".png")):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid image format. Expected JPG or PNG."
        )
    max_image_bytes = 25 * 1024 * 1024  # 25 MB cap for 2D slices
    content = await file.read(max_image_bytes + 1)
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded image file is empty."
        )
    if len(content) > max_image_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="Uploaded 2D image exceeds maximum allowed size of 25 MB."
        )
    try:
        from app.services.classification_service import ClassificationService
        result = ClassificationService.classify_image_bytes(content)
        return result
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Classification failed due to an internal processing error."
        )


# --- MPR Volume & BraTS Patient Dataset Endpoints ---

from fastapi import Query
from fastapi.responses import Response
from app.services.volume_service import VolumeService


@router.get("/patients")
async def get_patients():
    """
    Lists research subjects only when ENABLE_RESEARCH_DATASET_BROWSING=true.
    In production mode, returns an empty list so training/validation datasets are never exposed.
    """
    if not is_research_dataset_browsing_enabled():
        return {"patients": [], "total": 0, "research_datasets_disabled": True}
    patients = VolumeService.list_patients()
    return {"patients": patients, "total": len(patients)}


def _enforce_private_case_access(clean_id: str, user: Optional[AuthenticatedClerkUser]) -> None:
    """Private sessions require authentication and ownership; BraTS cases are only public if research browsing is enabled."""
    if is_research_dataset_browsing_enabled() and is_brats_benchmark_case(clean_id):
        return
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required to access private session data.",
        )
    verify_case_ownership(clean_id, user, allow_brats_public=False, allow_admin=True)


@router.get("/patients/{patient_id}")
async def get_patient_info(
    patient_id: str,
    user: Optional[AuthenticatedClerkUser] = Depends(get_optional_authenticated_user),
):
    """
    Retrieves spatial dimensions, voxel spacing, and tumor volumetrics for a patient.
    """
    clean_id = sanitize_filename(patient_id)
    _enforce_private_case_access(clean_id, user)
    meta = VolumeService.get_patient_metadata(clean_id)
    if not meta:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Patient {clean_id} not found or has no readable NIfTI volumes."
        )
    return meta


@router.get("/patients/{patient_id}/tumor-burden")
async def get_patient_tumor_burden(
    patient_id: str,
    seg_source: str = Query("ground_truth", description="ground_truth, prediction, or corrected"),
    confidence_threshold: Optional[float] = Query(None, description="Calibrated confidence threshold e.g. 0.90"),
    user: Optional[AuthenticatedClerkUser] = Depends(get_optional_authenticated_user),
):
    """
    Calculates quantitative tumor burden, affected slice extents, relative intracranial burden,
    3D connected components, and experimental research categorization for a patient based on real MRI and segmentation masks.
    """
    clean_id = sanitize_filename(patient_id)
    _enforce_private_case_access(clean_id, user)
    from app.services.tumor_burden_service import TumorBurdenService
    result = TumorBurdenService.analyze_tumor_burden(clean_id, seg_source=seg_source, confidence_threshold=confidence_threshold)
    if not result.get("success", False):
        err = result.get("error", "")
        if "expired or is unavailable" in err or "could not be found" in err:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=err
            )
        if "missing:" in err or "could not be read" in err:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=err
            )
    return result


@router.get("/patients/{patient_id}/mesh")
async def get_patient_tumor_mesh(
    patient_id: str,
    seg_source: str = Query("ground_truth", description="ground_truth, prediction, or corrected"),
    confidence_threshold: Optional[float] = Query(None, description="Calibrated confidence threshold e.g. 0.90"),
    user: Optional[AuthenticatedClerkUser] = Depends(get_optional_authenticated_user),
):
    """
    Extracts authentic 3D surface meshes (WT, TC, ET) from the real volumetric segmentation mask
    using Marching Cubes, formatted and scaled for direct Three.js rendering.
    """
    clean_id = sanitize_filename(patient_id)
    _enforce_private_case_access(clean_id, user)
    return VolumeService.extract_tumor_mesh(clean_id, seg_source=seg_source, confidence_threshold=confidence_threshold)


@router.get("/volume/slice")
async def get_volume_slice(
    patient_id: str = Query(..., description="Patient ID e.g. BraTS2021_01017"),
    plane: str = Query("axial", description="axial, coronal, or sagittal"),
    index: int = Query(75, description="Slice coordinate index"),
    modality: str = Query("flair", description="flair, t1, t1ce, or t2"),
    seg_source: str = Query("ground_truth", description="ground_truth, prediction, or none"),
    show_wt: bool = Query(True),
    show_tc: bool = Query(True),
    show_et: bool = Query(True),
    opacity: float = Query(0.75),
    show_overlay: bool = Query(True),
    confidence_threshold: Optional[float] = Query(None, description="Calibrated confidence threshold e.g. 0.90")
):
    """
    Renders an authentic 2D MRI slice along the requested anatomical plane
    with optional BraTS segmentation overlay in sub-millisecond response time.
    """
    clean_id = sanitize_filename(patient_id)
    try:
        png_bytes = VolumeService.render_slice(
            subject_id=clean_id,
            plane=plane,
            index=index,
            modality=modality,
            seg_source=seg_source,
            show_wt=show_wt,
            show_tc=show_tc,
            show_et=show_et,
            opacity=opacity,
            show_overlay=show_overlay,
            confidence_threshold=confidence_threshold
        )
        return Response(content=png_bytes, media_type="image/png")
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Slice render error: {str(e)}")


@router.post("/patients/{patient_id}/predict")
async def predict_patient_volume(
    patient_id: str,
    user: AuthenticatedClerkUser = Depends(require_authenticated_user),
):
    """
    Executes real Adaptive Self-Distillation sliding-window inference on a patient's 4 modalities,
    saving prediction.nii.gz into their session folder.
    """
    clean_id = sanitize_filename(patient_id)
    verify_case_ownership(clean_id, user, allow_brats_public=True, allow_admin=True)
    subj_dir = VolumeService._find_subject_dir(clean_id)
    if not subj_dir:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Patient {clean_id} not found.")

    # Create session directory for patient
    sess_dir = get_session_dir(clean_id)
    import shutil
    mapping = {
        f"{clean_id}_flair.nii.gz": "flair.nii.gz",
        f"{clean_id}_t1.nii.gz": "t1.nii.gz",
        f"{clean_id}_t1ce.nii.gz": "t1ce.nii.gz",
        f"{clean_id}_t2.nii.gz": "t2.nii.gz",
        f"{clean_id}_seg.nii.gz": "seg.nii.gz",
    }
    for src_name, dst_name in mapping.items():
        src_path = subj_dir / src_name
        if src_path.exists():
            shutil.copyfile(src_path, sess_dir / dst_name)

    try:
        result = InferenceService.run_segmentation(clean_id)
        # Clear cache for this subject's pred so new slice requests get updated
        with VolumeService._cache_lock:
            key = (clean_id, "pred")
            if key in VolumeService._cache:
                del VolumeService._cache[key]
        return result
    except RuntimeError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Prediction failed: {str(e)}")


# --- Model Lab & Research Analytics Endpoints ---

@router.get("/models/comparison")
async def get_models_comparison():
    """
    Returns research benchmark metrics and architectural specifications cleanly separated between:
    1) Historical 50-subject pilot ablation benchmark (D:/results)
    2) Verified Stage 1-3 progressive self-distillation 100-patient holdout reports (N:)
    """
    root_dir = get_project_root()
    results_dir = root_dir / "results"
    final_comp_file = results_dir / "final_evaluation" / "final_comparison.json"
    model_comp_file = results_dir / "model_comparison.json"

    comparison_data = {}
    if final_comp_file.exists():
        with open(final_comp_file, "r", encoding="utf-8") as f:
            comparison_data = json.load(f)

    summary_data = {}
    if model_comp_file.exists():
        with open(model_comp_file, "r", encoding="utf-8") as f:
            summary_data = json.load(f)

    # Read verified Stage 1-3 reports from N: (keep cohort strictly separated)
    reports_dir = get_training_reports_dir()
    staged_reports: Dict[str, Any] = {}
    if reports_dir.exists():
        for key, fname in (
            ("stage1", "stage1_summary.json"),
            ("stage2", "stage2_summary.json"),
            ("stage3", "stage3_summary.json"),
            ("final_comparison", "final_comparison.json"),
        ):
            fp = reports_dir / fname
            if fp.exists():
                try:
                    with open(fp, "r", encoding="utf-8") as f:
                        staged_reports[key] = json.load(f)
                except Exception:
                    pass

    # Architectural specs grounded in the actual codebase implementations
    architecture_specs = {
        "Baseline UNETR": {
            "family": "Baseline",
            "backbone": "Vision Transformer (ViT-B/16)",
            "parameters": "92.8M",
            "gflops": "83.2",
            "patch_size": "16x16x16",
            "hidden_size": 768,
            "num_layers": 12,
            "loss_function": "DiceCELoss (Soft Dice + Cross Entropy)",
            "distillation": "None",
            "dynamic_balancing": False,
            "description": "Standard MONAI UNETR transformer without auxiliary self-distillation branches.",
            "checkpoint": "checkpoints/baseline/epoch_10.pth"
        },
        "Online Tokenizer": {
            "family": "Ablation",
            "backbone": "ViT-B/16 + Token Projection Head",
            "parameters": "93.4M",
            "gflops": "84.1",
            "patch_size": "16x16x16",
            "hidden_size": 768,
            "num_layers": 12,
            "loss_function": "DiceCELoss + Cosine Similarity Token Distillation",
            "distillation": "Online Tokenizer (lambda_ot = 2.0)",
            "dynamic_balancing": False,
            "description": "Auxiliary online tokenizer head enforcing semantic token alignment via cosine similarity loss.",
            "checkpoint": "checkpoints/online_tokenizer/epoch_10.pth"
        },
        "Dense Predictor": {
            "family": "Ablation",
            "backbone": "ViT-B/16 + Dense Predictor Head",
            "parameters": "94.1M",
            "gflops": "85.3",
            "patch_size": "16x16x16",
            "hidden_size": 768,
            "num_layers": 12,
            "loss_function": "DiceCELoss + Dense Feature Distillation",
            "distillation": "Dense Predictor (lambda_dp = 1.58)",
            "dynamic_balancing": False,
            "description": "Dense spatial feature predictor distilling intermediate transformer representations.",
            "checkpoint": "checkpoints/dense_predictor/epoch_10.pth"
        },
        "Full MOD": {
            "family": "Comparative",
            "backbone": "ViT-B/16 + Dual Distillation Heads",
            "parameters": "94.7M",
            "gflops": "86.2",
            "patch_size": "16x16x16",
            "hidden_size": 768,
            "num_layers": 12,
            "loss_function": "DiceCELoss + Static MOD Loss (lambda_ot=1.0, lambda_dp=1.0)",
            "distillation": "Multi-Objective Distillation (Fixed Weights)",
            "dynamic_balancing": False,
            "description": "Joint online tokenizer and dense predictor with static, unweighted loss combination.",
            "checkpoint": "checkpoints/mod/epoch_09.pth"
        },
        "Adaptive MOD": {
            "family": "Proposed Framework",
            "backbone": "ViT-B/16 + Dual Heads + Dynamic Weight Controller",
            "parameters": "102.2M (194 tensors / 102,240,836 elements)",
            "gflops": "86.2",
            "patch_size": "16x16x16",
            "hidden_size": 768,
            "num_layers": 12,
            "loss_function": "DiceCELoss + Dynamic MOD Loss (lambda_ot(t), lambda_dp(t))",
            "distillation": "Adaptive Self-Distillation via EMA Gradient Balancing",
            "dynamic_balancing": True,
            "description": "Novel adaptive framework dynamically balancing token alignment and dense feature distillation over training epochs (Active: Stage 3 Epoch 8).",
            "checkpoint": str(get_adaptive_checkpoint_path()),
            "active_stage": VERIFIED_STAGE3_STATS["selected_stage"],
            "active_epoch": VERIFIED_STAGE3_STATS["selected_epoch"],
            "checkpoint_key": VERIFIED_STAGE3_STATS["checkpoint_key"],
            "research_use_only": VERIFIED_STAGE3_STATS["research_use_only"],
        }
    }

    return {
        "success": True,
        "dataset": "BraTS 2021 (Historical 50-Subject Ablation Cohort — Separate from Stage 3 100-Patient Holdout Validation)",
        "protocol": "Full-volume sliding-window inference (ROI 96x96x96, sw_batch_size=1, overlap=0.25)",
        "evaluation_metrics": comparison_data,
        "summary": summary_data,
        "architectures": architecture_specs,
        "active_model_verified_stats": VERIFIED_STAGE3_STATS,
        "staged_curriculum_reports": {
            "cohort": "BraTS 2021 100-Patient Holdout Validation (1,151 unique training patients, 0 overlap)",
            "research_use_only": True,
            "independent_test_completed": False,
            "reports": staged_reports,
        },
    }


@router.get("/analytics/history")
async def get_training_analytics():
    """
    Parses and returns real training loss dynamics, validation dice curves,
    and adaptive lambda trajectories from the experimental results logs.
    """
    import csv
    root_dir = get_project_root()
    results_dir = root_dir / "results"

    def read_csv(path: Path) -> List[Dict[str, Any]]:
        if not path.exists():
            return []
        rows = []
        with open(path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for r in reader:
                parsed_row = {}
                for k, v in r.items():
                    try:
                        parsed_row[k] = float(v) if "." in v else int(v)
                    except (ValueError, TypeError):
                        parsed_row[k] = v
                rows.append(parsed_row)
        return rows

    adaptive_train = read_csv(results_dir / "adaptive" / "training_history.csv")
    adaptive_val = read_csv(results_dir / "adaptive" / "validation_history.csv")
    baseline_train = read_csv(results_dir / "baseline" / "training_history.csv")
    pilot_lambda = read_csv(results_dir / "adaptive" / "pilot_lambda_history.csv")

    reports_dir = get_training_reports_dir()
    staged_curriculum: Dict[str, Any] = {}
    if reports_dir.exists():
        for key, fname in (
            ("stage1", "stage1_summary.json"),
            ("stage2", "stage2_summary.json"),
            ("stage3", "stage3_summary.json"),
        ):
            fp = reports_dir / fname
            if fp.exists():
                try:
                    with open(fp, "r", encoding="utf-8") as f:
                        staged_curriculum[key] = json.load(f)
                except Exception:
                    pass

    return {
        "success": True,
        "adaptive_training": adaptive_train,
        "adaptive_validation": adaptive_val,
        "baseline_training": baseline_train,
        "pilot_lambda_history": pilot_lambda,
        "staged_curriculum": staged_curriculum,
        "total_epochs": max(len(adaptive_train), len(baseline_train), 10)
    }


