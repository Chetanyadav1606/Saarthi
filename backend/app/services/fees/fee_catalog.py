"""
Fee catalog — maps fee types to labels, semester behavior, and per-student amounts.

Amounts are flat constants adjusted by the student's fee profile:
- admission: quota (merit | management)
- hostel: room type (single | double | triple)
- mess: flat per semester
Defaults when a field is unset: merit quota, double room.
"""

from typing import Optional

# Amounts in rupees (canonical units per Rule A-20, D-F33)
_ADMISSION_MERIT = 121_000
_ADMISSION_MANAGEMENT = 150_000

_HOSTEL_SINGLE = 37_500
_HOSTEL_DOUBLE = 27_500
_HOSTEL_TRIPLE = 20_000

_MESS = 15_000


def get_fee_amount(fee_type: str, fee_quota: Optional[str] = None, hostel_room_type: Optional[str] = None) -> int:
    """Resolve the amount (rupees) for a fee type given the student's fee profile."""
    quota = (fee_quota or "merit").strip().lower()
    room = (hostel_room_type or "double").strip().lower()

    if fee_type == "admission":
        return _ADMISSION_MANAGEMENT if quota == "management" else _ADMISSION_MERIT
    if fee_type == "hostel":
        if room == "single":
            return _HOSTEL_SINGLE
        if room == "triple":
            return _HOSTEL_TRIPLE
        return _HOSTEL_DOUBLE
    if fee_type == "mess":
        return _MESS
    raise ValueError(f"Unknown fee_type: {fee_type}")


def get_fee_label(fee_type: str) -> str:
    labels = {
        "admission": "Admission Fee",
        "admission_full": "Admission Fee (Full Payment)",
        "admission_installment_1": "Admission Fee (Installment 1)",
        "admission_installment_2": "Admission Fee (Installment 2)",
        "hostel": "Hostel Accommodation Fee",
        "hostel_fee": "Hostel Accommodation Fee",
        "mess": "Mess & Dining Fee",
        "mess_fee": "Mess & Dining Fee",
        "exam_fee": "Examination Fee",
    }
    return labels.get(fee_type, fee_type.replace("_", " ").title())


def is_semester_based(fee_type: str) -> bool:
    return fee_type in ("hostel", "mess")


def is_valid_fee_type(fee_type: str) -> bool:
    return fee_type in ("admission", "hostel", "mess")


def all_fee_types() -> list[str]:
    return ["admission", "hostel", "mess"]
