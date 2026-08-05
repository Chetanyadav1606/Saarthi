"""
Supervisor / Router Agent — the entry node of the LangGraph.

Analyzes the student's message and classifies it into an intent using
keyword matching with weighted sub-category scoring (no Ollama dependency).

Returns:
  - intent: one of greeting, task, admission, document, escalation, faq
  - query_category: admission sub-category (cet, jee, cap, eligibility, fee,
    scholarship, hostel, placement, exam, academic, documents, branch, general)
    or None for non-admission intents
"""

import re
from app.agents.state import AgentState
from app.services.conversation.input_sanitizer import sanitize_message

# Weighted keyword→intent mapping
# Higher weight = stronger signal for that intent
INTENT_KEYWORDS = {
    "greeting": {
        "patterns": [
            (r"\bhello\b", 1), (r"\bhi\b", 1), (r"\bhey\b", 1), (r"\bgreetings\b", 2),
            (r"\bhowdy\b", 1), (r"\bgood morning\b", 2), (r"\bgood evening\b", 2),
            (r"\bthanks\b", 1), (r"\bthank you\b", 2), (r"\bbye\b", 1), (r"\bgoodbye\b", 2),
            (r"\bhow are you\b", 1), (r"\bwhat'?s up\b", 1),
        ],
        "exclude": ["admission", "fee", "document", "task"],
    },
    "task": {
        "patterns": [
            (r"\btask\w*\b", 2), (r"\bonboarding\b", 3), (r"\bpending\b", 1),
            (r"\bchecklist\b", 3), (r"\bwhat.*(?:next|left|remain|due)\b", 2),
            (r"\bprogress\b", 1), (r"\bstatus\b", 1), (r"\bdeadline\b", 2),
            (r"\bto-do\b", 2), (r"\btodo\b", 2), (r"\bmy task\b", 3),
            (r"\bupload.*document\b", 2), (r"\bdocument.*upload\b", 2),
            (r"\bcompleted\b", 1), (r"\boverdue\b", 3),
            (r"\bacademic.year\b", 1), (r"\bfill.*form\b", 2),
            (r"\bwhat should I do\b", 3), (r"\bnext step\b", 3),
            (r"\bhow am i doing\b", 3),
        ],
        "exclude": [],
    },
    "admission": {
        "patterns": [
            (r"\badmission\b", 2), (r"\bapplication\b", 2), (r"\bapply\b", 1),
            (r"\benrollment\b", 2), (r"\bform\b", 1), (r"\bmy name is\b", 2),
            (r"\bi want to (?:study|take|join)\b", 3), (r"\bprogram\b", 1),
            (r"\bcourse.*(?:select|choose|prefer)\b", 2),
            (r"\bstream\b", 1), (r"\bbranch\b", 1),
            (r"\bcap\b", 3), (r"\bcet\b", 3), (r"\bjee\b", 3), (r"\bmerit\b", 2),
            (r"\bcounseling\b", 2), (r"\bseat\b", 1),
            (r"\belligibility\b", 3), (r"\bqualify\b", 2),
            (r"\bmanagement quota\b", 2), (r"\bnri quota\b", 2),
            (r"\bspot round\b", 3), (r"\bfreeze\b", 2), (r"\bfloat\b", 2), (r"\bslide\b", 2),
        ],
        "exclude": [],
    },
    "document": {
        "patterns": [
            (r"\bdocument\b", 3), (r"\bupload\b", 2), (r"\bsubmit\b", 1),
            (r"\battach\b", 1), (r"\bmarksheet\b", 4), (r"\bmark sheet\b", 4),
            (r"\bcertificate\b", 3), (r"\bdomicile\b", 4),
            (r"\bcaste certificate\b", 4), (r"\bnon.?creamy layer\b", 4),
            (r"\bincome certificate\b", 4), (r"\btransfer certificate\b", 4),
            (r"\bmigration certificate\b", 4), (r"\bproof\b", 1),
            (r"\bverif(y|ication)\b", 3), (r"\bscanned\b", 1),
            (r"\bphotocop\w+\b", 1), (r"\boriginal\b", 1),
            (r"\baadha?ar\b", 3), (r"\bpan card\b", 3),
            (r"\bpassport\b", 1), (r"\bphoto\b", 1),
            (r"\bwhat documents\b", 5), (r"\bdocuments needed\b", 5),
            (r"\bdocuments required\b", 5),
            (r"\bssc\b", 3), (r"\bhsc\b", 3),
            (r"\b10th marksheet\b", 4), (r"\b12th marksheet\b", 4),
            (r"\bgap certificate\b", 4), (r"\bgap affidavit\b", 4),
            (r"\bleaving certificate\b", 3), (r"\bconduct certificate\b", 3),
            (r"\bphysical fitness\b", 3), (r"\bmedical certificate\b", 3),
            (r"\belection card\b", 2), (r"\bvoter id\b", 2),
            (r"\bmissing\b", 2), (r"\bwhat.*upload\b", 3),
            (r"\bchecklist\b", 3), (r"\bmy documents\b", 4),
            (r"\bdocument status\b", 4), (r"\bverify.*document\b", 4),
            (r"\baadhaar card\b", 4), (r"\bcaste cert\b", 4),
            (r"\bincome cert\b", 4), (r"\bdomicile cert\b", 4),
            (r"\bneed to upload\b", 4), (r"\breupload\b", 4),
            (r"\breject\b", 3), (r"\bapproved.*document\b", 3),
            (r"\bhow.*upload\b", 3), (r"\bwhere.*upload\b", 3),
        ],
        "exclude": [],
    },
    "escalation": {
        "patterns": [
            (r"\b(?:not|can'?t|won'?t)\s*(?:working|able|letting)\b", 2),
            (r"\bfrustrated\b", 3), (r"\bannoyed\b", 3), (r"\bangry\b", 3),
            (r"\btalk to (?:human|person|agent|real)\b", 3),
            (r"\bspeak to\b", 3), (r"\bescalate\b", 3),
            (r"\bcomplaint\b", 3), (r"\bgrievance\b", 3),
            (r"\bunresolved\b", 2), (r"\brepeated\b", 1),
            (r"\breal person\b", 3), (r"\bhuman\b", 1),
        ],
        "exclude": [],
    },
    "faq": {
        "patterns": [
            (r"\bfee\b", 1), (r"\bfees\b", 1), (r"\bscholarship\b", 2),
            (r"\bhostel\b", 2), (r"\bacademic\b", 1), (r"\blms\b", 3),
            (r"\bexam\b", 1), (r"\bplacement\b", 2), (r"\battendance\b", 2),
            (r"\bhelp\b", 1), (r"\bhow to\b", 1), (r"\bwhat is\b", 1),
            (r"\bwhen\b", 1), (r"\bwhere\b", 1), (r"\bwho\b", 1),
            (r"\bwhy\b", 1), (r"\bcan i\b", 1), (r"\bhow do\b", 1),
            (r"\bcontact\b", 1), (r"\baddress\b", 1), (r"\btiming\b", 1),
            (r"\binfo\b", 1), (r"\binformation\b", 1), (r"\bguide\b", 1),
            (r"\bdress code\b", 2), (r"\brules\b", 1), (r"\bpolic\w+\b", 1),
            (r"\btransport\b", 2), (r"\blibrary\b", 2), (r"\bsports\b", 2),
            (r"\bcultural\b", 1), (r"\bextracurricular\b", 1),
            (r"\bcutoff\b", 2), (r"\brank\b", 1), (r"\bpercentile\b", 2),
        ],
        "exclude": ["admission", "document", "upload", "marksheet"],
    },
}

