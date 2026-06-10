import re

text = """1. Name of the pupil in full: RENUKE SHUBHAM NITIN
(Surname) (First Name) (Father Name)
Mother's Name: PRANITA 3. Mother Tongue : MARATHI"""

labeled_patterns = [
    r"(?:student|name|candidate|applicant|pupil)\s*[':]\s*([A-Za-z][A-Za-z\s'.]{2,50})",
    r"(?:name of the|full name|i am|my name is|this is)\s*(?:student|candidate|pupil)?\s*[':]\s*([A-Za-z][A-Za-z\s'.]{2,50})",
]

for i, pat in enumerate(labeled_patterns):
    print(f"Pattern {i}: {pat}")
    matches = re.finditer(pat, text, re.I)
    for m in matches:
        print(f"  Match: {repr(m.group(0))} | Group 1: {repr(m.group(1))}")
