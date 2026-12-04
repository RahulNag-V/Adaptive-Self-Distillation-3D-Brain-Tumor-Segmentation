"""
2D Brain Tumor Classification Service for dashboard backend.
Loads checkpoints/classifier/best.pth on demand or startup.
"""
import io
import os
import time
from pathlib import Path
from typing import Dict, Any
from PIL import Image, UnidentifiedImageError
import torch

from src.classifier.model import build_model
from src.classifier.dataset import get_val_transforms, CLASS_NAMES

from app.config.storage import (
    check_file_available,
    get_classifier_checkpoint_path,
    get_project_root,
    is_strict_checkpoint_no_fallback,
)

PROJECT_ROOT = get_project_root()

class ClassificationService:
    _model = None
    _device = None

    @classmethod
    def get_model(cls):
        if cls._model is None:
            cls._device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
            ckpt_path = get_classifier_checkpoint_path()
            ok, msg = check_file_available(ckpt_path)
            if not ok and not is_strict_checkpoint_no_fallback():
                rel_ckpt = Path("checkpoints/classifier/best.pth")
                rel_ok, _ = check_file_available(rel_ckpt)
                if rel_ok:
                    ckpt_path = rel_ckpt
                    ok = True
            if not ok:
                raise FileNotFoundError(f"Classifier checkpoint unavailable at {ckpt_path}: {msg}")
            model = build_model(num_classes=len(CLASS_NAMES), pretrained=False)
            checkpoint = torch.load(ckpt_path, map_location=cls._device)
            model.load_state_dict(checkpoint["model_state_dict"])
            model.to(cls._device)
            model.eval()
            cls._model = model
        return cls._model, cls._device

    @classmethod
    def classify_image_bytes(cls, image_bytes: bytes) -> Dict[str, Any]:
        if not image_bytes:
            raise ValueError("Uploaded image file is empty.")

        try:
            with Image.open(io.BytesIO(image_bytes)) as probe:
                img_format = (probe.format or "").upper()
                probe.verify()
            if img_format not in {"JPEG", "JPG", "PNG"}:
                raise ValueError(f"Unsupported image format '{img_format or 'unknown'}'. Expected JPEG or PNG.")
            with Image.open(io.BytesIO(image_bytes)) as opened:
                img = opened.convert("RGB")
        except ValueError:
            raise
        except (UnidentifiedImageError, OSError, SyntaxError) as exc:
            raise ValueError("Invalid or corrupted image file. Please upload a valid JPG or PNG scan.") from exc

        model, device = cls.get_model()

        transform = get_val_transforms(image_size=224)
        tensor_input = transform(img).unsqueeze(0).to(device)
        
        if device.type == "cuda":
            torch.cuda.synchronize()
        t0 = time.time()
        
        with torch.no_grad():
            logits = model(tensor_input)
            probs = torch.softmax(logits, dim=1).squeeze(0)
            
        if device.type == "cuda":
            torch.cuda.synchronize()
        inference_time = time.time() - t0
        
        pred_idx = torch.argmax(probs).item()
        pred_class = CLASS_NAMES[pred_idx]
        pred_conf = float(probs[pred_idx].item())
        
        prob_dict = {CLASS_NAMES[i]: float(probs[i].item()) for i in range(len(CLASS_NAMES))}
        
        return {
            "predicted_class": pred_class,
            "confidence": pred_conf,
            "probabilities": prob_dict,
            "inference_time_seconds": inference_time,
            "inference_time_ms": round(inference_time * 1000.0, 2),
            "model": "EfficientNet-B0",
            "device": "CUDA" if device.type == "cuda" else "CPU"
        }