# Admission sub-category detection for better RAG targeting
ADMISSION_INTERVIEW_KEYWORDS = {
    "interview": [
        r"\binterview\b", r"\bform filling\b", r"\bfill.*form\b",
        r"\bguided?\s*(?:admission|form|application)\b",
        r"\bstep.*(?:by.*step|wise)\b", r"\bquestion\b",
        r"\bask me\b", r"\bstart.*(?:admission|form|application)\b",
        r"\bbegin.*(?:admission|form)\b", r"\bhelp.*fill\b",
        r"\bshow me the questions\b",
    ],
}
ADMISSION_SUB_CATEGORIES = {
    "cet": [
        r"\bcet\b", r"\bmht.?cet\b", r"\bcommon entrance\b",
        r"\bentrance exam\b", r"\bexam pattern\b", r"\bmerit list\b",
        r"\bcomposite score\b", r"\b50.*50\b",
    ],
    "jee": [
        r"\bjee\b", r"\bjee main\b", r"\bjee advanced\b",
        r"\bnit\b", r"\biiit\b", r"\bgfti\b",
        r"\badvanced\b", r"\bnegative marking\b",
    ],
    "cap": [
        r"\bcap\b", r"\bcounseling\b", r"\bseat allotment\b",
        r"\bchoice fill\b", r"\bpreference\b",
        r"\bfreeze\b", r"\bfloat\b", r"\bslide\b",
        r"\bspot round\b", r"\bround\b",
    ],
    "eligibility": [
        r"\belligib\w+\b", r"\bminimum.*(?:percentage|marks)\b",
        r"\bqualify\b", r"\brequired\b", r"\bprerequisite\b",
        r"\b10th\b", r"\b12th\b", r"\bdiploma\b",
        r"\blateral entry\b", r"\bcategory\b", r"\breserv\w+\b",
        r"\bews\b", r"\bobc\b", r"\bsc\b", r"\bst\b",
        r"\bgeneral\b", r"\bdomicile\b",
    ],
    "fee": [
        r"\bfee\b", r"\bfees\b", r"\bpayment\b", r"\binstallment\b",
        r"\bpay\b", r"\btuition\b", r"\bcaution deposit\b",
        r"\bdevelopment fee\b", r"\badmission fee\b",
        r"\brefund\b", r"\breceipt\b",
    ],
    "scholarship": [
        r"\bscholarship\b", r"\bfinancial aid\b", r"\bstipend\b",
        r"\bconcession\b", r"\bfee waiver\b", r"\bpost.?matric\b",
        r"\bnsp\b", r"\bpragati\b",
    ],
    "hostel": [
        r"\bhostel\b", r"\broom\b", r"\bmess\b", r"\bdorm\b",
        r"\baccommodation\b", r"\bwarden\b", r"\bday scholar\b",
    ],
    "placement": [
        r"\bplacement\b", r"\bjob\b", r"\bcompany\b", r"\binterview\b",
        r"\bpackage\b", r"\bctc\b", r"\blpa\b", r"\brecruit\w*\b",
        r"\bcampus\b",
    ],
    "exam": [
        r"\bexam\b", r"\bsemester\b", r"\btest\b", r"\bfail\b",
        r"\bbacklog\b", r"\batkt\b", r"\bsupplementary\b",
        r"\bgrade\b", r"\bcgpa\b", r"\bsgpa\b", r"\bresult\b",
        r"\brevaluation\b", r"\bgrace marks\b",
    ],
    "academic": [
        r"\bacademic\b", r"\bsyllabus\b", r"\battendance\b",
        r"\btimetable\b", r"\btime.?table\b", r"\bsubject\b",
        r"\belective\b", r"\blms\b", r"\bcourse material\b",
        r"\bassignment\b", r"\bpractical\b", r"\blab\b",
    ],
    "documents": [
        r"\bdocument\b", r"\bmarksheet\b", r"\bcertificate\b",
        r"\bupload\b", r"\bscanned\b", r"\baadha?ar\b",
        r"\bpan card\b", r"\bpassport\b", r"\bphotocop\w+\b",
        r"\boriginal\b", r"\bproof\b",
    ],
    "branch": [
        r"\bbranch\b", r"\bcourse\b", r"\bstream\b", r"\bspecializ\w+\b",
        r"\bcse\b", r"\bit\b", r"\bmechanical\b", r"\bcivil\b",
        r"\belectrical\b", r"\belectronics\b", r"\bai\b", r"\bml\b",
        r"\bdata science\b", r"\brobotics\b", r"\bchemical\b",
        r"\bwhich.*branch\b", r"\bchoose\b",
    ],
}

