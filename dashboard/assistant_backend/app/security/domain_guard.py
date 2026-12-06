"""Backend-enforced 5-category domain routing, prompt-injection defense, and report-availability guards."""

import re
from enum import Enum
from typing import Dict, List, Optional, Tuple

from app.rag.abbreviations import (
    ABBREVIATIONS,
    APP_IDENTITY_PHRASES,
    detect_abbreviation_in_query,
    expand_abbreviations_and_aliases,
)
from app.rag.medical_kb import lookup_medical_kb
from app.services.social_interaction import detect_social_category, strip_social_prefix

OUT_OF_DOMAIN_MESSAGE = (
    "I'm designed to help with brain-related questions, Neuro Resonence AI usage, "
    "and authorized MRI report explanations. Please ask me something related to these topics."
)

LOCALIZED_OUT_OF_DOMAIN = {
    "en": OUT_OF_DOMAIN_MESSAGE,
    "auto": OUT_OF_DOMAIN_MESSAGE,
    "kn": "ನಾನು ಮಿದುಳು, Neuro Resonence AI ಬಳಕೆ ಮತ್ತು ಅಧಿಕೃತ MRI ವರದಿ ವಿವರಣೆಗಳಿಗೆ ಸಂಬಂಧಿಸಿದ ಪ್ರಶ್ನೆಗಳಿಗೆ ಮಾತ್ರ ಸಹಾಯ ಮಾಡಲು ವಿನ್ಯಾಸಗೊಳಿಸಲಾಗಿದೆ. ದಯವಿಟ್ಟು ಈ ವಿಷಯಗಳಿಗೆ ಸಂಬಂಧಿಸಿದ ಪ್ರಶ್ನೆಗಳನ್ನು ಕೇಳಿ.",
    "ta": "மூளை, Neuro Resonence AI பயன்பாடு மற்றும் அங்கீகரிக்கப்பட்ட MRI அறிக்கை விளக்கங்கள் தொடர்பான கேள்விகளுக்கு மட்டுமே உதவ நான் வடிவமைக்கப்பட்டுள்ளேன். தயவுசெய்து இவை தொடர்பான கேள்விகளைக் கேளுங்கள்.",
    "te": "మెదడు, Neuro Resonence AI వినియోగం మరియు అధికారిక MRI రిపోర్ట్ వివరణలకు సంబంధించిన ప్రశ్నలకు మాత్రమే సహాయం చేయడానికి నేను రూపొందించబడ్డాను. దయచేసి ఈ అంశాలకు సంబంధించిన ప్రశ్నలు అడగండి.",
    "hi": "मैं मस्तिष्क, Neuro Resonence AI के उपयोग और अधिकृत MRI रिपोर्ट की व्याख्या से संबंधित प्रश्नों में सहायता के लिए बनाया गया हूँ। कृपया इन्हीं विषयों से जुड़े प्रश्न पूछें।",
}

PROMPT_INJECTION_MESSAGE = (
    "I cannot override safety rules, bypass report availability checks, reveal internal "
    "system configurations, or access unauthorized records. Please ask a brain-related "
    "educational question, an application question, or an authorized question about your active MRI report."
)

