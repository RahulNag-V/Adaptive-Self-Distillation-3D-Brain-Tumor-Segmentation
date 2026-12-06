"""Extensible abbreviation, alias, and typo-tolerant dictionary for Neuro Resonence AI."""

import difflib
import re
from typing import Dict, List, Optional, Tuple

ABBREVIATIONS: Dict[str, Dict[str, str]] = {
    "NRAI": {
        "full_form": "Neuro Resonence AI",
        "summary": "an AI-powered brain tumor segmentation and visualization application.",
        "category": "application",
    },
    "WT": {
        "full_form": "Whole Tumor",
        "summary": "representing the entire segmented tumor region, including the tumor core and surrounding edema.",
        "category": "medical",
    },
    "TC": {
        "full_form": "Tumor Core",
        "summary": "representing the bulk tumor region excluding surrounding edema.",
        "category": "medical",
    },
    "ET": {
        "full_form": "Enhancing Tumor",
        "summary": "representing the active contrast-enhancing tumor region visible on T1ce MRI.",
        "category": "medical",
    },
    "MRI": {
        "full_form": "Magnetic Resonance Imaging",
        "summary": "a non-invasive imaging technique using magnetic fields and radio waves to visualize brain tissues.",
        "category": "medical",
    },
    "UNETR": {
        "full_form": "U-Net Transformer",
        "summary": "a deep learning architecture combining a transformer encoder with a U-Net-style decoder for 3D medical image segmentation.",
        "category": "application",
    },
    "ASD": {
        "full_form": "Adaptive Self-Distillation",
        "summary": "a training framework used in Neuro Resonence AI to transfer knowledge and improve brain tumor segmentation generalization.",
        "category": "application",
    },
    "HD95": {
        "full_form": "95th Percentile Hausdorff Distance",
        "summary": "a boundary-accuracy metric measuring the 95th percentile distance between predicted and reference segmentation surfaces.",
        "category": "medical",
    },
    "DSC": {
        "full_form": "Dice Similarity Coefficient",
        "summary": "a spatial overlap metric (0 to 1) used to evaluate segmentation accuracy.",
        "category": "medical",
    },
    "FLAIR": {
        "full_form": "Fluid-Attenuated Inversion Recovery",
        "summary": "an MRI sequence that suppresses normal cerebrospinal fluid signal to highlight peritumoral edema and lesions.",
        "category": "medical",
    },
    "T1CE": {
        "full_form": "Contrast-Enhanced T1-weighted MRI",
        "summary": "a T1 MRI sequence acquired with gadolinium contrast to highlight enhancing tumor regions.",
        "category": "medical",
    },
    "RAG": {
        "full_form": "Retrieval-Augmented Generation",
        "summary": "an architecture that grounds AI answers in curated, verified knowledge sources.",
        "category": "application",
    },
    "AI": {
        "full_form": "Artificial Intelligence",
        "summary": "computational methods used here to assist with brain MRI segmentation, visualization, and educational explanations.",
        "category": "application",
    },
    "GPU": {
        "full_form": "Graphics Processing Unit",
        "summary": "specialized hardware used for accelerating 3D deep learning training and inference.",
        "category": "application",
    },
    "CUDA": {
        "full_form": "Compute Unified Device Architecture",
        "summary": "NVIDIA's parallel computing platform for GPU-accelerated deep learning.",
        "category": "application",
    },
    "NIFTI": {
        "full_form": "Neuroimaging Informatics Technology Initiative",
        "summary": "a standard neuroimaging volumetric file format (.nii, .nii.gz) used for 3D brain MRI scans.",
        "category": "application",
    },
    "PDF": {
        "full_form": "Portable Document Format",
        "summary": "a document format used for exporting and printing clinical or research MRI reports.",
        "category": "application",
    },
}

TYPO_MAP: Dict[str, str] = {
    "NRIA": "NRAI",
    "NARI": "NRAI",
    "NRI": "NRAI",
    "NEURO RESONANCE": "Neuro Resonence AI",
    "NEURO RESONENCE": "Neuro Resonence AI",
    "NEURO AI": "Neuro Resonence AI",
    "UNET": "UNETR",
    "FLARE": "FLAIR",
    "T1-CE": "T1CE",
    "T1+C": "T1CE",
    "HD-95": "HD95",
}