# FAQ fallback to general if no specific sub-category matches
FAQ_CATEGORY_FALLBACK = "general"


def _detect_admission_category(message: str) -> str | None:
    """Detect admission sub-category from message."""
    msg_lower = message.lower()
    scores = {}
    for category, patterns in ADMISSION_SUB_CATEGORIES.items():
        score = sum(2 if re.search(p, msg_lower) else 0 for p in patterns)
        if score > 0:
            scores[category] = score

    if not scores:
        return None
    return max(scores, key=scores.get)


def _classify_intent(message: str) -> tuple:
    """Classify intent using weighted keyword matching."""
    msg_lower = message.lower().strip()

    if len(msg_lower) < 3:
        return "greeting", 0.99, None

    # Score each intent category with weighted patterns
    raw_scores = {}
    for intent, config in INTENT_KEYWORDS.items():
        score = 0
        for pattern, weight in config["patterns"]:
            if re.search(pattern, msg_lower):
                score += weight
        if score > 0:
            raw_scores[intent] = score

    if not raw_scores:
        return "faq", 0.5, _detect_admission_category(message)

    # Apply exclusion: if a lower-scored intent's keywords appear,
    # check if the top intent's exclude list blocks it
    best_intent = max(raw_scores, key=raw_scores.get)
    best_score = raw_scores[best_intent]

    # Check if second-best exists and should override due to exclusion
    sorted_intents = sorted(raw_scores.items(), key=lambda x: -x[1])
    if len(sorted_intents) > 1:
        second_intent, second_score = sorted_intents[1]
        # If best intent has exclude patterns that match, downgrade
        exclude_list = INTENT_KEYWORDS.get(best_intent, {}).get("exclude", [])
        if exclude_list:
            for excl_pattern in exclude_list:
                if re.search(r"\b" + excl_pattern + r"\b", msg_lower):
                    # Check if the second-best is a close contender
                    if second_score >= best_score * 0.7:
                        best_intent = second_intent
                        best_score = second_score
                        break

    confidence = min(0.5 + (best_score * 0.08), 0.98)

    # Detect admission sub-category if intent is admission or faq
    query_category = None
    if best_intent in ("admission", "faq"):
        query_category = _detect_admission_category(message)

    # If admission intent and interview keywords match, route to interview mode
    if best_intent in ("admission", "faq"):
        interview_score = sum(
            2 if re.search(p, msg_lower) else 0
            for p in ADMISSION_INTERVIEW_KEYWORDS["interview"]
        )
        if interview_score >= 2:
            return "admission_verification", 0.85, "interview"

    return best_intent, confidence, query_category


async def supervisor_node(state: AgentState) -> dict:
    """
    Classify the student's intent using weighted keyword matching.
    Checks for interview/guided-form-filling keywords to route to admission_verification.
    No Ollama dependency required.
    """
    user_message = sanitize_message(state.get("user_message", ""))
    intent, confidence, query_category = _classify_intent(user_message)

    # If interview already active in state, keep routing to admission_verification
    if state.get("interview_active") and intent not in ("escalation", "greeting"):
        intent = "admission_verification"
        confidence = 0.95
        query_category = "interview"

    return {
        "intent": intent,
        "confidence": confidence,
        "query_category": query_category,
        "messages": [{
            "role": "system",
            "content": (
                f"Supervisor classified intent as '{intent}' "
                f"({confidence:.0%} confidence)"
                + (f", category: {query_category}" if query_category else "")
            ),
            "agent": "supervisor",
        }],
    }
