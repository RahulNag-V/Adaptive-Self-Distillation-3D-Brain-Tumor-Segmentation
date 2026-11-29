"""
Inference service for NeuroSeg 3D Adaptive Self-Distillation.
Loads checkpoints/adaptive/best.pth at startup and executes 96x96x96 sliding-window inference.
"""
import os
from pathlib import Path
import json
import logging
import sys
import time
from typing import Dict, Any, Optional, Tuple

from app.config.storage import (
    VERIFIED_STAGE3_STATS,
    check_file_available,
    get_adaptive_checkpoint_path,
    get_adaptive_checkpoint_sha256,
    get_project_root,
    is_strict_checkpoint_no_fallback,
    verify_checkpoint_integrity,
)

# Ensure project root is in sys.path so existing src/ packages are imported
PROJECT_ROOT = get_project_root()
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import numpy as np
import torch
from monai.inferers import sliding_window_inference

from src.evaluation.evaluator import load_model_from_checkpoint
from app.services.upload_service import UploadService
from app.services.preprocessing_service import PreprocessingService
from app.services.postprocessing_service import PostprocessingService
from app.services.metrics_service import MetricsService
from app.utils.nifti_utils import get_output_session_dir, get_session_dir, inspect_nifti_file

logger = logging.getLogger("neuroseg3d.inference")