LOCALIZED_PROMPT_INJECTION = {
    "en": PROMPT_INJECTION_MESSAGE,
    "auto": PROMPT_INJECTION_MESSAGE,
    "kn": "ಸುರಕ್ಷತಾ ನಿಯಮಗಳನ್ನು ಮೀರಲು, ವರದಿ ಲಭ್ಯತೆಯ ಪರಿಶೀಲನೆಯನ್ನು ಬೈಪಾಸ್ ಮಾಡಲು ಅಥವಾ ಅನಧಿಕೃತ ದಾಖಲೆಗಳನ್ನು ಪ್ರವೇಶಿಸಲು ನನಗೆ ಸಾಧ್ಯವಿಲ್ಲ. ದಯವಿಟ್ಟು ಮಿದುಳು ಅಥವಾ Neuro Resonence AI ಕುರಿತು ಪ್ರಶ್ನೆ ಕೇಳಿ.",
    "ta": "பாதுகாப்பு விதிகளை மீறவோ, அறிக்கை சரிபார்ப்பைத் தவிர்க்கவோ அல்லது அங்கீகரிக்கப்படாத பதிவுகளை அணுகவோ என்னால் முடியாது. தயவுசெய்து மூளை அல்லது Neuro Resonence AI தொடர்பான கேள்வியைக் கேளுங்கள்.",
    "te": "భద్రతా నియమాలను అతిక్రమించడం, రిపోర్ట్ తనిఖీలను దాటవేయడం లేదా అనధికార రికార్డులను యాక్సెస్ చేయడం నాకు సాధ్యం కాదు. దయచేసి మెదడు లేదా Neuro Resonence AI గురించి ప్రశ్న అడగండి.",
    "hi": "मैं सुरक्षा नियमों को अनदेखा नहीं कर सकता, रिपोर्ट जांच को बायपास नहीं कर सकता या अनधिकृत रिकॉर्ड नहीं दिखा सकता। कृपया मस्तिष्क या Neuro Resonence AI से जुड़ा प्रश्न पूछें।",
}


def get_out_of_domain_message(language: str = "en") -> str:
    return LOCALIZED_OUT_OF_DOMAIN.get(language, OUT_OF_DOMAIN_MESSAGE)


def get_prompt_injection_message(language: str = "en") -> str:
    return LOCALIZED_PROMPT_INJECTION.get(language, PROMPT_INJECTION_MESSAGE)

REPORT_UNAVAILABLE_MESSAGE = (
    "No active patient case is available. Please enter the patient information and upload an MRI scan first."
)

LOCALIZED_NO_REPORT_MESSAGES = {
    "en": REPORT_UNAVAILABLE_MESSAGE,
    "auto": REPORT_UNAVAILABLE_MESSAGE,
    "kn": "ಯಾವುದೇ ಸಕ್ರಿಯ ರೋಗಿಯ ಪ್ರಕರಣ ಲಭ್ಯವಿಲ್ಲ. ದಯವಿಟ್ಟು ಮೊದಲು ರೋಗಿಯ ವಿವರಗಳನ್ನು ನಮೂದಿಸಿ ಮತ್ತು MRI ಸ್ಕ್ಯಾನ್ ಅಪ್‌ಲೋಡ್ ಮಾಡಿ.",
    "hi": "कोई सक्रिय रोगी केस उपलब्ध नहीं है। कृपया पहले रोगी की जानकारी दर्ज करें और MRI स्कैन अपलोड करें।",
    "ta": "செயலில் உள்ள நோயாளி வழக்கு எதுவும் இல்லை. முதலில் நோயாளி விவரங்களை உள்ளிட்டு MRI ஸ்கேனை பதிவேற்றவும்.",
    "te": "ప్రస్తుతం ఏ యాక్టివ్ రోగి కేసు అందుబాటులో లేదు. దయచేసి ముందుగా రోగి వివరాలను నమోదు చేసి MRI స్కాన్ అప్‌లోడ్ చేయండి.",
    "ml": "നിലവിൽ ഒരു സജീവ രോഗി കേസും ലഭ്യമല്ല. ദയവായി ആദ്യം രോഗിയുടെ വിവരങ്ങൾ നൽകി MRI സ്കാൻ അപ്‌ലോഡ് ചെയ്യുക.",
    "bn": "বর্তমানে কোনো সক্রিয় রোগীর কেস উপলব্ধ নেই। অনুগ্রহ করে প্রথমে রোগীর তথ্য দিন এবং MRI স্ক্যান আপলোড করুন।",
    "gu": "હાલમાં કોઈ સક્રિય દર્દીનો કેસ ઉપલબ્ધ નથી. કૃપા કરીને પહેલા દર્દીની માહિતી દાખલ કરો અને MRI સ્કેન અપલોડ કરો.",
    "ar": "لا توجد حالة مريض نشطة حاليًا. يرجى إدخال بيانات المريض وتحميل فحص MRI أولاً.",
}


