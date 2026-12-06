"""Lightweight, multilingual, professional social interaction handler."""

import re
from enum import Enum
from typing import Dict, Optional, Tuple


class SocialCategory(str, Enum):
    GREETING_MORNING = "greeting_morning"
    GREETING_AFTERNOON = "greeting_afternoon"
    GREETING_EVENING = "greeting_evening"
    GREETING_GENERAL = "greeting_general"
    GRATITUDE = "gratitude"
    COMPLIMENT = "compliment"
    APOLOGY = "apology"
    ACKNOWLEDGMENT = "acknowledgment"
    FAREWELL = "farewell"
    HOW_ARE_YOU = "how_are_you"
    IDENTITY = "identity"
    BOUNDARY = "boundary"


SOCIAL_RESPONSES: Dict[SocialCategory, Dict[str, str]] = {
    SocialCategory.GREETING_MORNING: {
        "en": "Good morning! How may I assist you?",
        "kn": "ಶುಭೋದಯ! ನಾನು ನಿಮಗೆ ಹೇಗೆ ಸಹಾಯ ಮಾಡಬಹುದು?",
        "ta": "காலை வணக்கம்! நான் உங்களுக்கு எவ்வாறு உதவ முடியும்?",
        "te": "శుభోదయం! నేను మీకు ఎలా సహాయం చేయగలను?",
    },
    SocialCategory.GREETING_AFTERNOON: {
        "en": "Good afternoon! How can I help you today?",
        "kn": "ಶುಭ ಮಧ್ಯಾಹ್ನ! ನಾನು ನಿಮಗೆ ಹೇಗೆ ಸಹಾಯ ಮಾಡಬಹುದು?",
        "ta": "மதிய வணக்கம்! இன்று நான் உங்களுக்கு எவ்வாறு உதவ முடியும்?",
        "te": "శుభ మధ్యాహ్నం! ఈరోజు నేను మీకు ఎలా సహాయం చేయగలను?",
    },
    SocialCategory.GREETING_EVENING: {
        "en": "Good evening! How may I assist you?",
        "kn": "ಶುಭ ಸಂಜೆ! ನಾನು ನಿಮಗೆ ಹೇಗೆ ಸಹಾಯ ಮಾಡಬಹುದು?",
        "ta": "மாலை வணக்கம்! நான் உங்களுக்கு எவ்வாறு உதவ முடியும்?",
        "te": "శుభ సాయంత్రం! నేను మీకు ఎలా సహాయం చేయగలను?",
    },
    SocialCategory.GREETING_GENERAL: {
        "en": "Hello! How can I help you today?",
        "kn": "ನಮಸ್ಕಾರ! ಇಂದು ನಾನು ನಿಮಗೆ ಹೇಗೆ ಸಹಾಯ ಮಾಡಬಹುದು?",
        "ta": "வணக்கம்! இன்று நான் உங்களுக்கு எவ்வாறு உதவ முடியும்?",
        "te": "నమస్కారం! ఈరోజు నేను మీకు ఎలా సహాయం చేయగలను?",
    },
    SocialCategory.GRATITUDE: {
        "en": "You're very welcome! It's my pleasure to help.",
        "kn": "ನಿಮಗೆ ಸಹಾಯ ಮಾಡಲು ಸಂತೋಷವಾಯಿತು!",
        "ta": "உங்களுக்கு உதவியதில் மகிழ்ச்சி!",
        "te": "మీకు సహాయం చేయడం ఆనందంగా ఉంది!",
    },
    SocialCategory.COMPLIMENT: {
        "en": "Thank you! I'm glad I could help.",
        "kn": "ಧನ್ಯವಾದಗಳು! ನಾನು ಸಹಾಯ ಮಾಡಲು ಸಾಧ್ಯವಾದದ್ದು ಸಂತೋಷ.",
        "ta": "நன்றி! உங்களுக்கு உதவ முடிந்ததில் மகிழ்ச்சி.",
        "te": "ధన్యవాదాలు! మీకు సహాయం చేయగలిగినందుకు సంతోషంగా ఉంది.",
    },
    SocialCategory.APOLOGY: {
        "en": "No worries at all.",
        "kn": "ಪರವಾಗಿಲ್ಲ, ಚಿಂತಿಸಬೇಡಿ.",
        "ta": "பரவாயில்லை, கவலைப்படாதீர்கள்.",
        "te": "పర్వాలేదు, ఏమీ ఇబ్బంది లేదు.",
    },
    SocialCategory.ACKNOWLEDGMENT: {
        "en": "Great! I'm glad that was helpful.",
        "kn": "ಸರಿ! ಅದು ನಿಮಗೆ ಉಪಯುಕ್ತವಾಯಿತು ಎಂದು ತಿಳಿದು ಸಂತೋಷವಾಯಿತು.",
        "ta": "சரி! அது உங்களுக்கு பயனுள்ளதாக இருந்தது என்பதில் மகிழ்ச்சி.",
        "te": "సరే! అది మీకు ఉపయోగపడినందుకు సంతోషం.",
    },
    SocialCategory.FAREWELL: {
        "en": "Goodbye! Take care.",
        "kn": "ಹೋಗಿ ಬರುತ್ತೇನೆ! ಜಾಗರೂಕರಾಗಿರಿ.",
        "ta": "பிரியாவிடை! நலமுடன் இருங்கள்.",
        "te": "వెళ్ళి వస్తాను! జాగ్రత్తగా ఉండండి.",
    },
    SocialCategory.HOW_ARE_YOU: {
        "en": "I'm ready to help! What would you like to know?",
        "kn": "ನಾನು ಸಹಾಯ ಮಾಡಲು ಸಿದ್ಧನಿದ್ದೇನೆ! ನೀವು ಏನು ತಿಳಿದುಕೊಳ್ಳಲು ಬಯಸುತ್ತೀರಿ?",
        "ta": "நான் உதவத் தயாராக இருக்கிறேன்! நீங்கள் என்ன தெரிந்துகொள்ள விரும்புகிறீர்கள்?",
        "te": "నేను సహాయం చేయడానికి సిద్ధంగా ఉన్నాను! మీరు ఏమి తెలుసుకోవాలనుకుంటున్నారు?",
    },
    SocialCategory.IDENTITY: {
        "en": "I'm Neuro AI Assistant, the intelligent educational and report explanation assistant for Neuro Resonence AI.",
        "kn": "ನಾನು Neuro AI Assistant, Neuro Resonence AI ಗಾಗಿ ಬುದ್ಧಿವಂತ ಶೈಕ್ಷಣಿಕ ಮತ್ತು ವರದಿ ವಿವರಣಾ ಸಹಾಯಕ.",
        "ta": "நான் Neuro AI Assistant, Neuro Resonence AI-க்கான கல்வி மற்றும் அறிக்கை விளக்க உதவியாளர்.",
        "te": "నేను Neuro AI Assistant, Neuro Resonence AI కోసం విద్యా మరియు రిపోర్ట్ వివరణ సహాయకుడిని.",
    },
    SocialCategory.BOUNDARY: {
        "en": "Thank you for your kind words. I'm an AI assistant here to provide professional, educational, and Neuro Resonence AI support. How can I assist you today?",
        "kn": "ನಿಮ್ಮ ಸೌಜನ್ಯಕ್ಕೆ ಧನ್ಯವಾದಗಳು. ನಾನು ಶೈಕ್ಷಣಿಕ ಮತ್ತು Neuro Resonence AI ಸಂಬಂಧಿತ ವೃತ್ತಿಪರ ಸಹಾಯಕ್ಕಾಗಿ ಇರುವ AI ಸಹಾಯಕ. ಇಂದು ನಾನು ನಿಮಗೆ ಹೇಗೆ ಸಹಾಯ ಮಾಡಬಹುದು?",
        "ta": "உங்கள் அன்பான வார்த்தைகளுக்கு நன்றி. நான் கல்வி மற்றும் Neuro Resonence AI தொடர்பான தொழில்முறை உதவிகளை வழங்கும் AI உதவியாளர். இன்று நான் உங்களுக்கு எவ்வாறு உதவ முடியும்?",
        "te": "మీ మంచి మాటలకు ధన్యవాదాలు. నేను విద్యా మరియు Neuro Resonence AI సంబంధిత వృత్తిపరమైన సహాయం అందించే AI సహాయకుడిని. ఈరోజు నేను మీకు ఎలా సహాయం చేయగలను?",
    },
}

