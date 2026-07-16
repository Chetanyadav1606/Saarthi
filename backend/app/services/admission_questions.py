"""
33 predefined admission interview questions across 6 categories.
Based on TCET Admission Form fields — used by the structured interview agent.

No LLM/Ollama dependency. Categories mirror the admission form sections.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class InterviewQuestion:
    id: str
    category: str
    category_label: str
    question: str
    field_key: str
    field_type: str
    options: Optional[List[str]] = None
    validation_hint: Optional[str] = None
    required: bool = True


# Branch list for TCET Direct Second Year
BRANCHES = [
    "B.E. Computer Engineering",
    "B.E. Information Technology",
    "B.Tech Artificial Intelligence and Data Science",
    "B.E. Electronics & Telecommunication Engineering",
    "B.E. Electronics & Computer Science",
    "B.E. Computer Science Engineering (Cyber Security)",
    "B.Tech Artificial Intelligence and Machine Learning",
    "B.E. Mechanical Engineering",
    "B.E. Civil Engineering",
    "B.E. Mechanical & Mechatronics Engineering (Additive Manufacturing)",
    "B.Tech Internet of Things",
]

CATEGORIES = [
    "Open", "SC", "ST", "DT", "NT", "NT1", "NT2", "NT3",
    "OBC", "SBC", "SEBC",
]

QUESTIONS: List[InterviewQuestion] = [
    # =========================================================================
    # Category 1: Personal Details
    # =========================================================================
    InterviewQuestion(
        id="personal_01",
        category="personal",
        category_label="Personal Details",
        question="What is your surname (last name)?",
        field_key="surname",
        field_type="text",
        validation_hint="Enter your surname as per official documents",
    ),
    InterviewQuestion(
        id="personal_02",
        category="personal",
        category_label="Personal Details",
        question="What is your first name?",
        field_key="first_name",
        field_type="text",
        validation_hint="Enter your first name as per official documents",
    ),
    InterviewQuestion(
        id="personal_03",
        category="personal",
        category_label="Personal Details",
        question="What is your father's name?",
        field_key="father_name",
        field_type="text",
    ),
    InterviewQuestion(
        id="personal_04",
        category="personal",
        category_label="Personal Details",
        question="What is your mother's name?",
        field_key="mother_name",
        field_type="text",
    ),
    InterviewQuestion(
        id="personal_05",
        category="personal",
        category_label="Personal Details",
        question="What is your date of birth? (DD/MM/YYYY)",
        field_key="dob",
        field_type="date",
        validation_hint="Use DD/MM/YYYY format, e.g. 15/08/2005",
    ),
    InterviewQuestion(
        id="personal_06",
        category="personal",
        category_label="Personal Details",
        question="What is your gender?",
        field_key="gender",
        field_type="choice",
        options=["Male", "Female", "Transgender"],
    ),
    InterviewQuestion(
        id="personal_07",
        category="personal",
        category_label="Personal Details",
        question="What is your Aadhaar card number?",
        field_key="aadhaar",
        field_type="text",
        validation_hint="12-digit Aadhaar number (optional, you can share later)",
        required=False,
    ),
    InterviewQuestion(
        id="personal_08",
        category="personal",
        category_label="Personal Details",
        question="What is your nationality?",
        field_key="nationality",
        field_type="text",
    ),
    InterviewQuestion(
        id="personal_09",
        category="personal",
        category_label="Personal Details",
        question="What is your religion?",
        field_key="religion",
        field_type="text",
        required=False,
    ),
    InterviewQuestion(
        id="personal_10",
        category="personal",
        category_label="Personal Details",
        question="What is your caste?",
        field_key="caste",
        field_type="text",
        required=False,
    ),
    # =========================================================================
    # Category 2: Contact & Residence
    # =========================================================================
    InterviewQuestion(
        id="contact_01",
        category="contact",
        category_label="Contact & Residence",
        question="What is your residential address?",
        field_key="residential_address",
        field_type="text",
        validation_hint="Full address with house number, street, locality",
    ),
    InterviewQuestion(
        id="contact_02",
        category="contact",
        category_label="Contact & Residence",
        question="What is the PIN code of your residential address?",
        field_key="residential_pincode",
        field_type="text",
        validation_hint="6-digit PIN code",
    ),
    InterviewQuestion(
        id="contact_03",
        category="contact",
        category_label="Contact & Residence",
        question="What is your student email address?",
        field_key="email",
        field_type="email",
        validation_hint="Valid email address, e.g. name@example.com",
    ),
    InterviewQuestion(
        id="contact_04",
        category="contact",
        category_label="Contact & Residence",
        question="What is your mobile number?",
        field_key="mobile",
        field_type="phone",
        validation_hint="10-digit Indian mobile number",
    ),
    InterviewQuestion(
        id="contact_05",
        category="contact",
        category_label="Contact & Residence",
        question="What is your permanent address (native place)?",
        field_key="permanent_address",
        field_type="text",
        required=False,
    ),
    InterviewQuestion(
        id="contact_06",
        category="contact",
        category_label="Contact & Residence",
        question="Which state is your domicile?",
        field_key="domicile_state",
        field_type="text",
    ),
    # =========================================================================
    # Category 3: Category & Residence Preference
    # =========================================================================
    InterviewQuestion(
        id="category_01",
        category="category",
        category_label="Category & Preferences",
        question="Which category do you belong to?",
        field_key="category",
        field_type="choice",
        options=CATEGORIES,
    ),
    InterviewQuestion(
        id="category_02",
        category="category",
        category_label="Category & Preferences",
        question="Do you plan to reside in a hostel?",
        field_key="hosteller",
        field_type="choice",
        options=["Yes", "No"],
    ),
    InterviewQuestion(
        id="category_03",
        category="category",
        category_label="Category & Preferences",
        question="Which branch do you prefer for admission?",
        field_key="branch_preference",
        field_type="choice",
        options=BRANCHES,
    ),
    # =========================================================================
    # Category 4: Academic Background
    # =========================================================================
    InterviewQuestion(
        id="academic_01",
        category="academic",
        category_label="Academic Background",
        question="Name of the college or institution you last attended?",
        field_key="last_college",
        field_type="text",
    ),
    InterviewQuestion(
        id="academic_02",
        category="academic",
        category_label="Academic Background",
        question="Do you have a Diploma in Engineering/Technology or a B.Sc degree?",
        field_key="has_diploma",
        field_type="choice",
        options=["Yes", "No"],
    ),
    InterviewQuestion(
        id="academic_03",
        category="academic",
        category_label="Academic Background",
        question="What was your diploma or B.Sc branch?",
        field_key="diploma_branch",
        field_type="text",
        required=False,
    ),
    InterviewQuestion(
        id="academic_04",
        category="academic",
        category_label="Academic Background",
        question="What was the month and year of passing your qualifying examination?",
        field_key="passing_year",
        field_type="text",
        validation_hint="e.g. May 2024 or June 2024",
    ),
    InterviewQuestion(
        id="academic_05",
        category="academic",
        category_label="Academic Background",
        question="What is the name of the board or university you passed from?",
        field_key="board",
        field_type="text",
    ),
    InterviewQuestion(
        id="academic_06",
        category="academic",
        category_label="Academic Background",
        question="What is your aggregate marks obtained?",
        field_key="aggregate_marks",
        field_type="text",
        validation_hint="e.g. 1200 out of 1500",
    ),
    InterviewQuestion(
        id="academic_07",
        category="academic",
        category_label="Academic Background",
        question="What is your overall percentage?",
        field_key="percentage",
        field_type="text",
        validation_hint="e.g. 82.5%",
    ),
    # =========================================================================
    # Category 5: Semester Records & Breaks
    # =========================================================================
    InterviewQuestion(
        id="semester_01",
        category="semester",
        category_label="Semester Records",
        question="What is your seat number for FE Semester I?",
        field_key="seat_no_fe1",
        field_type="text",
        validation_hint="Seat number as on your marksheet",
    ),
    InterviewQuestion(
        id="semester_02",
        category="semester",
        category_label="Semester Records",
        question="Did you pass all semesters on the first attempt?",
        field_key="all_passed_first_attempt",
        field_type="choice",
        options=["Yes", "No"],
    ),
    InterviewQuestion(
        id="semester_03",
        category="semester",
        category_label="Semester Records",
        question="If you failed any semester, which semesters and how many subjects?",
        field_key="failed_details",
        field_type="text",
        required=False,
    ),
    InterviewQuestion(
        id="semester_04",
        category="semester",
        category_label="Semester Records",
        question="Is there any break in your studies? If yes, please provide details.",
        field_key="study_break_details",
        field_type="text",
        required=False,
    ),
    # =========================================================================
    # Category 6: Achievements & Additional Info
    # =========================================================================
    InterviewQuestion(
        id="achievement_01",
        category="achievement",
        category_label="Achievements & Additional Info",
        question="Have you received any scholarship during the last two years? If yes, provide details.",
        field_key="scholarship_details",
        field_type="text",
        required=False,
    ),
    InterviewQuestion(
        id="achievement_02",
        category="achievement",
        category_label="Achievements & Additional Info",
        question="Do you have any prizes or medals in academics or co-curricular activities?",
        field_key="prizes_details",
        field_type="text",
        required=False,
    ),
    InterviewQuestion(
        id="achievement_03",
        category="achievement",
        category_label="Achievements & Additional Info",
        question="Do you have any special achievements in art, music, or sports?",
        field_key="special_achievements",
        field_type="text",
        required=False,
    ),
    InterviewQuestion(
        id="achievement_04",
        category="achievement",
        category_label="Achievements & Additional Info",
        question="Any other information you would like to share about yourself?",
        field_key="other_information",
        field_type="text",
        required=False,
    ),
    # =========================================================================
    # Guardian Details (asked after student's own info)
    # =========================================================================
    InterviewQuestion(
        id="guardian_01",
        category="guardian",
        category_label="Parent / Guardian Details",
        question="What is your parent or guardian's first name?",
        field_key="guardian_first_name",
        field_type="text",
    ),
    InterviewQuestion(
        id="guardian_02",
        category="guardian",
        category_label="Parent / Guardian Details",
        question="What is your parent or guardian's surname?",
        field_key="guardian_surname",
        field_type="text",
    ),
    InterviewQuestion(
        id="guardian_03",
        category="guardian",
        category_label="Parent / Guardian Details",
        question="What is the relationship of the guardian to you?",
        field_key="guardian_relationship",
        field_type="choice",
        options=["Father", "Mother", "Brother", "Sister", "Other"],
    ),
    InterviewQuestion(
        id="guardian_04",
        category="guardian",
        category_label="Parent / Guardian Details",
        question="What is your parent or guardian's occupation?",
        field_key="guardian_occupation",
        field_type="text",
    ),
    InterviewQuestion(
        id="guardian_05",
        category="guardian",
        category_label="Parent / Guardian Details",
        question="What is the annual income of your family?",
        field_key="guardian_annual_income",
        field_type="text",
        validation_hint="e.g. 500000 for ₹5,00,000",
    ),
]


def get_questions_by_category() -> dict:
    """Return questions grouped by category."""
    grouped: dict = {}
    for q in QUESTIONS:
        grouped.setdefault(q.category, []).append(q)
    return grouped


def get_category_labels() -> dict:
    """Return category_id → display label mapping."""
    labels = {}
    for q in QUESTIONS:
        labels[q.category] = q.category_label
    return labels


def get_question_by_id(qid: str) -> InterviewQuestion | None:
    """Look up a question by its ID."""
    for q in QUESTIONS:
        if q.id == qid:
            return q
    return None


def get_question_by_field_key(key: str) -> InterviewQuestion | None:
    """Look up a question by its field_key."""
    for q in QUESTIONS:
        if q.field_key == key:
            return q
    return None


def get_total_questions() -> int:
    return len(QUESTIONS)


CATEGORY_ORDER = [
    "personal",
    "contact",
    "category",
    "academic",
    "semester",
    "achievement",
    "guardian",
]