WORD_TYPO_MAP: Dict[str, str] = {
    "tumore": "tumor",
    "tumar": "tumor",
    "tumer": "tumor",
    "tumour": "tumor",
    "brian": "brain",
    "brin": "brain",
    "reprot": "report",
    "reoprt": "report",
    "segmetation": "segmentation",
    "segmentaton": "segmentation",
    "uplod": "upload",
    "uplode": "upload",
    "medulu": "brain",
    "medhulu": "brain",
    "moolai": "brain",
    "andre": "meaning",
}


def normalize_broken_text(text: str) -> str:
    """Normalize common spelling mistakes and transliterated words for NLU."""
    def _repl(match: re.Match) -> str:
        w = match.group(0)
        return WORD_TYPO_MAP.get(w.lower(), w)

    return re.sub(r"[A-Za-z]+", _repl, text)

APP_IDENTITY_PHRASES = (
    "neuro resonence ai",
    "neuro resonance ai",
    "neuro resonence",
    "neuro ai",
    "nrai",
    "nria",
    "this application",
    "this software",
    "this platform",
    "our application",
    "this project",
    "this app",
)


def normalize_token(token: str) -> str:
    return re.sub(r"[^A-Za-z0-9+_-]", "", token).upper()


def detect_abbreviation_in_query(text: str) -> Tuple[Optional[str], Optional[str]]:
    """Return (canonical_abbr, typo_original) if the query centers on an acronym."""
    tokens = re.findall(r"[A-Za-z0-9+_-]+", text)
    for raw in tokens:
        norm = normalize_token(raw)
        if norm in TYPO_MAP and TYPO_MAP[norm] in ABBREVIATIONS:
            return TYPO_MAP[norm], norm
        if norm in ABBREVIATIONS:
            return norm, None
        # Fuzzy match for short uppercase/mixed acronyms (4-6 chars)
        if 3 <= len(norm) <= 6:
            close = difflib.get_close_matches(norm, list(ABBREVIATIONS.keys()), n=1, cutoff=0.75)
            if close and close[0] in ("NRAI", "UNETR", "FLAIR", "NIFTI", "CUDA"):
                return close[0], norm
    return None, None


def expand_abbreviations_and_aliases(text: str) -> str:
    """Expand recognized abbreviations, typos, and aliases so RAG & routing match accurately."""
    normalized = normalize_broken_text(text)
    expanded_parts: List[str] = [normalized]
    lower = normalized.lower()
    for phrase in APP_IDENTITY_PHRASES:
        if phrase in lower:
            expanded_parts.append("Neuro Resonence AI NRAI application")
            break

    tokens = re.findall(r"[A-Za-z0-9+_-]+", text)
    for raw in tokens:
        norm = normalize_token(raw)
        if norm in TYPO_MAP:
            target = TYPO_MAP[norm]
            expanded_parts.append(target)
            norm = target.upper()
        if norm in ABBREVIATIONS:
            entry = ABBREVIATIONS[norm]
            expanded_parts.append(f"{norm} {entry['full_form']}")
    return " ".join(expanded_parts)


def try_deterministic_abbreviation_answer(text: str, language: str = "auto") -> Optional[str]:
    """Provide crisp direct answers for English single-word/full-form acronym queries."""
    # For non-English scripts (kn, hi, ta, te, etc.), let the LLM/localized path respond in that language
    if language not in ("auto", "en"):
        return None

    lower = text.lower().strip(" ?!.")
    words = lower.split()
    is_short_abbr_query = (
        len(words) <= 5
        and (
            len(words) == 1
            or any(
                cue in lower
                for cue in ("what is", "what's", "full form", "meaning", "stand for", "define", "what does")
            )
        )
    )
    if not is_short_abbr_query:
        return None

    # Do not intercept patient-specific queries like "what is my wt volume"
    if any(p in lower for p in ("my ", "volume", "patient", "report", "measurement", "size")):
        return None

    abbr, typo = detect_abbreviation_in_query(text)
    if not abbr:
        return None

    entry = ABBREVIATIONS[abbr]
    if typo and typo != abbr:
        return f"Did you mean **{abbr}**? It stands for **{entry['full_form']}**, {entry['summary']}"
    return f"**{abbr}** stands for **{entry['full_form']}**, {entry['summary']}"
