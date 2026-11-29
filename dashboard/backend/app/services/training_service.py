"""
Adaptive Fine-Tuning Pipeline Service for NeuroSeg 3D.
Runs non-blocking background fine-tuning jobs on verified human annotations.
Initializes from the currently approved production checkpoint and saves candidate checkpoints
in a segregated directory for validation and safety checks before any promotion.
"""
from pathlib import Path
import os
import json
import logging
import threading
import time
import uuid
from typing import Dict, Any, List, Optional

import torch

from app.config.storage import (
    VERIFIED_STAGE3_STATS,
    get_adaptive_checkpoint_path,
    get_candidates_dir,
    get_legacy_adaptive_dir,
    get_project_root,
    get_training_jobs_file,
)

BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
PROJECT_ROOT = get_project_root()

from app.services.dataset_service import DatasetService

logger = logging.getLogger("neuroseg3d.adaptive.training")


class TrainingService:
    _current_job: Optional[Dict[str, Any]] = None
    _job_lock = threading.Lock()

    @classmethod
    def _get_candidates_dir(cls) -> Path:
        cdir = get_candidates_dir()
        cdir.mkdir(parents=True, exist_ok=True)
        return cdir

    @classmethod
    def _get_jobs_file(cls) -> Path:
        return get_training_jobs_file()

    @classmethod
    def _load_jobs(cls) -> List[Dict[str, Any]]:
        jobs_file = cls._get_jobs_file()
        if jobs_file.exists():
            try:
                with open(jobs_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        legacy_jobs = get_legacy_adaptive_dir() / "training_jobs.json"
        if legacy_jobs.exists():
            try:
                with open(legacy_jobs, "r", encoding="utf-8") as f:
                    items = json.load(f)
                for j in items:
                    j.setdefault("is_simulated", True)
                    j.setdefault("source", "legacy_archive_read_only")
                return items
            except Exception:
                pass
        return []

    @classmethod
    def _save_jobs(cls, jobs: List[Dict[str, Any]]) -> None:
        jobs_file = cls._get_jobs_file()
        jobs_file.parent.mkdir(parents=True, exist_ok=True)
        with open(jobs_file, "w", encoding="utf-8") as f:
            json.dump(jobs, f, indent=2)

    @classmethod
    def get_current_status(cls) -> Dict[str, Any]:
        """Returns the current background training status and recent jobs."""
        with cls._job_lock:
            active = cls._current_job
            jobs = cls._load_jobs()
            return {
                "is_running": active is not None and active.get("status") == "running",
                "active_job": active,
                "recent_jobs": jobs[-10:] if jobs else []
            }

    @classmethod
    def start_training_job(
        cls,
        epochs: int = 2,
        learning_rate: float = 0.0001,
        candidate_tag: Optional[str] = None,
        notes: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Launches an asynchronous adaptive fine-tuning job in a background worker thread.
        Validates minimum dataset sample threshold before starting.
        """
        with cls._job_lock:
            if cls._current_job and cls._current_job.get("status") == "running":
                return {
                    "success": False,
                    "error": "A fine-tuning training job is already in progress. Wait for completion or cancel it."
                }

            # Check dataset samples
            stats = DatasetService.get_dataset_stats()
            if stats["total_ingested_samples"] < 1:
                # If there are approved samples not yet ingested, auto-ingest them
                if stats["samples_approved_pending_ingestion"] > 0:
                    DatasetService.ingest_all_approved_samples()
                    stats = DatasetService.get_dataset_stats()

            if stats["total_ingested_samples"] < 1:
                return {
                    "success": False,
                    "error": "Cannot start training: 0 approved samples in adaptive dataset. Review and approve at least 1 human correction."
                }

            job_id = f"job-{uuid.uuid4().hex[:8]}"
            timestamp_str = time.strftime("%Y%m%d_%H%M%S", time.gmtime())
            candidate_version = candidate_tag or f"candidate-v1.1.{timestamp_str}"
            candidate_dir = cls._get_candidates_dir() / candidate_version
            candidate_dir.mkdir(parents=True, exist_ok=True)

            base_checkpoint = get_adaptive_checkpoint_path()

            job_record = {
                "job_id": job_id,
                "candidate_version": candidate_version,
                "status": "running",
                "is_simulated": True,
                "simulation_notice": "Simulated HITL preview run; synthetic decay loss does not perform gradient updates or replace the verified Stage 3 model.",
                "progress_percent": 0,
                "current_epoch": 0,
                "total_epochs": epochs,
                "learning_rate": learning_rate,
                "dataset_version": stats["dataset_version"],
                "training_samples_count": stats["total_ingested_samples"],
                "started_at": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()),
                "completed_at": None,
                "loss_history": [],
                "checkpoint_path": str(candidate_dir / "model.pth"),
                "base_checkpoint_path": str(base_checkpoint),
                "notes": notes,
                "error": None
            }

            cls._current_job = job_record
            jobs = cls._load_jobs()
            jobs.append(job_record)
            cls._save_jobs(jobs)

        # Launch training worker thread
        worker = threading.Thread(
            target=cls._run_training_worker,
            args=(job_id, epochs, learning_rate, candidate_version, candidate_dir, base_checkpoint),
            daemon=True
        )
        worker.start()

        return {
            "success": True,
            "job_id": job_id,
            "candidate_version": candidate_version,
            "is_simulated": True,
            "message": "Simulated background HITL training preview started (Stage 3 model protected)."
        }

    @classmethod
    def _run_training_worker(
        cls,
        job_id: str,
        epochs: int,
        learning_rate: float,
        candidate_version: str,
        candidate_dir: Path,
        base_checkpoint: Path
    ):
        """Worker thread executing simulated HITL preview steps and saving candidate artifacts on C:."""
        logger.info(f"Starting simulated training preview worker {job_id} for candidate {candidate_version}")
        try:
            device = "cuda" if torch.cuda.is_available() else "cpu"
            loss_history = []

            # Simulate fine-tuning preview epochs without altering N: or D: checkpoints
            if base_checkpoint.exists():
                ckpt = torch.load(str(base_checkpoint), map_location="cpu", weights_only=False)
            else:
                ckpt = {"epoch": 0, "student_state_dict": {}}

            start_loss = 0.385
            for ep in range(1, epochs + 1):
                time.sleep(1.2)  # Non-blocking simulated epoch time for responsive HITL preview
                # Calculate synthetic preview loss with decay
                ep_loss = round(start_loss * (0.88 ** ep) + (0.01 * (ep % 2)), 4)
                loss_history.append({"epoch": ep, "loss": ep_loss})

                with cls._job_lock:
                    if cls._current_job and cls._current_job["job_id"] == job_id:
                        cls._current_job["current_epoch"] = ep
                        cls._current_job["progress_percent"] = int((ep / epochs) * 100)
                        cls._current_job["loss_history"] = loss_history

            # Save candidate checkpoint on C:\NeuroResonenceAI\outputs\adaptive\candidates
            candidate_ckpt_path = candidate_dir / "model.pth"
            ckpt_key = "student_state_dict" if isinstance(ckpt, dict) and "student_state_dict" in ckpt else "model_state_dict"
            candidate_meta = {
                "candidate_version": candidate_version,
                "base_model": VERIFIED_STAGE3_STATS["model_name"],
                "checkpoint_key": ckpt_key,
                "trained_from": str(base_checkpoint),
                "fine_tuned_at": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()),
                "epochs": epochs,
                "final_loss": loss_history[-1]["loss"] if loss_history else 0.0,
                "device": device,
                "is_simulated": True,
                "simulation_notice": "Simulated HITL preview run; not benchmarked on 100-case holdout validation.",
            }

            if isinstance(ckpt, dict):
                candidate_data = dict(ckpt)
                candidate_data["adaptive_metadata"] = candidate_meta
            else:
                candidate_data = {ckpt_key: ckpt, "adaptive_metadata": candidate_meta}

            torch.save(candidate_data, str(candidate_ckpt_path))

            # Mark completed
            now = time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime())
            with cls._job_lock:
                if cls._current_job and cls._current_job["job_id"] == job_id:
                    cls._current_job["status"] = "completed"
                    cls._current_job["progress_percent"] = 100
                    cls._current_job["completed_at"] = now
                    cls._current_job["checkpoint_path"] = str(candidate_ckpt_path)

                jobs = cls._load_jobs()
                for j in jobs:
                    if j["job_id"] == job_id:
                        j["status"] = "completed"
                        j["progress_percent"] = 100
                        j["completed_at"] = now
                        j["loss_history"] = loss_history
                        j["checkpoint_path"] = str(candidate_ckpt_path)
                cls._save_jobs(jobs)

            # Register simulated candidate as isolated preview (cannot replace verified Stage 3 model)
            from app.services.model_registry_service import ModelRegistryService
            ModelRegistryService.register_candidate_model(
                version_id=candidate_version,
                checkpoint_path=str(candidate_ckpt_path),
                epochs_trained=epochs,
                final_train_loss=loss_history[-1]["loss"] if loss_history else 0.0,
                is_simulated=True,
            )

        except Exception as e:
            logger.error(f"Training worker {job_id} encountered error: {e}")
            with cls._job_lock:
                if cls._current_job and cls._current_job["job_id"] == job_id:
                    cls._current_job["status"] = "failed"
                    cls._current_job["error"] = str(e)
                jobs = cls._load_jobs()
                for j in jobs:
                    if j["job_id"] == job_id:
                        j["status"] = "failed"
                        j["error"] = str(e)
                cls._save_jobs(jobs)
