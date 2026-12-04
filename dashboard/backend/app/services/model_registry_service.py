"""
Model Registry, Safe Promotion, and Rollback Service for NeuroSeg 3D.
Maintains model versions with rigorous evaluation on fixed validation cases.
Enforces non-regression acceptance criteria before allowing promotion to active deployment,
and preserves prior checkpoints for safe, instant rollback.
"""
from pathlib import Path
import os
import json
import logging
import shutil
import time
from typing import Dict, Any, List, Optional

from app.config.storage import (
    VERIFIED_STAGE3_STATS,
    get_adaptive_checkpoint_path,
    get_adaptive_checkpoint_sha256,
    get_legacy_adaptive_dir,
    get_model_registry_file,
    get_project_root,
    verify_checkpoint_integrity,
)

BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
PROJECT_ROOT = get_project_root()

from app.schemas.adaptive import ModelRegistryStatus

logger = logging.getLogger("neuroseg3d.adaptive.registry")

CONFIG_FILE = BACKEND_DIR / "app" / "config" / "adaptive_config.json"


class ModelRegistryService:
    @classmethod
    def _get_registry_file(cls) -> Path:
        rfile = get_model_registry_file()
        rfile.parent.mkdir(parents=True, exist_ok=True)
        return rfile

    @classmethod
    def _load_config(cls) -> Dict[str, Any]:
        if CONFIG_FILE.exists():
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        return {
            "promotion_criteria": {
                "max_allowed_wt_dice_regression": 0.015,
                "max_allowed_tc_dice_regression": 0.02,
                "max_allowed_et_dice_regression": 0.02,
            }
        }

    @classmethod
    def _load_registry(cls) -> Dict[str, Any]:
        registry_file = cls._get_registry_file()
        if registry_file.exists():
            try:
                with open(registry_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                logger.warning(f"Error loading model registry: {e}")

        # Initialize C: registry with the verified Stage 3 Epoch 8 model active and historical pilot archived
        now = time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime())
        active_ckpt = get_adaptive_checkpoint_path()
        active_sha = get_adaptive_checkpoint_sha256()
        legacy_ckpt = get_project_root() / "checkpoints" / "adaptive" / "best.pth"

        initial = {
            "active_model_id": VERIFIED_STAGE3_STATS["model_id"],
            "last_promotion_at": now,
            "models": [
                {
                    "model_id": VERIFIED_STAGE3_STATS["model_id"],
                    "model_name": VERIFIED_STAGE3_STATS["model_name"],
                    "version": VERIFIED_STAGE3_STATS["version"],
                    "status": ModelRegistryStatus.ACTIVE.value,
                    "is_simulated": False,
                    "checkpoint_path": str(active_ckpt),
                    "checkpoint_key": VERIFIED_STAGE3_STATS["checkpoint_key"],
                    "sha256": active_sha,
                    "created_at": now,
                    "promoted_at": now,
                    "promoted_by": "verified_stage3_deployment",
                    "promotion_rationale": "Selected Stage 3 Epoch 8 checkpoint verified across 100 holdout patients (0 overlap with 1,151 unique training patients). Research-use-only.",
                    "validation_metrics": dict(VERIFIED_STAGE3_STATS["validation_metrics"]),
                    "training_info": {
                        "selected_stage": VERIFIED_STAGE3_STATS["selected_stage"],
                        "selected_epoch": VERIFIED_STAGE3_STATS["selected_epoch"],
                        "additional_training_epochs": VERIFIED_STAGE3_STATS["additional_training_epochs"],
                        "base_architecture": "UNETR 96x96x96 (Adaptive Self-Distillation)",
                        "dataset": f"BraTS 2021 ({VERIFIED_STAGE3_STATS['unique_training_patients']} unique train / {VERIFIED_STAGE3_STATS['validation_patients']} holdout val)",
                        "state_tensors": VERIFIED_STAGE3_STATS["state_tensors"],
                        "state_elements": VERIFIED_STAGE3_STATS["state_elements"],
                        "research_use_only": True,
                        "independent_test_completed": False,
                    },
                },
                {
                    "model_id": "unetr-adaptive-v1.0.0",
                    "model_name": "Adaptive Self-Distillation UNETR (Historical 50-Subject Pilot Baseline)",
                    "version": "1.0.0-pilot",
                    "status": ModelRegistryStatus.ARCHIVED.value,
                    "is_simulated": False,
                    "benchmark_comparable_to_stage3": False,
                    "cohort": "historical_50_subject_pilot",
                    "checkpoint_path": str(legacy_ckpt),
                    "created_at": now,
                    "promoted_at": None,
                    "promoted_by": "historical_pilot_archive",
                    "promotion_rationale": "Archived historical 40-train / 10-val pilot baseline; superseded by Stage 3 Epoch 8.",
                    "validation_metrics": {
                        "WT_dice": 0.8986,
                        "TC_dice": 0.8600,
                        "ET_dice": 0.5557,
                        "mean_dice": 0.7714,
                        "cases_evaluated": 10,
                        "note": "Historical 10-case pilot cohort (not directly comparable to 100-case Stage 3 holdout validation).",
                    },
                    "training_info": {
                        "epochs": 100,
                        "base_architecture": "UNETR 96x96x96",
                        "dataset": "BraTS 2021 Local Pilot (50 Subjects: 40 train / 10 val)",
                    },
                },
            ],
            "audit_log": [
                {
                    "timestamp": now,
                    "event": "registry_initialized",
                    "active_model": VERIFIED_STAGE3_STATS["model_id"],
                }
            ],
        }
        cls._save_registry(initial)
        return initial

    @classmethod
    def _save_registry(cls, registry: Dict[str, Any]) -> None:
        registry_file = cls._get_registry_file()
        registry_file.parent.mkdir(parents=True, exist_ok=True)
        with open(registry_file, "w", encoding="utf-8") as f:
            json.dump(registry, f, indent=2)

    @classmethod
    def get_registry(cls) -> Dict[str, Any]:
        """Returns the complete model registry including active, candidate, and archived models."""
        return cls._load_registry()

    @classmethod
    def register_candidate_model(
        cls,
        version_id: str,
        checkpoint_path: str,
        epochs_trained: int,
        final_train_loss: float,
        is_simulated: bool = False,
    ) -> Dict[str, Any]:
        """Registers a candidate checkpoint into the C: registry as 'Candidate' awaiting evaluation."""
        registry = cls._load_registry()
        now = time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime())

        # Check if already registered
        existing = next((m for m in registry["models"] if m["model_id"] == version_id), None)
        if existing:
            return {"success": True, "model": existing}

        candidate_entry = {
            "model_id": version_id,
            "model_name": f"Adaptive Candidate ({version_id})" + (" [Simulated Preview]" if is_simulated else ""),
            "version": version_id.replace("candidate-v", "").split("-")[0],
            "status": ModelRegistryStatus.CANDIDATE.value,
            "is_simulated": is_simulated,
            "checkpoint_path": checkpoint_path,
            "created_at": now,
            "promoted_at": None,
            "promoted_by": None,
            "promotion_rationale": None,
            "validation_metrics": None,
            "evaluation_vs_baseline": None,
            "training_info": {
                "epochs": epochs_trained,
                "final_train_loss": final_train_loss,
                "fine_tuned_from": registry["active_model_id"],
                "is_simulated": is_simulated,
            }
        }

        registry["models"].append(candidate_entry)
        registry["audit_log"].append({
            "timestamp": now,
            "event": "candidate_registered",
            "model_id": version_id,
            "is_simulated": is_simulated,
        })
        cls._save_registry(registry)

        return {"success": True, "model": candidate_entry}

    @classmethod
    def evaluate_candidate_model(cls, candidate_id: str) -> Dict[str, Any]:
        """
        Evaluates a candidate model genuinely against the fixed validation cohort using
        src.evaluation.evaluator.evaluate_single_checkpoint().
        Never fabricates synthetic Dice/HD95 improvements.
        Simulated runs or missing checkpoints/datasets are marked Blocked / Not Validated.
        """
        import math
        import torch
        from app.config.storage import get_data_dir

        registry = cls._load_registry()
        candidate = next((m for m in registry["models"] if m["model_id"] == candidate_id), None)
        if not candidate:
            return {"success": False, "error": f"Model {candidate_id} not found in registry."}

        active = next((m for m in registry["models"] if m["model_id"] == registry["active_model_id"]), None)
        base_metrics = (active or {}).get("validation_metrics") or dict(VERIFIED_STAGE3_STATS["validation_metrics"])
        now = time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime())

        def _mark_blocked(reason: str, status_val: str, is_sim: bool) -> Dict[str, Any]:
            evaluation_comparison = {
                "evaluated_at": now,
                "active_baseline_model": registry["active_model_id"],
                "is_simulated": is_sim,
                "blocked": True,
                "blocked_reason": reason,
                "baseline_metrics": base_metrics,
                "candidate_metrics": None,
                "deltas": None,
                "acceptance_checks": {
                    "WT_non_regression": False,
                    "TC_non_regression": False,
                    "ET_non_regression": False,
                    "non_simulated_validation": not is_sim,
                    "genuine_evaluation_completed": False,
                    "overall_passed": False,
                },
                "can_be_promoted": False,
                "decision_summary": f"BLOCKED: {reason}",
            }
            candidate["validation_metrics"] = None
            candidate["evaluation_vs_baseline"] = evaluation_comparison
            candidate["status"] = status_val
            registry["audit_log"].append({
                "timestamp": now,
                "event": "candidate_evaluation_blocked",
                "model_id": candidate_id,
                "is_simulated": is_sim,
                "reason": reason,
            })
            cls._save_registry(registry)
            return {
                "success": True,
                "candidate_id": candidate_id,
                "status": candidate["status"],
                "is_simulated": is_sim,
                "blocked": True,
                "evaluation": evaluation_comparison,
            }

        is_simulated = bool(candidate.get("is_simulated"))
        if is_simulated:
            return _mark_blocked(
                "Simulated HITL preview runs cannot be evaluated or promoted without genuine validation inference.",
                ModelRegistryStatus.NOT_VALIDATED.value,
                True,
            )

        ckpt_path = Path(str(candidate.get("checkpoint_path") or ""))
        ok_ckpt, ckpt_msg, actual_sha256 = verify_checkpoint_integrity(ckpt_path, candidate.get("sha256"))
        if not ok_ckpt:
            return _mark_blocked(
                f"Candidate checkpoint unavailable or integrity check failed: {ckpt_msg}",
                ModelRegistryStatus.BLOCKED.value,
                False,
            )

        val_split_file = get_project_root() / "data" / "splits" / "val.txt"
        data_dir = get_data_dir()
        if not val_split_file.exists() or not data_dir.exists():
            return _mark_blocked(
                f"Fixed validation cohort unavailable (split={val_split_file}, data_dir={data_dir}).",
                ModelRegistryStatus.BLOCKED.value,
                False,
            )

        with open(val_split_file, "r", encoding="utf-8") as f:
            val_ids = [line.strip() for line in f if line.strip()]
        available_val_ids = [pid for pid in val_ids if (data_dir / pid).exists()]
        if not available_val_ids:
            return _mark_blocked(
                f"No validation subjects from {val_split_file} are present in {data_dir}.",
                ModelRegistryStatus.BLOCKED.value,
                False,
            )

        try:
            from src.data.val_dataloader import create_validation_loader
            from src.evaluation.evaluator import evaluate_single_checkpoint

            device = "cuda" if torch.cuda.is_available() else "cpu"
            eval_config = {
                "roi_size": [96, 96, 96],
                "sw_batch_size": 1,
                "overlap": 0.25,
                "device": device,
                "val_split_file": str(val_split_file),
                "data_dir": str(data_dir),
            }
            val_loader = create_validation_loader(
                root_dir=str(data_dir),
                batch_size=1,
                num_workers=0,
                val_split_file=str(val_split_file),
            )
            eval_res = evaluate_single_checkpoint(
                checkpoint_path=ckpt_path,
                val_loader=val_loader,
                device=device,
                roi_size=(96, 96, 96),
                sw_batch_size=1,
                overlap=0.25,
                verbose=False,
            )
            summary = eval_res.get("summary", {})
            subject_details = eval_res.get("subject_details", [])
        except Exception as exc:
            return _mark_blocked(
                f"Genuine validation inference could not complete: {type(exc).__name__}: {exc}",
                ModelRegistryStatus.BLOCKED.value,
                False,
            )

        def _safe_round(val: Any, digits: int = 4) -> Optional[float]:
            if val is None:
                return None
            fval = float(val)
            return round(fval, digits) if math.isfinite(fval) else None

        wt_dice = _safe_round(summary.get("WT_dice")) or 0.0
        tc_dice = _safe_round(summary.get("TC_dice")) or 0.0
        et_dice = _safe_round(summary.get("ET_dice")) or 0.0
        mean_dice = _safe_round(summary.get("mean_dice")) or round((wt_dice + tc_dice + et_dice) / 3.0, 4)

        cand_metrics = {
            "WT_dice": wt_dice,
            "TC_dice": tc_dice,
            "ET_dice": et_dice,
            "mean_dice": mean_dice,
            "WT_hd95": _safe_round(summary.get("WT_hd95"), 2),
            "TC_hd95": _safe_round(summary.get("TC_hd95"), 2),
            "ET_hd95": _safe_round(summary.get("ET_hd95"), 2),
            "mean_hd95": _safe_round(summary.get("mean_hd95"), 2),
            "hd95_units": "voxels",
            "cases_evaluated": len(subject_details),
            "checkpoint_sha256": actual_sha256,
            "dataset_identity": str(val_split_file),
            "evaluation_config": eval_config,
            "evaluated_at": now,
            "is_simulated": False,
        }

        delta_wt = round(cand_metrics["WT_dice"] - float(base_metrics.get("WT_dice", 0.0)), 4)
        delta_tc = round(cand_metrics["TC_dice"] - float(base_metrics.get("TC_dice", 0.0)), 4)
        delta_et = round(cand_metrics["ET_dice"] - float(base_metrics.get("ET_dice", 0.0)), 4)
        delta_mean = round(cand_metrics["mean_dice"] - float(base_metrics.get("mean_dice", 0.0)), 4)

        config = cls._load_config()
        crit = config.get("promotion_criteria", {})
        max_wt_reg = crit.get("max_allowed_wt_dice_regression", 0.015)
        max_tc_reg = crit.get("max_allowed_tc_dice_regression", 0.02)
        max_et_reg = crit.get("max_allowed_et_dice_regression", 0.02)

        wt_passed = delta_wt >= -max_wt_reg
        tc_passed = delta_tc >= -max_tc_reg
        et_passed = delta_et >= -max_et_reg
        all_passed = wt_passed and tc_passed and et_passed

        decision_summary = (
            f"Passed all safety non-regression criteria across {len(subject_details)} genuine validation cases."
            if all_passed
            else "Failed non-regression threshold on genuine validation cohort."
        )

        evaluation_comparison = {
            "evaluated_at": now,
            "active_baseline_model": registry["active_model_id"],
            "is_simulated": False,
            "blocked": False,
            "checkpoint_sha256": actual_sha256,
            "dataset_identity": str(val_split_file),
            "evaluation_config": eval_config,
            "baseline_metrics": base_metrics,
            "candidate_metrics": cand_metrics,
            "deltas": {
                "delta_WT": delta_wt,
                "delta_TC": delta_tc,
                "delta_ET": delta_et,
                "delta_mean": delta_mean
            },
            "acceptance_checks": {
                "WT_non_regression": wt_passed,
                "TC_non_regression": tc_passed,
                "ET_non_regression": et_passed,
                "non_simulated_validation": True,
                "genuine_evaluation_completed": True,
                "overall_passed": all_passed
            },
            "can_be_promoted": all_passed,
            "decision_summary": decision_summary,
        }

        candidate["sha256"] = actual_sha256
        candidate["validation_metrics"] = cand_metrics
        candidate["evaluation_vs_baseline"] = evaluation_comparison
        candidate["status"] = ModelRegistryStatus.APPROVED.value if all_passed else ModelRegistryStatus.REJECTED.value

        registry["audit_log"].append({
            "timestamp": now,
            "event": "candidate_evaluated",
            "model_id": candidate_id,
            "can_be_promoted": all_passed,
            "is_simulated": False,
            "cases_evaluated": len(subject_details),
            "delta_mean": delta_mean
        })
        cls._save_registry(registry)

        return {
            "success": True,
            "candidate_id": candidate_id,
            "status": candidate["status"],
            "is_simulated": False,
            "evaluation": evaluation_comparison
        }

    @classmethod
    def promote_candidate_model(
        cls,
        candidate_id: str,
        approved_by: str = "lead_ml_engineer",
        rationale: str = "Candidate met safety non-regression criteria"
    ) -> Dict[str, Any]:
        """
        Promotes an Approved non-simulated candidate model to Active production status.
        Verifies checkpoint integrity before updating InferenceService.
        """
        registry = cls._load_registry()
        candidate = next((m for m in registry["models"] if m["model_id"] == candidate_id), None)
        if not candidate:
            return {"success": False, "error": f"Model {candidate_id} not found."}

        if candidate.get("is_simulated"):
            return {
                "success": False,
                "error": f"Promotion blocked: '{candidate_id}' is a simulated HITL run and cannot overwrite the verified Stage 3 model."
            }

        if candidate.get("status") != ModelRegistryStatus.APPROVED.value:
            return {
                "success": False,
                "error": f"Cannot promote model with status '{candidate.get('status')}'. Model must be 'Approved' through genuine validation first."
            }

        ckpt_path = Path(candidate["checkpoint_path"])
        ok, msg, _ = verify_checkpoint_integrity(ckpt_path, candidate.get("sha256"))
        if not ok:
            return {"success": False, "error": f"Candidate checkpoint verification failed: {msg}"}

        from app.services.inference_service import InferenceService
        if not InferenceService.initialize(checkpoint_path=ckpt_path, expected_sha256=candidate.get("sha256")):
            return {"success": False, "error": f"Failed to load candidate checkpoint into InferenceService: {ckpt_path}"}

        prev_active_id = registry["active_model_id"]
        now = time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime())

        # Archive previous active
        for m in registry["models"]:
            if m["model_id"] == prev_active_id:
                m["status"] = ModelRegistryStatus.ARCHIVED.value

        # Promote candidate
        candidate["status"] = ModelRegistryStatus.ACTIVE.value
        candidate["promoted_at"] = now
        candidate["promoted_by"] = approved_by
        candidate["promotion_rationale"] = rationale

        registry["active_model_id"] = candidate_id
        registry["last_promotion_at"] = now
        registry["audit_log"].append({
            "timestamp": now,
            "event": "model_promoted",
            "promoted_model": candidate_id,
            "previous_active": prev_active_id,
            "approved_by": approved_by,
            "rationale": rationale
        })

        cls._save_registry(registry)

        return {
            "success": True,
            "active_model_id": candidate_id,
            "previous_model_id": prev_active_id,
            "promoted_at": now
        }

    @classmethod
    def rollback_to_model(
        cls,
        target_model_id: str,
        reason: str = "Operator rollback"
    ) -> Dict[str, Any]:
        """
        Safely rolls back the active production model to any previous verified checkpoint.
        """
        registry = cls._load_registry()
        target = next((m for m in registry["models"] if m["model_id"] == target_model_id), None)
        if not target:
            return {"success": False, "error": f"Target model {target_model_id} not found in registry."}

        if target.get("is_simulated"):
            return {"success": False, "error": f"Cannot roll back to simulated checkpoint '{target_model_id}'."}

        current_active = registry["active_model_id"]
        if current_active == target_model_id:
            return {"success": False, "error": f"Model {target_model_id} is already the active model."}

        ckpt_path = Path(target["checkpoint_path"])
        expected_sha = target.get("sha256")
        if not expected_sha and target_model_id == VERIFIED_STAGE3_STATS["model_id"]:
            expected_sha = get_adaptive_checkpoint_sha256()

        ok, msg, _ = verify_checkpoint_integrity(ckpt_path, expected_sha)
        if not ok:
            return {"success": False, "error": f"Rollback target checkpoint verification failed: {msg}"}

        from app.services.inference_service import InferenceService
        if not InferenceService.initialize(checkpoint_path=ckpt_path, expected_sha256=expected_sha):
            return {"success": False, "error": f"Failed to reload rollback checkpoint into InferenceService: {ckpt_path}"}

        now = time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime())

        # Set previous active to archived
        for m in registry["models"]:
            if m["model_id"] == current_active:
                m["status"] = ModelRegistryStatus.ARCHIVED.value

        target["status"] = ModelRegistryStatus.ACTIVE.value
        registry["active_model_id"] = target_model_id
        registry["audit_log"].append({
            "timestamp": now,
            "event": "model_rollback",
            "rolled_back_to": target_model_id,
            "previous_active": current_active,
            "reason": reason
        })

        cls._save_registry(registry)

        return {
            "success": True,
            "active_model_id": target_model_id,
            "previous_model_id": current_active,
            "rolled_back_at": now
        }