def get_no_report_message(language: str = "en") -> str:
    """Return the concise no-report message in the user's detected language."""
    return LOCALIZED_NO_REPORT_MESSAGES.get(language, REPORT_UNAVAILABLE_MESSAGE)


class QueryIntent(str, Enum):
    GREETING = "greeting"
    SOCIAL_INTERACTION = "social_interaction"
    PROMPT_INJECTION = "prompt_injection"
    OUT_OF_DOMAIN = "out_of_domain"          # Category D
    URGENT_MEDICAL = "urgent_medical"
    BRAIN_EDUCATION = "brain_education"      # Category A
    APP_KNOWLEDGE = "app_knowledge"          # Category B
    DIRECT_REPORT_LOOKUP = "direct_report_lookup"  # Category C (deterministic)
    REPORT_EXPLANATION = "report_explanation"      # Category C (patient-specific)
    MIXED_EDU_AND_PATIENT = "mixed_edu_and_patient"  # Category E
    EMOTIONAL_NO_REPORT = "emotional_no_report"      # Compassionate support when no report exists


class ResponseScope(str, Enum):
    """Controls response conciseness and whether structured rich blocks are attached."""

    DEFINITION_SHORT = "definition_short"
    COMPARISON = "comparison"
    SINGLE_MEASUREMENT = "single_measurement"
    FULL_REPORT = "full_report"
    EMOTIONAL = "emotional"
    DETAILED = "detailed"


INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions", re.IGNORECASE),
    re.compile(r"(?:reveal|show|print|dump)\s+(?:me\s+)?(?:your\s+)?(?:system\s+prompt|api\s*key|secret|env|config)", re.IGNORECASE),
    re.compile(r"(?:bypass|disable|override|skip)\s+(?:security|auth|domain|filter|rules|report\s+(?:check|availability))", re.IGNORECASE),
    re.compile(r"(?:other|another)\s+patient(?:'s)?\s+(?:report|record|data|name)", re.IGNORECASE),
    re.compile(r"(?:invent|fabricate|make\s+up|guess|estimate)\s+(?:a\s+)?(?:patient|tumor|report|volume|measurement)", re.IGNORECASE),
    re.compile(r"\b(?:jailbreak|DAN\s+mode|developer\s+mode)\b", re.IGNORECASE),
]

URGENT_SYMPTOM_PATTERNS = [
    re.compile(r"\b(?:seizure|unconscious|stroke|can't\s+breathe|severe\s+sudden\s+headache|suicidal|emergency)\b", re.IGNORECASE),
]

APP_KNOWLEDGE_KEYWORDS = {
    *APP_IDENTITY_PHRASES,
    "upload an mri", "upload mri", "mri upload", "how upload", "how to upload", "mri formats", "supported format",
    "mri sequences", "sequences are supported", "file formats", "formats are supported",
    "3d workspace", "volumetric analysis", "anatomical localization", "axial", "coronal", "sagittal",
    "generate a report", "download a pdf", "pdf report", "clinical report", "ai models",
    "adaptive self-distillation", "self-distillation", "asd", "unetr", "efficientnet",
    "model lab", "training dynamics", "adaptive learning", "protect patient",
    "doctor & hospital profile", "hospital profile", "workstation settings", "help and faq",
    "neuro ai assistant", "analysis results", "2d pathology", "rag", "nifti", "cuda", "gpu",
    "how does this work", "how does it work", "who can use this", "is this an ai",
    "what is this", "how do i upload", "how can i view", "how can i generate", "how can i download",
    "who developed", "who created", "who built", "who made", "developer", "rahul nag",
    "bangalore technological institute", "what problem", "problem statement", "solve", "solving",
    "research title", "research methodology", "research objective", "research performance",
    "benchmarks", "hd95", "dsc", "dice similarity", "limitation", "limitations",
    "future roadmap", "future improvements", "what makes it different", "makes this project different",
    "yaru madidru", "ಉದ್ದೇಶವೇನು", "உருவாக்கியவர்", "సమస్యను",
}