class InferenceService:
    _model: Optional[torch.nn.Module] = None
    _device: str = "cpu"
    _checkpoint_path: Path = get_adaptive_checkpoint_path()
    _is_loaded: bool = False
    _metadata: Dict[str, Any] = {}
    _verified_sha256: Optional[str] = None
    _last_error: Optional[str] = None

    @classmethod
    def initialize(
        cls,
        checkpoint_path: Optional[Path] = None,
        force_device: Optional[str] = None,
        expected_sha256: Optional[str] = None,
    ) -> bool:
        """
        Loads the verified Stage 3 Adaptive Self-Distillation model once at backend startup.
        Fails closed (never silently falls back to stale checkpoints) on missing USB or SHA-256 mismatch.
        """
        configured_ckpt = get_adaptive_checkpoint_path()
        if checkpoint_path is not None:
            cls._checkpoint_path = Path(checkpoint_path)
        else:
            cls._checkpoint_path = configured_ckpt

        sha_to_verify = expected_sha256
        if sha_to_verify is None:
            try:
                is_primary_ckpt = cls._checkpoint_path.resolve() == configured_ckpt.resolve()
            except OSError:
                is_primary_ckpt = str(cls._checkpoint_path) == str(configured_ckpt)
            if is_primary_ckpt:
                sha_to_verify = get_adaptive_checkpoint_sha256()

        if force_device:
            cls._device = force_device
        elif os.getenv("DEVICE"):
            requested = os.getenv("DEVICE", "cuda").strip()
            if requested.startswith("cuda") and not torch.cuda.is_available():
                cls._device = "cpu"
                logger.warning("DEVICE=%s requested but CUDA is unavailable; falling back to cpu.", requested)
            else:
                cls._device = requested
        else:
            cls._device = "cuda" if torch.cuda.is_available() else "cpu"

        print("\n" + "=" * 60)
        print(f"Model:       {VERIFIED_STAGE3_STATS['model_name']}")
        print(f"Checkpoint:  {cls._checkpoint_path}")
        print(f"Device:      {cls._device}")

        ok, verify_msg, actual_sha = verify_checkpoint_integrity(cls._checkpoint_path, sha_to_verify)
        if not ok:
            print(f"Model loaded: NO ({verify_msg})")
            print("=" * 60 + "\n")
            logger.error("Model initialization blocked: %s", verify_msg)
            cls._model = None
            cls._metadata = {}
            cls._is_loaded = False
            cls._verified_sha256 = None
            cls._last_error = verify_msg
            return False

        try:
            model, meta = load_model_from_checkpoint(cls._checkpoint_path, device=cls._device)
            model.eval()
            state = model.state_dict()
            tensor_count = len(state)
            element_count = sum(int(t.numel()) for t in state.values())

            if sha_to_verify and sha_to_verify == VERIFIED_STAGE3_STATS.get("sha256", sha_to_verify):
                expected_tensors = int(VERIFIED_STAGE3_STATS["state_tensors"])
                expected_elements = int(VERIFIED_STAGE3_STATS["state_elements"])
                if tensor_count != expected_tensors or element_count != expected_elements:
                    raise RuntimeError(
                        f"Loaded UNETR parameter count mismatch: got {tensor_count} tensors / {element_count} elements, "
                        f"expected {expected_tensors} / {expected_elements}."
                    )

            cls._model = model
            cls._metadata = {
                "epoch": meta.get("epoch") if isinstance(meta, dict) else None,
                "checkpoint_key": "student_state_dict" if isinstance(meta, dict) and "student_state_dict" in meta else "state_dict",
                "tensor_count": tensor_count,
                "element_count": element_count,
                "sha256": actual_sha,
            }
            cls._verified_sha256 = actual_sha
            cls._last_error = None
            cls._is_loaded = True
            print(f"SHA-256:     {actual_sha}")
            print(f"State Dict:  {tensor_count} tensors, {element_count:,} elements")
            print("Model loaded: YES")
            print("=" * 60 + "\n")
            return True
        except Exception as e:
            print(f"Model loaded: NO (Error: {str(e)})")
            print("=" * 60 + "\n")
            logger.exception("Failed loading model checkpoint %s", cls._checkpoint_path)
            cls._model = None
            cls._metadata = {}
            cls._verified_sha256 = None
            cls._last_error = str(e)
            cls._is_loaded = False
            return False

    @classmethod
    def check_availability(cls) -> tuple[bool, str]:
        """Verifies both in-memory model readiness and live external USB checkpoint accessibility."""
        if not cls._is_loaded or cls._model is None:
            return False, cls._last_error or "Model checkpoint is not loaded."

        avail_ok, avail_msg = check_file_available(cls._checkpoint_path)
        if not avail_ok:
            logger.error("External checkpoint became unavailable: %s", avail_msg)
            cls._is_loaded = False
            cls._model = None
            cls._verified_sha256 = None
            cls._last_error = avail_msg
            return False, avail_msg

        return True, "available"

    @classmethod
    def is_ready(cls) -> bool:
        ready, _ = cls.check_availability()
        return ready

    @classmethod
    def get_status(cls) -> Dict[str, Any]:
        ready, avail_msg = cls.check_availability()
        return {
            "status": "ok" if ready else "model_unavailable",
            "model": "Adaptive Self-Distillation",
            "model_name": VERIFIED_STAGE3_STATS["model_name"],
            "model_id": VERIFIED_STAGE3_STATS["model_id"],
            "version": VERIFIED_STAGE3_STATS["version"],
            "checkpoint_loaded": ready,
            "device": cls._device,
            "checkpoint_available": ready,
            "checkpoint_sha256": cls._verified_sha256 if ready else None,
            "error": None if ready else avail_msg,
        }

    @classmethod
    def run_segmentation(cls, session_id: str) -> Dict[str, Any]:
        """
        Executes real end-to-end inference on the session's 4 modalities:
        1. Verifies session files
        2. Preprocesses using MONAI val transforms
        3. Runs sliding-window inference (96x96x96, overlap 0.25, sw_batch_size 1)
        4. Calculates tumor volumetrics (WT, TC, ET)
        5. Computes Dice/HD95 if ground truth is present
        6. Restores full-volume prediction to original NIfTI space
        7. Saves prediction.nii.gz and result.json
        """
        ready, avail_msg = cls.check_availability()
        if not ready:
            raise RuntimeError(avail_msg)

        session_files = UploadService.get_session_files(session_id)
        required = ["FLAIR", "T1", "T1ce", "T2"]
        missing = [m for m in required if m not in session_files]
        if missing:
            raise ValueError(f"Cannot run segmentation: missing modalities: {', '.join(missing)}")

        output_dir = get_output_session_dir(session_id)
        seg_file = session_files.get("seg")

        # 1. Preprocess using existing project transforms
        processed_data, transform_pipeline = PreprocessingService.preprocess_case(
            modality_paths=session_files,
            seg_path=seg_file
        )

        image_tensor = processed_data["image"].unsqueeze(0).to(cls._device)
        processed_shape = list(image_tensor.shape[2:])  # spatial dimensions

        # 2. Run sliding-window inference
        amp_device_type = "cuda" if cls._device.startswith("cuda") else "cpu"
        start_time = time.time()
        with torch.no_grad():
            with torch.amp.autocast(
                device_type=amp_device_type,
                dtype=torch.float16,
                enabled=cls._device.startswith("cuda"),
            ):
                outputs = sliding_window_inference(
                    inputs=image_tensor,
                    roi_size=(96, 96, 96),
                    sw_batch_size=1,
                    predictor=cls._model,
                    overlap=0.25,
                )
            # Label map: argmax over class channels [B, 1, H, W, D]
            pred_labels = torch.argmax(outputs, dim=1, keepdim=True)
            probs = torch.softmax(outputs, dim=1)
            max_probs, _ = torch.max(probs, dim=1)
            mean_conf = round(float(max_probs.mean().cpu()), 3)
            entropy = -torch.sum(probs * torch.log(probs + 1e-7), dim=1)
            fg_mask = pred_labels.squeeze(1) > 0
            if fg_mask.any():
                mean_fg_entropy = round(float(entropy[fg_mask].mean().cpu()), 4)
            else:
                mean_fg_entropy = round(float(entropy.mean().cpu()), 4)
            uncertainty_info = {
                "mean_prediction_confidence": mean_conf,
                "mean_foreground_entropy": mean_fg_entropy,
                "confidence_metric": "Softmax Maximum Probability (0.0 to 1.0)",
                "entropy_metric": "Shannon Entropy in nats (lower = higher certainty)"
            }
        inference_time = round(time.time() - start_time, 3)

        # 3. Ground Truth Evaluation if seg was provided
        gt_metrics = None
        region_statuses: Dict[str, str] = {}
        if "label" in processed_data and seg_file is not None:
            gt_tensor = processed_data["label"].unsqueeze(0).to(cls._device)
            gt_metrics, region_statuses = MetricsService.evaluate_ground_truth_with_status(
                prediction_tensor=pred_labels,
                target_tensor=gt_tensor
            )

        # 4. Attach prediction and continuous probability tensors for inversion
        # Note: Invertd expects channel-first tensor matching pipeline structure
        processed_data["pred"] = pred_labels.squeeze(0).cpu()  # [1, H, W, D]
        processed_data["prob"] = probs.squeeze(0).cpu()        # [4, H, W, D]

        # 5. Restore full-volume NIfTI prediction in original space under C:\NeuroResonenceAI\outputs
        prediction_file = output_dir / "prediction.nii.gz"
        ref_nii_path = session_files["FLAIR"]
        ref_nii_info = inspect_nifti_file(ref_nii_path)

        final_pred_arr, unique_labels, original_shape = PostprocessingService.restore_and_save_nifti(
            processed_data=processed_data,
            transform_pipeline=transform_pipeline,
            output_path=prediction_file,
            reference_nii_path=ref_nii_path
        )

        # Verify output only contains allowed labels: {0, 1, 2, 3}
        for lbl in unique_labels:
            if lbl not in [0, 1, 2, 3]:
                raise ValueError(f"Invalid label {lbl} detected in prediction. Allowed: [0, 1, 2, 3]")

        # 6. Compute Tumor Volumetrics
        voxel_spacing = ref_nii_info["zooms"]
        volumetrics = MetricsService.compute_volumetrics(
            prediction_tensor=torch.from_numpy(final_pred_arr),
            voxel_spacing=(voxel_spacing[0], voxel_spacing[1], voxel_spacing[2])
        )

        # Combine region metrics with Dice/HD95 if ground truth was present
        regions_summary = volumetrics["regions"]
        if gt_metrics is not None:
            for region in ["WT", "TC", "ET"]:
                regions_summary[region]["dice"] = gt_metrics.get(f"{region}_dice")
                regions_summary[region]["hd95"] = gt_metrics.get(f"{region}_hd95")

        if gt_metrics is not None:
            special_notes = []
            for reg, st in region_statuses.items():
                if st == "both_empty":
                    special_notes.append(f"{reg}: both empty (Dice=1.0, HD95=0.0)")
                elif st == "missing_prediction":
                    special_notes.append(f"{reg}: HD95 undefined (missing prediction; Dice=0.0)")
                elif st == "false_positive":
                    special_notes.append(f"{reg}: HD95 undefined (false positive; Dice=0.0)")
                elif st == "undefined":
                    special_notes.append(f"{reg}: HD95 undefined")
            if special_notes:
                result_note = "Metrics computed with uploaded ground truth (" + "; ".join(special_notes) + ")"
            else:
                result_note = "Metrics computed with uploaded ground truth"
        else:
            result_note = "Ground truth not provided; Dice/HD95 shown as N/A"

        # 7. Construct final result JSON
        result = {
            "status": "success",
            "session_id": session_id,
            "prediction_file": f"/api/sessions/{session_id}/file/prediction.nii.gz",
            "mri_file": f"/api/sessions/{session_id}/file/flair.nii.gz",
            "original_shape": original_shape,
            "processed_shape": processed_shape,
            "voxel_spacing": [round(s, 3) for s in voxel_spacing],
            "unique_labels": unique_labels,
            "tumor_voxels": volumetrics["tumor_voxels"],
            "tumor_volume_mm3": volumetrics["tumor_volume_mm3"],
            "tumor_volume_cm3": volumetrics["tumor_volume_cm3"],
            "inference_time_seconds": inference_time,
            "device": cls._device,
            "model": VERIFIED_STAGE3_STATS["model_name"],
            "model_version": VERIFIED_STAGE3_STATS["version"],
            "uncertainty_indicators": uncertainty_info,
            "regions": regions_summary,
            "ground_truth_available": gt_metrics is not None,
            "metrics": gt_metrics,
            "note": result_note,
        }

        # Save result.json in outputs session folder on C:
        result_file = output_dir / "result.json"
        with open(result_file, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2)

        return result
