import re

file_path = r"c:\Users\Shubham Renuke\OneDrive\Desktop\Saarthi 2.0\Saarthi\backend\app\services\document_extractor.py"

with open(file_path, "r", encoding="utf-8") as f:
    content = f.read()

# Precompile a few major regexes at module level
precompile_header = """
import re
import logging
from typing import Any, Dict, List, Optional
from datetime import datetime

logger = logging.getLogger(__name__)

# --- PRECOMPILED REGEX PATTERNS ---
PAT_NAME_LABELED = [
    re.compile(r"\\b(?:name of the pupil|name of pupil|name of the student|student'?s?\\s*name|pupil'?s?\\s*name|candidate'?s?\\s*name|name of the candidate)\\b\\s*(?:in\\s*full\\s*)?[':.\\s-]*([A-Za-z][A-Za-z\\s'.]{2,50})", re.I),
    re.compile(r"\\b(?:full name|name)\\b\\s*[':.\\s-]*([A-Za-z][A-Za-z\\s'.]{3,50})", re.I),
    re.compile(r"\\b(?:shri|smt|mr|mrs|ms|kumari|kumar)\\b\\s*\\.?\\s*([A-Za-z][A-Za-z\\s'.]{3,50})", re.I),
]
PAT_TITLE_CASE = re.compile(r"\\b([A-Z][a-z]+(?:\\s[A-Z][a-z]+){1,4})\\b")

PAT_PERCENTAGE = [
    re.compile(r"(?:percentage|percent|टक्केवारी)\\s*[':.\\s-]*(\\d{1,3}(?:\\.\\d{1,2})?)(?:\\s*%|)", re.I),
    re.compile(r"(\\d{1,3}(?:\\.\\d{1,2})?)\\s*%\\s*(?:marks|percentage)", re.I),
    re.compile(r"(?:secured)\\s*[':.\\s-]*(\\d{1,3}(?:\\.\\d{1,2})?)(?:\\s*%|)", re.I),
]

PAT_YEAR = [
    re.compile(r"(?:year|exam\\s*year|passing\\s*year|academic\\s*year|session)\\s*[':.\\s-]*(\\d{4})", re.I),
    re.compile(r"\\b(?:JANUARY|FEBRUARY|MARCH|APRIL|MAY|JUNE|JULY|AUGUST|SEPTEMBER|OCTOBER|NOVEMBER|DECEMBER)\\s*-\\s*(\\d{2})\\b", re.I),
    re.compile(r"\\b(?:JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)\\s*-\\s*(\\d{2})\\b", re.I),
    re.compile(r"\\b(20\\d{2})\\b", re.I),
]

PAT_SEAT_NO = [
    re.compile(r"\\b([A-Z]\\d{6})\\b"),
    re.compile(r"(?:seat|roll|enrollment)\\s*(?:no|number)?\\s*[':.\\s-]*([A-Z0-9]{4,15})", re.I),
    re.compile(r"(?:prn|registration\\s*no|reg\\s*no)\\s*[':.\\s-]*([A-Z0-9]{4,20})", re.I),
]

"""

# Replace imports
content = re.sub(
    r"import re\nimport logging\nfrom typing import Any, Dict, List, Optional\nfrom datetime import datetime\n\nlogger = logging.getLogger\(__name__\)",
    precompile_header.strip(),
    content
)

# Refactor _extract_name
new_extract_name = """    def _extract_name(self, text: str, doc_type: Optional[str] = None) -> Optional[str]:
        \"\"\"Extract student name using patterns. Avoids full-text scan.\"\"\"
        # Focus on first 1500 chars to avoid repeated full text scanning
        search_text = text[:1500]
        
        for pat in PAT_NAME_LABELED:
            matches = pat.finditer(search_text)
            for m in matches:
                val = m.group(1).strip().rstrip('.')
                val = re.sub(r'\\s+[A-Z]{1,2}$', '', val)
                skip = ["government", "india", "board", "school", "college", "university",
                        "certificate", "leaving", "examination", "secondary", "state",
                        "maharashtra", "born", "birth", "date", "full", "mother", "father",
                        "parent", "guardian", "principal", "headmaster", "headmistress", "head"]
                val_lower = val.lower()
                if len(val) > 4 and not any(w in val_lower for w in skip):
                    return val.title()

        if doc_type == "aadhaar":
            return None

        matches = PAT_TITLE_CASE.findall(search_text)
        for val in matches:
            val = val.strip()
            val_lower = val.lower()
            skip_title = ["school", "college", "board", "university", "institute", "leaving", 
                          "certificate", "government", "india", "state", "passed", "secondary", 
                          "examination", "march", "mother", "father", "guardian", "parent", 
                          "principal", "headmaster", "headmistress", "head"]
            if any(w in val_lower for w in skip_title):
                continue
            if len(val) > 4:
                return val
        return None"""

content = re.sub(r"    def _extract_name\(self, text: str, doc_type: Optional\[str\] = None\) -> Optional\[str\]:.*?(?=    def _extract_seat_no)", new_extract_name + "\n\n", content, flags=re.DOTALL)

# Refactor _extract_seat_no
new_extract_seat_no = """    def _extract_seat_no(self, text: str) -> Optional[str]:
        search_text = text[:1500]
        for idx, pat in enumerate(PAT_SEAT_NO):
            m = pat.search(search_text)
            if m:
                val = m.group(1).upper()
                if "CENTRE" not in val and "CENTER" not in val:
                    return val
        return None"""

content = re.sub(r"    def _extract_seat_no\(self, text: str\) -> Optional\[str\]:.*?(?=    def _extract_percentage)", new_extract_seat_no + "\n\n", content, flags=re.DOTALL)

# Refactor _extract_percentage
new_extract_percentage = """    def _extract_percentage(self, text: str) -> Optional[str]:
        for pat in PAT_PERCENTAGE:
            m = pat.search(text)
            if m:
                val = m.group(1)
                try:
                    pct = float(val)
                    if 0 <= pct <= 100:
                        return val
                except ValueError:
                    pass
        return None"""

content = re.sub(r"    def _extract_percentage\(self, text: str\) -> Optional\[str\]:.*?(?=    def _extract_year)", new_extract_percentage + "\n\n", content, flags=re.DOTALL)

# Refactor _extract_year
new_extract_year = """    def _extract_year(self, text: str) -> Optional[str]:
        for pat in PAT_YEAR:
            m = pat.search(text)
            if m:
                val = m.group(1)
                if len(val) == 2:
                    val = "20" + val
                if 2000 <= int(val) <= 2030:
                    return val
        return None"""

content = re.sub(r"    def _extract_year\(self, text: str\) -> Optional\[str\]:.*?(?=    def _extract_board)", new_extract_year + "\n\n", content, flags=re.DOTALL)

with open(file_path, "w", encoding="utf-8") as f:
    f.write(content)
print("Refactored document_extractor.py successfully.")