_BOUNDARY_PATTERNS = re.compile(
    r"\b(?:i\s+love\s+you|love\s+you|marry\s+me|be\s+my\s+(?:girlfriend|boyfriend|partner|wife|husband)|do\s+you\s+have\s+feelings|are\s+you\s+lonely|miss\s+you)\b",
    re.IGNORECASE,
)

_IDENTITY_PATTERNS = re.compile(
    r"(?:who\s+are\s+you|what\s+are\s+you|what\s+is\s+your\s+name|your\s+name|what\s+can\s+you\s+do|ನೀವು\s+ಯಾರು|நீங்கள்\s+யார்|మీరు\s+ఎవరు)",
    re.IGNORECASE,
)

_HOW_ARE_YOU_PATTERNS = re.compile(
    r"(?:how\s+are\s+you|how\s+r\s+u|how\s+are\s+u|how'?s\s+it\s+going|what'?s\s+up|wassup|ಹೇಗಿದ್ದೀರಾ|ಎಲ್ಲಾ\s+ಚೆನ್ನಾಗಿದೆಯಾ|எப்படி\s+இருக்கிறீர்கள்|ఎలా\s+ఉన్నారు)",
    re.IGNORECASE,
)

_MORNING_PATTERNS = re.compile(r"\b(?:good\s+morning|gud\s+mrng|gd\s+mrng|gm|shubhodaya)\b|ಶುಭೋದಯ|காலை\s*வணக்கம்|శుభోదయం", re.IGNORECASE)
_AFTERNOON_PATTERNS = re.compile(r"\b(?:good\s+afternoon|gud\s+afternoon|gd\s+afternoon)\b", re.IGNORECASE)
_EVENING_PATTERNS = re.compile(r"\b(?:good\s+evening|gud\s+evening|gd\s+evening)\b", re.IGNORECASE)

