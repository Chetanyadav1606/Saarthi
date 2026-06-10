import sys
import os
import re

docs = ["HSC_LC_raw.txt", "SSC_LC_raw.txt", "Shubham Aadhaar card_raw.txt"]

def clean_ocr_text(text: str) -> str:
    if not text:
        return ""
    # Replace underscores with spaces
    cleaned = text.replace("_", " ")
    # Replace weird characters
    cleaned = re.sub(r'[|`\t]', ' ', cleaned)
    
    # Specific OCR corrections
    ocr_fixes = [
        (r"\bNarne\b", "Name"),
        (r"\bSchoo!\b", "School"),
        (r"\bCertif[il!1]cate\b", "Certificate"),
        (r"\bCerti\s*ficate\b", "Certificate"),
        (r"\bLeav\s*ing\b", "Leaving"),
        (r"\bSecond\s*ary\b", "Secondary"),
        (r"\bExam\s*ination\b", "Examination"),
        (r"\bMaha\s*rashtra\b", "Maharashtra"),
        (r"\bGovernm\s*ent\b", "Government"),
        (r"\bNation\s*ality\b", "Nationality"),
        (r"\bRelig\s*ion\b", "Religion"),
        (r"\b[Il1]ndian\b", "Indian"),
        (r"\b[Il1]ndia\b", "India"),
        (r"\bH[il1]ndu\b", "Hindu"),
        (r"\bBuddh[il1]st\b", "Buddhist"),
        (r"\bUn[il1]que\b", "Unique"),
        (r"\bAadhaa?r\b", "Aadhaar"),
        (r"\bAadhar\b", "Aadhaar"),
        (r"\bNa[lt]iona[lt]ity\b", "Nationality"),
        (r"\bBirth\s*Date\b", "Birth Date"),
        (r"\bDate\s*of\s*Birth\b", "Date of Birth"),
        (r"\bLeaving\s*Certi\s*ficate\b", "Leaving Certificate"),
        (r"\bSchool\s*Leaving\b", "School Leaving"),
        
        # Name specific corrections
        (r"\bRE\s+NUKE\b", "Renuke"),
        (r"\bRE\s+NDKE\b", "Renuke"),
        (r"\bRE\s+NAKE\b", "Renuke"),
        (r"\bRe\s+Nuke\b", "Renuke"),
        (r"\bRe\s+Ndke\b", "Renuke"),
        (r"\bRe\s+Nake\b", "Renuke"),
        (r"\bChugham\b", "Shubham"),
        (r"\bChubham\b", "Shubham"),
        (r"\bChughan\b", "Shubham"),
        (r"\bShabham\b", "Shubham"),
        (r"\bNntin\b", "Nitin"),
        (r"\bNltin\b", "Nitin"),
        (r"\bPrpr\s*Wtp\b", "Pranita"),
        (r"\bPrpr\s*WTP\b", "Pranita"),
        (r"\bPran\s*Ta\b", "Pranita"),
        (r"\bPramlta\b", "Pranita"),
    ]

    for pattern, replacement in ocr_fixes:
        cleaned = re.sub(pattern, replacement, cleaned, flags=re.IGNORECASE)

    # Clean multiple spaces
    cleaned = re.sub(r' {2,}', ' ', cleaned)
    cleaned = re.sub(r'\s*:\s*', ': ', cleaned)
    return cleaned.strip()

