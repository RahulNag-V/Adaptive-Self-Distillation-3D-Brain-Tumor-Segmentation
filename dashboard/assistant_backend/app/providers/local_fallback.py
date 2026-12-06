"""Curated multilingual local fallback (EN, KN, TA, TE) with complete, concise sentences."""

import re
from typing import Dict, List, Optional, Tuple
from app.rag.abbreviations import normalize_broken_text
from app.rag.retriever import KnowledgeChunk
from app.schemas.report import PatientReport

LOCAL_EMPATHY_OPENINGS: Dict[str, str] = {
    "en": (
        "It is completely understandable to feel worried or overwhelmed when looking at MRI results or "
        "hearing about a brain tumor. You do not have to navigate this alone—speaking with a qualified "
        "specialist, and having a trusted family member or caregiver with you, can help clarify the next steps."
    ),
    "kn": (
        "MRI ವರದಿಯನ್ನು ನೋಡಿದಾಗ ಅಥವಾ ಮಿದುಳಿನ ಗಡ್ಡೆಯ ಬಗ್ಗೆ ಕೇಳಿದಾಗ ಭಯ ಅಥವಾ ಚಿಂತೆ ಉಂಟಾಗುವುದು ಸಹಜ. "
        "ದಯವಿಟ್ಟು ಆತಂಕಪಡಬೇಡಿ—ಅರ್ಹ ವೈದ್ಯರು ಅಥವಾ ನರವಿಜ್ಞಾನ ತಜ್ಞರೊಂದಿಗೆ ಮತ್ತು ನಿಮ್ಮ ಕುಟುಂಬದವರ ಸಹಾಯದೊಂದಿಗೆ "
        "ಮುಂದಿನ ಹಂತಗಳನ್ನು ಸ್ಪಷ್ಟವಾಗಿ ತಿಳಿದುಕೊಳ್ಳಬಹುದು."
    ),
    "hi": (
        "MRI रिपोर्ट देखते समय या ब्रेन ट्यूमर के बारे में सुनकर चिंतित या भयभीत महसूस करना बिल्कुल स्वाभाविक है। "
        "कृपया किसी योग्य न्यूरोलॉजी विशेषज्ञ से परामर्श लें, और यदि संभव हो तो अपॉइंटमेंट पर किसी विश्वसनीय परिवारजन को साथ रखें।"
    ),
    "ta": (
        "MRI அறிக்கையைப் பார்க்கும்போது கவலையாகவோ பயமாகவோ உணர்வது இயல்பானது. "
        "தகுதியான நரம்பியல் நிபுணரைச் சந்தித்து, நம்பிக்கையான குடும்ப உறுப்பினரின் துணையுடன் அடுத்தகட்ட நடவடிக்கைகளைத் தெளிவாகப் புரிந்துகொள்ளலாம்."
    ),
    "te": (
        "MRI రిపోర్ట్ చూసినప్పుడు భయం లేదా ఆందోళన కలగడం సహజం. "
        "దయచేసి అర్హత కలిగిన నిపుణులను సంప్రదించి, నమ్మకమైన కుటుంబ సభ్యుల సహాయంతో తదుపరి దశలను స్పష్టంగా తెలుసుకోండి."
    ),
}