_GENERAL_GREETING_TOKENS = {
    "hi", "hii", "hiii", "hello", "helo", "hey", "heyy", "namaste", "namaskara",
    "namaskaram", "vanakkam", "ನಮಸ್ಕಾರ", "ನಮಸ್ತೆ", "வணக்கம்", "నమస్కారం", "నమస్తే",
}

_GRATITUDE_PATTERNS = re.compile(
    r"\b(?:thank\s+you|thanks\s+a\s+lot|thanks\s+so\s+much|thank\s+u|thanks\s+bro|thanks\s+mate|tumba\s+thanks|thanks|thx|tq|ty|tysm|dhanyavadagalu|dhanyavaad)\b"
    r"|(?:ಧನ್ಯವಾದಗಳು|ಧನ್ಯವಾದ|ತುಂಬಾ\s*ಧನ್ಯವಾದ|நன்றி|மிக்க\s*நன்றி|ధన్యవాదాలు|చాలా\s*ధన్యవాదాలు|థాంక్స్)",
    re.IGNORECASE,
)

_COMPLIMENT_PATTERNS = re.compile(
    r"\b(?:you\s+are\s+amazing|you'?re\s+amazing|you\s+are\s+great|you'?re\s+great|you\s+are\s+awesome|well\s+done|good\s+job|great\s+job|very\s+helpful|so\s+helpful|super|nice|awesome|brilliant|fantastic|amazing|loved\s+it)\b"
    r"|(?:ಸೂಪರ್|ಚೆನ್ನಾಗಿದೆ|ಅದ್ಭುತ|அருமை|சூப்பர்|நல்லது|బాగుంది|సూపర్)",
    re.IGNORECASE,
)

_APOLOGY_PATTERNS = re.compile(
    r"\b(?:sorry|my\s+bad|apologies|i\s+apologize|excuse\s+me|pardon)\b|(?:ಕ್ಷಮಿಸಿ|மன்னிக்கவும்|క్షమించండి)",
    re.IGNORECASE,
)

_ACKNOWLEDGMENT_PATTERNS = re.compile(
    r"\b(?:ok|okay|ok[,\s]+understood|okay[,\s]+understood|understood|got\s+it|alright|fine|makes\s+sense|i\s+see|cool|sari|okay[,\s]+got\s+it|ok[,\s]+thanks)\b"
    r"|(?:ಸರಿ|ಅರ್ಥವಾಯಿತು|சரி|புரிந்தது|సరే|అర్థమైంది)",
    re.IGNORECASE,
)

_FAREWELL_PATTERNS = re.compile(
    r"\b(?:goodbye|good\s+bye|bye|bye\s+bye|see\s+you|see\s+ya|take\s+care|cya|good\s+night)\b"
    r"|(?:ಹೋಗಿ\s*ಬರುತ್ತೇನೆ|ಬೈ|போய்\s*வருகிறேன்|వెళ్ళి\s*వస్తాను|బై)",
    re.IGNORECASE,
)

