"""Centralized Hybrid Question-Intent & Report Intelligence Engine for Neuro AI Assistant."""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional, Tuple

from app.schemas.report import PatientReport

# Spelling & colloquial normalization applied before intent classification
TYPO_REPLACEMENTS: Tuple[Tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\btumr\b|\btumer\b|\btumour\b", re.I), "tumor"),
    (re.compile(r"\bvolum\b|\bvol\b", re.I), "volume"),
    (re.compile(r"\bdimentions?\b|\bdimensons?\b|\bdims\b", re.I), "dimensions"),
    (re.compile(r"\blocalisation\b|\blocalizaton\b|\bloc\b", re.I), "localization"),
    (re.compile(r"\bhemispere\b|\bhemishpere\b", re.I), "hemisphere"),
    (re.compile(r"\bfrntal\b", re.I), "frontal"),
    (re.compile(r"\btemporel\b", re.I), "temporal"),
    (re.compile(r"\bparietel\b", re.I), "parietal"),
    (re.compile(r"\boccipitel\b", re.I), "occipital"),
    (re.compile(r"\bcerebelum\b", re.I), "cerebellum"),
    (re.compile(r"\bbrainstm\b", re.I), "brainstem"),
    (re.compile(r"\benhansing\b|\benhancng\b", re.I), "enhancing"),
    (re.compile(r"\breigon\b|\breigons\b", re.I), "region"),
    (re.compile(r"\bclssification\b|\bclasification\b", re.I), "classification"),
    (re.compile(r"\bstge\b", re.I), "stage"),
    (re.compile(r"ಎಷ್ಟು|ಗಾತ್ರ", re.U), " volume "),
    (re.compile(r"ಎಲ್ಲಿ", re.U), " where located "),
    (re.compile(r"ಹಂತ", re.U), " stage "),
)