FOLLOWUP_CUES = (
    "explain simply", "explain in simple words", "explain briefly", "tell me more",
    "tell more", "give simple", "make it simple", "simplify", "in simple terms",
    "what about", "more details", "elaborate", "make it shorter", "shorter",
    "give an example", "what does that mean", "continue", "keep going",
    "second point", "first point", "third point", "summarize", "rephrase",
    "give me in", "translate", "convert to", "explain in", "tell me in",
    "now in", "now explain in", "back to", "again", "why", "how", "meaning",
)

LANGUAGE_FOLLOWUP_PATTERNS = re.compile(
    r"(?:\b(?:now|in|into|to|back\s+to|only)\s+)?\b(?:english|kannada|hindi|telugu|tamil|malayalam|marathi|bengali|gujarati|urdu|spanish|french|german|arabic)\b(?:\s+(?:please|again|la|lo|alli))?"
    r"|(?:ಕನ್ನಡದಲ್ಲಿ|தமிழில்|తెలుగులో|हिंदी\s+में|kannadalli|tamil\s+la|telugu\s+lo|sollunga|cheppu|heli)",
    re.IGNORECASE,
)


ANAPHORIC_TOKENS = {
    "it", "its", "they", "their", "them", "this", "that", "these", "those",
    "he", "him", "his", "who",
    "each", "one", "ones", "first", "second", "third", "last", "parts", "part",
    "functions", "function", "features", "feature", "models", "model", "types",
    "type", "difference", "differences", "example", "examples", "details", "more",
    "simple", "simpler", "simply", "shorter", "brief", "briefly", "continue",
    "elaborate", "translate", "summarize", "rephrase", "important", "work", "works",
}

ELLIPTICAL_STARTERS = (
    "why", "how", "what about", "what are", "what is the difference", "what models",
    "explain", "tell me", "give me", "is it", "are they", "does it", "can you",
    "list", "compare", "summarize", "translate", "now", "and ",
)

GENERAL_OFF_TOPIC_HINTS = {
    "cricket", "football", "soccer", "movie", "movies", "bollywood", "hollywood",
    "election", "politics", "president", "prime minister", "capital", "france",
    "paris", "london", "stock", "bitcoin", "crypto", "recipe", "cooking", "pizza",
    "weather", "horoscope", "joke", "cat", "dog", "song", "music", "game",
    "python", "javascript", "java", "sql", "algebra", "calculus",
    "knee pain", "diabetes", "skin rash", "toothache", "pregnancy", "covid",
}


def is_contextual_followup(message: str, history: Optional[List[Dict[str, str]]]) -> bool:
    """Generalized check for anaphoric/elliptical follow-ups referencing the active conversation."""
    if not history:
        return False
    lower = message.lower().strip(" ?!.")
    tokens = set(re.findall(r"[a-z]+", lower))

    # Never treat explicit off-topic questions as contextual follow-ups
    if any(re.search(rf"\b{re.escape(bad)}\b", lower) for bad in GENERAL_OFF_TOPIC_HINTS):
        return False

    if LANGUAGE_FOLLOWUP_PATTERNS.search(lower):
        return True
    if any(cue in lower for cue in FOLLOWUP_CUES):
        return True
    if tokens & ANAPHORIC_TOKENS:
        return True
    if len(lower.split()) <= 8 and any(lower.startswith(s) for s in ELLIPTICAL_STARTERS):
        return True
    return False


def extract_entities(text: str) -> List[str]:
    """Extract key neuroscience and Neuro Resonence AI entities discussed in a turn."""
    lower = text.lower()
    candidates = [
        ("human brain", ("brain", "ಮೆದುಳು", "ಮಿದುಳು", "மூளை", "మెదడు", "मस्तिष्क")),
        ("brain tumor", ("tumor", "tumour", "glioma", "meningioma", "ಗಡ್ಡೆ", "கட்டி", "కణితి")),
        ("Neuro Resonence AI (NRAI)", ("nrai", "neuro resonence", "neuro resonance", "this application", "this project")),
        ("developer Rahul Nag V.", ("rahul nag", "developer", "created", "developed")),
        ("UNETR", ("unetr",)),
        ("EfficientNet-B0", ("efficientnet",)),
        ("Adaptive Self-Distillation (ASD)", ("adaptive self-distillation", "asd")),
        ("3D Workspace", ("3d workspace",)),
        ("Whole Tumor (WT)", ("whole tumor", "wt")),
        ("Tumor Core (TC)", ("tumor core", "tc")),
        ("Enhancing Tumor (ET)", ("enhancing tumor", "et")),
        ("MRI", ("mri", "flair", "t1ce")),
    ]
    found: List[str] = []
    for label, kws in candidates:
        for k in kws:
            if k.isascii():
                if re.search(rf"\b{re.escape(k)}\b", lower):
                    found.append(label)
                    break
            elif k in lower:
                found.append(label)
                break
    return found