CURATED_TOPICS: Dict[str, Dict[str, str]] = {
    "brain": {
        "en": (
            "The human brain is the control center of the nervous system, coordinating thought, memory, emotion, speech, movement, and vital functions like breathing and heart rate. "
            "It consists of the cerebrum (divided into frontal, parietal, temporal, and occipital lobes), the cerebellum (balance and coordination), and the brainstem."
        ),
        "kn": (
            "ಮಾನವ ಮೆದುಳು ನರಮಂಡಲದ ಪ್ರಮುಖ ನಿಯಂತ್ರಣ ಕೇಂದ್ರವಾಗಿದ್ದು, ಆಲೋಚನೆ, ಸ್ಮರಣೆ, ಭಾವನೆ, ಮಾತು, ಚಲನೆ ಹಾಗೂ ಉಸಿರಾಟ ಮತ್ತು ಹೃದಯ ಬಡಿತದಂತಹ ಜೀವಾಧಾರಕ ಕಾರ್ಯಗಳನ್ನು ನಿಯಂತ್ರಿಸುತ್ತದೆ. "
            "ಇದು ಸೆರಿಬ್ರಮ್ (ಫ್ರಂಟಲ್, ಪ್ಯಾರೈಟಲ್, ಟೆಂಪೊರಲ್ ಮತ್ತು ಆಕ್ಸಿಪಿಟಲ್ ಲೋಬ್‌ಗಳು), ಸೆರಿಬೆಲ್ಲಮ್ (ಸಮತೋಲನ) ಮತ್ತು ಬ್ರೈನ್‌ಸ್ಟೆಮ್‌ಗಳನ್ನು ಒಳಗೊಂಡಿದೆ."
        ),
        "ta": (
            "மனித மூளை நரம்பு மண்டலத்தின் கட்டுப்பாட்டு மையமாகும்; இது சிந்தனை, நினைவாற்றல், உணர்வுகள், பேச்சு, இயக்கம் மற்றும் சுவாசம், இதயத் துடிப்பு போன்ற முக்கிய செயல்பாடுகளை ஒருங்கிணைக்கிறது. "
            "இதில் பெருமூளை (Frontal, Parietal, Temporal, Occipital மடல்கள்), சிறுமூளை (சமநிலை) மற்றும் மூளைத்தண்டு ஆகியவை உள்ளன."
        ),
        "te": (
            "మానవ మెదడు నాడీ వ్యవస్థకు ప్రధాన నియంత్రణ కేంద్రం; ఇది ఆలోచన, జ్ఞాపకశక్తి, భావోద్వేగాలు, మాట, కదలికలు మరియు శ్వాస, గుండె స్పందన వంటి ప్రాణాధార విధులను నియంత్రిస్తుంది. "
            "ఇందులో సెరిబ్రమ్ (ఫ్రంటల్, పెరైటల్, టెంపోరల్, ఆక్సిಪಿటల్ లోబ్స్), సెరిబెల్లమ్ (సమతుల్యత) మరియు బ్రెయిన్‌స్టೆమ్ ఉంటాయి."
        ),
    },
    "brain_tumor": {
        "en": (
            "A brain tumor is an abnormal growth of cells inside the skull. Primary brain tumors originate in brain tissue or nearby membranes (such as gliomas and meningiomas), "
            "while metastatic tumors spread from elsewhere in the body. Definitive diagnosis and grading require evaluation by a qualified specialist."
        ),
        "kn": (
            "ಮಿದುಳಿನ ಗಡ್ಡೆ (Brain Tumor) ಎಂದರೆ ತಲೆಬುರುಡೆಯ ಒಳಗೆ ಜೀವಕೋಶಗಳು ಅಸಹಜವಾಗಿ ಬೆಳೆಯುವುದು. ಪ್ರಾಥಮಿಕ ಗಡ್ಡೆಗಳು ಮೆದುಳಿನ ಅಂಗಾಂಶ ಅಥವಾ ಪೊರೆಗಳಲ್ಲಿ (ಉದಾ: ಗ್ಲಿಯೋಮಾ, ಮೆನಿಂಜಿಯೋಮಾ) ಪ್ರಾರಂಭವಾಗುತ್ತವೆ. "
            "ನಿಖರವಾದ ರೋಗನಿರ್ಣಯಕ್ಕಾಗಿ ಅರ್ಹ ವೈದ್ಯಕೀಯ ತಜ್ಞರ ಪರಿಶೀಲನೆ ಅಗತ್ಯ."
        ),
        "ta": (
            "மூளைக் கட்டி (Brain Tumor) என்பது மண்டையோட்டிற்குள் செல்கள் அசாதாரணமாக வளர்வதாகும். முதன்மைக் கட்டிகள் மூளைத் திசுக்களில் அல்லது உறைகளில் (எ.கா. கிளியோமா, மெனிஞ்சியோமா) உருவாகின்றன. "
            "உறுதியான நோயறிதலுக்கு தகுதியான மருத்துவ நிபுணரின் மதிப்பீடு அவசியம்."
        ),
        "te": (
            "మెదడు కణితి (Brain Tumor) అనేది పుర్రె లోపల కణాలు అసాధారణంగా పెరగడం. ప్రాథమిక కణితులు మెదడు కణజాలంలో లేదా పొరలలో (ఉదా: గ్లియోమా, మెనింజియోమా) ప్రారంభమవుతాయి. "
            "ఖచ్చితమైన నిర్ధారణ కోసం అర్హత కలిగిన వైద్య నిపుణుల పరిశీలన అవసరం."
        ),
    },
    "wt_tc_et": {
        "en": (
            "In brain tumor MRI segmentation: **WT (Whole Tumor)** is the entire abnormal region including surrounding swelling (edema); "
            "**TC (Tumor Core)** is the main tumor mass excluding edema; and **ET (Enhancing Tumor)** is the active region that brightens with contrast dye on T1ce MRI."
        ),
        "kn": (
            "ಮಿದುಳಿನ ಗಡ್ಡೆ MRI ವಿಭಜನೆಯಲ್ಲಿ: **WT (Whole Tumor)** ಎಂದರೆ ಸುತ್ತಲಿನ ಊತ (edema) ಸೇರಿದಂತೆ ಸಂಪೂರ್ಣ ಅಸಹಜ ಭಾಗ; "
            "**TC (Tumor Core)** ಎಂದರೆ ಊತವನ್ನು ಹೊರತುಪಡಿಸಿದ ಮುಖ್ಯ ಗಡ್ಡೆ ಭಾಗ; ಮತ್ತು **ET (Enhancing Tumor)** ಎಂದರೆ T1ce MRI ನಲ್ಲಿ ಕಾಂಟ್ರಾಸ್ಟ್‌ನೊಂದಿಗೆ ಹೊಳೆಯುವ ಸಕ್ರಿಯ ಭಾಗ."
        ),
        "ta": (
            "மூளைக் கட்டி MRI பிரித்தலில்: **WT (Whole Tumor)** என்பது சுற்றியுள்ள வீக்கம் உட்பட முழு அசாதாரண பகுதி; "
            "**TC (Tumor Core)** என்பது வீக்கத்தைத் தவிர்த்த முக்கிய கட்டிப் பகுதி; மற்றும் **ET (Enhancing Tumor)** என்பது T1ce MRI-இல் கான்ட்ராஸ்ட் சாயத்தால் ஒளிரும் செயலில் உள்ள பகுதியாகும்."
        ),
        "te": (
            "మెదడు కణితి MRI విభజనలో: **WT (Whole Tumor)** అంటే చుట్టుపక్కల వాపు (edema)తో సహా మొత్తం అసాధారణ ప్రాంతం; "
            "**TC (Tumor Core)** అంటే వాపును మినహాయించి ప్రధాన కణితి భాగం; మరియు **ET (Enhancing Tumor)** అంటే T1ce MRIలో కాంట్రాస్ట్ డైతో ప్రకాశించే చురుకైన భాగం."
        ),
    },
    "mri": {
        "en": (
            "MRI (Magnetic Resonance Imaging) uses strong magnetic fields and radio waves to create detailed brain images without ionizing radiation. "
            "Common sequences include T1 (anatomy), T1ce (contrast enhancement), T2 (fluid/swelling), and FLAIR (highlighting edema while suppressing normal fluid)."
        ),
        "kn": (
            "MRI (ಮ್ಯಾಗ್ನೆಟಿಕ್ ರೆಸೋನೆನ್ಸ್ ಇಮೇಜಿಂಗ್) ವಿಕಿರಣವಿಲ್ಲದೆ ಬಲವಾದ ಕಾಂತಕ್ಷೇತ್ರ ಮತ್ತು ರೇಡಿಯೋ ತರಂಗಗಳ ಮೂಲಕ ಮೆದುಳಿನ ಸ್ಪಷ್ಟ ಚಿತ್ರಗಳನ್ನು ನೀಡುತ್ತದೆ. "
            "T1, T1ce, T2 ಮತ್ತು FLAIR ಪ್ರಮುಖ MRI ವಿಧಾನಗಳಾಗಿವೆ."
        ),
        "ta": (
            "MRI (காந்த அதிர்வு இமேஜிங்) கதிர்வீச்சு இல்லாமல் காந்தப்புலம் மற்றும் ரேடியோ அலைகளைப் பயன்படுத்தி மூளையின் தெளிவான படங்களை உருவாக்குகிறது. "
            "T1, T1ce, T2 மற்றும் FLAIR ஆகியவை முக்கிய MRI வரிசைகளாகும்."
        ),
        "te": (
            "MRI (మాగ్నెటిక్ రెసోనెన్స్ ఇమేజింగ్) రేడియేషన్ లేకుండా బలమైన అయస్కాంత క్షేత్రం మరియు రేడియో తరంగాలతో మెదడు యొక్క స్పష్టమైన చిత్రాలను అందిస్తుంది. "
            "T1, T1ce, T2 మరియు FLAIR ప్రధాన MRI సీక్వెన్సులు."
        ),
    },
    "nrai_app": {
        "en": (
            "**Neuro Resonence AI (NRAI)** is an AI-powered brain MRI tumor segmentation and visualization application. "
            "It uses UNETR for 3D segmentation, EfficientNet-B0 for classification, and provides a 3D Workspace, Volumetric Analysis, Anatomical Localization, and Clinical Reports."
        ),
        "kn": (
            "**Neuro Resonence AI (NRAI)** ಎಂಬುದು AI ಆಧಾರಿತ ಮಿದುಳಿನ MRI ಗಡ್ಡೆ ವಿಭಜನೆ ಮತ್ತು ದೃಶ್ಯೀಕರಣ ಅಪ್ಲಿಕೇಶನ್ ಆಗಿದೆ. "
            "ಇದು 3D ವಿಭಜನೆಗಾಗಿ UNETR, ವರ್ಗೀಕರಣಕ್ಕಾಗಿ EfficientNet-B0, 3D Workspace, Volumetric Analysis ಮತ್ತು ವರದಿಗಳನ್ನು ಒದಗಿಸುತ್ತದೆ."
        ),
        "ta": (
            "**Neuro Resonence AI (NRAI)** என்பது AI அடிப்படையிலான மூளை MRI கட்டிப் பிரித்தல் மற்றும் காட்சிப்படுத்தல் செயலியாகும். "
            "இது 3D பிரித்தலுக்கு UNETR, வகைப்பாட்டிற்கு EfficientNet-B0, 3D Workspace மற்றும் மருத்துவ அறிக்கைகளை வழங்குகிறது."
        ),
        "te": (
            "**Neuro Resonence AI (NRAI)** అనేది AI ఆధారిత మెదడు MRI కణితి విభజన మరియు దృశ్యీకరణ అప్లికేషన్. "
            "ఇది 3D విభಜన కోసం UNETR, వర్గీకరణ కోసం EfficientNet-B0, 3D Workspace మరియు క్లినికల్ రిపోర్ట్‌లను అందిస్తుంది."
        ),
    },
    "nrai_developer": {
        "en": (
            "**Neuro Resonence AI (NRAI)** was developed by **Rahul Nag V.** (Bachelor of Engineering in Computer Science and Engineering, Bangalore Technological Institute). "
            "His interests include software engineering, artificial intelligence, medical imaging, deep learning, and research-oriented application development."
        ),
        "kn": (
            "**Neuro Resonence AI (NRAI)** ಅನ್ನು **Rahul Nag V.** ಅವರು ಅಭಿವೃದ್ಧಿಪಡಿಸಿದ್ದಾರೆ (ಬ್ಯಾಚುಲರ್ ಆಫ್ ಎಂಜಿನಿಯರಿಂಗ್, ಕಂಪ್ಯೂಟರ್ ಸೈನ್ಸ್ ಮತ್ತು ಎಂಜಿನಿಯರಿಂಗ್ ವಿಭಾಗ, ಬೆಂಗಳೂರು ಟೆಕ್ನಾಲಜಿಕಲ್ ಇನ್‌ಸ್ಟಿಟ್ಯೂಟ್). "
            "ಸಾಫ್ಟ್‌ವೇರ್ ಎಂಜಿನಿಯರಿಂಗ್, ಕೃತಕ ಬುದ್ಧಿಮತ್ತೆ, ವೈದ್ಯಕೀಯ ಚಿತ್ರಣ (medical imaging) ಮತ್ತು ಡೀಪ್ ಲರ್ನಿಂಗ್ ಅವರ ಆಸಕ್ತಿಯ ಕ್ಷೇತ್ರಗಳಾಗಿವೆ."
        ),
        "ta": (
            "**Neuro Resonence AI (NRAI)** ஐ **Rahul Nag V.** உருவாக்கியுள்ளார் (Bachelor of Engineering, Computer Science and Engineering, Bangalore Technological Institute). "
            "மென்பொருள் பொறியியல், செயற்கை நுண்ணறிவு, மருத்துவப் படமாக்கல் மற்றும் ஆழமான கற்றல் ஆகியவை அவரது ஆர்வத் துறைகளாகும்."
        ),
        "te": (
            "**Neuro Resonence AI (NRAI)** ను **Rahul Nag V.** అభివృద్ధి చేశారు (బ్యాచిలర్ ఆఫ్ ఇంజనీరింగ్, కంప్యూటర్ సైన్స్ అండ్ ఇంజనీరింగ్, బెంగళూరు టెక్నలాజికల్ ఇన్‌స్టిట్యూట్). "
            "సాఫ్ట్‌వేರ್ ఇంజనీరింగ్, కృత్రిమ మేధస్సు, మెడికల్ ఇమేజింగ్ మరియు డీప్ లెర్నింగ్ ఆయన ఆసక్తి రంగాలు."
        ),
    },
    "nrai_problem": {
        "en": (
            "**Neuro Resonence AI (NRAI)** aims to address time-consuming manual brain tumor identification in 3D MRI scans, difficulty interpreting complex MRI findings and volumetric measurements (WT, TC, ET), "
            "limited accessibility of interactive 3D tumor visualization and anatomical localization, and communication gaps between technical medical outputs and users."
        ),
        "kn": (
            "**Neuro Resonence AI (NRAI)** 3D MRI ಸ್ಕ್ಯಾನ್‌ಗಳಲ್ಲಿ ಕೈಯಾರೆ ಗಡ್ಡೆಯನ್ನು ಗುರುತಿಸಲು ತಗಲುವ ಸಮಯ, ಸಂಕೀರ್ಣ MRI ಅಳತೆಗಳನ್ನು (WT, TC, ET) ಅರ್ಥಮಾಡಿಕೊಳ್ಳುವ ಕಷ್ಟ, "
            "ಇಂಟರಾಕ್ಟಿವ್ 3D ದೃಶ್ಯೀಕರಣದ ಕೊರತೆ ಮತ್ತು ತಾಂತ್ರಿಕ ವೈದ್ಯಕೀಯ ಮಾಹಿತಿಯನ್ನು ಸರಳವಾಗಿ ವಿವರಿಸುವ ಅಂತರವನ್ನು ಕಡಿಮೆ ಮಾಡುವ ಉದ್ದೇಶವನ್ನು ಹೊಂದಿದೆ."
        ),
        "ta": (
            "**Neuro Resonence AI (NRAI)** 3D MRI ஸ்கேன்களில் கட்டி பகுதிகளை கைமுறையாகக் கண்டறியும் நேர விரயம், சிக்கலான MRI அளவீடுகளைப் (WT, TC, ET) புரிந்துகொள்வதில் உள்ள சிரமம், "
            "3D காட்சிப்படுத்தல் அணுகல் குறைபாடு மற்றும் தொழில்நுட்ப மருத்துவத் தகவல்களை எளிமையாக விளக்கும் இடைவெளியை குறைப்பதை நோக்கமாகக் கொண்டுள்ளது."
        ),
        "te": (
            "**Neuro Resonence AI (NRAI)** 3D MRI స్కాన్‌లలో కణితి ప్రాంతాలను మాన్యువల్‌గా గుర్తించే సమయం, క్లిష్టమైన MRI కొలతలు (WT, TC, ET) అర్థం చేసుకోవడంలో కష్టం, "
            "ఇంటరాక్టివ్ 3D విజువలైజేషన్ కొరత మరియు సాంకేతిక వైద్య సమాచారాన్ని సులభంగా వివరించే అంతరాన్ని తగ్గించడాన్ని లక్ష్యంగా పెట్టుకుంది."
        ),
    },
}