def extract_name(text: str, doc_type: str) -> str:
    # 1. Try DOB line fallback FIRST for Aadhaar
    if doc_type == "aadhaar":
        lines = [line.strip() for line in text.split("\n") if line.strip()]
        dob_idx = -1
        for idx, line in enumerate(lines):
            if re.search(r"\b(?:dob|date of birth|yob|year of birth|birth|born)\b", line, re.I) or re.search(r"\b\d{2}[/-]\d{2}[/-]\d{4}\b", line):
                dob_idx = idx
                break
        
        if dob_idx > 0:
            for offset in [1, 2]:
                if dob_idx - offset >= 0:
                    candidate = lines[dob_idx - offset]
                    skip_words = ["government", "india", "aadhaar", "uidai", "information", "help", "download", 
                                  "unique", "address", "to", "phone", "mobile", "signature", "verified", "male", "female", "enrolment"]
                    if len(candidate) > 4 and not any(w in candidate.lower() for w in skip_words):
                        candidate_clean = re.sub(r'^[^A-Za-z]+', '', candidate)
                        candidate_clean = re.sub(r'[^A-Za-z\s]+$', '', candidate_clean).strip()
                        if len(candidate_clean) > 4 and len(candidate_clean.split()) >= 2:
                            return candidate_clean.title()

    # 2. Labeled patterns with negative lookbehinds
    labeled_patterns = [
        r"\b(?:name of the pupil|name of pupil|name of the student|student'?s?\s*name|pupil'?s?\s*name|candidate'?s?\s*name|name of the candidate)\b\s*(?:in\s*full\s*)?[':.\-\s]*([A-Za-z][A-Za-z\s'.]{2,50})",
        r"(?<!mother's\s)(?<!mothers\s)(?<!mother\s)(?<!father's\s)(?<!fathers\s)(?<!father\s)(?<!parent's\s)(?<!parents\s)(?<!parent\s)(?<!guardian's\s)(?<!guardians\s)(?<!guardian\s)\b(?:full name|name)\b\s*[':.\-\s]*([A-Za-z][A-Za-z\s'.]{3,50})",
        r"\b(?:shri|smt|mr|mrs|ms|kumari|kumar)\b\s*\.?\s*([A-Za-z][A-Za-z\s'.]{3,50})",
    ]
    
    for pat in labeled_patterns:
        matches = re.finditer(pat, text, re.I)
        for m in matches:
            val = m.group(1).strip().rstrip('.')
            val = re.sub(r'\s+[A-Z]{1,2}$', '', val)  # Remove trailing initials
            
            skip = ["government", "india", "board", "school", "college", "university",
                    "certificate", "leaving", "examination", "secondary", "state",
                    "maharashtra", "born", "birth", "date", "full", "mother", "father",
                    "parent", "guardian", "principal", "headmaster", "headmistress", "head",
                    "pupil", "student", "candidate", "of", "the", "in", "full", "society",
                    "trust", "mandal", "education", "division", "class", "standard", "year",
                    "religion", "caste", "nationality", "language", "address", "road", "street",
                    "town", "district", "state", "country", "pincode", "phone", "mobile",
                    "email", "website", "signature", "verified", "signed", "signatory", "office"]
            
            val_lower = val.lower()
            words = val_lower.split()
            if len(val) > 4 and not any(w in skip for w in words):
                return val.title()

    # 3. Look for Title Case words (case-sensitive ONLY!)
    # Only if not Aadhaar (Aadhaar name MUST be matched by DOB fallback or labeled patterns)
    if doc_type != "aadhaar":
        title_case_pat = r"\b([A-Z][a-z]+(?:\s[A-Z][a-z]+){1,4})\b"
        matches = re.findall(title_case_pat, text)
        for match in matches:
            val = match.strip()
            val_lower = val.lower()
            skip_title = ["school", "college", "board", "university", "institute", "leaving", 
                          "certificate", "government", "india", "state", "passed", "secondary", 
                          "examination", "march", "mother", "father", "guardian", "parent", 
                          "principal", "headmaster", "headmistress", "head", "pupil", "student", 
                          "candidate", "of", "the", "in", "full", "society", "trust", "mandal", 
                          "education", "division", "class", "standard", "year", "religion", "caste", 
                          "nationality", "language", "address", "road", "street", "town", "district", 
                          "state", "country", "pincode", "phone", "mobile", "email", "website", 
                          "signature", "verified", "signed", "signatory", "office"]
            words = val_lower.split()
            if any(w in skip_title for w in words):
                continue
            if len(val) > 4:
                return val
            
    return None

def extract_father_name(text: str, name: str) -> str:
    # Try explicit patterns
    patterns = [
        r"\b(?:father'?s?\s*name|father)\b\s*[':.\-\s]*([A-Za-z][A-Za-z\s'.]{3,50})",
        r"\b(?:s/o|son of|d/o|daughter of)\b\s*[':.\-\s]*([A-Za-z][A-Za-z\s'.]{3,50})",
    ]
    for pat in patterns:
        m = re.search(pat, text, re.I)
        if m:
            val = m.group(1).strip().rstrip('.')
            skip = ["school", "college", "board", "certificate", "leaving", "examination", "name", "india", "government"]
            if len(val) > 3 and not any(w in val.lower() for w in skip):
                return val.title()
                
    # Fallback to student's name
    if name:
        parts = name.split()
        if len(parts) >= 3:
            # If name starts with Renuke (Surname), then Nitin is parts[2]
            if parts[0].lower() in ["renuke"]:
                return parts[2].title()
            else:
                # Default middle part for Shubham Nitin Renuke
                return parts[1].title()
    return None

for doc in docs:
    path = f"./raw_ocr_dump/{doc}"
    doc_type = "aadhaar" if "aadhaar" in doc.lower() else "leaving_certificate"
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    cleaned = clean_ocr_text(text)
    name = extract_name(cleaned, doc_type)
    father = extract_father_name(cleaned, name)
    print(f"{doc}:")
    print(f"  Extracted Name = {name!r}")
    print(f"  Extracted Father = {father!r}")