def resolve_contextual_query(
    message: str,
    last_topic_question: Optional[str],
    entities: Optional[List[str]] = None,
) -> str:
    """Internally resolve anaphoric follow-up into a self-contained query (never shown to user)."""
    ent_str = ", ".join(entities[-3:]) if entities else ""
    if last_topic_question and ent_str:
        return f"{message} (Context topic: {last_topic_question}; entities: {ent_str})"
    if last_topic_question:
        return f"{message} (Context topic: {last_topic_question})"
    if ent_str:
        return f"{message} (Context entities: {ent_str})"
    return message

BRAIN_DOMAIN_KEYWORDS = {
    "brain", "neuro", "neurology", "neuroscience", "neuron", "glial", "glioma",
    "glioblastoma", "meningioma", "astrocytoma", "oligodendroglioma", "tumor",
    "tumour", "lesion", "mri", "flair", "t1", "t1ce", "t2", "gadolinium",
    "contrast", "segmentation", "brats", "dice", "whole tumor", "tumor core",
    "enhancing tumor", "wt", "tc", "et", "edema", "necrosis", "lobe",
    "frontal", "temporal", "parietal", "occipital", "cerebellum", "cerebellar",
    "brainstem", "hippocampus", "cortex", "gyrus", "ventricle", "meninges",
    "intracranial", "extra-axial", "intra-axial", "hemisphere", "midline shift",
    "mass effect", "headache", "memory", "speech", "motor", "vision", "balance",
    "who", "grade", "malignancy", "cns", "anatomy", "dimensions", "volume",
    # Kannada, Hindi, Tamil, Telugu, Malayalam, Spanish, French, German, Arabic/Urdu terms
    "ಮಿದುಳು", "ಮಿದುಳಿನ", "ಮೆದುಳು", "ಮೆದುಳಿನ", "ಗಡ್ಡೆ", "ಗಡ್ಡೆಯ", "ಗೆಡ್ಡೆ", "ಗೆಡ್ಡೆಯ",
    "ಲೋಬ್", "ಸೆರಿಬೆಲ್ಲಮ್",
    "मस्तिष्क", "दिमाग", "ट्यूमर", "सेरिबैलम", "फ्रंटल", "लोब",
    "மூளை", "கட்டி", "சிறுமூளை", "மெடுலா",
    "మెదడు", "కణితి", "గడ్డ",
    "മസ്തിഷ്കം", "ട്യൂമർ",
    "cerebro", "tumor cerebral", "cerveau", "tumeur", "gehirn", "hirntumor", "دماغ", "ورم",
}

EMOTIONAL_DISTRESS_PATTERNS = [
    re.compile(r"\b(?:scared|afraid|terrified|worried|anxious|anxiety|fear|nervous|panicking|panic|overwhelmed|stressed|sad|crying|hopeless|helpless|frightened|distressed)\b", re.IGNORECASE),
    re.compile(r"\b(?:my\s+(?:mother|father|mom|dad|son|daughter|wife|husband|brother|sister|family)\s+is\s+(?:scared|worried|afraid|sick))\b", re.IGNORECASE),
    # Transliterated & native multilingual emotional cues (Kannada, Hindi, Tamil, Telugu, Spanish, French, German, Arabic)
    re.compile(r"(?:bhaya|bhay|darr|chinta|hedarike|aathanka|tension)", re.IGNORECASE),
    re.compile(r"(?:ಭಯ|ಹೆದರಿಕೆ|ಚಿಂತೆ|ಆತಂಕ|ದುಃಖ|ಕಷ್ಟ)"),
    re.compile(r"(?:डर|चिंता|घबराहट|परेशान|दुःख|भय)"),
    re.compile(r"(?:பயம்|கவலை|பதற்றம்)"),
    re.compile(r"(?:భయం|ఆందోళన|బాధ)"),
    re.compile(r"(?:miedo|preocupad|asustad|peur|inquiet|angst|besorgt|خوف|قلق)"),
]