LIMITED_NOTICE: Dict[str, str] = {
    "en": "I am currently operating in Limited Mode (local knowledge only) and cannot generate a complete answer for that specific phrasing. Please try asking about the brain, brain tumors, WT/TC/ET, MRI sequences, or Neuro Resonence AI.",
    "kn": "ಪ್ರಸ್ತುತ ಸೀಮಿತ ಸ್ಥಳೀಯ ಮೋಡ್ (Limited Mode) ನಲ್ಲಿ ಕಾರ್ಯನಿರ್ವಹಿಸುತ್ತಿದ್ದೇನೆ. ದಯವಿಟ್ಟು ಮೆದುಳು, ಮಿದುಳಿನ ಗಡ್ಡೆ, WT/TC/ET, MRI ಅಥವಾ Neuro Resonence AI ಬಗ್ಗೆ ಕೇಳಿ.",
    "ta": "தற்போது வரையறுக்கப்பட்ட உள்ளூர் பயன்முறையில் (Limited Mode) செயல்படுகிறேன். மூளை, மூளைக் கட்டி, WT/TC/ET, MRI அல்லது Neuro Resonence AI பற்றி கேளுங்கள்.",
    "te": "ప్రస్తుతం పరిమిత లోకల్ మోడ్ (Limited Mode) లో పనిచేస్తున్నాను. దయచేసి మెదడు, బ్రెయిన్ ట్యూమర్, WT/TC/ET, MRI లేదా Neuro Resonence AI గురించి అడగండి.",
}