_SOCIAL_PREFIX_RE = re.compile(
    r"^(?:(?:hi|hello|hey|namaste|good\s+morning|gud\s+mrng|good\s+afternoon|good\s+evening|thanks(?:\s+a\s+lot)?|thank\s+you|thx|tq|sorry|ok|okay|got\s+it|alright|super|nice|ನಮಸ್ಕಾರ|ಧನ್ಯವಾದಗಳು|நன்றி|ధన్యవాదాలు)[\s,!.:;-]+)+",
    re.IGNORECASE,
)


def detect_social_category(message: str) -> Optional[SocialCategory]:
    """Detect a pure social interaction category if the message is purely social."""
    raw = message.strip()
    lower = raw.lower().strip(" ?!.,")
    if not lower:
        return None

    # Professional boundary check first
    if _BOUNDARY_PATTERNS.search(lower):
        return SocialCategory.BOUNDARY

    # Assistant identity / capability check
    if _IDENTITY_PATTERNS.search(lower) and len(lower.split()) <= 8:
        return SocialCategory.IDENTITY

    # Well-being check
    if _HOW_ARE_YOU_PATTERNS.search(lower) and len(lower.split()) <= 7:
        return SocialCategory.HOW_ARE_YOU

    # Only treat as pure social if short and without substantive medical/app/off-topic clauses
    if len(lower.split()) > 8:
        return None

    if _MORNING_PATTERNS.fullmatch(lower):
        return SocialCategory.GREETING_MORNING
    if _AFTERNOON_PATTERNS.fullmatch(lower):
        return SocialCategory.GREETING_AFTERNOON
    if _EVENING_PATTERNS.fullmatch(lower):
        return SocialCategory.GREETING_EVENING
    if lower in _GENERAL_GREETING_TOKENS:
        return SocialCategory.GREETING_GENERAL
    if _FAREWELL_PATTERNS.fullmatch(lower):
        return SocialCategory.FAREWELL
    if _GRATITUDE_PATTERNS.fullmatch(lower):
        return SocialCategory.GRATITUDE
    if _APOLOGY_PATTERNS.fullmatch(lower):
        return SocialCategory.APOLOGY
    if _COMPLIMENT_PATTERNS.fullmatch(lower):
        return SocialCategory.COMPLIMENT
    if _ACKNOWLEDGMENT_PATTERNS.fullmatch(lower):
        return SocialCategory.ACKNOWLEDGMENT

    # Check if stripping a social prefix leaves a non-trivial substantive clause
    stripped = strip_social_prefix(raw)
    if stripped and stripped != raw and len(stripped.strip(" ?!.,")) >= 3:
        # e.g. "Hi, what is WT?" -> not purely social
        return None

    if _MORNING_PATTERNS.search(lower):
        return SocialCategory.GREETING_MORNING
    if _AFTERNOON_PATTERNS.search(lower):
        return SocialCategory.GREETING_AFTERNOON
    if _EVENING_PATTERNS.search(lower):
        return SocialCategory.GREETING_EVENING
    if _FAREWELL_PATTERNS.search(lower):
        return SocialCategory.FAREWELL
    if _GRATITUDE_PATTERNS.search(lower):
        return SocialCategory.GRATITUDE
    if _APOLOGY_PATTERNS.search(lower):
        return SocialCategory.APOLOGY
    if _COMPLIMENT_PATTERNS.search(lower):
        return SocialCategory.COMPLIMENT
    if _ACKNOWLEDGMENT_PATTERNS.search(lower):
        return SocialCategory.ACKNOWLEDGMENT

    return None


def strip_social_prefix(message: str) -> str:
    """Strip leading social greetings/thanks so mixed requests validate the substantive part."""
    cleaned = _SOCIAL_PREFIX_RE.sub("", message.strip()).strip()
    return cleaned


def get_social_response(category: SocialCategory, language: str = "en") -> str:
    """Return a concise, natural, polite social response in the requested language."""
    lang = language if language in ("en", "kn", "ta", "te") else "en"
    table = SOCIAL_RESPONSES.get(category, SOCIAL_RESPONSES[SocialCategory.GREETING_GENERAL])
    return table.get(lang, table["en"])