def normalize_medical_query(text: str) -> str:
    """Normalize spelling errors, abbreviations, and regional cues for intent matching."""
    cleaned = text.strip()
    for pat, repl in TYPO_REPLACEMENTS:
        cleaned = pat.sub(repl, cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def _is_definition_request(q: str) -> bool:
    """Return True if the user is asking for a definition/meaning rather than a patient measurement."""
    return bool(
        re.search(
            r"\b(?:what\s+(?:is|are|does)\s+(?:a|an|the)?\s*(?:wt|tc|et|whole\s+tumor|tumor\s+core|enhancing\s+tumor|flair|t1|t1ce|t2|mri|axial|coronal|sagittal|anatomical\s+registration)|define|meaning\s+of|what\s+do\s+wt,\s*tc,\s*(?:and\s+)?et\s+mean|difference\s+between\s+tumor\s+volume\s+and\s+dimensions)\b",
            q,
        )
    )


def classify_smart_intent(
    message: str,
    has_active_report: bool,
    last_topic_question: Optional[str] = None,
) -> Optional[str]:
    """
    Classify user query into a precise sub-intent for instant/direct routing.
    Returns None when general RAG/conversation handling should run.
    """
    q = normalize_medical_query(message).lower()

    # 0. Direct Patient Information intents (fast, deterministic lookup; no RAG)
    if re.search(
        r"\b(?:who\s+is\s+(?:the\s+)?(?:current\s+|this\s+)?patient|patient(?:'s)?\s+name|give\s+me\s+(?:the\s+)?patient\s+details|patient\s+details|patient\s+information|current\s+patient(?!'s\s+report|\s+report))\b",
        q,
    ) and not any(w in q for w in ("report", "summarize", "protect", "privacy", "neuro resonence")):
        return "patient_identity"
    if re.search(r"\b(?:patient(?:'s)?\s+age|how\s+old\s+is\s+(?:the\s+)?patient|what\s+is\s+(?:the\s+)?(?:patient(?:'s)?\s+)?age)\b", q):
        return "patient_age"
    if re.search(r"\b(?:patient(?:'s)?\s+(?:gender|sex)|what\s+is\s+(?:the\s+)?(?:patient(?:'s)?\s+)?(?:gender|sex)|male\s+or\s+female)\b", q):
        return "patient_gender"
    if re.search(r"\b(?:what\s+is\s+(?:the\s+)?patient\s*(?:id|mrn|reference\s*id)|patient(?:'s)?\s+(?:id|mrn|reference\s*id)|case\s+id)\b", q):
        return "patient_id"
    if re.search(r"\b(?:when\s+was\s+(?:the\s+)?(?:mri\s+examination|mri\s+scan|mri|scan|examination)\s+(?:performed|done|taken)|(?:exam|examination|scan)\s+date)\b", q):
        return "exam_date"
    if re.search(r"\b(?:clinical\s+indication|reason\s+for\s+(?:the\s+)?(?:mri|scan)|referring\s+(?:physician|doctor)|patient(?:'s)?\s+symptoms)\b", q):
        return "clinical_indication"

    # 1. Medical limitations: Clinical stage / WHO grade / malignancy / diagnosis confirmation
    if re.search(
        r"\b(?:stage|grade|who\s+grade|benign|malignant|cancerous|cancer\b|confirm\s+(?:a\s+)?diagnosis|determine\s+(?:the\s+)?tumor\s+grade|is\s+this\s+(?:a\s+)?(?:glioma|glioblastoma|meningioma))\b",
        q,
    ):
        return "clinical_stage_grade"

    # 2. Patient concerns, prognosis, treatment, growth, next steps
    if re.search(
        r"\b(?:is\s+this\s+(?:condition\s+)?serious|should\s+i\s+be\s+worried|can\s+this\s+tumor\s+be\s+treated|recover\s+completely|need\s+surgery|chemotherapy|radiation\s+therapy|is\s+the\s+tumor\s+growing|has\s+the\s+tumor\s+spread|what\s+should\s+i\s+do\s+next|which\s+specialist|questions\s+should\s+i\s+ask|replace\s+a\s+doctor|how\s+accurate\s+is\s+my\s+individual\s+report)\b",
        q,
    ):
        return "medical_limitation_concern"

    # 3. MRI sequences, views, and actual application color legend (Route C)
    if re.search(
        r"\b(?:what\s+is\s+(?:flair|t1ce|t1|t2)|why\s+are\s+four\s+mri\s+sequences|what\s+is\s+the\s+(?:axial|coronal|sagittal)\s+view|colored\s+segmentation\s+overlays|yellow\s+region|blue\s+region|cyan\s+region|segmentation\s+mask\s+show|difference\s+between\s+(?:the\s+)?original\s+mri|peak\s+tumor\s+slice|mri\s+regions\s+brighter)\b",
        q,
    ):
        return "mri_sequences_views"

    # 4. Model-level benchmarks & validation questions (Route C)
    if re.search(
        r"\b(?:dice\s+score|hd95|validation\s+performance|clinically\s+validated|case-specific\s+measurement\s+or\s+a\s+research\s+benchmark|every\s+type\s+of\s+brain\s+tumor|limitations\s+of\s+this\s+segmentation)\b",
        q,
    ):
        return "model_benchmarks"

    # 5. Difference between volume and dimensions (educational)
    if "difference between" in q and "volume" in q and "dimension" in q:
        return "diff_volume_dimensions"

    # 6. Brain region functions (requires region/lobe/function context)
    if re.search(
        r"\b(?:what\s+(?:does|functions\s+does|is\s+the\s+function)\s+(?:the\s+|this\s+|these\s+|affected\s+|most\s+affected\s+|frontal|temporal|parietal|occipital|cerebellum|brainstem)[^\n]*?(?:region|lobe|area|cerebellum|brainstem|do|perform|control)|normally\s+do|associated\s+with\s+(?:memory|speech|movement|vision)|affect\s+my\s+memory|overlap\s+mean\s+that\s+brain\s+function\s+is\s+impaired|functions\s+of\s+(?:these|the|their)\s+regions|what\s+are\s+their\s+functions)\b",
        q,
    ):
        return "region_functions"

    # 7. Definitions of WT/TC/ET (only when NOT asking for patient volume/size/extent)
    if _is_definition_request(q) and not re.search(r"\b(?:my|this|report|volume|size|extent|how\s+big|how\s+much)\b", q):
        return None

    # 8a. Dimensions / extents (check before generic volume cues)
    if re.search(r"\b(?:dimensions|axial\s+extent|coronal\s+extent|sagittal\s+extent|length|width|height)\b", q):
        return "dimensions"

    # 8b. Specific compartment volumes & comparisons
    if re.search(r"\b(?:compare\s+wt,\s*tc|highest\s+volume|percentage\s+of\s+the\s+whole\s+tumor|exact\s+tumor\s+volume)\b", q):
        return "vol_compare"

    has_size_cue = bool(re.search(r"\b(?:volume|size|how\s+big|how\s+large|how\s+much|measurement|cm3|cm³)\b", q))
    is_short_tc = has_active_report and bool(re.search(r"^(?:what\s+about\s+|and\s+(?:the\s+)?)?(?:tc|tumor\s+core)\??$", q))
    is_short_et = has_active_report and bool(re.search(r"^(?:what\s+about\s+|and\s+(?:the\s+)?)?(?:et|enhancing\s+tumor)\??$", q))
    is_short_wt = has_active_report and bool(re.search(r"^(?:what\s+about\s+|and\s+(?:the\s+)?)?(?:wt|whole\s+tumor)\??$", q))

    if (has_size_cue and ("tumor core" in q or re.search(r"\btc\b", q) or "core volume" in q)) or is_short_tc:
        if "wt" not in q and "et" not in q:
            return "vol_tc"
    if (has_size_cue and ("enhancing tumor" in q or re.search(r"\bet\b", q))) or is_short_et:
        if "wt" not in q and "tc" not in q:
            return "vol_et"
    if (has_size_cue and ("whole tumor" in q or re.search(r"\bwt\b", q))) or is_short_wt:
        if "tc" not in q and "et" not in q:
            return "vol_wt"
    if re.search(r"\b(?:total\s+tumor\s+volume|how\s+large\s+is\s+the\s+predicted\s+tumor|tumor\s+volume|my\s+volume|what\s+units\s+are\s+used)\b", q):
        return "vol_total"

    # 8c. Anatomical localization & specific region checks
    if re.search(
        r"\b(?:which\s+(?:brain\s+)?regions|affected\s+(?:brain\s+)?regions|where\s+is\s+(?:the|my)\s+tumor|what\s+about\s+its\s+location|which\s+(?:side|hemisphere)|left\s+or\s+right|highest\s+overlap|regions\s+overlap|overlap\s+percentages|localization\s+reliable|is\s+the\s+(?:frontal|temporal|parietal|occipital)\s+lobe\s+involved|overlap\s+the\s+(?:cerebellum|brainstem)|explain\s+(?:the\s+)?affected\s+regions|explain\s+all\s+these\s+regions)\b",
        q,
    ):
        return "localization_query"

    # 8d. Classification result
    if re.search(r"\b(?:type\s+of\s+tumor|classification\s+result|classification\s+confidence)\b", q):
        return "classification_result"

    # 8e. Technical report metadata (model, checkpoint, voxel spacing, atlas, device, ground truth)
    if re.search(
        r"\b(?:which\s+segmentation\s+model|which\s+checkpoint|voxel\s+spacing|mri\s+volume\s+dimensions|segmentation\s+confidence|what\s+preprocessing|registration\s+successful|which\s+atlas|ground\s+truth\s+available|inference\s+time|inference\s+device)\b",
        q,
    ):
        return "tech_metadata"

    # 8f. General MRI report overview
    if re.search(
        r"\b(?:explain\s+(?:my|this|the)\s+(?:mri\s+|client\s+)?report|what\s+does\s+this\s+report\s+say|summarize\s+(?:my\s+results|everything|(?:the\s+)?(?:current\s+)?patient(?:'s)?\s+report)|main\s+findings|abnormalities\s+detected|predicted\s+tumor\s+region|important\s+measurements|explain\s+these\s+results)\b",
        q,
    ):
        return "report_overview"

    # 8g. Short contextual follow-up ("how much?", "which side?", "what about its location?")
    if has_active_report and last_topic_question:
        if re.search(r"^(?:how\s+much|which\s+side)\??$", q):
            return "localization_query" if "side" in q else "vol_total"

    return None


def _describe_region_function(region_name: str) -> str:
    low = region_name.lower()
    if "frontal" in low or "precentral" in low:
        return "executive function, planning, voluntary movement, and speech production"
    if "temporal" in low or "hippocamp" in low or "amygdala" in low:
        return "auditory processing, language comprehension, and memory formation"
    if "parietal" in low or "postcentral" in low:
        return "sensory perception, spatial awareness, and visuomotor coordination"
    if "occipital" in low or "calcarine" in low or "lingual" in low:
        return "visual processing and visual-spatial interpretation"
    if "insula" in low:
        return "interoception, autonomic regulation, pain perception, and speech-motor integration"
    if "thalamus" in low:
        return "relaying sensory and motor signals to the cerebral cortex and regulating alertness"
    if "caudate" in low or "putamen" in low or "pallidum" in low or "accumbens" in low:
        return "motor control, procedural learning, and movement coordination"
    if "cerebell" in low:
        return "balance, posture, and fine motor coordination"
    if "brainstem" in low or "pons" in low or "medulla" in low:
        return "vital autonomic functions such as breathing, heart rate, and cranial nerve pathways"
    if "ventricle" in low:
        return "cerebrospinal fluid (CSF) circulation and cushioning"
    return "regional neural processing and white-matter connectivity"


def answer_educational_or_limitation_intent(
    intent: str,
    question: str,
    language: str,
    report: Optional[PatientReport],
) -> Optional[str]:
    """Answer Route C & Route E intents cleanly without vector search overhead."""
    lang = language if language in ("en", "kn", "ta", "te") else "en"
    q = normalize_medical_query(question).lower()

    if intent == "clinical_stage_grade":
        msgs = {
            "en": (
                "The current MRI analysis does not establish the tumor's clinical stage or WHO grade. "
                "Further specialist evaluation and, where appropriate, additional diagnostic testing are required.\n\n"
                "- *Note:* The \"Stage 3\" label in Neuro Resonence AI refers to the **model training stage**, not the patient's clinical tumor stage. "
                "Automated MRI segmentation and classification cannot determine malignancy or replace histopathological diagnosis."
            ),
            "kn": (
                "ಪ್ರಸ್ತುತ MRI ವಿಶ್ಲೇಷಣೆಯು ಗಡ್ಡೆಯ ಕ್ಲಿನಿಕಲ್ ಹಂತ (stage) ಅಥವಾ WHO ಗ್ರೇಡ್ ಅನ್ನು ನಿರ್ಧರಿಸುವುದಿಲ್ಲ. "
                "ಇದಕ್ಕೆ ಅರ್ಹ ತಜ್ಞರ ಮೌಲ್ಯಮಾಪನ ಮತ್ತು ಅಗತ್ಯವಿದ್ದರೆ ಹೆಚ್ಚುವರಿ ರೋಗನಿರ್ಣಯ ಪರೀಕ್ಷೆಗಳು ಅಗತ್ಯವಿದೆ."
            ),
            "ta": (
                "தற்போதைய MRI பகுப்பாய்வு கட்டியின் மருத்துவ நிலை (stage) அல்லது WHO தரத்தை (grade) உறுதிப்படுத்தாது. "
                "இதற்கு தகுதியான நிபுணரின் மதிப்பீடும், தேவைப்பட்டால் கூடுதல் பரிசோதனைகளும் அவசியம்."
            ),
            "te": (
                "ప్రస్తుత MRI విశ్లేషణ కణితి యొక్క క్లినికల్ దశ (stage) లేదా WHO గ్రేడ్‌ను నిర్ధారించదు. "
                "దీనికి నిపుణుల పరిశీలన మరియు అవసరమైతే అదనపు రోగనిర్ధారణ పరీక్షలు అవసరం."
            ),
        }
        return msgs[lang]

    if intent == "medical_limitation_concern":
        if "question" in q and "doctor" in q:
            return (
                "**Suggested Questions for Your Doctor:**\n"
                "1. How do the radiologist's findings compare with the automated MRI measurements?\n"
                "2. What does the lesion's anatomical location mean for symptoms or neurological function?\n"
                "3. Are additional imaging sequences, follow-up scans, or specialist consultations recommended?"
            )
        if "growing" in q or "spread" in q:
            return (
                "A **single MRI examination** cannot determine whether a tumor is growing or has spread over time. "
                "Assessing tumor progression requires serial (follow-up) imaging comparisons and clinical evaluation by a qualified specialist."
            )
        if "replace" in q or "accurate is my individual" in q:
            return (
                "No—this automated MRI research report **cannot replace a clinician's diagnosis**. "
                "Model-level research Dice scores reflect aggregate validation benchmarks, not the exact accuracy of an individual patient's scan. "
                "Every prediction must be reviewed by a qualified radiologist or neuro-oncologist."
            )
        msgs = {
            "en": (
                "It is completely understandable to have questions about seriousness, treatment options, or recovery. "
                "Because an automated MRI segmentation report cannot establish tumor grade, diagnosis, or prognosis, "
                "personalized decisions about surgery, radiation, chemotherapy, or monitoring must be made with a qualified neurosurgeon or neuro-oncologist."
            ),
            "kn": (
                "ಗಡ್ಡೆಯ ಗಂಭೀರತೆ, ಚಿಕಿತ್ಸೆ ಅಥವಾ ಚೇತರಿಕೆಯ ಬಗ್ಗೆ ಚಿಂತೆ ಉಂಟಾಗುವುದು ಸಹಜ. "
                "ಸ್ವಯಂಚಾಲಿತ MRI ವಿಭಜನಾ ವರದಿಯು ರೋಗನಿರ್ಣಯ ಅಥವಾ ಚಿಕಿತ್ಸೆಯನ್ನು ನಿರ್ಧರಿಸಲಾಗುವುದಿಲ್ಲ; "
                "ದಯವಿಟ್ಟು ಅರ್ಹ ನರವಿಜ್ಞಾನಿ ಅಥವಾ ನ್ಯೂರೋ-ಆಂಕಾಲಜಿಸ್ಟ್ ಅವರೊಂದಿಗೆ ಮುಂದಿನ ಹಂತಗಳನ್ನು ಚರ್ಚಿಸಿ."
            ),
            "ta": (
                "கட்டியின் தீவிரம் அல்லது சிகிச்சை குறித்து கவலைப்படுவது இயல்பானது. "
                "தானியங்கி MRI அறிக்கை நோயறிதலையோ சிகிச்சையையோ தீர்மானிக்காது; "
                "தகுதியான நரம்பியல் நிபுணரிடம் ஆலோசனை பெறுவது அவசியம்."
            ),
            "te": (
                "కణితి తీవ్రత లేదా చికిత్స గురించి ఆందోళన కలగడం సహజం. "
                "ఆటోమేటెడ్ MRI రిపోర్ట్ రోగనిర్ధారణ లేదా చికిత్సను నిర్ణయించలేదు; "
                "దయచేసి అర్హత కలిగిన న్యూరాలజిస్ట్ లేదా న్యూరో-ఆంకాలజిస్ట్‌ను సంప్రదించండి."
            ),
        }
        return msgs[lang]

    if intent == "mri_sequences_views":
        if any(k in q for k in ("yellow", "blue", "cyan", "red", "colored", "overlay", "mask")):
            return (
                "In Neuro Resonence AI's standardized segmentation palette:\n"
                "- **Yellow (`#EAB308`)**: **Whole Tumor (WT)** — entire abnormal region including peritumoral edema.\n"
                "- **Red / Coral Red (`#F43F5E` / `#EF4444`)**: **Tumor Core (TC)** — necrotic/non-enhancing core plus enhancing tumor.\n"
                "- **Blue / Cyan (`#06B6D4` / `#38BDF8`)**: **Enhancing Tumor (ET)** — active contrast-enhancing tissue on T1ce.\n\n"
                "The original MRI shows raw tissue intensity, while the segmentation mask overlays the AI-predicted tumor compartments."
            )
        if any(k in q for k in ("axial", "coronal", "sagittal")):
            return (
                "Multiplanar MRI views slice the 3D brain along three orthogonal axes:\n"
                "- **Axial (Z)**: Horizontal top-to-bottom slices.\n"
                "- **Coronal (Y)**: Front-to-back vertical slices.\n"
                "- **Sagittal (X)**: Left-to-right side profile slices.\n"
                "The **peak tumor slice** is the axial slice with the largest segmented cross-sectional area."
            )
        return (
            "Multimodal brain tumor segmentation uses four complementary MRI sequences:\n"
            "- **T1**: Structural anatomy.\n"
            "- **T1ce**: Gadolinium contrast-enhanced scan highlighting active enhancing tumor (ET).\n"
            "- **T2**: Highlights fluid and tissue water content.\n"
            "- **FLAIR**: Suppresses normal CSF fluid so peritumoral edema (WT) stands out clearly."
        )

    if intent == "model_benchmarks":
        return (
            "In Neuro Resonence AI's **Single Authoritative Protocol** (10 validation subjects, 96³ sliding window, 0.25 overlap):\n"
            "- **Baseline UNETR**: Mean Dice `0.6887` (WT `0.7525`, TC `0.6520`, ET `0.6615`; Mean HD95 `83.2071`)\n"
            "- **Adaptive MOD (Stage 3)**: Mean Dice `0.6213` (WT `0.5139`, TC `0.6690`, ET `0.6808`; Mean HD95 `80.4479`)\n\n"
            "*Important:* These are **aggregate research benchmarks**, not the accuracy of an individual patient's scan. "
            "The model is a research and educational aid and is **not clinically validated or approved** for standalone diagnosis."
        )

    if intent == "diff_volume_dimensions":
        return (
            "**Tumor Volume (`cm³`)** measures the total 3D space occupied by segmented tumor voxels, "
            "whereas **Tumor Dimensions (`mm`)** measure the outer 3D bounding box extent (`Sagittal X × Coronal Y × Axial Z`)."
        )

    if intent == "region_functions":
        if "impaired" in q or "overlap mean" in q:
            return (
                "No. **Anatomical overlap on MRI indicates spatial proximity**, not a confirmed loss of brain function. "
                "Whether a patient experiences neurological symptoms depends on many clinical factors and must be evaluated by a physician."
            )
        # Mention specific lobe if asked
        for lobe in ("frontal", "temporal", "parietal", "occipital", "cerebellum", "brainstem"):
            if lobe in q:
                return (
                    f"The **{lobe.capitalize()}** region is typically involved in {_describe_region_function(lobe)}. "
                    "Anatomical proximity on MRI does not by itself confirm functional impairment."
                )
        if report and report.anatomical_localization and report.anatomical_localization.affected_regions:
            regs = report.anatomical_localization.affected_regions[:5]
            lines = [f"General physiological functions of the overlapping regions in report `{report.report_id}`:"]
            for rname in regs:
                lines.append(f"- **{rname}**: Typically involved in {_describe_region_function(rname)}.")
            lines.append("\n*Note: Anatomical overlap indicates spatial proximity on MRI and does not confirm functional impairment.*")
            return "\n".join(lines)
        return (
            "Different brain regions coordinate distinct functions (e.g., frontal lobe: movement and executive planning; "
            "temporal lobe: memory and language comprehension; parietal lobe: sensation; occipital lobe: vision; cerebellum: balance)."
        )

    return None


def _answer_patient_info_intent(
    intent: str,
    question: str,
    report: PatientReport,
    lang: str,
) -> Optional[str]:
    q = normalize_medical_query(question).lower()
    not_provided = {
        "en": "Not provided",
        "kn": "ನೀಡಲಾಗಿಲ್ಲ",
        "ta": "வழங்கப்படவில்லை",
        "te": "అందించబడలేదు",
    }[lang]

    name = report.patient_name or not_provided
    age_str = f"{report.patient_age} years" if report.patient_age is not None else not_provided
    gender_str = report.patient_sex or not_provided
    ref_id_str = report.patient_ref_id or not_provided
    exam_date_str = report.analysis_date or not_provided
    indication_str = report.clinical_indication or not_provided
    physician_str = report.referring_physician or not_provided

    if intent == "patient_identity":
        asking_name_only = ("name" in q) and ("details" not in q) and ("information" not in q) and ("who is" not in q)
        if asking_name_only:
            if not report.patient_name:
                return {
                    "en": f"The patient's name was **not provided** for active case `{report.case_id}`.",
                    "kn": f"ಸಕ್ರಿಯ ಪ್ರಕರಣ `{report.case_id}` ಗಾಗಿ ರೋಗಿಯ ಹೆಸರು **ನೀಡಲಾಗಿಲ್ಲ**.",
                    "ta": f"தற்போதைய வழக்கு `{report.case_id}` க்கான நோயாளியின் பெயர் **வழங்கப்படவில்லை**.",
                    "te": f"ప్రస్తుత కేసు `{report.case_id}` కోసం రోగి పేరు **అందించబడలేదు**.",
                }[lang]
            return {
                "en": f"The current patient's name is **{report.patient_name}** (Case ID: `{report.case_id}`).",
                "kn": f"ಪ್ರಸ್ತುತ ರೋಗಿಯ ಹೆಸರು **{report.patient_name}** (Case ID: `{report.case_id}`).",
                "ta": f"தற்போதைய நோயாளியின் பெயர் **{report.patient_name}** (Case ID: `{report.case_id}`).",
                "te": f"ప్రస్తుత రోగి పేరు **{report.patient_name}** (Case ID: `{report.case_id}`).",
            }[lang]

        headers = {
            "en": f"**Current Patient Details** (Case ID: `{report.case_id}`):",
            "kn": f"**ಪ್ರಸ್ತುತ ರೋಗಿಯ ವಿವರಗಳು** (Case ID: `{report.case_id}`):",
            "ta": f"**தற்போதைய நோயாளி விவரங்கள்** (Case ID: `{report.case_id}`):",
            "te": f"**ప్రస్తుత రోగి వివరాలు** (Case ID: `{report.case_id}`):",
        }[lang]
        lines = [
            headers,
            f"- **Patient Name**: {name}",
            f"- **Age**: {age_str}",
            f"- **Gender**: {gender_str}",
            f"- **Patient ID / MRN**: {ref_id_str}",
            f"- **Examination Date**: {exam_date_str}",
            f"- **Clinical Indication**: {indication_str}",
        ]
        if report.referring_physician:
            lines.append(f"- **Referring Physician**: {physician_str}")
        return "\n".join(lines)

    if intent == "patient_age":
        if report.patient_age is None:
            return {
                "en": f"The patient's age was **not recorded / not provided** for case `{report.case_id}`.",
                "kn": f"ಪ್ರಕರಣ `{report.case_id}` ಗಾಗಿ ರೋಗಿಯ ವಯಸ್ಸು **ನೀಡಲಾಗಿಲ್ಲ**.",
                "ta": f"வழக்கு `{report.case_id}` க்கான நோயாளியின் வயது **வழங்கப்படவில்லை**.",
                "te": f"కేసు `{report.case_id}` కోసం రోగి వయస్సు **అందించబడలేదు**.",
            }[lang]
        return {
            "en": f"The current patient's age is **{report.patient_age} years** (Case ID: `{report.case_id}`).",
            "kn": f"ಪ್ರಸ್ತುತ ರೋಗಿಯ ವಯಸ್ಸು **{report.patient_age} ವರ್ಷಗಳು** (Case ID: `{report.case_id}`).",
            "ta": f"தற்போதைய நோயாளியின் வயது **{report.patient_age} ஆண்டுகள்** (Case ID: `{report.case_id}`).",
            "te": f"ప్రస్తుత రోగి వయస్సు **{report.patient_age} సంవత్సరాలు** (Case ID: `{report.case_id}`).",
        }[lang]

    if intent == "patient_gender":
        if not report.patient_sex:
            return {
                "en": f"The patient's gender was **not provided** for case `{report.case_id}`.",
                "kn": f"ಪ್ರಕರಣ `{report.case_id}` ಗಾಗಿ ರೋಗಿಯ ಲಿಂಗ **ನೀಡಲಾಗಿಲ್ಲ**.",
                "ta": f"வழக்கு `{report.case_id}` க்கான நோயாளியின் பாலினம் **வழங்கப்படவில்லை**.",
                "te": f"కేసు `{report.case_id}` కోసం రోగి లింగం **అందించబడలేదు**.",
            }[lang]
        return {
            "en": f"The current patient's gender is **{report.patient_sex}** (Case ID: `{report.case_id}`).",
            "kn": f"ಪ್ರಸ್ತುತ ರೋಗಿಯ ಲಿಂಗ **{report.patient_sex}** (Case ID: `{report.case_id}`).",
            "ta": f"தற்போதைய நோயாளியின் பாலினம் **{report.patient_sex}** (Case ID: `{report.case_id}`).",
            "te": f"ప్రస్తుత రోగి లింగం **{report.patient_sex}** (Case ID: `{report.case_id}`).",
        }[lang]

    if intent == "patient_id":
        if not report.patient_ref_id:
            return {
                "en": f"A separate Patient Reference ID / MRN was **not provided**. The active Case ID is `{report.case_id}`.",
                "kn": f"ಪ್ರತ್ಯೇಕ Patient Reference ID / MRN **ನೀಡಲಾಗಿಲ್ಲ**. ಸಕ್ರಿಯ Case ID `{report.case_id}` ಆಗಿದೆ.",
                "ta": f"தனிப்பட்ட Patient Reference ID / MRN **வழங்கப்படவில்லை**. தற்போதைய Case ID `{report.case_id}` ஆகும்.",
                "te": f"ప్రత్యేక Patient Reference ID / MRN **అందించబడలేదు**. ప్రస్తుత Case ID `{report.case_id}`.",
            }[lang]
        return {
            "en": f"The current patient's Patient ID / MRN is **{report.patient_ref_id}** (Active Case ID: `{report.case_id}`).",
            "kn": f"ಪ್ರಸ್ತುತ ರೋಗಿಯ Patient ID / MRN **{report.patient_ref_id}** ಆಗಿದೆ (Case ID: `{report.case_id}`).",
            "ta": f"தற்போதைய நோயாளியின் Patient ID / MRN **{report.patient_ref_id}** ஆகும் (Case ID: `{report.case_id}`).",
            "te": f"ప్రస్తుత రోగి Patient ID / MRN **{report.patient_ref_id}** (Case ID: `{report.case_id}`).",
        }[lang]

    if intent == "exam_date":
        if not report.analysis_date:
            return {
                "en": f"The MRI examination date was **not provided** for case `{report.case_id}`.",
                "kn": f"ಪ್ರಕರಣ `{report.case_id}` ಗಾಗಿ MRI ಪರೀಕ್ಷೆಯ ದಿನಾಂಕ **ನೀಡಲಾಗಿಲ್ಲ**.",
                "ta": f"வழக்கு `{report.case_id}` க்கான MRI பரிசோதனை தேதி **வழங்கப்படவில்லை**.",
                "te": f"కేసు `{report.case_id}` కోసం MRI పరీక్ష తేదీ **అందించబడలేదు**.",
            }[lang]
        return {
            "en": f"The MRI examination date recorded for case `{report.case_id}` is **{report.analysis_date}**.",
            "kn": f"ಪ್ರಕರಣ `{report.case_id}` ಗಾಗಿ ದಾಖಲಾದ MRI ಪರೀಕ್ಷೆಯ ದಿನಾಂಕ **{report.analysis_date}**.",
            "ta": f"வழக்கு `{report.case_id}` க்கு பதிவு செய்யப்பட்ட MRI பரிசோதனை தேதி **{report.analysis_date}**.",
            "te": f"కేసు `{report.case_id}` కోసం నమోదు చేసిన MRI పరీక్ష తేదీ **{report.analysis_date}**.",
        }[lang]

    if intent == "clinical_indication":
        if not report.clinical_indication and not report.referring_physician:
            return {
                "en": f"The clinical indication was **not provided** for case `{report.case_id}`.",
                "kn": f"ಪ್ರಕರಣ `{report.case_id}` ಗಾಗಿ ಕ್ಲಿನಿಕಲ್ ಸೂಚನೆ (clinical indication) **ನೀಡಲಾಗಿಲ್ಲ**.",
                "ta": f"வழக்கு `{report.case_id}` க்கான மருத்துவக் காரணம் (clinical indication) **வழங்கப்படவில்லை**.",
                "te": f"కేసు `{report.case_id}` కోసం క్లినికల్ సూచన (clinical indication) **అందించబడలేదు**.",
            }[lang]
        ind_text = report.clinical_indication or not_provided
        resp = {
            "en": f"Clinical indication for case `{report.case_id}`: **{ind_text}**.",
            "kn": f"ಪ್ರಕರಣ `{report.case_id}` ಗಾಗಿ ಕ್ಲಿನಿಕಲ್ ಸೂಚನೆ: **{ind_text}**.",
            "ta": f"வழக்கு `{report.case_id}` க்கான மருத்துவக் காரணம்: **{ind_text}**.",
            "te": f"కేసు `{report.case_id}` కోసం క్లినికల్ సూచన: **{ind_text}**.",
        }[lang]
        if report.referring_physician:
            resp += f" (Referring Physician: **{report.referring_physician}**)"
        return resp

    return None


def answer_report_intent(
    intent: str,
    question: str,
    report: PatientReport,
    language: str = "en",
) -> Tuple[str, List[str]]:
    """Generate a concise, exact, localized answer from the authorized PatientReport."""
    lang = language if language in ("en", "kn", "ta", "te") else "en"
    q = normalize_medical_query(question).lower()
    flags: List[str] = []

    if intent in ("patient_identity", "patient_age", "patient_gender", "patient_id", "exam_date", "clinical_indication"):
        if intent == "patient_age" and report.patient_age is None:
            flags.append("patient_age missing")
        elif intent == "patient_gender" and not report.patient_sex:
            flags.append("patient_sex missing")
        elif intent == "patient_identity" and not report.patient_name:
            flags.append("patient_name missing")
        elif intent == "patient_id" and not report.patient_ref_id:
            flags.append("patient_ref_id missing")
        elif intent == "exam_date" and not report.analysis_date:
            flags.append("analysis_date missing")
        elif intent == "clinical_indication" and not report.clinical_indication:
            flags.append("clinical_indication missing")
        patient_ans = _answer_patient_info_intent(intent, question, report, lang)
        if patient_ans is not None:
            return patient_ans, flags

    if report.analysis_status != "completed" or not report.report_valid:
        incomplete_msgs = {
            "en": (
                f"Patient information is saved for case `{report.case_id}`, but the MRI scan upload or "
                "segmentation analysis has not been completed yet. Tumor measurements and MRI findings are not available."
            ),
            "kn": (
                f"ಪ್ರಕರಣ `{report.case_id}` ಗಾಗಿ ರೋಗಿಯ ವಿವರಗಳನ್ನು ಉಳಿಸಲಾಗಿದೆ, ಆದರೆ MRI ಸ್ಕ್ಯಾನ್ ಅಪ್‌ಲೋಡ್ ಅಥವಾ "
                "ವಿಶ್ಲೇಷಣೆ ಇನ್ನೂ ಪೂರ್ಣಗೊಂಡಿಲ್ಲ. ಗಡ್ಡೆಯ ಅಳತೆಗಳು ಮತ್ತು MRI ಫಲಿತಾಂಶಗಳು ಲಭ್ಯವಿಲ್ಲ."
            ),
            "ta": (
                f"வழக்கு `{report.case_id}` க்கான நோயாளி விவரங்கள் சேமிக்கப்பட்டுள்ளன, ஆனால் MRI ஸ்கேன் பதிவேற்றம் அல்லது "
                "பகுப்பாய்வு இன்னும் முடியவில்லை. கட்டி அளவுகள் மற்றும் MRI முடிவுகள் இன்னும் கிடைக்கவில்லை."
            ),
            "te": (
                f"కేసు `{report.case_id}` కోసం రోగి వివరాలు సేవ్ చేయబడ్డాయి, కానీ MRI స్కాన్ అప్‌లోడ్ లేదా "
                "విశ్లేషణ ఇంకా పూర్తి కాలేదు. కణితి కొలతలు మరియు MRI ఫలితాలు అందుబాటులో లేవు."
            ),
        }
        return incomplete_msgs.get(lang, incomplete_msgs["en"]), ["analysis_incomplete"]

    wt = report.subregions.whole_tumor if report.subregions else None
    tc = report.subregions.tumor_core if report.subregions else None
    et = report.subregions.enhancing_tumor if report.subregions else None

    if intent == "vol_tc":
        if tc and tc.value is not None:
            if lang == "kn":
                return f"ನಿಮ್ಮ MRI ವಿಶ್ಲೇಷಣೆ (`{report.report_id}`) ಪ್ರಕಾರ, **Tumor Core (TC)** ಗಾತ್ರವು **{tc.value} {tc.unit}** ಆಗಿದೆ.", flags
            if lang == "ta":
                return f"உங்கள் MRI பகுப்பாய்வின் (`{report.report_id}`) படி, **Tumor Core (TC)** அளவு **{tc.value} {tc.unit}** ஆகும்.", flags
            if lang == "te":
                return f"మీ MRI విశ్లేషణ (`{report.report_id}`) ప్రకారం, **Tumor Core (TC)** పరిమాణం **{tc.value} {tc.unit}**.", flags
            return f"According to your MRI analysis (`{report.report_id}`), the **Tumor Core (TC)** volume is **{tc.value} {tc.unit}**.", flags
        flags.append("tumor_core missing")
        return f"Tumor Core (TC) volume is **not available** in report `{report.report_id}`.", flags

    if intent == "vol_et":
        if et and et.value is not None:
            if lang == "kn":
                return f"ನಿಮ್ಮ MRI ವಿಶ್ಲೇಷಣೆ (`{report.report_id}`) ಪ್ರಕಾರ, **Enhancing Tumor (ET)** ಗಾತ್ರವು **{et.value} {et.unit}** ಆಗಿದೆ.", flags
            return f"According to your MRI analysis (`{report.report_id}`), the **Enhancing Tumor (ET)** volume is **{et.value} {et.unit}**.", flags
        flags.append("enhancing_tumor missing")
        return f"Enhancing Tumor (ET) volume is **not available** in report `{report.report_id}`.", flags

    if intent == "vol_wt" or intent == "vol_total":
        v = wt or report.total_tumor_volume
        if v and v.value is not None:
            if lang == "kn":
                return f"ನಿಮ್ಮ MRI ವಿಶ್ಲೇಷಣೆ (`{report.report_id}`) ಪ್ರಕಾರ, **Whole Tumor (WT)** ಒಟ್ಟು ಗಾತ್ರವು **{v.value} {v.unit}** ಆಗಿದೆ.", flags
            if lang == "ta":
                return f"உங்கள் MRI பகுப்பாய்வின் (`{report.report_id}`) படி, **Whole Tumor (WT)** மொத்த அளவு **{v.value} {v.unit}** ஆகும்.", flags
            if lang == "te":
                return f"మీ MRI విశ్లేషణ (`{report.report_id}`) ప్రకారం, **Whole Tumor (WT)** మొత్తం పరిమాణం **{v.value} {v.unit}**.", flags
            return f"According to your MRI analysis (`{report.report_id}`), the **Whole Tumor (WT)** volume is **{v.value} {v.unit}**.", flags
        flags.append("total_tumor_volume missing")
        return f"Whole Tumor (WT) volume is **not available** in report `{report.report_id}`.", flags

    if intent == "vol_compare":
        parts = []
        vols: List[Tuple[str, float]] = []
        for label, sub in [("Whole Tumor (WT)", wt), ("Tumor Core (TC)", tc), ("Enhancing Tumor (ET)", et)]:
            if sub and sub.value is not None:
                parts.append(f"- **{label}**: {sub.value} {sub.unit}")
                vols.append((label, float(sub.value)))
        if not parts:
            return f"Compartment volume measurements are not available in report `{report.report_id}`.", ["subregions missing"]
        extra = ""
        if "percentage" in q and wt and wt.value and tc and tc.value is not None:
            pct = round((float(tc.value) / float(wt.value)) * 100.0, 1)
            extra = f"\n- **TC Share of WT**: {pct}%"
        elif "highest" in q and vols:
            top_lbl, top_val = max(vols, key=lambda x: x[1])
            extra = f"\n- **Largest Compartment**: **{top_lbl}** ({top_val} cm³)"
        return f"Verified compartment volumes in report `{report.report_id}`:\n" + "\n".join(parts) + extra, flags

    if intent == "dimensions":
        d = report.tumor_dimensions
        if d:
            if "axial" in q and d.height_mm is not None:
                return f"The **Axial (Z) extent** in report `{report.report_id}` is **{d.height_mm} {d.unit}**.", flags
            if "coronal" in q and d.width_mm is not None:
                return f"The **Coronal (Y) extent** in report `{report.report_id}` is **{d.width_mm} {d.unit}**.", flags
            if "sagittal" in q and d.length_mm is not None:
                return f"The **Sagittal (X) extent** in report `{report.report_id}` is **{d.length_mm} {d.unit}**.", flags
            return (
                f"Bounding dimensions (Sagittal X × Coronal Y × Axial Z) in report `{report.report_id}`: "
                f"**{d.length_mm} × {d.width_mm} × {d.height_mm} {d.unit}**."
            ), flags
        flags.append("tumor_dimensions missing")
        return f"Tumor dimensions are **not available** in report `{report.report_id}`.", flags

    if intent == "classification_result":
        if report.classification and report.classification.predicted_label:
            conf = f" ({round(report.classification.confidence_score * 100)}% confidence)" if report.classification.confidence_score is not None else ""
            return f"AI Classification in report `{report.report_id}`: **{report.classification.predicted_label}**{conf}. {report.classification.limitations}", flags
        flags.append("classification unavailable")
        return f"No 2D pathology classification result is attached to this 3D segmentation report (`{report.report_id}`).", flags

    if intent == "tech_metadata":
        meta = report.metadata or {}
        if "voxel spacing" in q:
            return f"Voxel spacing in report `{report.report_id}`: **{meta.get('voxel_spacing_mm', 'Not recorded')}** mm.", flags
        if "volume dimensions" in q:
            return f"MRI volume dimensions in report `{report.report_id}`: **{meta.get('volume_dimensions', 'Not recorded')}**.", flags
        if "atlas" in q:
            return "Anatomical localization uses the **Harvard-Oxford Cortical & Subcortical Atlas** registered to **MNI152 2mm** space.", flags
        if "preprocessing" in q:
            return "Applied preprocessing: canonical **RAS orientation**, intensity normalization, and 96×96×96 sliding-window inference.", flags
        model_name = report.segmentation_metrics.model_name if report.segmentation_metrics else "Adaptive Self-Distillation UNETR (Stage 3)"
        return f"Segmentation model/checkpoint for report `{report.report_id}`: **{model_name}**.", flags

    # Report overview
    if intent == "report_overview":
        vol_val = f"{wt.value} {wt.unit}" if (wt and wt.value is not None) else "Unavailable"
        tc_val = f"{tc.value} {tc.unit}" if (tc and tc.value is not None) else "Unavailable"
        et_val = f"{et.value} {et.unit}" if (et and et.value is not None) else "Unavailable"
        loc_str = (
            f"{report.anatomical_localization.primary_location} ({report.anatomical_localization.hemisphere or 'unspecified'})"
            if (report.anatomical_localization and report.anatomical_localization.primary_location)
            else "Unavailable"
        )
        if lang == "kn":
            return (
                f"### MRI ವರದಿ ಸಾರಾಂಶ (`{report.report_id}`)\n"
                f"- **Whole Tumor (WT):** {vol_val}\n"
                f"- **Tumor Core (TC):** {tc_val}\n"
                f"- **Enhancing Tumor (ET):** {et_val}\n"
                f"- **ಪ್ರಮುಖ ಸ್ಥಾನ:** {loc_str}"
            ), flags
        if lang == "ta":
            return (
                f"### MRI அறிக்கை சுருக்கம் (`{report.report_id}`)\n"
                f"- **Whole Tumor (WT):** {vol_val}\n"
                f"- **Tumor Core (TC):** {tc_val}\n"
                f"- **Enhancing Tumor (ET):** {et_val}\n"
                f"- **முதன்மை இடம்:** {loc_str}"
            ), flags
        if lang == "te":
            return (
                f"### MRI రిపోర్ట్ సారాంశం (`{report.report_id}`)\n"
                f"- **Whole Tumor (WT):** {vol_val}\n"
                f"- **Tumor Core (TC):** {tc_val}\n"
                f"- **Enhancing Tumor (ET):** {et_val}\n"
                f"- **ప్రధాన స్థానం:** {loc_str}"
            ), flags
        return (
            f"### MRI Report Summary (`{report.report_id}`)\n"
            f"- **Whole Tumor (WT):** {vol_val}\n"
            f"- **Tumor Core (TC):** {tc_val}\n"
            f"- **Enhancing Tumor (ET):** {et_val}\n"
            f"- **Primary Location:** {loc_str}"
        ), flags

    return "", flags
