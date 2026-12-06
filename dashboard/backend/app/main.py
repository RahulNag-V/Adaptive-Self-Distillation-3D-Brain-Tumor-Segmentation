"""
NeuroSeg 3D - FastAPI Backend Application
Loads Adaptive Self-Distillation checkpoint once at startup and serves inference API.
"""
import logging
from logging.handlers import RotatingFileHandler
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config.storage import (
    ensure_runtime_directories,
    get_logs_dir,
    validate_split_configuration,
)
from app.api.routes import router
from app.api.patient_case_routes import router as patient_case_router
from app.api.adaptive_routes import router as adaptive_router
from app.authentication.routes import router as auth_router
from app.profile.routes import router as profile_router
from app.clinical_report_export.routes import router as report_export_router
from app.api.security_policy_pdf import router as security_policy_router
from app.anatomical_localization.routes import router as localization_router
from app.database.db import cleanup_expired_patient_cases, init_db
from app.services.inference_service import InferenceService
from app.utils.nifti_utils import cleanup_expired_runtime_sessions


def _configure_logging() -> None:
    logs_dir = get_logs_dir()
    logs_dir.mkdir(parents=True, exist_ok=True)
    log_file = logs_dir / "neuroseg3d_backend.log"
    root_logger = logging.getLogger("neuroseg3d")
    if not any(isinstance(h, RotatingFileHandler) for h in root_logger.handlers):
        root_logger.setLevel(logging.INFO)
        fh = RotatingFileHandler(log_file, maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8")
        fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s"))
        root_logger.addHandler(fh)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Ensure C: runtime dirs, configure C: logging, check split integrity, and load Stage 3 model from N:
    ensure_runtime_directories()
    _configure_logging()
    init_db()
    try:
        cleanup_expired_patient_cases()
    except Exception as exc:
        logging.getLogger("neuroseg3d").warning("Expired case cleanup skipped: %s", type(exc).__name__)
    split_status = validate_split_configuration()
    if not split_status.get("splits_disjoint"):
        logging.getLogger("neuroseg3d").error("Dataset split overlap detected: %s", split_status)
    try:
        cleanup_expired_runtime_sessions(dry_run=False)
    except Exception as exc:
        logging.getLogger("neuroseg3d").warning("Startup retention cleanup skipped: %s", type(exc).__name__)
    InferenceService.initialize()
    yield
    # Shutdown logic if needed


_is_prod = os.getenv("APP_ENV", "development").strip().lower() == "production"
app = FastAPI(
    title="NeuroSeg 3D API",
    description="Backend API for NeuroSeg 3D - Adaptive Self-Distillation 3D Brain Tumor Segmentation",
    version="1.0.0",
    docs_url=None if _is_prod else "/docs",
    redoc_url=None if _is_prod else "/redoc",
    lifespan=lifespan
)

# Configure CORS to allow frontend communication
allowed_origins = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "https://neurovision-ai-3d.web.app",
    "https://neurovision-ai-3d.firebaseapp.com",
]
env_origins = os.getenv("ALLOWED_ORIGINS", "")
if env_origins:
    for origin in env_origins.split(","):
        clean = origin.strip().rstrip("/")
        if clean and clean != "*" and clean not in allowed_origins:
            allowed_origins.append(clean)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API routes
app.include_router(router)
app.include_router(patient_case_router)
app.include_router(adaptive_router)
app.include_router(auth_router)
app.include_router(profile_router)
app.include_router(report_export_router)
app.include_router(security_policy_router)
app.include_router(localization_router)


@app.get("/")
def root():
    return {
        "name": "NeuroSeg 3D API",
        "status": "online",
        "model_ready": InferenceService.is_ready(),
        "health_check": "/api/health",
        "docs": "/docs"
    }