def _has_kw(q: str, keywords: Tuple[str, ...]) -> bool:
    for k in keywords:
        if k.isascii():
            if re.search(rf"\b{re.escape(k)}\b", q):
                return True
        elif k in q:
            return True
    return False


def _match_curated_topic(query: str) -> Optional[str]:
    q = normalize_broken_text(query).lower()
    if _has_kw(q, ("developer", "rahul nag", "who developed", "who created", "who built", "yaru madidru", "உருவாக்கியவர்", "bangalore technological institute")):
        return "nrai_developer"
    if _has_kw(q, ("problem", "solve", "solving", "ಉದ್ದೇಶವೇನು", "ಸಮಸ್ಯೆ", "సమస్యను", "சிக்கல்")):
        return "nrai_problem"
    if _has_kw(q, ("nrai", "neuro resonence", "neuro resonance", "unetr", "efficientnet", "3d workspace", "model lab", "upload", "this app", "this application", "this platform", "this software")):
        return "nrai_app"
    if _has_kw(q, ("wt", "tc", "et", "whole tumor", "tumor core", "enhancing tumor")):
        return "wt_tc_et"
    if _has_kw(q, ("tumor", "tumour", "glioma", "meningioma", "lesion", "ಗಡ್ಡೆ", "ಗೆಡ್ಡೆ", "ट्यूमर", "கட்டி", "కణితి")):
        return "brain_tumor"
    if _has_kw(q, ("mri", "flair", "t1", "t2", "t1ce", "scan")):
        return "mri"
    if _has_kw(q, ("brain", "lobe", "cerebellum", "cortex", "ಮೆದುಳು", "ಮಿದುಳು", "मस्तिष्क", "दिमाग", "மூளை", "మెదడు")):
        return "brain"
    return None


