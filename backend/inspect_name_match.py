import re

text = """
SPR UAC MRC ecick Caracal are.
Mobile: 8452098224 Aadhaar is proof of identity, not of citizenship or Date of Birth (DOB). DOB
Shubham Nitin Renuke
oieq aRa/DOB: 23/08/2005
"""

lines = [line.strip() for line in text.split("\n") if line.strip()]

dob_idx = -1
for idx, line in enumerate(lines):
    has_dob_kw = re.search(r"\b(?:dob|date of birth|yob|year of birth|birth|born)\b", line, re.I)
    has_date = re.search(r"\b\d{2}[/-]\d{2}[/-]\d{4}\b", line) or re.search(r"\b(19\d{2}|20\d{2})\b", line)
    if has_dob_kw and has_date:
        print(f"Found DOB at line index {idx}: {line!r}")
        dob_idx = idx
        break

if dob_idx > 0:
    for offset in [1, 2]:
        if dob_idx - offset >= 0:
            candidate = lines[dob_idx - offset]
            print(f"Candidate (offset {offset}): {candidate!r}")
            skip_words = ["government", "india", "aadhaar", "uidai", "information", "help", "download", 
                          "unique", "address", "to", "phone", "mobile", "signature", "verified", "male", "female", "enrolment"]
            has_skip = any(w in candidate.lower() for w in skip_words)
            print(f"  has_skip: {has_skip}")
            if not has_skip:
                candidate_clean = re.sub(r'^[^A-Za-z]+', '', candidate)
                candidate_clean = re.sub(r'[^A-Za-z\s]+$', '', candidate_clean).strip()
                print(f"  Cleaned: {candidate_clean!r}, length: {len(candidate_clean)}, words: {len(candidate_clean.split())}")
                break