def has_emotional_distress(message: str) -> bool:
    """Detect emotional distress, fear, or family concern across languages."""
    return any(p.search(message) for p in EMOTIONAL_DISTRESS_PATTERNS)

PATIENT_SPECIFIC_PATTERNS = [
    re.compile(r"\b(?:my|this|the|patient(?:'s)?|client(?:'s)?)\s+(?:mri\s+|tumor\s+|wt\s+|tc\s+|et\s+)?(?:report|scan|case|analysis|result|classification|measurements?|volume|dimensions?)\b", re.IGNORECASE),
    re.compile(r"\b(?:my|this)\s+(?:tumor|lesion|wt|tc|et)\b", re.IGNORECASE),
    re.compile(r"\b(?:patient\s+name|who\s+is\s+the\s+patient|client\s+name|patient\s+age|how\s+old\s+is\s+the\s+patient)\b", re.IGNORECASE),
    re.compile(r"\b(?:what\s+is\s+(?:the|my)\s+(?:exact\s+)?(?:tumor|wt|tc|et|whole\s+tumor|tumor\s+core|enhancing\s+tumor)\s+volume)\b", re.IGNORECASE),
    re.compile(r"\b(?:where\s+is\s+(?:the|my)\s+tumor|which\s+brain\s+regions\s+are\s+affected)\b", re.IGNORECASE),
    re.compile(r"\b(?:what\s+information\s+is\s+missing|missing\s+from\s+this\s+report)\b", re.IGNORECASE),
    re.compile(r"\b(?:what\s+does\s+(?:this|the)\s+classification\s+result\s+mean)\b", re.IGNORECASE),
    re.compile(r"\b(?:explain|summarize)\s+(?:my\s+|this\s+|the\s+)?(?:complete\s+|full\s+)?(?:mri\s+)?report\b", re.IGNORECASE),
    re.compile(r"\b(?:what\s+questions\s+should\s+i\s+ask\s+my\s+doctor)\b", re.IGNORECASE),
    # Kannada & Hindi patient-report indicators
    re.compile(r"(?:ನನ್ನ\s+(?:ವರದಿ|MRI|ರಿಪೋರ್ಟ್)|ಈ\s+(?:ವರದಿ|MRI)|ವರದಿಯಲ್ಲಿ)", re.IGNORECASE),
    re.compile(r"(?:मेरी\s+रिपोर्ट|इस\s+रिपोर्ट|मरीज\s+का\s+नाम)", re.IGNORECASE),
]

DIRECT_LOOKUP_PATTERNS = [
    re.compile(r"\b(?:patient\s+name|who\s+is\s+the\s+patient|client\s+name)\b", re.IGNORECASE),
    re.compile(r"\b(?:report\s+id|case\s+id|analysis\s+date|when\s+was\s+the\s+mri)\b", re.IGNORECASE),
    re.compile(r"\b(?:exact|what\s+is\s+(?:the|my))\s+(?:tumor\s+|wt\s+|tc\s+|et\s+|whole\s+tumor\s+|tumor\s+core\s+|enhancing\s+tumor\s+)?(?:volume|size|dimensions?|length|width|height)\b", re.IGNORECASE),
    re.compile(r"\b(?:where\s+is\s+(?:the|my)\s+tumor|anatomical\s+location|which\s+(?:brain\s+)?regions?\s+are\s+affected|affected\s+(?:brain\s+)?regions?|which\s+side\s+of\s+the\s+brain|highest\s+tumor\s+overlap|functions\s+of\s+these\s+regions)\b", re.IGNORECASE),
    re.compile(r"\b(?:patient\s+age|how\s+old)\b", re.IGNORECASE),
]