def generate_local_fallback_response(
    question: str,
    report: Optional[PatientReport],
    rag_hits: List[Tuple[KnowledgeChunk, float]],
    reason: str = "Cloud AI providers are currently unavailable.",
    emotional_support: bool = False,
    language: str = "en",
    context_topic_hint: Optional[str] = None,
) -> str:
    """Provide complete, concise local-only answers in EN/KN/TA/TE without banners or truncation."""
    q = question.lower()
    lang_key = language if language in ("en", "kn", "ta", "te", "hi") else "en"
    sections: List[str] = []

    if emotional_support:
        sections.append(LOCAL_EMPATHY_OPENINGS.get(lang_key, LOCAL_EMPATHY_OPENINGS["en"]))

    if report is not None:
        if any(k in q for k in ("summary", "explain my mri", "explain the report", "explain this client report", "explain these results", "overview", "report", "result")):
            vol_val = f"{report.total_tumor_volume.value} {report.total_tumor_volume.unit}" if (report.total_tumor_volume and report.total_tumor_volume.value is not None) else "Unavailable"
            loc_str = (
                f"{report.anatomical_localization.primary_location} ({report.anatomical_localization.hemisphere or 'hemisphere unspecified'})"
                if (report.anatomical_localization and report.anatomical_localization.primary_location)
                else "Unavailable"
            )
            regs_str = ", ".join(report.anatomical_localization.affected_regions[:5]) if (report.anatomical_localization and report.anatomical_localization.affected_regions) else None
            if lang_key == "kn":
                lines = [
                    f"### MRI ವರದಿ ಸಾರಾಂಶ (`{report.report_id}`)",
                    f"- **ಒಟ್ಟು ಗಡ್ಡೆಯ ಗಾತ್ರ (WT):** {vol_val}",
                    f"- **ಪ್ರಮುಖ ಸ್ಥಾನ:** {loc_str}",
                ]
                if regs_str:
                    lines.append(f"- **ಪ್ರಭಾವಿತ ಮೆದುಳಿನ ಭಾಗಗಳು:** {regs_str}")
                lines.append("*(ಸೂಚನೆ: ಇದು AI ಆಧಾರಿತ ಸಂಶೋಧನಾ ವಿಶ್ಲೇಷಣೆಯಾಗಿದ್ದು, ವೈದ್ಯಕೀಯ ತಜ್ಞರ ಪರಿಶೀಲನೆ ಅಗತ್ಯ.)*")
                return "\n\n".join(sections + lines)
            if lang_key == "ta":
                lines = [
                    f"### MRI அறிக்கை சுருக்கம் (`{report.report_id}`)",
                    f"- **மொத்த கட்டி அளவு (WT):** {vol_val}",
                    f"- **முதன்மை இடம்:** {loc_str}",
                ]
                if regs_str:
                    lines.append(f"- **பாதிக்கப்பட்ட மூளைப் பகுதிகள்:** {regs_str}")
                return "\n\n".join(sections + lines)
            if lang_key == "te":
                lines = [
                    f"### MRI రిపోర్ట్ సారాంశం (`{report.report_id}`)",
                    f"- **మొత్తం కణితి పరిమాణం (WT):** {vol_val}",
                    f"- **ప్రధాన స్థానం:** {loc_str}",
                ]
                if regs_str:
                    lines.append(f"- **ప్రభావిత మెదడు ప్రాంతాలు:** {regs_str}")
                return "\n\n".join(sections + lines)

            sections.append(f"### Report Overview (`{report.report_id}` — `{report.provenance_label}`)")
            if report.existing_summary:
                sections.append(report.existing_summary)
            if report.total_tumor_volume and report.total_tumor_volume.value is not None:
                sections.append(
                    f"- **Total Tumor Volume:** {report.total_tumor_volume.value} {report.total_tumor_volume.unit}"
                )
            if report.anatomical_localization and report.anatomical_localization.primary_location:
                sections.append(
                    f"- **Primary Location:** {report.anatomical_localization.primary_location} ({report.anatomical_localization.hemisphere or 'hemisphere unspecified'})"
                )
            if regs_str:
                sections.append(f"- **Affected Brain Regions:** {regs_str}")
            if report.classification and report.classification.predicted_label:
                conf = (
                    f" ({round(report.classification.confidence_score * 100)}% model confidence)"
                    if report.classification.confidence_score is not None
                    else ""
                )
                sections.append(f"- **AI Classification:** {report.classification.predicted_label}{conf}")
                sections.append(f"  - *Limitation:* {report.classification.limitations}")
            if report.missing_fields:
                sections.append(f"- **Missing / Unavailable Fields:** {', '.join(report.missing_fields)}")
            return "\n\n".join(sections)

        if any(k in q for k in ("classification", "grade", "malignant", "diagnosis")):
            if report.classification and report.classification.predicted_label:
                conf = (
                    f"{round(report.classification.confidence_score * 100)}%"
                    if report.classification.confidence_score is not None
                    else "Not reported"
                )
                sections.append(
                    f"**Model Output:** {report.classification.predicted_label} ({conf} confidence). "
                    f"{report.classification.limitations}"
                )
            else:
                sections.append("No classification result is available in this report.")
            return "\n\n".join(sections)

        if any(k in q for k in ("doctor", "questions to ask", "physician", "consult")):
            sections.append(
                "**Suggested Questions for Your Doctor:**\n"
                "1. How do the radiologist's findings compare with the automated MRI measurements?\n"
                "2. What does the lesion's location mean for symptoms or neurological function?\n"
                "3. Are additional imaging sequences or specialist consultations recommended?"
            )
            return "\n\n".join(sections)

    # Curated multilingual lookup (supports EN, KN, TA, TE natively)
    topic_key = _match_curated_topic(question) or (
        _match_curated_topic(context_topic_hint) if context_topic_hint else None
    )
    if topic_key and topic_key in CURATED_TOPICS:
        curated_lang = lang_key if lang_key in CURATED_TOPICS[topic_key] else "en"
        sections.append(CURATED_TOPICS[topic_key][curated_lang])
        return "\n\n".join(sections)

    # For English queries with high-confidence RAG hits, return clean full sentences
    if lang_key == "en" and rag_hits:
        sections.append(rag_hits[0][0].text)
        return "\n\n".join(sections)

    if not sections:
        sections.append(LIMITED_NOTICE.get(lang_key, LIMITED_NOTICE["en"]))

    return "\n\n".join(sections)