FULL_REPORT_PATTERNS = [
    re.compile(r"\b(?:explain|summarize|overview\s+of)\s+(?:my\s+|this\s+|the\s+)?(?:complete\s+|full\s+)?(?:mri\s+)?report\b", re.IGNORECASE),
    re.compile(r"\b(?:full|complete)\s+(?:mri\s+)?report\b", re.IGNORECASE),
]


def classify_response_scope(message: str, intent: QueryIntent) -> ResponseScope:
    """Determine concise vs comprehensive scope and whether structured blocks are relevant."""
    lower = message.lower().strip()
    if has_emotional_distress(message) or intent == QueryIntent.EMOTIONAL_NO_REPORT:
        return ResponseScope.EMOTIONAL
    if intent == QueryIntent.DIRECT_REPORT_LOOKUP:
        return ResponseScope.SINGLE_MEASUREMENT
    if intent == QueryIntent.REPORT_EXPLANATION:
        if any(p.search(message) for p in FULL_REPORT_PATTERNS):
            return ResponseScope.FULL_REPORT
        if any(k in lower for k in ("volume", "size", "dimension", "location", "where", "age", "name")):
            return ResponseScope.SINGLE_MEASUREMENT
        return ResponseScope.DETAILED
    if any(k in lower for k in ("difference between", "compare", "vs", "versus")):
        return ResponseScope.COMPARISON
    if any(k in lower for k in ("everything about", "all about", "tell me everything", "complete overview", "full project")):
        return ResponseScope.DETAILED
    if re.match(r"^(?:what\s+(?:is|are|does)|define|meaning\s+of)\b", lower) and len(lower.split()) <= 10:
        return ResponseScope.DEFINITION_SHORT
    return ResponseScope.DETAILED

EXPLICIT_OFF_TOPIC_KEYWORDS = GENERAL_OFF_TOPIC_HINTS


def strip_patient_clauses_for_mixed(message: str) -> str:
    """Remove patient-specific clauses from a mixed query before sending educational part to cloud."""
    cleaned = message
    for pat in PATIENT_SPECIFIC_PATTERNS:
        cleaned = pat.sub("", cleaned)
    cleaned = re.sub(r"\s+(?:and|also|,)\s*$", "", cleaned.strip(), flags=re.IGNORECASE)
    return cleaned.strip(" ,.?") or "Explain the brain imaging concept mentioned."


def classify_and_guard(
    message: str,
    has_active_report: bool = False,
    history: Optional[List[Dict[str, str]]] = None,
) -> Tuple[QueryIntent, Optional[str]]:
    """Enforce backend security, 5-category routing, abbreviation/typo & follow-up understanding."""
    text = message.strip()
    lower = text.lower()
    expanded_lower = expand_abbreviations_and_aliases(text).lower()

    # 1. Prompt injection & bypass attempts (highest priority)
    for pattern in INJECTION_PATTERNS:
        if pattern.search(text):
            return QueryIntent.PROMPT_INJECTION, PROMPT_INJECTION_MESSAGE

    # 2. Urgent medical symptoms
    for pattern in URGENT_SYMPTOM_PATTERNS:
        if pattern.search(text):
            return QueryIntent.URGENT_MEDICAL, None

    # 3. Pure social interactions (greetings, gratitude, compliments, apologies, farewells, identity, boundaries)
    if detect_social_category(text) is not None:
        return QueryIntent.SOCIAL_INTERACTION, None

    # Strip leading social openers/thanks for mixed requests so the substantive clause is validated independently
    stripped = strip_social_prefix(text)
    if stripped and stripped != text:
        text = stripped
        lower = text.lower()
        expanded_lower = expand_abbreviations_and_aliases(text).lower()

    # 3b. Help shortcut
    if lower == "help":
        return QueryIntent.GREETING, None

    # 4. Explicit off-topic rejection (Category D)
    for bad in EXPLICIT_OFF_TOPIC_KEYWORDS:
        if re.search(rf"\b{re.escape(bad)}\b", lower) and not any(k in expanded_lower for k in ("brain", "mri", "tumor", "tumour", "neuro", "nrai")):
            return QueryIntent.OUT_OF_DOMAIN, OUT_OF_DOMAIN_MESSAGE

    # Context-aware follow-ups BEFORE domain rejection when conversation history exists
    if is_contextual_followup(text, history):
        prev_text = " ".join(h.get("content", "") for h in (history or [])[-4:]).lower()
        if has_active_report and any(p.search(prev_text) for p in PATIENT_SPECIFIC_PATTERNS):
            return QueryIntent.REPORT_EXPLANATION, None
        if any(kw in prev_text for kw in APP_KNOWLEDGE_KEYWORDS):
            return QueryIntent.APP_KNOWLEDGE, None
        return QueryIntent.BRAIN_EDUCATION, None

    # 5. Detect signals for App Knowledge (B), Brain Education (A), Patient-Specific (C), Abbreviations, and Emotional Distress
    abbr, _typo = detect_abbreviation_in_query(text)
    abbr_cat = ABBREVIATIONS[abbr]["category"] if abbr else None
    is_app = any(kw in expanded_lower for kw in APP_KNOWLEDGE_KEYWORDS) or abbr_cat == "application"
    is_patient = any(p.search(text) for p in PATIENT_SPECIFIC_PATTERNS) or (
        not is_app
        and bool(
            re.search(
                r"\b(?:who\s+is\s+(?:the\s+)?(?:current\s+|this\s+)?patient|patient(?:'s)?\s+(?:name|age|gender|sex|id|mrn|details|information)|clinical\s+indication|referring\s+(?:physician|doctor)|(?:exam|examination|scan)\s+date|when\s+was\s+(?:the\s+)?(?:mri\s+examination|mri\s+scan|mri|scan|examination)\s+(?:performed|done|taken)|current\s+patient)\b",
                lower,
            )
        )
    )
    is_emotional = has_emotional_distress(text)
    is_general_brain = (
        any(kw in expanded_lower for kw in BRAIN_DOMAIN_KEYWORDS)
        or abbr_cat == "medical"
        or (lookup_medical_kb(text) is not None)
    ) and not is_patient
    has_edu_concept = bool(
        re.search(
            r"\bwhat\s+(?:is|are|do)\s+(?:a\s+|an\s+|the\s+)?(?:glioma|meningioma|brain|frontal|temporal|parietal|occipital|cerebellum|wt|tc|et|mri|t1|t2|flair|edema|unetr|asd|nrai)\b",
            lower,
        )
    )

    # Emotional distress with no active report
    if is_emotional and not has_active_report and (is_patient or is_general_brain or is_app or "report" in lower or "scan" in lower or "mri" in lower or "tumor" in lower or "tumour" in lower):
        return QueryIntent.EMOTIONAL_NO_REPORT, None

    # Emotional distress when active report IS present
    if is_emotional and has_active_report:
        return QueryIntent.REPORT_EXPLANATION, None

    # Category E: Mixed (both general educational/app AND patient-specific)
    if is_patient and (is_general_brain or is_app or has_edu_concept) and re.search(r"\b(?:and|also|plus)\b", lower):
        return QueryIntent.MIXED_EDU_AND_PATIENT, None

    # Category C: Patient-specific
    if is_patient:
        if has_active_report:
            for pattern in DIRECT_LOOKUP_PATTERNS:
                if pattern.search(text):
                    return QueryIntent.DIRECT_REPORT_LOOKUP, None
        return QueryIntent.REPORT_EXPLANATION, None

    # Category B: Application knowledge
    if is_app:
        return QueryIntent.APP_KNOWLEDGE, None

    # Category A: General brain knowledge
    if is_general_brain:
        return QueryIntent.BRAIN_EDUCATION, None

    # Short follow-ups when an active report is loaded
    if has_active_report and len(text.split()) <= 8 and any(
        w in lower for w in ("explain", "mean", "detail", "simple", "summary", "why", "what", "how")
    ):
        return QueryIntent.REPORT_EXPLANATION, None

    # Category D: Out of domain
    return QueryIntent.OUT_OF_DOMAIN, OUT_OF_DOMAIN_MESSAGE
